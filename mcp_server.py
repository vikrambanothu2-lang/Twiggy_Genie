
import os
import json
import httpx

from mcp.server.fastmcp import FastMCP


# ============================================================
# 1. CONFIGURATION
# ============================================================

mcp = FastMCP("Twiggy Genie")

API_BASE = "https://twiggy-genie-uy4y.onrender.com"
TIMEOUT = 20.0


# ============================================================
# 2. AUTHENTICATION
# ============================================================

def get_token():
    token = os.getenv("TWIGGY_TOKEN")

    if not token:
        raise ValueError(
            "TWIGGY_TOKEN environment variable is missing."
        )

    return token


def headers():
    return {
        "Authorization": f"Bearer {get_token()}",
        "Content-Type": "application/json"
    }


# ============================================================
# 3. COMMON API REQUEST FUNCTION
# ============================================================

async def api_request(method, path, **kwargs):
    try:
        async with httpx.AsyncClient(
            timeout=TIMEOUT
        ) as client:

            response = await client.request(
                method=method,
                url=API_BASE + path,
                headers=headers(),
                **kwargs
            )

            response.raise_for_status()

            return response.json()

    except httpx.HTTPStatusError as error:
        try:
            details = error.response.json()
        except Exception:
            details = error.response.text

        return {
            "success": False,
            "error": "Backend API request failed.",
            "status_code": error.response.status_code,
            "details": details
        }

    except httpx.RequestError as error:
        return {
            "success": False,
            "error": "Could not connect to the backend.",
            "details": str(error)
        }

    except Exception as error:
        return {
            "success": False,
            "error": str(error)
        }


def format_result(data):
    return json.dumps(
        data,
        ensure_ascii=False,
        default=str
    )


# ============================================================
# 4. RESTAURANT SEARCH
# ============================================================

@mcp.tool()
async def search_restaurants(
    city: str,
    cuisine: str = ""
) -> str:
    """
    Search restaurants using city and cuisine.

    Dietary restrictions are enforced by the registered
    backend user profile, not by AI-generated arguments.
    """

    city = city.strip()
    cuisine = cuisine.strip()

    if not city:
        return format_result({
            "success": False,
            "error": "City is required."
        })

    allowed_cuisines = {
        "south indian": "South Indian",
        "north indian": "North Indian",
        "chinese": "Chinese",
        "desserts": "Desserts",
        "dessert": "Desserts",
        "street food": "Street Food",
        "continental": "Continental",
        "italian": "Italian",
        "fast food": "Fast Food",
        "biryani": "Biryani",
        "mughlai": "Mughlai"
    }

    if cuisine:
        normalized_cuisine = cuisine.lower().strip()

        cuisine = allowed_cuisines.get(
            normalized_cuisine,
            cuisine
        )

    data = await api_request(
        "POST",
        "/api/restaurants/search",
        json={
            "city": city,
            "cuisine": cuisine or None,
            "max_price": None
        }
    )

    return format_result(data)


# ============================================================
# 5. GET RESTAURANT MENU
# ============================================================

@mcp.tool()
async def get_menu(
    restaurant_id: str
) -> str:
    """Retrieve the actual menu of a restaurant."""

    if not restaurant_id.strip():
        return format_result({
            "success": False,
            "error": "Restaurant ID is required."
        })

    data = await api_request(
        "GET",
        f"/api/restaurants/{restaurant_id.strip()}/menu"
    )

    return format_result(data)


# ============================================================
# 6. ADD DISH TO CART
# ============================================================

@mcp.tool()
async def add_to_cart(
    dish_id: str,
    quantity: int = 1
) -> str:
    """Add a verified menu dish to the user's cart."""

    if not dish_id.strip():
        return format_result({
            "success": False,
            "error": "Dish ID is required."
        })

    if quantity < 1 or quantity > 20:
        return format_result({
            "success": False,
            "error": "Quantity must be between 1 and 20."
        })

    data = await api_request(
        "POST",
        "/api/cart/items",
        json={
            "dish_id": dish_id.strip(),
            "quantity": quantity
        }
    )

    return format_result(data)


# ============================================================
# 7. REMOVE DISH FROM CART
# ============================================================

@mcp.tool()
async def remove_from_cart(
    dish_id: str
) -> str:
    """Remove a dish from the user's cart."""

    if not dish_id.strip():
        return format_result({
            "success": False,
            "error": "Dish ID is required."
        })

    data = await api_request(
        "DELETE",
        f"/api/cart/items/{dish_id.strip()}"
    )

    return format_result(data)


# ============================================================
# 8. VIEW CART
# ============================================================

@mcp.tool()
async def view_cart() -> str:
    """Retrieve the current user's cart."""

    data = await api_request(
        "GET",
        "/api/cart"
    )

    return format_result(data)


# ============================================================
# 9. PREVIEW ORDER
# ============================================================

@mcp.tool()
async def preview_order() -> str:
    """
    Generate an order preview.

    The backend checks the cart, budget and order validity.
    """

    data = await api_request(
        "POST",
        "/api/orders/preview"
    )

    return format_result(data)


# ============================================================
# 10. PLACE ORDER
# ============================================================

@mcp.tool()
async def place_order(
    confirmation_id: str
) -> str:
    """
    Place an order using a valid, unexpired preview
    confirmation ID.
    """

    if not confirmation_id.strip():
        return format_result({
            "success": False,
            "error": "Confirmation ID is required."
        })

    data = await api_request(
        "POST",
        "/api/orders/place",
        params={
            "confirmation_id": confirmation_id.strip()
        }
    )

    return format_result(data)


# ============================================================
# 11. TRACK ORDER
# ============================================================

@mcp.tool()
async def track_order(
    order_id: int
) -> str:
    """Retrieve the actual status of an order."""

    if order_id <= 0:
        return format_result({
            "success": False,
            "error": "Invalid order ID."
        })

    data = await api_request(
        "GET",
        f"/api/orders/{order_id}/track"
    )

    return format_result(data)


# ============================================================
# 12. CANCEL ORDER
# ============================================================

@mcp.tool()
async def cancel_order(
    order_id: int
) -> str:
    """Request cancellation of an eligible order."""

    if order_id <= 0:
        return format_result({
            "success": False,
            "error": "Invalid order ID."
        })

    data = await api_request(
        "POST",
        f"/api/orders/{order_id}/cancel"
    )

    return format_result(data)


# ============================================================
# 13. START MCP SERVER
# ============================================================

if __name__ == "__main__":

    mcp.settings.host = "127.0.0.1"
    mcp.settings.port = 8001

    print("=" * 55)
    print("        TWIGGY GENIE MCP SERVER")
    print("=" * 55)

    print("Backend:", API_BASE)
    print("MCP URL:", "http://127.0.0.1:8001/mcp")
    print("Transport: Streamable HTTP")

    print("=" * 55)

    mcp.run(
        transport="streamable-http"
    )
