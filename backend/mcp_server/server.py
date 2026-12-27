from typing import Any

from mcp.server.fastmcp import Context, FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from starlette.requests import Request
from starlette.responses import JSONResponse

from backend.app.core.database import get_database
from backend.app.core.security import decode_access_token
from backend.app.repositories.users import find_user_by_id
from backend.app.schemas.commerce import (
    CartResult,
    DishResult,
    OrderResult,
    PreviewResult,
    RestaurantResult,
)
from backend.app.schemas.mcp import (
    AddToCartInput,
    EmptyInput,
    GetMenuInput,
    OrderActionInput,
    PlaceOrderInput,
    SearchRestaurantsInput,
    RestaurantMenuOutput,
    PreviewInput,
)
from backend.app.services.commerce import (
    build_cart_preview,
    create_confirmation,
    get_restaurant_menu,
    place_order,
    remove_cart_item,
    search_restaurants,
    set_cart_item,
    track_order,
    cancel_order,
    validate_cart_item,
    CartChangedError,
)


mcp = FastMCP(
    "Twiggy Genie",
    instructions="Authenticated commerce tools. Never place an order without a preview confirmation.",
    streamable_http_path="/mcp",
    stateless_http=True,
)


def authenticated_user(ctx: Context) -> dict:
    request: Any = ctx.request_context.request
    if request is None:
        raise ToolError("Authentication required")
    authorization = request.headers.get("authorization")
    if not authorization or not authorization.lower().startswith("bearer "):
        raise ToolError("Authentication required")
    token = authorization.split(" ", 1)[1].strip()
    try:
        user_id = decode_access_token(token)
    except ValueError as exc:
        raise ToolError(str(exc)) from exc
    user = find_user_by_id(get_database(), user_id)
    if user is None:
        raise ToolError("User not found")
    return user


@mcp.tool(
    name="search_restaurants",
    description="Search restaurants using the authenticated user's profile.",
    structured_output=True,
)
def search_restaurants_tool(
    payload: SearchRestaurantsInput,
    ctx: Context,
) -> list[RestaurantResult]:
    user = authenticated_user(ctx)
    try:
        results = search_restaurants(
            get_database(),
            user,
            city=payload.city,
            cuisine=payload.cuisine,
            diet=payload.diet,
            allergens=payload.allergens,
            max_price=payload.max_price,
            min_rating=payload.min_rating,
            max_eta=payload.max_eta,
            is_open=payload.is_open,
            max_results=payload.max_results,
            dish_keyword=payload.dish_keyword,
        )
        return [RestaurantResult.model_validate(item) for item in results]
    except ValueError as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(
    name="get_menu",
    description="Retrieve a restaurant menu.",
    structured_output=True,
)
def get_menu_tool(
    payload: GetMenuInput,
    ctx: Context,
) -> RestaurantMenuOutput:
    authenticated_user(ctx)
    try:
        menu = get_restaurant_menu(
            get_database(),
            payload.restaurant_id,
            diet=payload.diet,
            allergens=payload.allergens,
            max_price=payload.max_price,
            dish_keyword=payload.dish_keyword,
        )
        return RestaurantMenuOutput.model_validate(menu)
    except LookupError as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(
    name="add_to_cart",
    description="Add a dish to the authenticated user's cart.",
    structured_output=True,
)
def add_to_cart_tool(
    payload: AddToCartInput,
    ctx: Context,
) -> CartResult:
    user = authenticated_user(ctx)
    database = get_database()
    try:
        validate_cart_item(database, user, payload.dish_id)
        set_cart_item(database, user["id"], payload.dish_id, payload.quantity)
        return CartResult.model_validate(build_cart_preview(database, user))
    except ValueError as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(
    name="view_cart",
    description="View the authenticated user's cart.",
    structured_output=True,
)
def view_cart_tool(
    payload: EmptyInput,
    ctx: Context,
) -> CartResult:
    user = authenticated_user(ctx)
    try:
        return CartResult.model_validate(build_cart_preview(get_database(), user))
    except ValueError as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(
    name="preview_order",
    description="Validate the cart and create a short-lived order confirmation.",
    structured_output=True,
)
def preview_order_tool(
    payload: PreviewInput,
    ctx: Context,
) -> PreviewResult:
    user = authenticated_user(ctx)
    try:
        created = create_confirmation(
            get_database(),
            user,
            additional_confirmation=payload.additional_confirmation,
        )
        preview = created["preview"]
        return PreviewResult.model_validate({
            "confirmation_id": created["confirmation"]["id"],
            "expires_at": created["confirmation"]["expires_at"],
            "cart": preview,
            "estimated_delivery_minutes": preview["estimated_delivery_minutes"],
        })
    except ValueError as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(
    name="place_order",
    description="Place an order only with an owned, unexpired, unused confirmation ID.",
    structured_output=True,
)
def place_order_tool(
    payload: PlaceOrderInput,
    ctx: Context,
) -> OrderResult:
    user = authenticated_user(ctx)
    try:
        return OrderResult.model_validate(
            place_order(get_database(), user, payload.confirmation_id)
        )
    except PermissionError as exc:
        raise ToolError(str(exc)) from exc
    except CartChangedError as exc:
        raise ToolError(str(exc)) from exc
    except ValueError as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(
    name="track_order",
    description="Track an order owned by the authenticated user.",
    structured_output=True,
)
def track_order_tool(
    payload: OrderActionInput,
    ctx: Context,
) -> OrderResult:
    user = authenticated_user(ctx)
    try:
        return OrderResult.model_validate(
            track_order(get_database(), user["id"], payload.order_id)
        )
    except LookupError as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool(
    name="cancel_order",
    description="Cancel an cancellable order owned by the authenticated user.",
    structured_output=True,
)
def cancel_order_tool(
    payload: OrderActionInput,
    ctx: Context,
) -> OrderResult:
    user = authenticated_user(ctx)
    try:
        return OrderResult.model_validate(
            cancel_order(get_database(), user["id"], payload.order_id)
        )
    except LookupError as exc:
        raise ToolError(str(exc)) from exc
    except ValueError as exc:
        raise ToolError(str(exc)) from exc


class JwtMcpMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] in {"http", "websocket"}:
            path = scope.get("path", "")
            if path == "/mcp" or path.startswith("/mcp/"):
                headers = {key.lower(): value for key, value in scope.get("headers", [])}
                authorization = headers.get(b"authorization")
                if authorization is not None:
                    authorization = authorization.decode("latin-1")
                if not authorization or not authorization.lower().startswith("bearer "):
                    response = JSONResponse(
                        {"detail": "Authentication required"},
                        status_code=401,
                    )
                    await response(scope, receive, send)
                    return
                token = authorization.split(" ", 1)[1].strip()
                try:
                    user_id = decode_access_token(token)
                    if find_user_by_id(get_database(), user_id) is None:
                        raise ValueError("User not found")
                except ValueError as exc:
                    response = JSONResponse(
                        {"detail": str(exc)},
                        status_code=401,
                    )
                    await response(scope, receive, send)
                    return
        await self.app(scope, receive, send)


mcp_app = JwtMcpMiddleware(mcp.streamable_http_app())
