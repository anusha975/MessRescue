from typing import List, Literal, Optional
from pydantic import BaseModel, EmailStr, Field

AppRole = Literal["student", "hostel_rep", "restaurant_partner", "ops_admin"]

ROLE_REDIRECT_MAP = {
    "student": "/student",
    "hostel_rep": "/hostel-rep",
    "restaurant_partner": "/restaurant-dashboard",
    "ops_admin": "/ops-dashboard",
}


class HostelOut(BaseModel):
    id: str
    name: str
    code: str
    campus_name: str
    student_capacity: int

    model_config = {"from_attributes": True}


class RestaurantOut(BaseModel):
    id: str
    name: str
    cuisines: List[str]
    distance_km: float
    avg_prep_mins: int
    base_solo_delivery_fee: float
    is_active: bool

    model_config = {"from_attributes": True}


class RegisterStudentRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=120)
    hostel_id: str = Field(min_length=1)
    room_number: Optional[str] = Field(default=None, max_length=32)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1)
    expected_role: Optional[AppRole] = None


class RefreshTokenRequest(BaseModel):
    refresh_token: str = Field(min_length=1)


class PasswordResetRequest(BaseModel):
    email: EmailStr
    redirect_to: Optional[str] = None


class ProfileUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    phone: Optional[str] = Field(default=None, max_length=32)
    dietary_preferences: Optional[List[str]] = None
    room_number: Optional[str] = Field(default=None, max_length=32)


class UserProfileOut(BaseModel):
    id: str
    email: EmailStr
    full_name: str
    phone: Optional[str] = None
    role: AppRole
    hostel_id: Optional[str] = None
    hostel_name: Optional[str] = None
    room_number: Optional[str] = None
    restaurant_id: Optional[str] = None
    restaurant_name: Optional[str] = None
    dietary_preferences: List[str] = []
    redirect_path: str


class AuthSessionResponse(BaseModel):
    access_token: Optional[str] = None
    refresh_token: Optional[str] = None
    expires_in: Optional[int] = None
    requires_email_verification: bool = False
    user: UserProfileOut
    message: str


class HostelMemberOut(BaseModel):
    id: str
    user_id: str
    full_name: str
    email: str
    room_number: Optional[str]
    member_role: str
    status: str


class ScopedOrderOut(BaseModel):
    id: str
    order_code: str
    student_id: str
    hostel_id: str
    restaurant_id: str
    subtotal: float
    delivery_fee: float
    status: str

    model_config = {"from_attributes": True}
