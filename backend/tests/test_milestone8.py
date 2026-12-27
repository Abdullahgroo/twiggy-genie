from concurrent.futures import ThreadPoolExecutor
import json
from threading import Barrier
from pathlib import Path

import mongomock
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from backend.app.core.config import Settings, get_settings
from backend.app.core import database as database_module
from backend.app.core.database import ensure_indexes, get_database, set_database
from backend.app.services import commerce
from backend.main import app


DATASET = Path(__file__).resolve().parents[2] / "dataset"


@pytest.fixture
def runtime():
    database = mongomock.MongoClient().twiggy_genie
    database["restaurants"].insert_many(
        json.loads((DATASET / "restaurants.json").read_text(encoding="utf-8"))
    )
    database["dishes"].insert_many(
        json.loads((DATASET / "dishes.json").read_text(encoding="utf-8"))
    )
    ensure_indexes(database)
    set_database(database)
    get_settings.cache_clear()
    with TestClient(app) as client:
        yield client, database
    set_database(None)
    get_settings.cache_clear()


def evaluation_token(client: TestClient) -> str:
    response = client.post(
        "/api/eval/token",
        json={
            "diet": "veg",
            "allergens": [],
            "city": "Bengaluru",
            "budget": 10000,
        },
    )
    assert response.status_code == 200
    return response.json()["token"]


def test_database_client_uses_reliable_atlas_connection_timeouts(monkeypatch) -> None:
    options = {}

    class FakeMongoClient:
        def __init__(self, _uri, **kwargs):
            options.update(kwargs)

        def __getitem__(self, name):
            return {"database_name": name}

    monkeypatch.setattr(database_module, "MongoClient", FakeMongoClient)
    set_database(None)
    try:
        database = get_database()
        assert database["database_name"] == get_settings().mongodb_db
        assert options == {
            "serverSelectionTimeoutMS": 15000,
            "connectTimeoutMS": 10000,
        }
    finally:
        set_database(None)


def test_production_settings_reject_insecure_defaults() -> None:
    with pytest.raises(ValidationError, match="JWT_SECRET"):
        Settings(
            app_env="production",
            mongodb_uri="mongodb+srv://cluster.example/twiggy",
            jwt_secret="change-me-in-development-change-me",
            cors_origins=["https://app.example"],
            llm_provider="mock",
        )


def test_production_settings_reject_wildcard_cors_and_missing_provider_key() -> None:
    secure_secret = "a" * 48
    with pytest.raises(ValidationError, match="CORS_ORIGINS"):
        Settings(
            app_env="production",
            mongodb_uri="mongodb+srv://cluster.example/twiggy",
            jwt_secret=secure_secret,
            cors_origins=["*"],
            llm_provider="mock",
        )
    with pytest.raises(ValidationError, match="GROQ_API_KEY"):
        Settings(
            app_env="production",
            mongodb_uri="mongodb+srv://cluster.example/twiggy",
            jwt_secret=secure_secret,
            cors_origins=["https://app.example"],
            llm_provider="groq",
        )


def test_readiness_endpoint_checks_database(runtime) -> None:
    client, _ = runtime
    response = client.get("/health/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ready", "database": "ok"}


def test_production_disables_user_order_status_simulation(runtime, monkeypatch) -> None:
    client, _ = runtime
    token = evaluation_token(client)
    headers = {"Authorization": f"Bearer {token}"}
    added = client.post(
        "/api/cart/items",
        headers=headers,
        json={"dish_id": "D0001", "quantity": 1},
    )
    assert added.status_code == 200
    preview = client.post("/api/orders/preview", headers=headers)
    assert preview.status_code == 200
    placed = client.post(
        "/api/orders",
        headers=headers,
        json={"confirmation_id": preview.json()["confirmation_id"]},
    )
    assert placed.status_code == 200

    monkeypatch.setattr(
        "backend.app.api.commerce.get_settings",
        lambda: type("ProductionSettings", (), {"app_env": "production"})(),
    )
    response = client.post(
        f"/api/orders/{placed.json()['id']}/advance",
        headers=headers,
    )
    assert response.status_code == 404


def test_confirmation_can_only_create_one_order_under_concurrent_replay(
    runtime,
    monkeypatch,
) -> None:
    client, database = runtime
    token = evaluation_token(client)
    headers = {"Authorization": f"Bearer {token}"}
    assert client.post(
        "/api/cart/items",
        headers=headers,
        json={"dish_id": "D0001", "quantity": 1},
    ).status_code == 200
    preview_response = client.post("/api/orders/preview", headers=headers)
    assert preview_response.status_code == 200
    confirmation_id = preview_response.json()["confirmation_id"]
    user = client.get("/api/users/me", headers=headers).json()

    original_build_preview = commerce.build_cart_preview
    barrier = Barrier(2)

    def synchronized_preview(db, current_user):
        value = original_build_preview(db, current_user)
        barrier.wait(timeout=10)
        return value

    monkeypatch.setattr(commerce, "build_cart_preview", synchronized_preview)

    def place_once():
        try:
            commerce.place_order(database, user, confirmation_id)
            return "placed"
        except ValueError:
            return "rejected"

    with ThreadPoolExecutor(max_workers=2) as executor:
        outcomes = list(executor.map(lambda _: place_once(), range(2)))

    assert sorted(outcomes) == ["placed", "rejected"]
    assert database["orders"].count_documents({"confirmation_id": confirmation_id}) == 1
    confirmation = database["order_confirmations"].find_one({"id": confirmation_id})
    assert confirmation["used"] is True
