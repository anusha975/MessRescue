from dataclasses import dataclass
from typing import Any, Dict, Optional
import httpx
import jwt
from fastapi import HTTPException, status

from app.core.config import Settings


@dataclass
class TokenClaims:
    user_id: str
    email: Optional[str]
    raw_claims: Dict[str, Any]


def decode_supabase_jwt(token: str, settings: Settings) -> TokenClaims:
    """Verify a Supabase JWT token using configured secret or JWKS."""
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing bearer access token.",
        )

    try:
        header = jwt.get_unverified_header(token)
        alg = header.get("alg", "HS256")

        if alg.startswith("HS"):
            if not settings.SUPABASE_JWT_SECRET:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="SUPABASE_JWT_SECRET is not configured on backend.",
                )
            payload = jwt.decode(
                token,
                settings.SUPABASE_JWT_SECRET,
                algorithms=[alg],
                audience="authenticated",
                options={"verify_aud": False},
            )
        else:
            if not settings.SUPABASE_URL:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="SUPABASE_URL is required for asymmetric JWT verification.",
                )
            jwks_url = f"{settings.SUPABASE_URL.rstrip('/')}/auth/v1/.well-known/jwks.json"
            jwk_client = jwt.PyJWKClient(jwks_url)
            signing_key = jwk_client.get_signing_key_from_jwt(token)
            payload = jwt.decode(
                token,
                signing_key.key,
                algorithms=[alg],
                options={"verify_aud": False},
            )

        user_id = payload.get("sub")
        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="JWT missing subject claim.",
            )
        return TokenClaims(
            user_id=str(user_id),
            email=payload.get("email"),
            raw_claims=payload,
        )
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired. Please sign in again.",
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
        ) from exc


class SupabaseAuthClient:
    """Thin async client for Supabase GoTrue Auth REST endpoints."""

    def __init__(self, settings: Settings, http_client: Optional[httpx.AsyncClient] = None):
        self.settings = settings
        self._client = http_client

    def _base_url(self) -> str:
        if not self.settings.SUPABASE_URL:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Supabase Auth is not configured on this server.",
            )
        return f"{self.settings.SUPABASE_URL.rstrip('/')}/auth/v1"

    def _headers(self, bearer: Optional[str] = None, use_service_role: bool = False) -> Dict[str, str]:
        api_key = (
            self.settings.SUPABASE_SERVICE_ROLE_KEY
            if use_service_role and self.settings.SUPABASE_SERVICE_ROLE_KEY
            else self.settings.SUPABASE_ANON_KEY or self.settings.SUPABASE_SERVICE_ROLE_KEY
        )
        if not api_key:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Supabase API key is not configured on this server.",
            )
        headers = {"apikey": api_key, "Content-Type": "application/json"}
        if bearer:
            headers["Authorization"] = f"Bearer {bearer}"
        return headers

    async def _request(
        self,
        method: str,
        path: str,
        json_body: Optional[Dict[str, Any]] = None,
        bearer: Optional[str] = None,
        use_service_role: bool = False,
    ) -> Dict[str, Any]:
        url = f"{self._base_url()}{path}"
        headers = self._headers(bearer=bearer, use_service_role=use_service_role)

        if self._client is not None:
            resp = await self._client.request(method, url, json=json_body, headers=headers, timeout=15.0)
        else:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.request(method, url, json=json_body, headers=headers)

        if resp.status_code >= 400:
            err_payload = resp.json() if resp.content else {}
            msg = (
                err_payload.get("msg")
                or err_payload.get("error_description")
                or err_payload.get("error")
                or "Authentication request failed."
            )
            raise HTTPException(status_code=resp.status_code, detail=msg)

        return resp.json() if resp.content else {}

    async def sign_up_student(
        self,
        email: str,
        password: str,
        full_name: str,
        hostel_id: str,
        room_number: Optional[str] = None,
    ) -> Dict[str, Any]:
        return await self._request(
            "POST",
            "/signup",
            json_body={
                "email": email,
                "password": password,
                "data": {
                    "full_name": full_name,
                    "hostel_id": hostel_id,
                    "room_number": room_number,
                },
            },
        )

    async def sign_in_with_password(self, email: str, password: str) -> Dict[str, Any]:
        return await self._request(
            "POST",
            "/token?grant_type=password",
            json_body={"email": email, "password": password},
        )

    async def refresh_session(self, refresh_token: str) -> Dict[str, Any]:
        return await self._request(
            "POST",
            "/token?grant_type=refresh_token",
            json_body={"refresh_token": refresh_token},
        )

    async def send_password_reset(self, email: str, redirect_to: Optional[str] = None) -> Dict[str, Any]:
        body: Dict[str, Any] = {"email": email}
        if redirect_to:
            body["redirect_to"] = redirect_to
        return await self._request("POST", "/recover", json_body=body)

    async def sign_out(self, access_token: str) -> None:
        await self._request("POST", "/logout", bearer=access_token)
