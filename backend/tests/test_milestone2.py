import mongomock
import pytest
from fastapi.testclient import TestClient

from backend.app.core.database import set_database
from backend.main import app
from scripts.import_dataset import (
    load_json,
    load_restaurants,
    upsert_records,
    validate_dishes,
)


@pytest.fixture(autouse=True)
def database():
    set_database(mongomock.MongoClient().twiggy_genie)
    yield
    set_database(None)


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def register(client: TestClient, email: str, password: str = "password123"):
    return client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": password,
            "name": "Test User",
            "profile": {
                "diet": "veg",
                "allergens": ["peanut"],
                "addresses": [{
                    "label": "Home",
                    "city": "Bengaluru",
                    "is_default": True,
                }],
                "default_budget": 500,
            },
        },
    )


def test_registration_login_and_profile(client: TestClient) -> None:
    registered = register(client, "one@example.com")
    assert registered.status_code == 201
    body = registered.json()
    assert body["token"]
    assert body["user"]["profile"]["diet"] == "veg"

    login = client.post(
        "/api/auth/login",
        json={"email": "one@example.com", "password": "password123"},
    )
    assert login.status_code == 200

    headers = {"Authorization": f"Bearer {body['token']}"}
    profile = client.get("/api/users/me", headers=headers)
    assert profile.status_code == 200
    assert profile.json()["email"] == "one@example.com"

    updated = client.patch(
        "/api/users/me",
        headers=headers,
        json={"name": "Updated Name", "diet": "jain", "allergens": ["dairy"], "default_budget": 750},
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Updated Name"
    assert updated.json()["profile"]["diet"] == "jain"
    assert updated.json()["profile"]["allergens"] == ["dairy"]
    assert updated.json()["profile"]["default_budget"] == 750


def test_duplicate_registration(client: TestClient) -> None:
    assert register(client, "duplicate@example.com").status_code == 201
    assert register(client, "duplicate@example.com").status_code == 409


def test_bad_login_and_missing_auth(client: TestClient) -> None:
    register(client, "login@example.com")
    assert client.post(
        "/api/auth/login",
        json={"email": "login@example.com", "password": "wrong-password"},
    ).status_code == 401
    assert client.get("/api/users/me").status_code == 401
    assert client.get(
        "/api/users/me",
        headers={"Authorization": "Bearer invalid.token"},
    ).status_code == 401


def test_eval_token_creates_fresh_user_and_usable_profile(
    client: TestClient,
) -> None:
    first = client.post(
        "/api/eval/token",
        json={
            "diet": "veg",
            "allergens": ["peanuts"],
            "city": "Bengaluru",
            "budget": 500,
        },
    )
    second = client.post(
        "/api/eval/token",
        json={
            "diet": "jain",
            "allergens": [],
            "city": "Mumbai",
            "budget": 400,
        },
    )
    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["token"] != second.json()["token"]

    profile = client.get(
        "/api/users/me",
        headers={"Authorization": f"Bearer {first.json()['token']}"},
    )
    assert profile.status_code == 200
    assert profile.json()["profile"]["diet"] == "veg"
    assert profile.json()["profile"]["allergens"] == ["peanuts"]
    assert profile.json()["profile"]["addresses"][0]["city"] == "Bengaluru"


def test_users_are_isolated(client: TestClient) -> None:
    first = register(client, "first@example.com").json()
    second = register(client, "second@example.com").json()

    first_profile = client.get(
        "/api/users/me",
        headers={"Authorization": f"Bearer {first['token']}"},
    ).json()
    second_profile = client.get(
        "/api/users/me",
        headers={"Authorization": f"Bearer {second['token']}"},
    ).json()

    assert first_profile["id"] != second_profile["id"]
    assert first_profile["email"] == "first@example.com"
    assert second_profile["email"] == "second@example.com"


def test_dataset_import_is_idempotent() -> None:
    database = mongomock.MongoClient().twiggy_genie
    set_database(database)
    restaurants = load_restaurants()
    dishes = validate_dishes(load_json("dishes.json"))

    upsert_records(database, "restaurants", restaurants)
    upsert_records(database, "dishes", dishes)
    upsert_records(database, "restaurants", restaurants)
    upsert_records(database, "dishes", dishes)

    assert database["restaurants"].count_documents({}) == 120
    assert database["dishes"].count_documents({}) == 3000
