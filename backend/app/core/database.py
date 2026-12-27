from pymongo.database import Database
from pymongo.mongo_client import MongoClient

from .config import get_settings


_client: MongoClient | None = None
_database: Database | None = None


def get_database() -> Database:
    global _client, _database
    if _database is None:
        settings = get_settings()
        _client = MongoClient(
            settings.mongodb_uri,
            serverSelectionTimeoutMS=15000,
            connectTimeoutMS=10000,
        )
        _database = _client[settings.mongodb_db]
    return _database


def set_database(database: Database | None) -> None:
    global _client, _database
    _database = database
    if database is None:
        _client = None


def ensure_indexes(database: Database) -> None:
    database["users"].create_index("email", unique=True)
    database["users"].create_index("profile.city")
    database["restaurants"].create_index("id", unique=True)
    database["restaurants"].create_index([("city", 1), ("rating", -1)])
    database["restaurants"].create_index([("cuisine", 1), ("is_open", 1)])
    database["dishes"].create_index("id", unique=True)
    database["dishes"].create_index("restaurant_id")
    database["dishes"].create_index([("veg_type", 1), ("price", 1)])
    database["carts"].create_index("user_id", unique=True)
    database["orders"].create_index("id", unique=True)
    database["orders"].create_index(
        "confirmation_id",
        unique=True,
        sparse=True,
    )
    database["orders"].create_index([("user_id", 1), ("created_at", -1)])
    database["order_confirmations"].create_index("id", unique=True)
    database["order_confirmations"].create_index(
        [("expires_at", 1)],
        expireAfterSeconds=0,
    )
    database["order_confirmations"].create_index(
        [("user_id", 1), ("used", 1)],
    )
    database["conversations"].create_index(
        [("user_id", 1), ("updated_at", -1)],
    )
    database["intents"].create_index("id", unique=True)
