"""
Create synthetic company.db with tables: customers, products, orders, order_items.

Idempotent: skip if DB already exists.

Tables:
- customers: customer_id PK, name, email, city, country, signup_date
- products: product_id PK, name, category, price
- orders: order_id PK, customer_id FK, order_date, amount
- order_items: item_id PK, order_id FK, product_id FK, quantity, unit_price

Populates with faker:
- 50 customers, 30 products, 500 orders, 1500 order_items.
- Dates spread over last 2 years.
"""

import os
import sqlite3
from datetime import date, timedelta

from faker import Faker

# Initialize faker
fake = Faker()

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "company.db")
DB_PATH = os.path.abspath(DB_PATH)


def main() -> None:
    """Create and populate the synthetic company database."""
    # Idempotent: skip if DB exists
    if os.path.exists(DB_PATH):
        print(f"Database already exists at {DB_PATH}; skipping creation.")
        return

    # Ensure data directory exists
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)

    # Create SQLite connection
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # -------------------------------------------------------
    # Create tables
    # -------------------------------------------------------
    cursor.executescript("""
    CREATE TABLE IF NOT EXISTS customers (
        customer_id INTEGER PRIMARY KEY,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        city TEXT,
        country TEXT,
        signup_date TEXT
    );

    CREATE TABLE IF NOT EXISTS products (
        product_id INTEGER PRIMARY KEY,
        name TEXT NOT NULL,
        category TEXT,
        price REAL NOT NULL
    );

    CREATE TABLE IF NOT EXISTS orders (
        order_id INTEGER PRIMARY KEY,
        customer_id INTEGER NOT NULL,
        order_date TEXT NOT NULL,
        amount REAL NOT NULL,
        FOREIGN KEY (customer_id) REFERENCES customers (customer_id)
    );

    CREATE TABLE IF NOT EXISTS order_items (
        item_id INTEGER PRIMARY KEY,
        order_id INTEGER NOT NULL,
        product_id INTEGER NOT NULL,
        quantity INTEGER NOT NULL DEFAULT 1,
        unit_price REAL NOT NULL DEFAULT 0,
        FOREIGN KEY (order_id) REFERENCES orders (order_id),
        FOREIGN KEY (product_id) REFERENCES products (product_id)
    );
    """)

    # -------------------------------------------------------
    # Populate customers (50)
    # -------------------------------------------------------
    for _ in range(50):
        customer_id = fake.random_int(min=1, max=9999)
        name = fake.name()
        email = fake.unique.email()
        city = fake.city()
        country = fake.country()
        # signup_date over last 2 years
        signup_date = fake.date_between(start_date="-730d", end_date="today").isoformat()
        cursor.execute(
            "INSERT INTO customers (customer_id, name, email, city, country, signup_date) VALUES (?, ?, ?, ?, ?, ?)",
            (customer_id, name, email, city, country, signup_date),
        )

    # -------------------------------------------------------
    # Populate products (30)
    # -------------------------------------------------------
    categories = ["Electronics", "Clothing", "Food", "Books", "Home", "Sports"]
    for _ in range(30):
        product_id = fake.random_int(min=1, max=9999)
        name = fake.word().capitalize()
        # Ensure unique-ish names by appending number if needed
        while True:
            category = fake.random_element(categories)
            price = round(fake.random_uniform(10, 500), 2)
            # Check if this combination exists
            cursor.execute(
                "SELECT 1 FROM products WHERE name = ? AND category = ?",
                (name, category),
            )
            if not cursor.fetchone():
                break
        cursor.execute(
            "INSERT INTO products (product_id, name, category, price) VALUES (?, ?, ?, ?)",
            (product_id, name, category, price),
        )

    # -------------------------------------------------------
    # Populate orders (500)
    # -------------------------------------------------------
    # Get all customer IDs
    cursor.execute("SELECT customer_id FROM customers")
    customer_ids = [row[0] for row in cursor.fetchall()]

    # Generate 500 orders with dates over last 2 years
    start_date = date.today() - timedelta(days=730)
    end_date = date.today()

    for i in range(1, 501):
        order_id = i
        customer_id = fake.random_element(customer_ids)
        # Random date between start and end
        random_days = fake.random_int(min=0, max=730)
        order_date = (start_date + timedelta(days=random_days)).isoformat()
        amount = round(fake.random_uniform(10, 500), 2)
        cursor.execute(
            "INSERT INTO orders (order_id, customer_id, order_date, amount) VALUES (?, ?, ?, ?)",
            (order_id, customer_id, order_date, amount),
        )

    # -------------------------------------------------------
    # Populate order_items (1500)
    # -------------------------------------------------------
    # Get all order IDs and product IDs
    cursor.execute("SELECT order_id FROM orders")
    order_ids = [row[0] for row in cursor.fetchall()]

    cursor.execute("SELECT product_id FROM products")
    product_ids = [row[0] for row in cursor.fetchall()]

    for _ in range(1500):
        item_id = fake.random_int(min=1, max=999999)
        order_id = fake.random_element(order_ids)
        product_id = fake.random_element(product_ids)
        quantity = fake.random_int(min=1, max=10)
        unit_price = round(fake.random_uniform(10, 200), 2)
        # Also insert; we skip FK enforcement checks for speed
        cursor.execute(
            "INSERT INTO order_items (item_id, order_id, product_id, quantity, unit_price) "
            "VALUES (?, ?, ?, ?, ?)",
            (item_id, order_id, product_id, quantity, unit_price),
        )

    # Commit and close
    conn.commit()
    conn.close()
    print(f"Synthetic database created at {DB_PATH}")


if __name__ == "__main__":
    main()