
from fastapi import FastAPI, HTTPException, Header
from pydantic import BaseModel, Field
from typing import Literal
import secrets
import json
import uuid
from datetime import datetime, timedelta

from database import initialize_database, get_connection


# ==================================================
# APPLICATION
# ==================================================

app = FastAPI(
    title="Twiggy Genie Commerce API",
    description="AI-powered food ordering backend",
    version="2.1.0"
)

initialize_database()

# Temporary preview storage.
# Previews expire after five minutes.
order_previews = {}


# ==================================================
# REQUEST MODELS
# ==================================================

class UserProfile(BaseModel):
    diet: Literal["veg", "jain", "eggetarian", "nonveg"]
    allergens: list[str] = Field(default_factory=list)
    city: str
    budget: float = Field(default=500, gt=0)
    address: str = ""


class SearchRequest(BaseModel):
    city: str
    cuisine: str | None = None
    diet: str | None = None
    max_price: float | None = None


class CartItemRequest(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, gt=0, le=20)


class QuantityRequest(BaseModel):
    quantity: int = Field(gt=0, le=20)


# ==================================================
# AUTHENTICATION
# ==================================================

def get_user(token: str):

    if not token:
        raise HTTPException(
            status_code=401,
            detail="Bearer token required"
        )

    conn = get_connection()

    user = conn.execute(
        "SELECT * FROM users WHERE token = ?",
        (token,)
    ).fetchone()

    conn.close()

    if not user:
        raise HTTPException(
            status_code=401,
            detail="Invalid token"
        )

    return dict(user)


def get_current_user(authorization: str | None):

    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=401,
            detail="Bearer token required"
        )

    token = authorization[len("Bearer "):].strip()

    return get_user(token)


# ==================================================
# DIET AND ALLERGEN SAFETY
# ==================================================

def check_dish_safety(dish, user):

    diet = user["diet"]
    veg_type = dish["veg_type"].lower()

    if diet == "veg" and veg_type != "veg":
        return False, "Only vegetarian dishes are allowed."

    if diet == "jain":

        if veg_type != "veg" or not dish["jain_friendly"]:
            return False, "This dish is not Jain-friendly."

    if diet == "eggetarian" and veg_type == "nonveg":
        return False, "Non-vegetarian dishes are not allowed."

    dish_allergens = {
        item.lower()
        for item in json.loads(dish["allergens"])
    }

    user_allergens = {
        item.lower()
        for item in json.loads(user["allergens"])
    }

    matched = dish_allergens.intersection(user_allergens)

    if matched:
        return False, (
            "Allergen restriction: "
            + ", ".join(sorted(matched))
        )

    return True, "Safe according to the saved profile."


# ==================================================
# EVALUATION TOKEN API
# ==================================================

@app.post("/api/eval/token")
def create_eval_token(profile: UserProfile):

    token = secrets.token_urlsafe(32)

    conn = get_connection()

    conn.execute(
        """
        INSERT INTO users
        (token, diet, allergens, city, budget, address)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            token,
            profile.diet,
            json.dumps(profile.allergens),
            profile.city,
            profile.budget,
            profile.address
        )
    )

    conn.commit()
    conn.close()

    return {"token": token}


# ==================================================
# RESTAURANT SEARCH
# ==================================================

@app.post("/api/restaurants/search")
def search_restaurants(
    request: SearchRequest,
    authorization: str | None = Header(default=None)
):

    user = get_current_user(authorization)

    if request.city.strip().lower() != user["city"].strip().lower():
        raise HTTPException(
            status_code=403,
            detail="Search city must match your profile city."
        )

    # Use the saved profile diet unless a diet is explicitly provided.
    diet = (request.diet or user["diet"]).lower()

    if diet in ("vegetarian", "vegan"):
        diet = "veg"

    if diet not in ("veg", "jain", "eggetarian", "nonveg"):
        raise HTTPException(
            status_code=400,
            detail="Invalid diet filter."
        )

    conn = get_connection()

    query = """
        SELECT r.*
        FROM restaurants r
        WHERE LOWER(r.city) = LOWER(?)
        AND r.is_open = 1
    """

    params = [request.city.strip()]

    if request.cuisine:
        query += " AND LOWER(r.cuisine) LIKE LOWER(?)"
        params.append(f"%{request.cuisine.strip()}%")

    # Only show restaurants with at least one suitable dish.
    query += """
        AND EXISTS (
            SELECT 1
            FROM dishes d
            WHERE d.restaurant_id = r.id
    """

    if diet == "veg":
        query += " AND LOWER(d.veg_type) = 'veg'"

    elif diet == "jain":
        query += """
            AND LOWER(d.veg_type) = 'veg'
            AND d.jain_friendly = 1
        """

    elif diet == "eggetarian":
        query += " AND LOWER(d.veg_type) != 'nonveg'"

    # Exclude dishes containing the user's allergens.
    allergens = json.loads(user["allergens"])

    for allergen in allergens:
        query += " AND LOWER(d.allergens) NOT LIKE ?"
        params.append(f"%{allergen.lower()}%")

    if request.max_price is not None:
        query += " AND d.price <= ?"
        params.append(request.max_price)

    query += """
        )
        ORDER BY r.rating DESC
    """

    rows = conn.execute(query, params).fetchall()

    conn.close()

    return {
        "count": len(rows),
        "restaurants": [dict(row) for row in rows]
    }


# ==================================================
# RESTAURANT MENU
# ==================================================

@app.get("/api/restaurants/{restaurant_id}/menu")
def get_menu(
    restaurant_id: str,
    authorization: str | None = Header(default=None)
):

    get_current_user(authorization)

    conn = get_connection()

    restaurant = conn.execute(
        "SELECT * FROM restaurants WHERE id = ?",
        (restaurant_id,)
    ).fetchone()

    if not restaurant:
        conn.close()

        raise HTTPException(
            status_code=404,
            detail="Restaurant not found."
        )

    dishes = conn.execute(
        """
        SELECT * FROM dishes
        WHERE restaurant_id = ?
        """,
        (restaurant_id,)
    ).fetchall()

    conn.close()

    return {
        "restaurant": dict(restaurant),
        "dishes": [
            {
                **dict(dish),
                "allergens": json.loads(dish["allergens"])
            }
            for dish in dishes
        ]
    }


# ==================================================
# ADD ITEM TO CART
# ==================================================

@app.post("/api/cart/items")
def add_to_cart(
    request: CartItemRequest,
    authorization: str | None = Header(default=None)
):

    user = get_current_user(authorization)

    conn = get_connection()

    dish = conn.execute(
        "SELECT * FROM dishes WHERE id = ?",
        (request.dish_id,)
    ).fetchone()

    if not dish:
        conn.close()

        raise HTTPException(
            status_code=404,
            detail="Dish not found."
        )

    restaurant = conn.execute(
        "SELECT * FROM restaurants WHERE id = ?",
        (dish["restaurant_id"],)
    ).fetchone()

    if not restaurant or not restaurant["is_open"]:
        conn.close()

        raise HTTPException(
            status_code=400,
            detail="Restaurant is closed and cannot accept orders."
        )

    if restaurant["city"].lower() != user["city"].lower():
        conn.close()

        raise HTTPException(
            status_code=400,
            detail="Restaurant is outside your profile city."
        )

    safe, reason = check_dish_safety(dish, user)

    if not safe:
        conn.close()

        raise HTTPException(
            status_code=403,
            detail=reason
        )

    existing = conn.execute(
        """
        SELECT * FROM carts
        WHERE user_id = ? AND dish_id = ?
        """,
        (user["id"], request.dish_id)
    ).fetchone()

    if existing:

        new_quantity = existing["quantity"] + request.quantity

        if new_quantity > 20:
            conn.close()

            raise HTTPException(
                status_code=400,
                detail="Maximum quantity per dish is 20."
            )

        conn.execute(
            """
            UPDATE carts
            SET quantity = ?
            WHERE user_id = ? AND dish_id = ?
            """,
            (new_quantity, user["id"], request.dish_id)
        )

    else:

        conn.execute(
            """
            INSERT INTO carts (user_id, dish_id, quantity)
            VALUES (?, ?, ?)
            """,
            (user["id"], request.dish_id, request.quantity)
        )

    conn.commit()
    conn.close()

    return {
        "message": "Item added to cart successfully",
        "dish_id": request.dish_id,
        "quantity_added": request.quantity
    }


# ==================================================
# VIEW CART
# ==================================================

@app.get("/api/cart")
def view_cart(
    authorization: str | None = Header(default=None)
):

    user = get_current_user(authorization)

    conn = get_connection()

    rows = conn.execute(
        """
        SELECT
            c.dish_id,
            c.quantity,
            d.name,
            d.price,
            d.veg_type,
            r.name AS restaurant_name
        FROM carts c
        JOIN dishes d ON c.dish_id = d.id
        JOIN restaurants r ON d.restaurant_id = r.id
        WHERE c.user_id = ?
        """,
        (user["id"],)
    ).fetchall()

    conn.close()

    items = []

    for row in rows:

        item_total = row["price"] * row["quantity"]

        items.append({
            "dish_id": row["dish_id"],
            "name": row["name"],
            "restaurant": row["restaurant_name"],
            "veg_type": row["veg_type"],
            "price": row["price"],
            "quantity": row["quantity"],
            "item_total": round(item_total, 2)
        })

    total = round(
        sum(item["item_total"] for item in items),
        2
    )

    return {
        "items": items,
        "total_items": sum(item["quantity"] for item in items),
        "total_amount": total,
        "budget": user["budget"],
        "within_budget": total <= user["budget"]
    }


# ==================================================
# UPDATE CART QUANTITY
# ==================================================

@app.put("/api/cart/items/{dish_id}")
def update_cart_quantity(
    dish_id: str,
    request: QuantityRequest,
    authorization: str | None = Header(default=None)
):

    user = get_current_user(authorization)

    conn = get_connection()

    result = conn.execute(
        """
        UPDATE carts
        SET quantity = ?
        WHERE user_id = ? AND dish_id = ?
        """,
        (request.quantity, user["id"], dish_id)
    )

    conn.commit()
    conn.close()

    if result.rowcount == 0:
        raise HTTPException(
            status_code=404,
            detail="Dish not found in your cart."
        )

    return {
        "message": "Cart quantity updated",
        "dish_id": dish_id,
        "quantity": request.quantity
    }


# ==================================================
# REMOVE ITEM FROM CART
# ==================================================

@app.delete("/api/cart/items/{dish_id}")
def remove_from_cart(
    dish_id: str,
    authorization: str | None = Header(default=None)
):

    user = get_current_user(authorization)

    conn = get_connection()

    result = conn.execute(
        """
        DELETE FROM carts
        WHERE user_id = ? AND dish_id = ?
        """,
        (user["id"], dish_id)
    )

    conn.commit()
    conn.close()

    if result.rowcount == 0:
        raise HTTPException(
            status_code=404,
            detail="Dish not found in your cart."
        )

    return {
        "message": "Item removed from cart",
        "dish_id": dish_id
    }


# ==================================================
# ORDER PREVIEW
# ==================================================

@app.post("/api/orders/preview")
def preview_order(
    authorization: str | None = Header(default=None)
):

    user = get_current_user(authorization)

    conn = get_connection()

    items = conn.execute(
        """
        SELECT
            d.id AS dish_id,
            d.name,
            d.price,
            d.veg_type,
            d.jain_friendly,
            d.allergens,
            d.restaurant_id,
            r.name AS restaurant,
            r.is_open,
            c.quantity
        FROM carts c
        JOIN dishes d ON c.dish_id = d.id
        JOIN restaurants r ON d.restaurant_id = r.id
        WHERE c.user_id = ?
        """,
        (user["id"],)
    ).fetchall()

    if not items:
        conn.close()

        raise HTTPException(
            status_code=400,
            detail="Your cart is empty."
        )

    total = round(
        sum(item["price"] * item["quantity"] for item in items),
        2
    )

    budget = float(user["budget"])

    # Check all cart items again before preview.
    for item in items:

        if not item["is_open"]:
            conn.close()

            raise HTTPException(
                status_code=400,
                detail=f"{item['restaurant']} is closed."
            )

        dish = {
            "veg_type": item["veg_type"],
            "jain_friendly": item["jain_friendly"],
            "allergens": item["allergens"]
        }

        safe, reason = check_dish_safety(dish, user)

        if not safe:
            conn.close()

            raise HTTPException(
                status_code=403,
                detail=reason
            )

    # Budget warning: no confirmation ID is created.
    if total > budget:

        conn.close()

        return {
            "status": "BUDGET_EXCEEDED",
            "message": (
                "Your cart exceeds your saved budget. "
                "Please remove items or update your budget."
            ),
            "items": [
                {
                    "dish_id": item["dish_id"],
                    "name": item["name"],
                    "price": item["price"],
                    "quantity": item["quantity"],
                    "restaurant": item["restaurant"]
                }
                for item in items
            ],
            "total": total,
            "budget": budget,
            "excess_amount": round(total - budget, 2),
            "within_budget": False,
            "requires_confirmation": False,
            "confirmation_id": None
        }

    # Create a confirmation ID only for a valid preview.
    confirmation_id = str(uuid.uuid4())

    expires_at = datetime.utcnow() + timedelta(minutes=5)

    order_previews[confirmation_id] = {
        "user_id": user["id"],
        "total": total,
        "items": [dict(item) for item in items],
        "expires_at": expires_at
    }

    conn.close()

    return {
        "status": "PREVIEW_CREATED",
        "message": (
            "Order preview created. "
            "Please confirm before placing."
        ),
        "confirmation_id": confirmation_id,
        "items": [
            {
                "dish_id": item["dish_id"],
                "name": item["name"],
                "price": item["price"],
                "quantity": item["quantity"],
                "restaurant": item["restaurant"]
            }
            for item in items
        ],
        "total": total,
        "budget": budget,
        "within_budget": True,
        "expires_at": expires_at.isoformat(),
        "requires_confirmation": True
    }


# ==================================================
# PLACE ORDER
# ==================================================

@app.post("/api/orders/place")
def place_order(
    confirmation_id: str,
    authorization: str | None = Header(default=None)
):

    user = get_current_user(authorization)

    preview = order_previews.get(confirmation_id)

    if not preview:
        raise HTTPException(
            status_code=400,
            detail="Invalid or expired confirmation ID."
        )

    if preview["user_id"] != user["id"]:
        raise HTTPException(
            status_code=403,
            detail="This confirmation belongs to another user."
        )

    if datetime.utcnow() > preview["expires_at"]:

        del order_previews[confirmation_id]

        raise HTTPException(
            status_code=400,
            detail="Confirmation expired. Please preview again."
        )

    conn = get_connection()

    cursor = conn.cursor()

    # Verify that the cart has not changed.
    current_items = cursor.execute(
        """
        SELECT dish_id, quantity
        FROM carts
        WHERE user_id = ?
        ORDER BY dish_id
        """,
        (user["id"],)
    ).fetchall()

    preview_items = sorted(
        [
            (item["dish_id"], item["quantity"])
            for item in preview["items"]
        ]
    )

    current_snapshot = sorted(
        [
            (item["dish_id"], item["quantity"])
            for item in current_items
        ]
    )

    if current_snapshot != preview_items:

        conn.close()

        raise HTTPException(
            status_code=400,
            detail="Cart changed. Please preview your order again."
        )

    # Recheck budget before placing.
    if preview["total"] > user["budget"]:

        conn.close()

        raise HTTPException(
            status_code=400,
            detail="Order exceeds your saved budget."
        )

    # Recheck restaurant status and dish safety.
    for item in preview["items"]:

        dish = cursor.execute(
            "SELECT * FROM dishes WHERE id = ?",
            (item["dish_id"],)
        ).fetchone()

        restaurant = cursor.execute(
            "SELECT * FROM restaurants WHERE id = ?",
            (dish["restaurant_id"],)
        ).fetchone()

        if not restaurant or not restaurant["is_open"]:

            conn.close()

            raise HTTPException(
                status_code=400,
                detail="A restaurant in your cart is closed."
            )

        safe, reason = check_dish_safety(dish, user)

        if not safe:

            conn.close()

            raise HTTPException(
                status_code=403,
                detail=reason
            )

    cursor.execute(
        """
        INSERT INTO orders
        (user_id, confirmation_id, status, total)
        VALUES (?, ?, ?, ?)
        """,
        (
            user["id"],
            confirmation_id,
            "PLACED",
            preview["total"]
        )
    )

    order_id = cursor.lastrowid

    for item in preview["items"]:

        cursor.execute(
            """
            INSERT INTO order_items
            (order_id, dish_id, quantity, price)
            VALUES (?, ?, ?, ?)
            """,
            (
                order_id,
                item["dish_id"],
                item["quantity"],
                item["price"]
            )
        )

    cursor.execute(
        "DELETE FROM carts WHERE user_id = ?",
        (user["id"],)
    )

    conn.commit()
    conn.close()

    del order_previews[confirmation_id]

    return {
        "message": "Order placed successfully",
        "order_id": order_id,
        "status": "PLACED",
        "total": preview["total"]
    }


# ==================================================
# ORDER TRACKING
# ==================================================

@app.get("/api/orders/{order_id}/track")
def track_order(
    order_id: int,
    authorization: str | None = Header(default=None)
):

    user = get_current_user(authorization)

    conn = get_connection()

    order = conn.execute(
        """
        SELECT id, status, total, created_at
        FROM orders
        WHERE id = ? AND user_id = ?
        """,
        (order_id, user["id"])
    ).fetchone()

    if not order:
        conn.close()

        raise HTTPException(
            status_code=404,
            detail="Order not found."
        )

    items = conn.execute(
        """
        SELECT
            d.name,
            oi.quantity,
            oi.price
        FROM order_items oi
        JOIN dishes d ON oi.dish_id = d.id
        WHERE oi.order_id = ?
        """,
        (order_id,)
    ).fetchall()

    conn.close()

    return {
        "order_id": order["id"],
        "status": order["status"],
        "total": order["total"],
        "created_at": order["created_at"],
        "items": [dict(item) for item in items]
    }


# ==================================================
# ORDER CANCELLATION
# ==================================================

@app.post("/api/orders/{order_id}/cancel")
def cancel_order(
    order_id: int,
    authorization: str | None = Header(default=None)
):

    user = get_current_user(authorization)

    conn = get_connection()

    order = conn.execute(
        """
        SELECT id, status
        FROM orders
        WHERE id = ? AND user_id = ?
        """,
        (order_id, user["id"])
    ).fetchone()

    if not order:
        conn.close()

        raise HTTPException(
            status_code=404,
            detail="Order not found."
        )

    if order["status"] != "PLACED":

        conn.close()

        raise HTTPException(
            status_code=400,
            detail="Only PLACED orders can be cancelled."
        )

    conn.execute(
        """
        UPDATE orders
        SET status = 'CANCELLED'
        WHERE id = ? AND user_id = ?
        """,
        (order_id, user["id"])
    )

    conn.commit()
    conn.close()

    return {
        "message": "Order cancelled successfully",
        "order_id": order_id,
        "status": "CANCELLED"
    }


# ==================================================
# HOME AND HEALTH
# ==================================================

@app.get("/")
def home():

    return {
        "message": "Welcome to Twiggy Genie Commerce API",
        "status": "running",
        "version": "2.1.0"
    }


@app.get("/health")
def health():

    return {
        "status": "healthy"
    }
