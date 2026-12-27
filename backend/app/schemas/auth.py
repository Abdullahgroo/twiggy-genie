from enum import Enum

from pydantic import BaseModel, EmailStr, Field


class Diet(str, Enum):
    veg = "veg"
    jain = "jain"
    eggetarian = "eggetarian"
    nonveg = "nonveg"


class Address(BaseModel):
    label: str = "Home"
    line1: str = ""
    city: str = ""
    postal_code: str = ""
    lat: float | None = None
    lng: float | None = None
    is_default: bool = True


class ProfileUpdate(BaseModel):
    name: str | None = None
    addresses: list[Address] | None = None
    diet: Diet | None = None
    allergens: list[str] | None = None
    default_budget: float | None = Field(default=None, ge=0)


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    name: str = Field(min_length=1, max_length=100)
    profile: ProfileUpdate | None = None


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserResponse(BaseModel):
    id: str
    email: EmailStr
    name: str
    profile: dict


class AuthResponse(BaseModel):
    user: UserResponse
    token: str


class EvalTokenRequest(BaseModel):
    diet: Diet
    allergens: list[str] = Field(default_factory=list)
    city: str = Field(min_length=1)
    budget: float = Field(default=500, ge=0)


class EvalTokenResponse(BaseModel):
    token: str
