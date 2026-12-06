import random
from datetime import datetime, timedelta

import psycopg2
from psycopg2.extras import execute_values
from faker import Faker

fake = Faker("en_IN")
Faker.seed(42)
random.seed(42)  # same data every run -> reproducible benchmark

N_CUSTOMERS = 300
N_ORDERS = 3000
NOW = datetime.now()

CATALOG = {
    "Electronics": (["Headphones", "Keyboard", "Mouse", "Charger", "Speaker"], (500, 8000)),
    "Clothing":    (["T-Shirt", "Jeans", "Jacket", "Hoodie", "Sneakers"], (400, 4000)),
    "Home":        (["Lamp", "Cushion", "Bottle", "Curtains", "Clock"], (200, 3000)),
    "Books":       (["Novel", "Textbook", "Notebook", "Comic", "Guide"], (150, 1200)),
    "Sports":      (["Yoga Mat", "Dumbbells", "Football", "Racket", "Skipping Rope"], (300, 5000)),
}

conn = psycopg2.connect(
    host="localhost", port=5433, dbname="shop", user="admin", password="admin123"
)
cur = conn.cursor()

# ---------- customers ----------
customers = []
for _ in range(N_CUSTOMERS):
    signup = fake.date_between(start_date="-2y", end_date="-30d")
    customers.append((fake.name(), fake.unique.email(), fake.city(), "India", signup))

cust_rows = execute_values(
    cur,
    "INSERT INTO customers (name, email, city, country, signup_date) VALUES %s "
    "RETURNING customer_id, signup_date",
    customers, fetch=True, page_size=1000,
)

# ---------- products ----------
products = []
for category, (nouns, (lo, hi)) in CATALOG.items():
    for noun in nouns:
        for variant in ("Basic", "Pro", "Premium"):
            price = round(random.uniform(lo, hi), 2)
            products.append((f"{variant} {noun}", category, price))

prod_rows = execute_values(
    cur,
    "INSERT INTO products (name, category, price) VALUES %s RETURNING product_id, price",
    products, fetch=True, page_size=1000,
)

# ---------- orders ----------
# Pareto weights: a few customers order MUCH more than others,
# so "best customer" questions have meaningful answers.
weights = [random.paretovariate(1.5) for _ in cust_rows]

orders = []
for _ in range(N_ORDERS):
    cust_id, signup = random.choices(cust_rows, weights=weights)[0]
    earliest = max(datetime.combine(signup, datetime.min.time()), NOW - timedelta(days=365))
    order_date = earliest + (NOW - earliest) * random.random()
    status = random.choices(
        ["delivered", "shipped", "placed", "cancelled"], weights=[70, 12, 8, 10]
    )[0]
    orders.append((cust_id, order_date, status))

order_rows = execute_values(
    cur,
    "INSERT INTO orders (customer_id, order_date, status) VALUES %s RETURNING order_id",
    orders, fetch=True, page_size=5000,
)

# ---------- order_items + payments ----------
items, payments = [], []
for (order_id,), (_, order_date, status) in zip(order_rows, orders):
    total = 0
    for product_id, price in random.sample(prod_rows, random.randint(1, 4)):
        qty = random.randint(1, 3)
        items.append((order_id, product_id, qty, price))
        total += qty * float(price)

    if status == "cancelled":
        pay_status = random.choice(["failed", "refunded"])
    else:
        pay_status = random.choices(["paid", "failed"], weights=[95, 5])[0]

    payments.append((
        order_id, round(total, 2),
        random.choice(["card", "upi", "netbanking", "cod"]),
        pay_status,
        order_date + timedelta(minutes=random.randint(1, 30)) if pay_status == "paid" else None,
    ))

execute_values(cur, "INSERT INTO order_items (order_id, product_id, quantity, unit_price) VALUES %s",
               items, page_size=5000)
execute_values(cur, "INSERT INTO payments (order_id, amount, method, status, paid_at) VALUES %s",
               payments, page_size=5000)

conn.commit()
cur.close()
conn.close()
print(f"Seeded {len(customers)} customers, {len(products)} products, "
      f"{len(orders)} orders, {len(items)} items, {len(payments)} payments.")