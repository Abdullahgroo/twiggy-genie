from typing import Literal

from pydantic import BaseModel, Field

from .commerce import DishResult


class SearchRestaurantsInput(BaseModel):
    city: str | None = None
    cuisine: str | None = None
    diet: Literal["veg", "jain", "eggetarian", "nonveg"] | None = None
    allergens: list[str] = Field(default_factory=list)
    max_price: float | None = Field(default=None, ge=0)
    min_rating: float | None = Field(default=None, ge=0, le=5)
    max_eta: int | None = Field(default=None, ge=1)
    is_open: bool | None = None
    max_results: int | None = Field(default=None, ge=1, le=5)
    dish_keyword: str | None = Field(default=None, min_length=1, max_length=100)


class GetMenuInput(BaseModel):
    restaurant_id: str = Field(min_length=1)
    diet: Literal["veg", "jain", "eggetarian", "nonveg"] | None = None
    allergens: list[str] = Field(default_factory=list)
    max_price: float | None = Field(default=None, ge=0)
    dish_keyword: str | None = Field(default=None, min_length=1, max_length=100)


class AddToCartInput(BaseModel):
    dish_id: str = Field(min_length=1)
    quantity: int = Field(default=1, ge=1, le=50)


class EmptyInput(BaseModel):
    pass


class PreviewInput(BaseModel):
    additional_confirmation: bool = False


class PlaceOrderInput(BaseModel):
    confirmation_id: str = Field(min_length=1)


class OrderActionInput(BaseModel):
    order_id: str = Field(min_length=1)


class RestaurantMenuInfo(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    description: str
    lat: float
    lng: float
    rating: float
    open_hours: str
    is_open: bool
    price_band: int


class RestaurantMenuOutput(BaseModel):
    restaurant: RestaurantMenuInfo
    dishes: list[DishResult]
