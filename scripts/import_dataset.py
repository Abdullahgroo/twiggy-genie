import json
from pathlib import Path
from typing import Iterable

from pymongo.database import Database

from backend.app.core.database import ensure_indexes, get_database


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATASET_DIR = PROJECT_ROOT / "dataset"


def load_json(name: str) -> list[dict]:
    path = DATASET_DIR / name
    if not path.is_file():
        raise FileNotFoundError(f"Required dataset file is missing: {path}")
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, list):
        raise ValueError(f"{path} must contain a JSON array")
    return value


def validate_restaurants(records: Iterable[dict]) -> list[dict]:
    validated = []
    for record in records:
        required = ("id", "name", "city", "cuisine", "lat", "lng", "rating", "is_open")
        missing = [key for key in required if key not in record]
        if missing:
            raise ValueError(f"Restaurant {record.get('id', '<unknown>')} missing: {missing}")
        validated.append(dict(record))
    return validated


def validate_dishes(records: Iterable[dict]) -> list[dict]:
    validated = []
    restaurant_ids = {
        record["id"]
        for record in load_restaurants()
    }
    for record in records:
        required = (
            "id",
            "restaurant_id",
            "name",
            "veg_type",
            "jain_friendly",
            "spice_level",
            "allergens",
            "price",
            "prep_minutes",
            "rating",
        )
        missing = [key for key in required if key not in record]
        if missing:
            raise ValueError(f"Dish {record.get('id', '<unknown>')} missing: {missing}")
        if record["restaurant_id"] not in restaurant_ids:
            raise ValueError(
                f"Dish {record['id']} references unknown restaurant "
                f"{record['restaurant_id']}"
            )
        if record["veg_type"] not in {"veg", "egg", "nonveg"}:
            raise ValueError(f"Dish {record['id']} has invalid veg_type")
        if not isinstance(record["allergens"], list):
            raise ValueError(f"Dish {record['id']} allergens must be a list")
        validated.append(dict(record))
    return validated


def load_restaurants() -> list[dict]:
    return validate_restaurants(load_json("restaurants.json"))


def upsert_records(database: Database, collection: str, records: Iterable[dict]) -> tuple[int, int]:
    inserted = 0
    updated = 0
    for record in records:
        result = database[collection].update_one(
            {"id": record["id"]},
            {"$set": record},
            upsert=True,
        )
        inserted += 1 if result.upserted_id is not None else 0
        updated += 1 if result.upserted_id is None and result.matched_count > 0 else 0
    return inserted, updated


def import_intents(database: Database) -> tuple[int, int]:
    intents = load_json("intents.json")
    return upsert_records(database, "intents", intents)


def main() -> None:
    database = get_database()
    ensure_indexes(database)

    restaurants = load_restaurants()
    dishes = validate_dishes(load_json("dishes.json"))
    restaurant_inserted, restaurant_updated = upsert_records(
        database,
        "restaurants",
        restaurants,
    )
    dish_inserted, dish_updated = upsert_records(database, "dishes", dishes)
    intent_inserted, intent_updated = import_intents(database)

    print(
        "Dataset import complete: "
        f"restaurants {restaurant_inserted} inserted/{restaurant_updated} updated, "
        f"dishes {dish_inserted} inserted/{dish_updated} updated, "
        f"intents {intent_inserted} inserted/{intent_updated} updated"
    )


if __name__ == "__main__":
    main()
