from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from pymongo.database import Database


def create_user(
    database: Database,
    *,
    email: str,
    password_hash: str,
    name: str,
    profile: dict[str, Any] | None = None,
) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    document = {
        "id": str(uuid4()),
        "email": email.strip().lower(),
        "password_hash": password_hash,
        "name": name.strip(),
        "profile": {
            "addresses": [],
            "diet": "veg",
            "allergens": [],
            "default_budget": 500,
            **(profile or {}),
        },
        "created_at": now,
        "updated_at": now,
    }
    database["users"].insert_one(document)
    return document


def find_user_by_email(database: Database, email: str) -> dict[str, Any] | None:
    return database["users"].find_one({"email": email.strip().lower()})


def find_user_by_id(database: Database, user_id: str) -> dict[str, Any] | None:
    return database["users"].find_one({"id": user_id})


def update_user_profile(
    database: Database,
    user_id: str,
    updates: dict[str, Any],
) -> dict[str, Any] | None:
    set_values = {f"profile.{key}": value for key, value in updates.items()}
    set_values["updated_at"] = datetime.now(timezone.utc)
    result = database["users"].find_one_and_update(
        {"id": user_id},
        {"$set": set_values},
        return_document=True,
    )
    return result
