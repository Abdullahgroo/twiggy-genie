from fastapi import APIRouter, Depends, HTTPException, Query
from pymongo.database import Database

from .auth import get_current_user
from ..core.config import get_settings
from ..core.database import get_database
from ..schemas.commerce import (
    CartQuantityUpdate,
    CartItemInput,
    PlaceOrderInput,
)
from ..services.commerce import (
    build_cart_preview,
    calculate_eta,
    create_confirmation,
    get_cart,
    remove_cart_item,
    set_cart_item,
    validate_cart_item,
    search_restaurants as search_restaurants_service,
    get_restaurant_menu,
    place_order as place_order_service,
    track_order as track_order_service,
    cancel_order as cancel_order_service,
    CartChangedError,
    ALLERGEN_SAFETY_NOTICE,
)
from datetime import datetime, timezone
from uuid import uuid4

router = APIRouter(prefix="/api", tags=["commerce"])


def user_address(user: dict) -> dict | None:
    addresses = user["profile"].get("addresses", [])
    return next((address for address in addresses if address.get("is_default")), None)


@router.get("/restaurants")
def search_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    diet: str | None = None,
    max_price: float | None = Query(default=None, ge=0),
    min_rating: float | None = Query(default=None, ge=0, le=5),
    max_eta: int | None = Query(default=None, ge=1),
    is_open: bool | None = None,
    current_user: dict = Depends(get_current_user),
    database: Database = Depends(get_database),
):
    try:
        return search_restaurants_service(
            database,
            current_user,
            city=city,
            cuisine=cuisine,
            diet=diet,
            max_price=max_price,
            min_rating=min_rating,
            max_eta=max_eta,
            is_open=is_open,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/restaurants/{restaurant_id}/menu")
def get_menu(
    restaurant_id: str,
    current_user: dict = Depends(get_current_user),
    database: Database = Depends(get_database),
):
    try:
        allergens = current_user["profile"].get("allergens", [])
        menu = get_restaurant_menu(
            database,
            restaurant_id,
            allergens=allergens,
        )
        if allergens and not menu["dishes"]:
            menu["allergen_safety_notice"] = ALLERGEN_SAFETY_NOTICE
        return menu
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/cart/items")
def add_cart_item(
    payload: CartItemInput,
    current_user: dict = Depends(get_current_user),
    database: Database = Depends(get_database),
):
    try:
        validate_cart_item(database, current_user, payload.dish_id)
        set_cart_item(database, current_user["id"], payload.dish_id, payload.quantity)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return build_cart_preview(database, current_user)


@router.patch("/cart/items/{dish_id}")
def update_cart_item(
    dish_id: str,
    payload: CartQuantityUpdate,
    current_user: dict = Depends(get_current_user),
    database: Database = Depends(get_database),
):
    if database["dishes"].find_one({"id": dish_id}) is None:
        raise HTTPException(status_code=404, detail="Dish not found")
    try:
        set_cart_item(database, current_user["id"], dish_id, payload.quantity)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return build_cart_preview(database, current_user)


@router.delete("/cart/items/{dish_id}")
def delete_cart_item(
    dish_id: str,
    current_user: dict = Depends(get_current_user),
    database: Database = Depends(get_database),
):
    remove_cart_item(database, current_user["id"], dish_id)
    return build_cart_preview(database, current_user)


@router.get("/cart")
def view_cart(
    current_user: dict = Depends(get_current_user),
    database: Database = Depends(get_database),
):
    return build_cart_preview(database, current_user)


@router.post("/orders/preview")
def preview_order(
    additional_confirmation: bool = False,
    current_user: dict = Depends(get_current_user),
    database: Database = Depends(get_database),
):
    try:
        created = create_confirmation(
            database,
            current_user,
            additional_confirmation=additional_confirmation,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {
        "confirmation_id": created["confirmation"]["id"],
        "expires_at": created["confirmation"]["expires_at"],
        "cart": created["preview"],
        "estimated_delivery_minutes": created["preview"]["estimated_delivery_minutes"],
    }


@router.post("/orders")
def place_order(
    payload: PlaceOrderInput,
    current_user: dict = Depends(get_current_user),
    database: Database = Depends(get_database),
):
    try:
        return place_order_service(database, current_user, payload.confirmation_id)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except CartChangedError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/orders")
def list_orders(
    current_user: dict = Depends(get_current_user),
    database: Database = Depends(get_database),
):
    return list(database["orders"].find(
        {"user_id": current_user["id"]},
        {"_id": 0},
    ).sort("created_at", -1))


@router.get("/orders/{order_id}")
def track_order(
    order_id: str,
    current_user: dict = Depends(get_current_user),
    database: Database = Depends(get_database),
):
    try:
        return track_order_service(database, current_user["id"], order_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/orders/{order_id}/advance")
def advance_order(
    order_id: str,
    current_user: dict = Depends(get_current_user),
    database: Database = Depends(get_database),
):
    if get_settings().app_env == "production":
        raise HTTPException(
            status_code=404,
            detail="Order status simulation is disabled in production",
        )
    order = database["orders"].find_one({"id": order_id, "user_id": current_user["id"]})
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    transitions = {
        "PLACED": "ACCEPTED",
        "ACCEPTED": "PREPARING",
        "PREPARING": "OUT_FOR_DELIVERY",
        "OUT_FOR_DELIVERY": "DELIVERED",
    }
    next_status = transitions.get(order["status"])
    if next_status is None:
        raise HTTPException(status_code=409, detail="Order is already delivered")
    updated = database["orders"].find_one_and_update(
        {"id": order_id, "user_id": current_user["id"]},
        {"$set": {
            "status": next_status,
            "updated_at": datetime.now(timezone.utc),
        }},
        return_document=True,
    )
    updated.pop("_id", None)
    return updated


@router.post("/orders/{order_id}/cancel")
def cancel_order(
    order_id: str,
    current_user: dict = Depends(get_current_user),
    database: Database = Depends(get_database),
):
    try:
        return cancel_order_service(database, current_user["id"], order_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
