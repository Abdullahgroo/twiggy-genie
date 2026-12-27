from types import SimpleNamespace
from typing import Any

from mcp.server.fastmcp.exceptions import ToolError

from backend.mcp_server.server import (
    add_to_cart_tool,
    cancel_order_tool,
    get_menu_tool,
    place_order_tool,
    preview_order_tool,
    search_restaurants_tool,
    track_order_tool,
    view_cart_tool,
)
from backend.app.schemas.mcp import (
    AddToCartInput,
    EmptyInput,
    GetMenuInput,
    OrderActionInput,
    PlaceOrderInput,
    SearchRestaurantsInput,
    PreviewInput,
)


class MCPToolGateway:
    def __init__(self, token: str):
        self.request = SimpleNamespace(
            headers={"authorization": f"Bearer {token}"}
        )
        self.context = SimpleNamespace(
            request_context=SimpleNamespace(request=self.request)
        )

    def call(self, name: str, arguments: dict[str, Any]) -> dict | list:
        try:
            if name == "search_restaurants":
                return [item.model_dump() for item in search_restaurants_tool(
                    SearchRestaurantsInput.model_validate(arguments),
                    self.context,
                )]
            if name == "get_menu":
                return get_menu_tool(
                    GetMenuInput.model_validate(arguments),
                    self.context,
                ).model_dump()
            if name == "add_to_cart":
                return add_to_cart_tool(
                    AddToCartInput.model_validate(arguments),
                    self.context,
                ).model_dump()
            if name == "view_cart":
                return view_cart_tool(
                    EmptyInput.model_validate(arguments),
                    self.context,
                ).model_dump()
            if name == "preview_order":
                return preview_order_tool(
                    PreviewInput.model_validate(arguments),
                    self.context,
                ).model_dump(mode="json")
            if name == "place_order":
                return place_order_tool(
                    PlaceOrderInput.model_validate(arguments),
                    self.context,
                ).model_dump(mode="json")
            if name == "track_order":
                return track_order_tool(
                    OrderActionInput.model_validate(arguments),
                    self.context,
                ).model_dump(mode="json")
            if name == "cancel_order":
                return cancel_order_tool(
                    OrderActionInput.model_validate(arguments),
                    self.context,
                ).model_dump(mode="json")
            raise ValueError(f"Unknown MCP tool: {name}")
        except ToolError as exc:
            raise ValueError(str(exc)) from exc
