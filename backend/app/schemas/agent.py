from typing import Literal

from pydantic import BaseModel, Field

from .commerce import DishResult, RestaurantResult


class AgentChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    conversation_id: str | None = None


class AgentRecommendation(BaseModel):
    restaurant: RestaurantResult
    dish: DishResult


class ToolTrace(BaseModel):
    tool: str
    arguments: dict
    status: Literal["success", "error"]
    result: dict | list | str | None = None
    error: str | None = None


class AgentChatResponse(BaseModel):
    conversation_id: str
    message: str
    tool_calls: list[ToolTrace] = Field(default_factory=list)
    recommendations: list[AgentRecommendation] = Field(default_factory=list)
    cart_preview: dict | None = None
    confirmation_required: bool = False
    extra_confirmation_required: bool = False
