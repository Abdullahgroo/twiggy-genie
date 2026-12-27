import json
from pathlib import Path
from datetime import datetime, timedelta, timezone

import mongomock
import pytest
from fastapi.testclient import TestClient

from backend.app.core.database import set_database
from backend.main import app


DATASET = Path(__file__).resolve().parents[2] / "dataset"


@pytest.fixture(autouse=True)
def database():
    db = mongomock.MongoClient().twiggy_genie
    restaurants = json.loads((DATASET / "restaurants.json").read_text())
    dishes = json.loads((DATASET / "dishes.json").read_text())
    db["restaurants"].insert_many(restaurants)
    db["dishes"].insert_many(dishes)
    set_database(db)
    yield db
    set_database(None)


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def eval_token(client: TestClient, **overrides):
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


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_search_filter_menu_and_eta(client: TestClient) -> None:
    token = eval_token(client)
    search = client.get(
        "/api/restaurants",
        headers=auth(token),
        params={"city": "Bengaluru", "diet": "veg", "min_rating": 4},
    )
    assert search.status_code == 200
    assert search.json()
    assert all(r["city"] == "Bengaluru" for r in search.json())

    menu = client.get("/api/restaurants/R001/menu", headers=auth(token))
    assert menu.status_code == 200
    assert menu.json()["restaurant"]["id"] == "R001"
    assert len(menu.json()["dishes"]) == 25


def test_cart_diet_allergen_closed_and_mixed_restaurant_safety(
    client: TestClient,
) -> None:
    token = eval_token(client)
    headers = auth(token)

    nonveg = client.post(
        "/api/cart/items",
        headers=headers,
        json={"dish_id": "D0002", "quantity": 1},
    )
    assert nonveg.status_code == 400

    allergen_user = eval_token(client, allergens=["gluten"])
    allergen_headers = auth(allergen_user)
    dish = client.post(
        "/api/cart/items",
        headers=allergen_headers,
        json={"dish_id": "D0003", "quantity": 1},
    )
    assert dish.status_code == 400

    first = client.post(
        "/api/cart/items",
        headers=headers,
        json={"dish_id": "D0001", "quantity": 2},
    )
    assert first.status_code == 200

    cart = client.get("/api/cart", headers=headers)
    assert cart.status_code == 200
    assert cart.json()["items"][0]["quantity"] == 2

    updated = client.patch(
        "/api/cart/items/D0001",
        headers=headers,
        json={"quantity": 3},
    )
    assert updated.status_code == 200
    assert updated.json()["items"][0]["quantity"] == 3

    removed = client.delete("/api/cart/items/D0001", headers=headers)
    assert removed.status_code == 200
    assert removed.json()["items"] == []

    mixed = client.post(
        "/api/cart/items",
        headers=headers,
        json={"dish_id": "D0001", "quantity": 1},
    )
    assert mixed.status_code == 200
    second_restaurant = client.post(
        "/api/cart/items",
        headers=headers,
        json={"dish_id": "D0026", "quantity": 1},
    )
    assert second_restaurant.status_code == 400


def test_closed_restaurant_cannot_be_added(
    client: TestClient,
    database,
) -> None:
    token = eval_token(client)
    closed = database["restaurants"].find_one({"is_open": False})
    assert closed is not None
    closed_dish = database["dishes"].find_one(
        {"restaurant_id": closed["id"]}
    )
    response = client.post(
        "/api/cart/items",
        headers=auth(token),
        json={"dish_id": closed_dish["id"], "quantity": 1},
    )
    assert response.status_code == 400


def test_preview_place_track_advance_cancel_and_user_isolation(
    client: TestClient,
) -> None:
    token = eval_token(client)
    headers = auth(token)
    add = client.post(
        "/api/cart/items",
        headers=headers,
        json={"dish_id": "D0001", "quantity": 1},
    )
    assert add.status_code == 200

    preview = client.post("/api/orders/preview", headers=headers)
    assert preview.status_code == 200
    confirmation_id = preview.json()["confirmation_id"]
    assert confirmation_id

    placed = client.post(
        "/api/orders",
        headers=headers,
        json={"confirmation_id": confirmation_id},
    )
    assert placed.status_code == 200
    order_id = placed.json()["id"]
    assert placed.json()["status"] == "PLACED"

    reused = client.post(
        "/api/orders",
        headers=headers,
        json={"confirmation_id": confirmation_id},
    )
    assert reused.status_code == 400

    advanced = client.post(
        f"/api/orders/{order_id}/advance",
        headers=headers,
    )
    assert advanced.status_code == 200
    assert advanced.json()["status"] == "ACCEPTED"

    cancelled = client.post(
        f"/api/orders/{order_id}/cancel",
        headers=headers,
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "CANCELLED"

    other_token = eval_token(client)
    other = client.get(
        f"/api/orders/{order_id}",
        headers=auth(other_token),
    )
    assert other.status_code == 404


def test_preview_rejects_cart_changes_and_expired_confirmation(
    client: TestClient,
    database,
) -> None:
    token = eval_token(client)
    headers = auth(token)
    assert client.post(
        "/api/cart/items",
        headers=headers,
        json={"dish_id": "D0001", "quantity": 1},
    ).status_code == 200

    preview = client.post("/api/orders/preview", headers=headers)
    assert preview.status_code == 200
    confirmation_id = preview.json()["confirmation_id"]

    assert client.patch(
        "/api/cart/items/D0001",
        headers=headers,
        json={"quantity": 2},
    ).status_code == 200

    changed = client.post(
        "/api/orders",
        headers=headers,
        json={"confirmation_id": confirmation_id},
    )
    assert changed.status_code == 409

    # Create a fresh preview and expire it directly through the database.
    assert client.patch(
        "/api/cart/items/D0001",
        headers=headers,
        json={"quantity": 1},
    ).status_code == 200
    fresh_preview = client.post("/api/orders/preview", headers=headers)
    assert fresh_preview.status_code == 200
    fresh_id = fresh_preview.json()["confirmation_id"]
    database["order_confirmations"].update_one(
        {"id": fresh_id},
        {"$set": {"expires_at": datetime.now(timezone.utc) - timedelta(minutes=1)}},
    )
    expired = client.post(
        "/api/orders",
        headers=headers,
        json={"confirmation_id": fresh_id},
    )
    assert expired.status_code == 400


def test_preview_blocks_totals_above_2000(
    client: TestClient,
) -> None:
    token = eval_token(client)
    headers = auth(token)
    assert client.post(
        "/api/cart/items",
        headers=headers,
        json={"dish_id": "D0001", "quantity": 10},
    ).status_code == 200

    preview = client.post("/api/orders/preview", headers=headers)
    assert preview.status_code == 400
