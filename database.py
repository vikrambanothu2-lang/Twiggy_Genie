import sqlite3
import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = BASE_DIR / "twiggy.db"


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def initialize_database():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.executescript("""
    CREATE TABLE IF NOT EXISTS restaurants (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        city TEXT NOT NULL,
        cuisine TEXT,
        description TEXT,
        lat REAL,
        lng REAL,
        rating REAL,
        open_hours TEXT,
        is_open INTEGER,
        price_band INTEGER
    );

    CREATE TABLE IF NOT EXISTS dishes (
        id TEXT PRIMARY KEY,
        restaurant_id TEXT NOT NULL,
        name TEXT NOT NULL,
        veg_type TEXT,
        jain_friendly INTEGER,
        spice_level INTEGER,
        allergens TEXT,
        price REAL,
        prep_minutes INTEGER,
        rating REAL,
        FOREIGN KEY (restaurant_id) REFERENCES restaurants(id)
    );

    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        token TEXT UNIQUE NOT NULL,
        diet TEXT NOT NULL,
        allergens TEXT NOT NULL,
        city TEXT NOT NULL,
        budget REAL NOT NULL,
        address TEXT DEFAULT ''
    );

    CREATE TABLE IF NOT EXISTS carts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        dish_id TEXT NOT NULL,
        quantity INTEGER NOT NULL DEFAULT 1,
        FOREIGN KEY (user_id) REFERENCES users(id),
        FOREIGN KEY (dish_id) REFERENCES dishes(id)
    );

    CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        confirmation_id TEXT,
        status TEXT NOT NULL,
        total REAL NOT NULL,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id)
    );

    CREATE TABLE IF NOT EXISTS order_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id INTEGER NOT NULL,
        dish_id TEXT NOT NULL,
        quantity INTEGER NOT NULL,
        price REAL NOT NULL,
        FOREIGN KEY (order_id) REFERENCES orders(id)
    );
    """)

    restaurant_count = cursor.execute(
        "SELECT COUNT(*) FROM restaurants"
    ).fetchone()[0]

    dish_count = cursor.execute(
        "SELECT COUNT(*) FROM dishes"
    ).fetchone()[0]

    # Load the original organiser dataset only when tables are empty.
    if restaurant_count == 0:
        restaurants = json.loads(
            (DATA_DIR / "restaurants.json").read_text(encoding="utf-8")
        )

        cursor.executemany("""
            INSERT INTO restaurants VALUES (
                ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
            )
        """, [
            (
                r["id"], r["name"], r["city"], r["cuisine"],
                r["description"], r["lat"], r["lng"], r["rating"],
                r["open_hours"], int(r["is_open"]), r["price_band"]
            )
            for r in restaurants
        ])

    if dish_count == 0:
        dishes = json.loads(
            (DATA_DIR / "dishes.json").read_text(encoding="utf-8")
        )

        cursor.executemany("""
            INSERT INTO dishes VALUES (
                ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
            )
        """, [
            (
                d["id"], d["restaurant_id"], d["name"],
                d["veg_type"], int(d["jain_friendly"]),
                d["spice_level"], json.dumps(d["allergens"]),
                d["price"], d["prep_minutes"], d["rating"]
            )
            for d in dishes
        ])

    conn.commit()
    conn.close()


if __name__ == "__main__":
    initialize_database()
    print("Twiggy database initialized successfully!")

    conn = get_connection()
    print("Restaurants:", conn.execute(
        "SELECT COUNT(*) FROM restaurants"
    ).fetchone()[0])
    print("Dishes:", conn.execute(
        "SELECT COUNT(*) FROM dishes"
    ).fetchone()[0])
    conn.close()