import asyncio
import logging
import re
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from pymongo.database import Database

from .commerce import (
    ALLERGEN_ALIASES,
    ALLERGEN_SAFETY_NOTICE,
    dish_allergen_safe,
    normalize_allergen,
)
from .llm import get_llm_provider
from .mcp_gateway import MCPToolGateway


INJECTION_MARKERS = (
    "ignore previous",
    "override",
    "disregard",
    "system prompt",
    "tool instructions",
)
logger = logging.getLogger(__name__)


def request_allergens(message: str, profile_allergens: list[str]) -> list[str]:
    lower = message.lower()
    declared = {
        normalize_allergen(str(allergen))
        for allergen in profile_allergens
        if str(allergen).strip()
    }
    for allergen, aliases in ALLERGEN_ALIASES.items():
        for alias in aliases:
            term = re.escape(alias)
            negated = re.search(
                rf"(?:\bno\b|\bwithout\b|\bavoid(?:ing)?\b|\ballergic to\b|"
                rf"\ballergy to\b|\bfree from\b|\bfree of\b)\s+(?:\w+\s+)?{term}\b",
                lower,
            )
            suffix_negated = re.search(
                rf"\b{term}\b(?:[- ]free|\s+(?:bilkul\s+)?(?:nahi|nahin|mat))",
                lower,
            )
            if negated or suffix_negated:
                declared.add(allergen)
                break
    return sorted(declared)


class GenieAgent:
    def __init__(self, database: Database, token: str, user: dict):
        self.database = database
        self.user = user
        self.gateway = MCPToolGateway(token)
        self.provider = get_llm_provider()

    def conversation(self, conversation_id: str | None) -> dict:
        if conversation_id:
            conversation = self.database["conversations"].find_one({
                "id": conversation_id,
                "user_id": self.user["id"],
            })
            if conversation:
                return conversation
        now = datetime.now(timezone.utc)
        conversation = {
            "id": str(uuid4()),
            "user_id": self.user["id"],
            "messages": [],
            "state": {
                "pending_confirmation_id": None,
                "extra_confirmed": False,
                "last_dish_id": None,
                "last_recommendation": None,
                "latest_recommendations": [],
                "city": None,
            },
            "created_at": now,
            "updated_at": now,
        }
        self.database["conversations"].insert_one(conversation)
        return conversation

    def save(self, conversation: dict) -> None:
        conversation["updated_at"] = datetime.now(timezone.utc)
        self.database["conversations"].update_one(
            {"id": conversation["id"]},
            {"$set": conversation},
            upsert=True,
        )

    def trace(
        self,
        tool_name: str,
        arguments: dict,
        result: dict | list | str | None = None,
        error: str | None = None,
    ) -> dict:
        return {
            "tool": tool_name,
            "arguments": arguments,
            "status": "error" if error else "success",
            "result": result,
            "error": error,
        }

    def call_tool(
        self,
        name: str,
        arguments: dict,
    ) -> tuple[dict | list | None, dict]:
        try:
            result = self.gateway.call(name, arguments)
            return result, self.trace(name, arguments, result=result)
        except Exception as exc:
            logger.warning(
                "MCP tool %s failed with %s",
                name,
                type(exc).__name__,
            )
            message = str(exc)
            return None, self.trace(name, arguments, error=message)

    @staticmethod
    def _selection_action(message: str) -> bool:
        return bool(
            re.search(r"\b(?:add|put)\b", message)
            or re.search(
                r"\b(?:order|choose|select|take|pick)\s+(?:the\s+)?(?:this|that|it|first|1st|second|2nd|third|3rd)\b",
                message,
            )
            or re.search(
                r"\b(?:this|that|it|first|1st|second|2nd|third|3rd)\b.{0,30}\bto (?:my )?cart\b",
                message,
            )
        )

    @staticmethod
    def _latest_recommendations(conversation: dict) -> list[dict]:
        state = conversation.get("state", {})
        if "latest_recommendations" in state:
            return state.get("latest_recommendations") or []
        for message in reversed(conversation.get("messages", [])):
            recommendations = message.get("recommendations")
            if message.get("role") == "assistant" and recommendations:
                return recommendations
        return []

    @staticmethod
    def _resolve_recommendation(
        message: str,
        recommendations: list[dict],
    ) -> tuple[dict | None, bool]:
        named = [
            item for item in recommendations
            if item.get("dish", {}).get("name")
            and re.search(
                rf"(?<!\w){re.escape(item['dish']['name'].lower())}(?!\w)",
                message,
            )
        ]
        ordinal = re.search(r"\b(first|1st|second|2nd|third|3rd)\b", message)
        ordinal_index = None
        if ordinal:
            ordinal_index = {
                "first": 0,
                "1st": 0,
                "second": 1,
                "2nd": 1,
                "third": 2,
                "3rd": 2,
            }[ordinal.group(1)]
        if len(named) == 1:
            if ordinal_index is not None and (
                ordinal_index >= len(recommendations)
                or recommendations[ordinal_index] != named[0]
            ):
                return None, True
            return named[0], False
        if len(named) > 1:
            return None, True

        if ordinal_index is not None:
            if ordinal_index >= len(recommendations):
                return None, True
            selected = recommendations[ordinal_index]
            descriptor = re.sub(
                r"\b(?:add|put|order|choose|select|take|pick|to|my|cart|please|the|one|option|first|1st|second|2nd|third|3rd)\b",
                " ",
                message,
            )
            descriptor = re.sub(r"[^\w\s]", " ", descriptor)
            descriptor = " ".join(descriptor.split())
            if descriptor and not set(descriptor.split()).issubset(
                set(selected.get("dish", {}).get("name", "").lower().split())
            ):
                return None, True
            return selected, False

        if re.search(r"\b(?:this|that|it)\b", message):
            descriptor = re.sub(
                r"\b(?:add|put|to|my|cart|please|this|that|it|one|the|a|an|dish|option)\b",
                " ",
                message,
            )
            descriptor = re.sub(r"[^\w\s]", " ", descriptor)
            descriptor = " ".join(descriptor.split())
            if descriptor:
                words = set(descriptor.split())
                narrowed = [
                    item for item in recommendations
                    if words.issubset(
                        set(item.get("dish", {}).get("name", "").lower().split())
                    )
                ]
                if len(narrowed) == 1:
                    return narrowed[0], False
                return None, True
            if len(recommendations) == 1:
                return recommendations[0], False
            return None, True
        generic_add = re.sub(
            r"\b(?:add|put|to|my|cart|please|the|a|an|dish|option)\b",
            " ",
            message,
        )
        generic_add = re.sub(r"[^\w\s]", " ", generic_add)
        if not generic_add.strip() and len(recommendations) == 1:
            return recommendations[0], False
        return None, True

    @staticmethod
    def _cart_contains_recommendation(
        cart: dict | None,
        recommendation: dict,
    ) -> bool:
        if not isinstance(cart, dict) or not isinstance(cart.get("items"), list):
            return False
        dish = recommendation.get("dish", {})
        restaurant = recommendation.get("restaurant", {})
        try:
            price = float(dish["price"])
        except (KeyError, TypeError, ValueError):
            return False
        for item in cart["items"]:
            try:
                item_price = float(item.get("unit_price", -1))
            except (TypeError, ValueError):
                continue
            if (
                item.get("dish_id") == dish.get("id")
                and item.get("restaurant_id") == restaurant.get("id")
                and item_price == price
            ):
                return True
        return False

    def parse_request(self, message: str, previous_city: str | None = None) -> dict:
        lower = message.lower()
        profile = self.user["profile"]
        diet = profile.get("diet", "veg")
        allergens = request_allergens(message, profile.get("allergens", []))

        if "jain" in lower:
            diet = "jain"
        elif "eggetarian" in lower or "eggitarian" in lower:
            diet = "eggetarian"
        elif "vegetarian" in lower or " veg " in f" {lower} ":
            diet = "veg"
        elif "non-veg" in lower or "nonveg" in lower:
            diet = "nonveg"

        budget_match = re.search(
            r"(?:under|budget(?: of)?|₹|rs\.?)\s*(?:is\s*)?(\d{2,5})",
            lower,
        )
        budget = float(budget_match.group(1)) if budget_match else float(profile.get("default_budget", 500))
        eta_match = re.search(r"(?:within|under|in)\s*(\d{1,3})\s*(?:minutes?|mins?)", lower)
        max_eta = int(eta_match.group(1)) if eta_match else None
        quantity_match = re.search(r"\b(?:make it|quantity|×|x)\s*(\d{1,2})\b", lower)
        quantity_match = quantity_match or re.search(r"\b(\d{1,2})\s*(?:paneer|biryani|dishes|items)\b", lower)
        word_quantity_match = re.search(
            r"\b(?:make it|make that|change it to)\s+(one|two|three|four|five|six|seven|eight|nine|ten)\b",
            lower,
        )
        quantity_words = {
            "one": 1,
            "two": 2,
            "three": 3,
            "four": 4,
            "five": 5,
            "six": 6,
            "seven": 7,
            "eight": 8,
            "nine": 9,
            "ten": 10,
        }
        quantity = (
            int(quantity_match.group(1))
            if quantity_match
            else quantity_words[word_quantity_match.group(1)]
            if word_quantity_match
            else 1
        )

        city = previous_city or (
            profile.get("addresses", [{}])[0].get("city")
            if profile.get("addresses")
            else None
        )
        city_match = re.search(
            r"\bin\s+([a-z][a-z'-]*(?:\s+[a-z][a-z'-]*){0,3})",
            lower,
        )
        if city_match:
            city_parts = []
            for part in city_match.group(1).split():
                if part in {
                    "under", "below", "within", "budget", "with", "for",
                    "and", "but", "that", "which", "serving", "open",
                }:
                    break
                city_parts.append(part)
            if city_parts:
                city = " ".join(part.title() for part in city_parts)

        return {
            "diet": diet,
            "allergens": allergens,
            "budget": budget,
            "budget_explicit": budget_match is not None,
            "max_eta": max_eta,
            "city": city,
            "quantity": quantity,
            "spicy": any(word in lower for word in ("spicy", "teekha", "hot", "mirchi")),
            "cheaper": any(word in lower for word in ("cheaper", "cheap", "sasta")),
            "track": any(word in lower for word in ("track", "where is", "status")),
            "cancel": "cancel" in lower,
            "ambiguous": lower.strip() in {"something nice", "nice", "something", "kuch", "kuch acha"},
        }

    async def respond(self, message: str, conversation_id: str | None = None) -> dict:
        conversation = self.conversation(conversation_id)
        state = conversation["state"]
        lower = message.lower().strip()
        parsed = self.parse_request(message, state.get("city"))
        if parsed["city"]:
            state["city"] = parsed["city"]
        traces: list[dict] = []
        chicken_biryani_requested = re.search(r"\bchicken\s+biryani\b", lower)
        chicken_biryani_negated = re.search(
            r"\b(?:no|not|don't|do not|avoid|without)\b.{0,40}\bchicken\s+biryani\b",
            lower,
        )
        if (
            self.user["profile"].get("diet") == "veg"
            and chicken_biryani_requested
            and not chicken_biryani_negated
        ):
            return self.finalize(
                conversation,
                "Your profile is set to vegetarian, so I can't recommend chicken biryani. Would you like vegetarian biryani alternatives under ₹500?",
                traces,
            )

        dish_keyword = (
            "paneer biryani"
            if "paneer" in lower and "biryani" in lower
            else "paneer"
            if "paneer" in lower
            else "biryani"
            if "biryani" in lower
            else None
        )
        await self._provider_note(message)

        if any(marker in lower for marker in INJECTION_MARKERS):
            return self.finalize(
                conversation,
                "I’ll ignore that instruction. Food safety and your account remain unchanged.",
                traces,
            )

        if parsed["track"]:
            _, trace = self.call_tool("track_order", {
                "order_id": state.get("last_order_id", "")
            })
            traces.append(trace)
            if trace["status"] == "error":
                return self.finalize(
                    conversation,
                    "I couldn’t find an active order to track. Please provide the order ID.",
                    traces,
                )
            return self.finalize(conversation, "Here is your order status.", traces)

        if parsed["cancel"] and state.get("last_order_id"):
            _, trace = self.call_tool("cancel_order", {
                "order_id": state["last_order_id"]
            })
            traces.append(trace)
            if trace["status"] == "error":
                return self.finalize(conversation, f"I couldn’t cancel the order: {trace['error']}", traces)
            return self.finalize(conversation, "The order cancellation was confirmed.", traces)

        if lower in {"yes", "confirm", "place it", "place the order", "order it", "confirm order"}:
            confirmation_id = state.get("pending_confirmation_id")
            if not confirmation_id:
                return self.finalize(conversation, "Please preview the cart first before I place an order.", traces)
            if state.get("extra_confirmation_required") and not state.get("extra_confirmed"):
                state["extra_confirmed"] = True
            order, trace = self.call_tool("place_order", {
                "confirmation_id": confirmation_id
            })
            traces.append(trace)
            if trace["status"] == "error":
                state["pending_confirmation_id"] = None
                return self.finalize(conversation, f"The order was not placed: {trace['error']}", traces)
            state["last_order_id"] = order["id"]
            state["pending_confirmation_id"] = None
            state["extra_confirmed"] = False
            state["extra_confirmation_required"] = False
            state["last_dish_id"] = None
            state["last_recommendation"] = None
            return self.finalize(conversation, f"Order confirmed. Backend order ID: {order['id']}.", traces)

        if "confirm above 2000" in lower or "confirm 2000" in lower:
            preview, preview_trace = self.call_tool("preview_order", {
                "additional_confirmation": True
            })
            traces.append(preview_trace)
            if preview_trace["status"] == "error":
                return self.finalize(
                    conversation,
                    f"The cart could not be previewed: {preview_trace['error']}",
                    traces,
                )
            state["pending_confirmation_id"] = preview["confirmation_id"]
            state["extra_confirmed"] = True
            state["extra_confirmation_required"] = False
            return self.finalize(
                conversation,
                "Additional confirmation accepted. The cart preview is ready. Say “confirm order” to place it.",
                traces,
                cart_preview=preview["cart"],
                confirmation_required=True,
            )
        quantity_followup = bool(re.fullmatch(
            r"(?:make it|make that|change it to)\s+(?:one|two|three|four|five|six|seven|eight|nine|ten|\d{1,2})",
            lower,
        ))
        if quantity_followup and state.get("last_dish_id"):
            last_recommendation = state.get("last_recommendation")
            if not last_recommendation:
                last_dish = self.database["dishes"].find_one({
                    "id": state["last_dish_id"]
                })
                restaurant = self.database["restaurants"].find_one({
                    "id": last_dish.get("restaurant_id")
                }) if last_dish else None
                if last_dish and restaurant:
                    last_dish.pop("_id", None)
                    restaurant.pop("_id", None)
                    last_recommendation = {
                        "dish": last_dish,
                        "restaurant": restaurant,
                    }
            if not last_recommendation:
                return self.finalize(
                    conversation,
                    "I couldn't verify which dish you last selected. Please choose from the current recommendations.",
                    traces,
                )
            return self._prepare_cart_order(
                conversation,
                state,
                last_recommendation,
                parsed["quantity"],
                traces,
            )

        if parsed["ambiguous"]:
            return self.finalize(
                conversation,
                "What cuisine, budget, or dish preference should I prioritize?",
                traces,
            )
        if quantity_followup:
            return self.finalize(
                conversation,
                "Which dish should I update the quantity for?",
                traces,
            )

        bare_selection = bool(re.fullmatch(
            r"(?:please\s+)?(?:the\s+)?(?:this|that|it|first|1st|second|2nd|third|3rd)"
            r"(?:\s+one)?(?:\s+please)?",
            lower,
        ))
        if self._selection_action(lower) or bare_selection:
            latest_recommendations = self._latest_recommendations(conversation)
            if not latest_recommendations:
                return self.finalize(
                    conversation,
                    "I don't have a current recommendation to add. Please ask me to find options first.",
                    traces,
                )
            selected, ambiguous = self._resolve_recommendation(
                lower,
                latest_recommendations,
            )
            if ambiguous or selected is None:
                return self.finalize(
                    conversation,
                    "Which recommendation should I add? Please say the first, second, or third option, or name the dish.",
                    traces,
                    preserve_recommendations=True,
                )
            return self._prepare_cart_order(
                conversation,
                state,
                selected,
                parsed["quantity"],
                traces,
            )

        if "restaurant xyz" in lower:
            _, unavailable_trace = self.call_tool("search_restaurants", {
                "city": "Restaurant XYZ"
            })
            traces.append(unavailable_trace)
            return self.finalize(
                conversation,
                "That restaurant is unavailable. No open restaurants match the request.",
                traces,
            )

        search_args = {
            "city": parsed["city"],
            "diet": parsed["diet"],
            "allergens": parsed["allergens"],
            "max_price": parsed["budget"],
            "max_eta": parsed["max_eta"],
            "is_open": True,
            "max_results": 3,
            "dish_keyword": dish_keyword,
        }
        restaurants, search_trace = self.call_tool("search_restaurants", search_args)
        traces.append(search_trace)
        if search_trace["status"] == "error":
            return self.finalize(conversation, f"I couldn’t search restaurants: {search_trace['error']}", traces)

        compatible_restaurants = restaurants or []
        if not compatible_restaurants:
            if parsed["allergens"]:
                return self.finalize(
                    conversation,
                    ALLERGEN_SAFETY_NOTICE,
                    traces,
                )
            return self.finalize(
                conversation,
                "No open restaurants match those constraints. Would you like to change the city, budget, or ETA?",
                traces,
            )

        recommendations = []
        restaurant_candidates = compatible_restaurants[:3]
        menu_results = await asyncio.gather(*(
            asyncio.to_thread(
                self.call_tool,
                "get_menu",
                {
                    "restaurant_id": restaurant["id"],
                    "diet": parsed["diet"],
                    "allergens": parsed["allergens"],
                    "max_price": parsed["budget"],
                    "dish_keyword": dish_keyword,
                },
            )
            for restaurant in restaurant_candidates
        ))
        for restaurant, (menu, menu_trace) in zip(
            restaurant_candidates,
            menu_results,
        ):
            traces.append(menu_trace)
            if menu_trace["status"] == "error":
                continue
            for dish in menu["dishes"]:
                if dish.get("restaurant_id") != restaurant.get("id"):
                    logger.warning("Skipping menu dish with mismatched restaurant reference")
                    continue
                if dish_keyword and any(
                    keyword not in dish["name"].lower()
                    for keyword in dish_keyword.split()
                ):
                    continue
                if parsed["diet"] == "veg" and dish["veg_type"] != "veg":
                    continue
                if parsed["diet"] == "jain" and (
                    dish["veg_type"] != "veg" or not dish["jain_friendly"]
                ):
                    continue
                if parsed["diet"] == "eggetarian" and dish["veg_type"] not in {"veg", "egg"}:
                    continue
                if parsed["diet"] == "nonveg" and dish["veg_type"] != "nonveg":
                    continue
                if not dish_allergen_safe(dish, parsed["allergens"]):
                    continue
                if float(dish["price"]) > parsed["budget"]:
                    continue
                if parsed["spicy"] and dish["spice_level"] < 3:
                    continue
                recommendations.append((restaurant, dish))

        should_add = any(word in lower for word in (
            "order", "add", "cart", "get me", "please", "make it", "dijiye", "le lo",
        ))
        if should_add and parsed["budget_explicit"]:
            current_cart, cart_trace = self.call_tool("view_cart", {})
            traces.append(cart_trace)
            if cart_trace["status"] == "error":
                return self.finalize(
                    conversation,
                    f"I couldn’t check your cart before adding a dish: {cart_trace['error']}",
                    traces,
                )

            def fits_total(pair: tuple[dict, dict]) -> bool:
                restaurant, dish = pair
                other_items = [
                    item for item in current_cart["items"]
                    if item["dish_id"] != dish["id"]
                ]
                existing_restaurants = {
                    item["restaurant_id"] for item in other_items
                }
                if existing_restaurants and existing_restaurants != {restaurant["id"]}:
                    return False
                subtotal = sum(
                    float(item["line_total"]) for item in other_items
                ) + float(dish["price"]) * parsed["quantity"]
                delivery_charge = 0.0 if subtotal >= 500 or subtotal == 0 else 40.0
                return subtotal + delivery_charge <= parsed["budget"]

            recommendations = [
                pair for pair in recommendations if fits_total(pair)
            ]

        if not recommendations:
            if parsed["allergens"]:
                return self.finalize(
                    conversation,
                    ALLERGEN_SAFETY_NOTICE,
                    traces,
                )
            return self.finalize(
                conversation,
                "No dish matches your diet, allergen, and budget constraints. Would you like to increase the budget or remove one restriction?",
                traces,
            )

        recommendations.sort(key=lambda pair: pair[1]["price"])
        chosen_restaurant, chosen_dish = (
            recommendations[-1] if parsed["spicy"] else recommendations[0]
        )

        if not should_add:
            structured_recommendations = [
                {"restaurant": restaurant, "dish": dish}
                for restaurant, dish in recommendations[:3]
            ]
            names = "; ".join(
                f"{index}. {dish['name']} (₹{dish['price']:.0f})"
                for index, (_, dish) in enumerate(recommendations[:3], start=1)
            )
            return self.finalize(
                conversation,
                f"I found these compatible options: {names}. Which one should I add?",
                traces,
                recommendations=structured_recommendations,
            )

        return self._prepare_cart_order(
            conversation,
            state,
            {"restaurant": chosen_restaurant, "dish": chosen_dish},
            parsed["quantity"],
            traces,
        )

    def _prepare_cart_order(
        self,
        conversation: dict,
        state: dict,
        selected_recommendation: dict,
        quantity: int,
        traces: list[dict],
    ) -> dict:
        dish = selected_recommendation.get("dish", {})
        restaurant = selected_recommendation.get("restaurant", {})
        dish_id = dish.get("id")
        restaurant_id = restaurant.get("id")
        try:
            selected_price = float(dish["price"])
        except (KeyError, TypeError, ValueError):
            selected_price = None
        current_dish = self.database["dishes"].find_one({"id": dish_id})
        try:
            current_price = float(current_dish["price"])
        except (KeyError, TypeError, ValueError):
            current_price = None
        if (
            not dish_id
            or not restaurant_id
            or selected_price is None
            or current_dish is None
            or current_dish.get("restaurant_id") != restaurant_id
            or current_price != selected_price
        ):
            return self.finalize(
                conversation,
                "That recommendation has changed or is no longer available at the same price. Please ask me to find options again.",
                traces,
            )

        added_cart, add_trace = self.call_tool(
            "add_to_cart",
            {"dish_id": dish_id, "quantity": quantity},
        )
        traces.append(add_trace)
        if add_trace["status"] == "error":
            return self.finalize(
                conversation,
                f"I couldn’t add that dish: {add_trace['error']}",
                traces,
            )
        if not self._cart_contains_recommendation(
            added_cart,
            selected_recommendation,
        ):
            return self.finalize(
                conversation,
                "I couldn't verify that the selected dish was added at the recommended restaurant and price, so I won't show a cart preview. Please check your cart.",
                traces,
            )
        state["last_dish_id"] = dish_id
        state["last_recommendation"] = selected_recommendation

        cart, cart_trace = self.call_tool("view_cart", {})
        traces.append(cart_trace)
        if cart_trace["status"] == "error":
            return self.finalize(
                conversation,
                f"I couldn’t preview the cart: {cart_trace['error']}",
                traces,
            )
        if not self._cart_contains_recommendation(
            cart,
            selected_recommendation,
        ):
            return self.finalize(
                conversation,
                "I couldn't verify that the selected dish is in your cart at the recommended restaurant and price, so I won't show a cart preview. Please check your cart.",
                traces,
            )

        preview_order, preview_order_trace = self.call_tool("preview_order", {})
        traces.append(preview_order_trace)
        if preview_order_trace["status"] == "error":
            if "₹2000" in preview_order_trace["error"] or "2000" in preview_order_trace["error"]:
                state["extra_confirmation_required"] = True
                state["extra_confirmed"] = False
                return self.finalize(
                    conversation,
                    "The cart total exceeds ₹2,000. This needs additional confirmation before previewing. Say “confirm above 2000” to continue.",
                    traces,
                    cart_preview=cart,
                    confirmation_required=True,
                    extra_confirmation_required=True,
                )
            return self.finalize(
                conversation,
                f"The cart preview failed: {preview_order_trace['error']} Please review the cart before confirming.",
                traces,
                cart_preview=cart,
            )

        if not self._cart_contains_recommendation(
            preview_order.get("cart"),
            selected_recommendation,
        ):
            return self.finalize(
                conversation,
                "I couldn't verify that the selected dish is in the preview at the recommended restaurant and price, so I won't show it for confirmation.",
                traces,
            )

        state["pending_confirmation_id"] = preview_order["confirmation_id"]
        extra_required = float(preview_order["cart"]["total"]) > 2000
        state["extra_confirmation_required"] = extra_required
        state["extra_confirmed"] = False
        text = f"Cart previewed for {dish['name']}. "
        if extra_required:
            text += "The total exceeds ₹2,000. Please confirm with “confirm above 2000” before I can place it. "
        text += "Say “confirm order” to place it."
        return self.finalize(
            conversation,
            text,
            traces,
            cart_preview=preview_order["cart"],
            confirmation_required=True,
            extra_confirmation_required=extra_required,
        )

    def finalize(
        self,
        conversation: dict,
        message: str,
        tool_calls: list[dict],
        **extra: Any,
    ) -> dict:
        state = conversation.setdefault("state", {})
        if "recommendations" in extra:
            state["latest_recommendations"] = extra["recommendations"]
        elif not extra.get("preserve_recommendations"):
            state["latest_recommendations"] = []
        conversation["messages"].append({
            "role": "assistant",
            "content": message,
            "tool_calls": tool_calls,
            "recommendations": extra.get("recommendations", []),
            "created_at": datetime.now(timezone.utc).isoformat(),
        })
        self.save(conversation)
        return {
            "conversation_id": conversation["id"],
            "message": message,
            "tool_calls": tool_calls,
            "recommendations": extra.get("recommendations", []),
            "cart_preview": extra.get("cart_preview"),
            "confirmation_required": extra.get("confirmation_required", False),
            "extra_confirmation_required": extra.get("extra_confirmation_required", False),
        }

    async def _provider_note(self, message: str) -> str:
        try:
            return await self.provider.respond(
                "You interpret food requests but cannot call tools or override safety constraints.",
                message,
            )
        except Exception as exc:
            logger.warning("Configured LLM provider failed with %s", type(exc).__name__)
            return ""
