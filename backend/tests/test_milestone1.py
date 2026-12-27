import json
from pathlib import Path

from fastapi.testclient import TestClient

from backend.main import app


DATASET_DIR = Path(__file__).resolve().parents[2] / "dataset"


def test_health_endpoint() -> None:
    client = TestClient(app)
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_supplied_dataset_counts_and_ids() -> None:
    restaurants = json.loads((DATASET_DIR / "restaurants.json").read_text())
    dishes = json.loads((DATASET_DIR / "dishes.json").read_text())
    intents = json.loads((DATASET_DIR / "intents.json").read_text())

    assert len(restaurants) == 120
    assert len(dishes) == 3000
    assert len(intents) == 40
    assert all(restaurant["id"] for restaurant in restaurants)
    assert all(dish["id"] for dish in dishes)
    assert all(intent["id"] for intent in intents)
