from typing import Literal, Optional
from fastapi import APIRouter, Depends, Header, HTTPException, Query, status

from app.core.config import Settings, get_settings
from app.core.deps import AuthenticatedContext, require_roles
from app.schemas.mcp_schemas import (
    McpAddressesResponse,
    McpCartResponse,
    McpCartUpdateRequest,
    McpIntegrationStatusResponse,
    McpMenuSearchResponse,
    McpMode,
    McpPlaceOrderRequest,
    McpPlaceOrderResponse,
    McpRestaurantMenuResponse,
    McpRestaurantSearchResponse,
    McpToolsListResponse,
)
from app.services.swiggy_mcp_client import SwiggyMcpError, SwiggyMcpService

router = APIRouter(prefix="/mcp", tags=["Swiggy MCP Integration"])


def get_swiggy_mcp_service(settings: Settings = Depends(get_settings)) -> SwiggyMcpService:
    mode_raw = getattr(settings, "SWIGGY_MCP_MODE", "auto")
    mode: McpMode = mode_raw if mode_raw in ("auto", "live", "mock") else "auto"
    return SwiggyMcpService(
        mode=mode,
        food_url=getattr(settings, "SWIGGY_MCP_FOOD_URL", "https://mcp.swiggy.com/food"),
        dineout_url=getattr(settings, "SWIGGY_MCP_DINEOUT_URL", "https://mcp.swiggy.com/dineout"),
        oauth_token=getattr(settings, "SWIGGY_MCP_OAUTH_TOKEN", None),
    )


def _translate_mcp_error(exc: SwiggyMcpError) -> HTTPException:
    code = exc.status_code or (429 if exc.is_rate_limited else 401 if exc.is_auth_error else 502)
    return HTTPException(status_code=code, detail=exc.message)


@router.get("/status", response_model=McpIntegrationStatusResponse)
async def get_mcp_status(
    x_swiggy_oauth_token: Optional[str] = Header(default=None, alias="X-Swiggy-OAuth-Token"),
    ctx: AuthenticatedContext = Depends(
        require_roles("student", "hostel_rep", "restaurant_partner", "ops_admin")
    ),
    service: SwiggyMcpService = Depends(get_swiggy_mcp_service),
) -> McpIntegrationStatusResponse:
    del ctx
    return service.get_status(request_token=x_swiggy_oauth_token)


@router.get("/tools", response_model=McpToolsListResponse)
async def list_mcp_tools(
    server: Literal["food", "dineout"] = Query(default="food"),
    x_swiggy_oauth_token: Optional[str] = Header(default=None, alias="X-Swiggy-OAuth-Token"),
    ctx: AuthenticatedContext = Depends(
        require_roles("student", "hostel_rep", "restaurant_partner", "ops_admin")
    ),
    service: SwiggyMcpService = Depends(get_swiggy_mcp_service),
) -> McpToolsListResponse:
    del ctx
    try:
        return await service.list_tools(server=server, request_token=x_swiggy_oauth_token)
    except SwiggyMcpError as exc:
        raise _translate_mcp_error(exc) from exc


@router.get("/addresses", response_model=McpAddressesResponse)
async def get_mcp_addresses(
    x_swiggy_oauth_token: Optional[str] = Header(default=None, alias="X-Swiggy-OAuth-Token"),
    ctx: AuthenticatedContext = Depends(require_roles("student", "hostel_rep", "ops_admin")),
    service: SwiggyMcpService = Depends(get_swiggy_mcp_service),
) -> McpAddressesResponse:
    del ctx
    try:
        return await service.get_addresses(request_token=x_swiggy_oauth_token)
    except SwiggyMcpError as exc:
        raise _translate_mcp_error(exc) from exc


@router.get("/restaurants", response_model=McpRestaurantSearchResponse)
async def search_mcp_restaurants(
    query: str = Query(..., min_length=1, max_length=120),
    address_id: Optional[str] = Query(default=None),
    latitude: Optional[float] = Query(default=None),
    longitude: Optional[float] = Query(default=None),
    offset: Optional[int] = Query(default=None, ge=0),
    x_swiggy_oauth_token: Optional[str] = Header(default=None, alias="X-Swiggy-OAuth-Token"),
    ctx: AuthenticatedContext = Depends(
        require_roles("student", "hostel_rep", "restaurant_partner", "ops_admin")
    ),
    service: SwiggyMcpService = Depends(get_swiggy_mcp_service),
) -> McpRestaurantSearchResponse:
    del ctx
    try:
        return await service.search_restaurants(
            query=query,
            address_id=address_id,
            latitude=latitude,
            longitude=longitude,
            offset=offset,
            request_token=x_swiggy_oauth_token,
        )
    except SwiggyMcpError as exc:
        raise _translate_mcp_error(exc) from exc


@router.get("/restaurants/{restaurant_id}/menu", response_model=McpRestaurantMenuResponse)
async def get_mcp_restaurant_menu(
    restaurant_id: str,
    address_id: Optional[str] = Query(default=None),
    latitude: Optional[float] = Query(default=None),
    longitude: Optional[float] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=5, ge=1, le=8),
    x_swiggy_oauth_token: Optional[str] = Header(default=None, alias="X-Swiggy-OAuth-Token"),
    ctx: AuthenticatedContext = Depends(
        require_roles("student", "hostel_rep", "restaurant_partner", "ops_admin")
    ),
    service: SwiggyMcpService = Depends(get_swiggy_mcp_service),
) -> McpRestaurantMenuResponse:
    del ctx
    try:
        return await service.get_restaurant_menu(
            restaurant_id=restaurant_id,
            address_id=address_id,
            latitude=latitude,
            longitude=longitude,
            page=page,
            page_size=page_size,
            request_token=x_swiggy_oauth_token,
        )
    except SwiggyMcpError as exc:
        raise _translate_mcp_error(exc) from exc


@router.get("/menu/search", response_model=McpMenuSearchResponse)
async def search_mcp_menu(
    query: str = Query(..., min_length=1, max_length=120),
    restaurant_id: Optional[str] = Query(default=None),
    address_id: Optional[str] = Query(default=None),
    veg_filter: Optional[int] = Query(default=None, ge=0, le=1),
    offset: Optional[int] = Query(default=None, ge=0),
    x_swiggy_oauth_token: Optional[str] = Header(default=None, alias="X-Swiggy-OAuth-Token"),
    ctx: AuthenticatedContext = Depends(
        require_roles("student", "hostel_rep", "restaurant_partner", "ops_admin")
    ),
    service: SwiggyMcpService = Depends(get_swiggy_mcp_service),
) -> McpMenuSearchResponse:
    del ctx
    try:
        return await service.search_menu(
            query=query,
            restaurant_id=restaurant_id,
            address_id=address_id,
            veg_filter=veg_filter,
            offset=offset,
            request_token=x_swiggy_oauth_token,
        )
    except SwiggyMcpError as exc:
        raise _translate_mcp_error(exc) from exc


@router.post("/cart", response_model=McpCartResponse)
async def update_mcp_cart(
    payload: McpCartUpdateRequest,
    x_swiggy_oauth_token: Optional[str] = Header(default=None, alias="X-Swiggy-OAuth-Token"),
    ctx: AuthenticatedContext = Depends(require_roles("student", "hostel_rep", "ops_admin")),
    service: SwiggyMcpService = Depends(get_swiggy_mcp_service),
) -> McpCartResponse:
    try:
        return await service.update_food_cart(
            user_id=ctx.user.id,
            payload=payload,
            request_token=x_swiggy_oauth_token,
        )
    except SwiggyMcpError as exc:
        raise _translate_mcp_error(exc) from exc


@router.get("/cart", response_model=McpCartResponse)
async def get_mcp_cart(
    address_id: str = Query(default="mock-addr-kitsw-a"),
    restaurant_name: Optional[str] = Query(default=None),
    x_swiggy_oauth_token: Optional[str] = Header(default=None, alias="X-Swiggy-OAuth-Token"),
    ctx: AuthenticatedContext = Depends(require_roles("student", "hostel_rep", "ops_admin")),
    service: SwiggyMcpService = Depends(get_swiggy_mcp_service),
) -> McpCartResponse:
    try:
        return await service.get_food_cart(
            user_id=ctx.user.id,
            address_id=address_id,
            restaurant_name=restaurant_name,
            request_token=x_swiggy_oauth_token,
        )
    except SwiggyMcpError as exc:
        raise _translate_mcp_error(exc) from exc


@router.delete("/cart")
async def flush_mcp_cart(
    x_swiggy_oauth_token: Optional[str] = Header(default=None, alias="X-Swiggy-OAuth-Token"),
    ctx: AuthenticatedContext = Depends(require_roles("student", "hostel_rep", "ops_admin")),
    service: SwiggyMcpService = Depends(get_swiggy_mcp_service),
) -> dict:
    try:
        return await service.flush_food_cart(user_id=ctx.user.id, request_token=x_swiggy_oauth_token)
    except SwiggyMcpError as exc:
        raise _translate_mcp_error(exc) from exc


@router.post("/order", response_model=McpPlaceOrderResponse)
async def place_mcp_order(
    payload: McpPlaceOrderRequest,
    x_swiggy_oauth_token: Optional[str] = Header(default=None, alias="X-Swiggy-OAuth-Token"),
    ctx: AuthenticatedContext = Depends(require_roles("student", "hostel_rep", "ops_admin")),
    service: SwiggyMcpService = Depends(get_swiggy_mcp_service),
) -> McpPlaceOrderResponse:
    try:
        return await service.place_food_order(
            user_id=ctx.user.id,
            payload=payload,
            request_token=x_swiggy_oauth_token,
        )
    except SwiggyMcpError as exc:
        raise _translate_mcp_error(exc) from exc
