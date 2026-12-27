import math
import re
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import uuid4

from pymongo.database import Database


class CartChangedError(ValueError):
    pass


CITY_CENTERS = {
    "Bengaluru": (12.9716, 77.5946),
    "Mumbai": (19.0760, 72.8777),
    "Delhi": (28.6139, 77.2090),
    "Hyderabad": (17.3850, 78.4867),
    "Chennai": (13.0827, 80.2707),
    "Pune": (18.5204, 73.8567),
}

ALLERGEN_ALIASES = {
    "peanut": ("peanut", "peanuts", "groundnut", "groundnuts", "moongphali"),
    "tree_nut": (
        "tree nut", "tree nuts", "almond", "almonds", "badam", "cashew",
        "cashews", "kaju", "walnut", "walnuts", "pecan", "pecans",
        "pistachio", "pistachios", "hazelnut", "hazelnuts",
    ),
    "dairy": ("dairy", "milk", "doodh"),
    "egg": ("egg", "eggs", "anda", "ande"),
    "gluten": ("gluten", "wheat", "gehu"),
    "soy": ("soy", "soya"),
    "shellfish": ("shellfish", "prawn", "prawns", "shrimp", "shrimps"),
}
ALLERGEN_SAFETY_NOTICE = (
    "I couldn't verify any dishes as safe for your listed allergens, so I won't "
    "recommend unverified dishes. Please check with the restaurant for complete "
    "ingredient and allergen information."
)


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    radius_km = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lng = math.radians(lng2 - lng1)
    a = (
        math.sin(delta_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lng / 2) ** 2
    )
    return radius_km * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def calculate_eta(
    restaurant: dict,
    delivery_address: dict | None,
    prep_minutes: int | None = None,
) -> int:
    if delivery_address and delivery_address.get("lat") is not None:
        lat, lng = delivery_address["lat"], delivery_address["lng"]
    else:
        city = (delivery_address or {}).get("city") or restaurant.get("city")
        lat, lng = CITY_CENTERS.get(city, (restaurant["lat"], restaurant["lng"]))

    distance = haversine_km(
        float(restaurant["lat"]),
        float(restaurant["lng"]),
        float(lat),
        float(lng),
    )
    travel_minutes = math.ceil(distance / 30 * 60)
    preparation = prep_minutes if prep_minutes is not None else int(
        restaurant.get("prep_minutes", 20)
    )
    return preparation + travel_minutes


def normalize_allergen(allergen: str) -> str:
    normalized = allergen.strip().lower().replace("_", " ")
    for canonical, aliases in ALLERGEN_ALIASES.items():
        if normalized == canonical.replace("_", " ") or normalized in aliases:
            return canonical
    return normalized


def _contains_allergen(text: str, allergen: str) -> bool:
    normalized = normalize_allergen(allergen)
    aliases = ALLERGEN_ALIASES.get(normalized, (normalized,))
    return any(
        re.search(rf"(?<!\w){re.escape(alias)}(?!\w)", text.strip().lower())
        for alias in aliases
    )


def dish_allergen_safe(
    dish: dict,
    restrictions: list[str] | None,
) -> bool:
    declared = {
        normalize_allergen(item)
        for item in (restrictions or [])
        if isinstance(item, str) and item.strip()
    }
    if not declared:
        return True

    dish_allergens = dish.get("allergens")
    if isinstance(dish_allergens, list):
        for item in dish_allergens:
            if isinstance(item, str) and any(
                _contains_allergen(item, allergen) for allergen in declared
            ):
                return False

    ingredients = dish.get("ingredients")
    if (
        dish.get("allergen_info_verified") is not True
        or not isinstance(dish_allergens, list)
        or any(not isinstance(item, str) or not item.strip() for item in dish_allergens)
        or not isinstance(ingredients, list)
        or not ingredients
        or any(not isinstance(item, str) or not item.strip() for item in ingredients)
    ):
        return False

    return not any(
        _contains_allergen(ingredient, allergen)
        for ingredient in ingredients
        for allergen in declared
    )


def diet_compatible(dish: dict, diet: str) -> bool:
    veg_type = dish["veg_type"]
    if diet == "jain":
        return dish["jain_friendly"] is True
    if diet == "veg":
        return veg_type == "veg"
    if diet == "eggetarian":
        return veg_type in {"veg", "egg"}
    return True


def validate_cart_item(database: Database, user: dict, dish_id: str) -> dict:
    dish = database["dishes"].find_one({"id": dish_id})
    if dish is None:
        raise ValueError("Dish not found")
    restaurant = database["restaurants"].find_one({"id": dish["restaurant_id"]})
    if restaurant is None:
        raise ValueError("Restaurant not found")
    if not restaurant["is_open"]:
        raise ValueError("Restaurant is closed")

    diet = user["profile"].get("diet", "veg")
    if not diet_compatible(dish, diet):
        raise ValueError("Dish does not match your dietary preference")
    declared = user["profile"].get("allergens", [])
    if not dish_allergen_safe(dish, declared):
        raise ValueError(
            "Dish is not verified safe for your declared allergens"
        )
    return dish


def get_cart(database: Database, user_id: str) -> dict:
    cart = database["carts"].find_one({"user_id": user_id})
    if cart is None:
        cart = {"user_id": user_id, "items": []}
        database["carts"].update_one(
            {"user_id": user_id},
            {"$set": cart},
            upsert=True,
        )
    return cart


def build_cart_preview(database: Database, user: dict) -> dict:
    cart = get_cart(database, user["id"])
    items = []
    restaurant_id = None
    subtotal = 0.0
    warnings = []

    for raw in cart.get("items", []):
        dish = database["dishes"].find_one({"id": raw["dish_id"]})
        if dish is None:
            raise ValueError("Cart contains a dish that no longer exists")
        validated = validate_cart_item(database, user, dish["id"])
        if restaurant_id is None:
            restaurant_id = validated["restaurant_id"]
        elif restaurant_id != validated["restaurant_id"]:
            raise ValueError("Cart cannot contain dishes from multiple restaurants")
        quantity = int(raw["quantity"])
        line_total = float(validated["price"]) * quantity
        subtotal += line_total
        items.append({
            "dish_id": validated["id"],
            "restaurant_id": validated["restaurant_id"],
            "name": validated["name"],
            "quantity": quantity,
            "unit_price": float(validated["price"]),
            "line_total": line_total,
        })

    delivery_charge = 0.0 if subtotal >= 500 or subtotal == 0 else 40.0
    total = subtotal + delivery_charge
    budget = float(user["profile"].get("default_budget", 500))
    if total > budget:
        warnings.append(
            f"Cart total ₹{total:.2f} exceeds your default budget of ₹{budget:.2f}"
        )

    estimated_delivery = 0
    if restaurant_id:
        restaurant = database["restaurants"].find_one({"id": restaurant_id})
        prep_minutes = max(
            int(database["dishes"].find_one({"id": item["dish_id"]})["prep_minutes"])
            for item in cart.get("items", [])
        ) if cart.get("items") else 20
        address = next(
            (
                item
                for item in user["profile"].get("addresses", [])
                if item.get("is_default")
            ),
            None,
        )
        estimated_delivery = calculate_eta(restaurant, address, prep_minutes)

    return {
        "items": items,
        "subtotal": subtotal,
        "delivery_charge": delivery_charge,
        "total": total,
        "warnings": warnings,
        "budget": budget,
        "estimated_delivery_minutes": estimated_delivery,
    }


def set_cart_item(database: Database, user_id: str, dish_id: str, quantity: int) -> dict:
    cart = get_cart(database, user_id)
    incoming = database["dishes"].find_one({"id": dish_id})
    if incoming is None:
        raise ValueError("Dish not found")
    incoming_restaurant = incoming["restaurant_id"]
    for item in cart.get("items", []):
        if item["dish_id"] == dish_id:
            continue
        existing = database["dishes"].find_one({"id": item["dish_id"]})
        if existing and existing["restaurant_id"] != incoming_restaurant:
            raise ValueError("Cart cannot contain dishes from multiple restaurants")
    items = [
        item for item in cart.get("items", [])
        if item["dish_id"] != dish_id
    ]
    items.append({"dish_id": dish_id, "quantity": quantity})
    database["carts"].update_one(
        {"user_id": user_id},
        {"$set": {"items": items, "updated_at": datetime.now(timezone.utc)}},
        upsert=True,
    )
    return get_cart(database, user_id)


def remove_cart_item(database: Database, user_id: str, dish_id: str) -> dict:
    cart = get_cart(database, user_id)
    items = [
        item for item in cart.get("items", [])
        if item["dish_id"] != dish_id
    ]
    database["carts"].update_one(
        {"user_id": user_id},
        {"$set": {"items": items, "updated_at": datetime.now(timezone.utc)}},
        upsert=True,
    )
    return get_cart(database, user_id)


def cart_fingerprint(database: Database, user: dict) -> str:
    preview = build_cart_preview(database, user)
    return repr([
        (item["dish_id"], item["quantity"], item["unit_price"])
        for item in preview["items"]
    ])


def create_confirmation(
    database: Database,
    user: dict,
    additional_confirmation: bool = False,
) -> dict:
    preview = build_cart_preview(database, user)
    if not preview["items"]:
        raise ValueError("Cart is empty")
    if preview["total"] > 2000 and not additional_confirmation:
        raise ValueError("Totals above ₹2000 require explicit additional confirmation")
    now = datetime.now(timezone.utc)
    confirmation = {
        "id": str(uuid4()),
        "user_id": user["id"],
        "cart_fingerprint": cart_fingerprint(database, user),
        "expires_at": now + timedelta(minutes=10),
        "used": False,
        "created_at": now,
    }
    database["order_confirmations"].insert_one(confirmation)
    return {"confirmation": confirmation, "preview": preview}


def search_restaurants(
    database: Database,
    user: dict,
    *,
    city: str | None = None,
    cuisine: str | None = None,
    diet: str | None = None,
    max_price: float | None = None,
    min_rating: float | None = None,
    max_eta: int | None = None,
    is_open: bool | None = None,
    allergens: list[str] | None = None,
    max_results: int | None = None,
    dish_keyword: str | None = None,
) -> list[dict]:
    if diet not in {None, "veg", "jain", "eggetarian", "nonveg"}:
        raise ValueError("Invalid diet")
    query = {}
    if city:
        query["city"] = {"$regex": f"^{city}$", "$options": "i"}
    if cuisine:
        query["cuisine"] = {"$regex": cuisine, "$options": "i"}
    if is_open is not None:
        query["is_open"] = is_open
    if min_rating is not None:
        query["rating"] = {"$gte": min_rating}

    addresses = user["profile"].get("addresses", [])
    address = next(
        (item for item in addresses if item.get("is_default")),
        None,
    )
    restaurant_docs = list(database["restaurants"].find(query))
    if not restaurant_docs:
        return []
    restaurant_ids = [restaurant["id"] for restaurant in restaurant_docs]
    dish_query: dict = {"restaurant_id": {"$in": restaurant_ids}}
    if diet == "veg":
        dish_query["veg_type"] = "veg"
    elif diet == "jain":
        dish_query.update({"veg_type": "veg", "jain_friendly": True})
    elif diet == "eggetarian":
        dish_query["veg_type"] = {"$in": ["veg", "egg"]}
    elif diet == "nonveg":
        dish_query["veg_type"] = "nonveg"
    if max_price is not None:
        dish_query["price"] = {"$lte": max_price}
    if allergens:
        dish_query.update({
            "allergen_info_verified": True,
            "ingredients": {"$type": "array", "$ne": []},
            "allergens": {"$type": "array"},
        })
    if dish_keyword:
        dish_query["name"] = {
            "$regex": re.escape(dish_keyword),
            "$options": "i",
        }
    dish_projection = {
        "_id": 0,
        "restaurant_id": 1,
        "veg_type": 1,
        "jain_friendly": 1,
        "allergens": 1,
        "ingredients": 1,
        "allergen_info_verified": 1,
        "price": 1,
        "prep_minutes": 1,
        "name": 1,
    }
    dishes_by_restaurant: dict[str, list[dict]] = {}
    for dish in database["dishes"].find(
        dish_query,
        dish_projection,
    ):
        if allergens and not dish_allergen_safe(dish, allergens):
            continue
        dishes_by_restaurant.setdefault(dish["restaurant_id"], []).append(dish)

    results = []
    for restaurant in restaurant_docs:
        restaurant_dishes = dishes_by_restaurant.get(restaurant["id"], [])
        if (
            (diet is not None or max_price is not None or allergens or dish_keyword)
            and not restaurant_dishes
        ):
            continue

        representative = restaurant_dishes[0] if restaurant_dishes else None
        prep_minutes = (
            int(representative.get("prep_minutes", 20))
            if representative else 20
        )
        eta = calculate_eta(restaurant, address, prep_minutes)
        if max_eta is not None and eta > max_eta:
            continue
        results.append({
            "id": restaurant["id"],
            "name": restaurant["name"],
            "city": restaurant["city"],
            "cuisine": restaurant["cuisine"],
            "description": restaurant["description"],
            "rating": restaurant["rating"],
            "is_open": restaurant["is_open"],
            "price_band": restaurant["price_band"],
            "eta_minutes": eta,
        })
    if max_results is not None:
        results.sort(
            key=lambda item: (
                -float(item["rating"]),
                int(item["eta_minutes"]),
                item["id"],
            )
        )
        results = results[:max_results]
    return results


def get_restaurant_menu(
    database: Database,
    restaurant_id: str,
    *,
    diet: str | None = None,
    allergens: list[str] | None = None,
    max_price: float | None = None,
    dish_keyword: str | None = None,
) -> dict:
    restaurant = database["restaurants"].find_one({"id": restaurant_id})
    if restaurant is None:
        raise LookupError("Restaurant not found")
    if diet not in {None, "veg", "jain", "eggetarian", "nonveg"}:
        raise ValueError("Invalid diet")
    restaurant_response = dict(restaurant)
    restaurant_response.pop("_id", None)
    dish_query: dict = {"restaurant_id": restaurant_id}
    if diet == "veg":
        dish_query["veg_type"] = "veg"
    elif diet == "jain":
        dish_query.update({"veg_type": "veg", "jain_friendly": True})
    elif diet == "eggetarian":
        dish_query["veg_type"] = {"$in": ["veg", "egg"]}
    elif diet == "nonveg":
        dish_query["veg_type"] = "nonveg"
    if allergens:
        dish_query.update({
            "allergen_info_verified": True,
            "ingredients": {"$type": "array", "$ne": []},
            "allergens": {"$type": "array"},
        })
    if max_price is not None:
        dish_query["price"] = {"$lte": max_price}
    if dish_keyword:
        dish_query["name"] = {
            "$regex": re.escape(dish_keyword),
            "$options": "i",
        }
    dishes = []
    for dish in database["dishes"].find(dish_query):
        if allergens and not dish_allergen_safe(dish, allergens):
            continue
        dishes.append({
            "id": dish["id"],
            "restaurant_id": dish["restaurant_id"],
            "name": dish["name"],
            "veg_type": dish["veg_type"],
            "jain_friendly": dish["jain_friendly"],
            "spice_level": dish["spice_level"],
            "allergens": dish.get("allergens"),
            "ingredients": dish.get("ingredients"),
            "allergen_info_verified": dish.get("allergen_info_verified", False),
            "price": dish["price"],
            "prep_minutes": dish["prep_minutes"],
            "rating": dish["rating"],
        })
    return {"restaurant": restaurant_response, "dishes": dishes}


def place_order(database: Database, user: dict, confirmation_id: str) -> dict:
    confirmation = database["order_confirmations"].find_one({"id": confirmation_id})
    if confirmation is None:
        raise ValueError("Invalid confirmation ID")
    if confirmation["user_id"] != user["id"]:
        raise PermissionError("Confirmation belongs to another user")
    if confirmation["used"]:
        raise ValueError("Confirmation ID has already been used")
    expires_at = confirmation["expires_at"]
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= datetime.now(timezone.utc):
        raise ValueError("Confirmation ID has expired")

    preview = build_cart_preview(database, user)
    if not preview["items"]:
        raise ValueError("Cart is empty")
    fingerprint = repr([
        (item["dish_id"], item["quantity"], item["unit_price"])
        for item in preview["items"]
    ])
    if fingerprint != confirmation["cart_fingerprint"]:
        raise CartChangedError("Cart changed after preview")

    now = datetime.now(timezone.utc)
    claimed = database["order_confirmations"].update_one(
        {
            "id": confirmation_id,
            "user_id": user["id"],
            "used": False,
            "expires_at": {"$gt": now},
            "cart_fingerprint": fingerprint,
        },
        {"$set": {"used": True, "used_at": now}},
    )
    if claimed.matched_count != 1:
        latest = database["order_confirmations"].find_one({"id": confirmation_id})
        if latest and latest.get("used"):
            raise ValueError("Confirmation ID has already been used")
        if latest:
            latest_expiry = latest["expires_at"]
            if latest_expiry.tzinfo is None:
                latest_expiry = latest_expiry.replace(tzinfo=timezone.utc)
            if latest_expiry <= now:
                raise ValueError("Confirmation ID has expired")
        raise CartChangedError("Cart changed after preview")

    order = {
        "id": str(uuid4()),
        "user_id": user["id"],
        "confirmation_id": confirmation_id,
        "status": "PLACED",
        "items": preview["items"],
        "subtotal": preview["subtotal"],
        "delivery_charge": preview["delivery_charge"],
        "total": preview["total"],
        "estimated_delivery_minutes": preview["estimated_delivery_minutes"],
        "created_at": now,
        "updated_at": now,
    }
    try:
        database["orders"].insert_one(order)
    except Exception:
        database["order_confirmations"].update_one(
            {"id": confirmation_id, "used": True},
            {"$unset": {"used_at": ""}, "$set": {"used": False}},
        )
        raise
    database["carts"].update_one(
        {"user_id": user["id"]},
        {"$set": {"items": [], "updated_at": now}},
    )
    order.pop("_id", None)
    return order


def track_order(database: Database, user_id: str, order_id: str) -> dict:
    order = database["orders"].find_one({
        "id": order_id,
        "user_id": user_id,
    })
    if order is None:
        raise LookupError("Order not found")
    order.pop("_id", None)
    return order


def cancel_order(database: Database, user_id: str, order_id: str) -> dict:
    order = database["orders"].find_one({
        "id": order_id,
        "user_id": user_id,
    })
    if order is None:
        raise LookupError("Order not found")
    if order["status"] in {"OUT_FOR_DELIVERY", "DELIVERED", "CANCELLED"}:
        raise ValueError("Order can no longer be cancelled")
    updated = database["orders"].find_one_and_update(
        {"id": order_id, "user_id": user_id},
        {"$set": {
            "status": "CANCELLED",
            "updated_at": datetime.now(timezone.utc),
        }},
        return_document=True,
    )
    updated.pop("_id", None)
    return updated
