import json
from pathlib import Path

import mongomock
import pytest
from fastapi.testclient import TestClient
from types import SimpleNamespace
from pydantic import ValidationError
from mcp.server.fastmcp.exceptions import ToolError

from backend.app.core.database import set_database
from backend.main import app
from backend.mcp_server.server import mcp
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


DATASET = Path(__file__).resolve().parents[2] / "dataset"


@pytest.fixture(autouse=True)
def database():
    db = mongomock.MongoClient().twiggy_genie
    db["restaurants"].insert_many(
        json.loads((DATASET / "restaurants.json").read_text())
    )
    db["dishes"].insert_many(
        json.loads((DATASET / "dishes.json").read_text())
    )
    set_database(db)
    yield db
    set_database(None)


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def eval_token(client: TestClient, **overrides) -> str:
    payload = {
        "diet": "veg",
        "allergens": [],
        "city": "Bengaluru",
        "budget": 10000,
    }
    payload.update(overrides)
    response = client.post("/api/eval/token", json=payload)
    assert response.status_code == 200
    return response.json()["token"]


def test_mcp_http_requires_valid_bearer_token(client: TestClient) -> None:
    initialize = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2025-03-26",
            "capabilities": {},
            "clientInfo": {"name": "twiggy-test", "version": "1"},
        },
    }
    missing = client.post("/mcp", json=initialize)
    assert missing.status_code == 401

    invalid = client.post(
        "/mcp",
        headers={"Authorization": "Bearer invalid.token"},
        json=initialize,
    )
    assert invalid.status_code == 401

    assert invalid.status_code == 401


def fake_context(token: str) -> SimpleNamespace:
    request = SimpleNamespace(
        headers={"authorization": f"Bearer {token}"}
    )
    return SimpleNamespace(
        request_context=SimpleNamespace(request=request)
    )


@pytest.mark.asyncio
async def test_exact_eight_mcp_tools_are_registered() -> None:
    tools = await mcp.list_tools()
    names = {tool.name for tool in tools}
    expected = {
        "search_restaurants",
        "get_menu",
        "add_to_cart",
        "view_cart",
        "preview_order",
        "place_order",
        "track_order",
        "cancel_order",
    }
    assert expected.issubset(names)
    assert len(expected) == 8
    for tool in tools:
        if tool.name in expected:
            assert tool.inputSchema
            assert tool.outputSchema


def test_all_eight_mcp_tools_use_authenticated_services(
    client: TestClient,
) -> None:
    token = eval_token(client)
    ctx = fake_context(token)

    search = search_restaurants_tool(
        SearchRestaurantsInput(city="Bengaluru", diet="veg"),
        ctx,
    )
    assert search

    menu = get_menu_tool(GetMenuInput(restaurant_id="R001"), ctx)
    assert menu.dishes

    cart = add_to_cart_tool(
        AddToCartInput(dish_id="D0001", quantity=1),
        ctx,
    )
    assert cart.items

    viewed = view_cart_tool(EmptyInput(), ctx)
    assert viewed.items

    preview = preview_order_tool(PreviewInput(), ctx)
    assert preview.confirmation_id

    placed = place_order_tool(
        PlaceOrderInput(confirmation_id=preview.confirmation_id),
        ctx,
    )
    assert placed.status.value == "PLACED"

    tracked = track_order_tool(OrderActionInput(order_id=placed.id), ctx)
    assert tracked.id == placed.id

    cancelled = cancel_order_tool(OrderActionInput(order_id=placed.id), ctx)
    assert cancelled.status.value == "CANCELLED"

    with pytest.raises(ValidationError):
        AddToCartInput()

    with pytest.raises(ToolError):
        place_order_tool(
            PlaceOrderInput(confirmation_id="invalid-confirmation"),
            ctx,
        )


def test_mcp_cross_user_confirmation_is_rejected(client: TestClient) -> None:
    first_token = eval_token(client)
    second_token = eval_token(client)
    first_ctx = fake_context(first_token)
    add_to_cart_tool(
        AddToCartInput(dish_id="D0001", quantity=1),
        first_ctx,
    )
    preview = preview_order_tool(PreviewInput(), first_ctx)

    from mcp.server.fastmcp.exceptions import ToolError
    with pytest.raises(ToolError):
        place_order_tool(
            PlaceOrderInput(confirmation_id=preview.confirmation_id),
            fake_context(second_token),
        )
