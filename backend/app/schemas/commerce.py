from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


class CartItemInput(BaseModel):
    dish_id: str = Field(min_length=1)
    quantity: int = Field(default=1, ge=1, le=50)


class CartQuantityUpdate(BaseModel):
    quantity: int = Field(ge=1, le=50)


class RestaurantSearch(BaseModel):
    city: str | None = None
    cuisine: str | None = None
    diet: str | None = None
    max_price: float | None = Field(default=None, ge=0)
    min_rating: float | None = Field(default=None, ge=0, le=5)
    max_eta: int | None = Field(default=None, ge=1)
    is_open: bool | None = None


class RestaurantResult(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    description: str
    rating: float
    is_open: bool
    price_band: int
    eta_minutes: int


class DishResult(BaseModel):
    id: str
    restaurant_id: str
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str] | None = None
    ingredients: list[str] | None = None
    allergen_info_verified: bool = False
    price: float
    prep_minutes: int
    rating: float


class CartItemResult(BaseModel):
    dish_id: str
    restaurant_id: str
    name: str
    quantity: int
    unit_price: float
    line_total: float


class CartResult(BaseModel):
    items: list[CartItemResult]
    subtotal: float
    delivery_charge: float
    total: float
    warnings: list[str]
    budget: float


class PreviewResult(BaseModel):
    confirmation_id: str
    expires_at: datetime
    cart: CartResult
    estimated_delivery_minutes: int


class PlaceOrderInput(BaseModel):
    confirmation_id: str = Field(min_length=1)


class OrderStatus(str, Enum):
    placed = "PLACED"
    accepted = "ACCEPTED"
    preparing = "PREPARING"
    out_for_delivery = "OUT_FOR_DELIVERY"
    delivered = "DELIVERED"
    cancelled = "CANCELLED"


class OrderResult(BaseModel):
    id: str
    user_id: str
    status: OrderStatus
    items: list[CartItemResult]
    subtotal: float
    delivery_charge: float
    total: float
    estimated_delivery_minutes: int
    created_at: datetime
    updated_at: datetime
