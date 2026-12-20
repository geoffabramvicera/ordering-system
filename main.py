import json
import os
import sqlite3
from contextlib import closing

from flask import Flask, jsonify, request, send_file

app = Flask(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE_FILE = os.path.join(BASE_DIR, "restaurant.db")

MENU = {
    1: {"name": "Burger", "price": 120, "prep_time": 8},
    2: {"name": "Pizza", "price": 250, "prep_time": 15},
    3: {"name": "Pasta", "price": 180, "prep_time": 12},
    4: {"name": "Fried Chicken", "price": 150, "prep_time": 10},
    5: {"name": "Fries", "price": 60, "prep_time": 5},
    6: {"name": "Iced Tea", "price": 40, "prep_time": 2}
}

REGULAR_PRIORITY = 2
PRIORITY_LANE_PRIORITY = 1


def get_database_connection():
    connection = sqlite3.connect(DATABASE_FILE)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_database():
    with closing(get_database_connection()) as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                order_id INTEGER PRIMARY KEY,
                lane TEXT NOT NULL,
                priority INTEGER NOT NULL,
                items TEXT NOT NULL,
                total_price REAL NOT NULL,
                arrival_time INTEGER NOT NULL,
                burst_time INTEGER NOT NULL,
                status TEXT NOT NULL,
                start_time INTEGER,
                completion_time INTEGER,
                turnaround_time INTEGER,
                waiting_time INTEGER
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                setting_name TEXT PRIMARY KEY,
                setting_value INTEGER NOT NULL
            )
        """)

        connection.execute("""
            INSERT OR IGNORE INTO settings (setting_name, setting_value)
            VALUES ('next_arrival_time', 0)
        """)

        connection.commit()


def convert_order(row):
    order = dict(row)
    order["items"] = json.loads(order["items"])
    return order


initialize_database()


@app.route("/")
def home():
    return send_file(os.path.join(BASE_DIR, "index.html"))


@app.route("/style.css")
def stylesheet():
    return send_file(os.path.join(BASE_DIR, "style.css"))


@app.route("/api/menu")
def get_menu():
    return jsonify(MENU)


@app.route("/api/orders", methods=["GET", "POST"])
def orders_api():
    if request.method == "GET":
        with closing(get_database_connection()) as connection:
            rows = connection.execute(
                "SELECT * FROM orders ORDER BY order_id"
            ).fetchall()

        all_orders = [convert_order(row) for row in rows]
        pending = [order for order in all_orders if order["status"] == "Pending"]
        completed = [order for order in all_orders if order["status"] == "Completed"]
        completed.sort(key=lambda order: (order["completion_time"], order["order_id"]))

        return jsonify({"pending": pending, "completed": completed})

    data = request.get_json(silent=True) or {}

    try:
        lane = data["lane"]
        cart = data["items"]

        if lane not in ["Regular", "Priority"]:
            return jsonify({"error": "Invalid lane selected."}), 400

        if not isinstance(cart, list) or not cart:
            return jsonify({"error": "Please add an item to your order."}), 400

        ordered_items = []
        total_price = 0
        burst_time = 0

        for choice in cart:
            menu_number = int(choice["id"])
            quantity = int(choice["quantity"])

            if menu_number not in MENU or quantity < 1:
                return jsonify({"error": "Invalid menu item or quantity."}), 400

            food = MENU[menu_number]
            subtotal = food["price"] * quantity
            prep_time = food["prep_time"] * quantity

            ordered_items.append({
                "name": food["name"],
                "quantity": quantity,
                "subtotal": subtotal
            })

            total_price += subtotal
            burst_time += prep_time

    except (KeyError, TypeError, ValueError):
        return jsonify({"error": "Invalid order information."}), 400

    priority = REGULAR_PRIORITY
    if lane == "Priority":
        priority = PRIORITY_LANE_PRIORITY

    with closing(get_database_connection()) as connection:
        next_order_id = connection.execute(
            "SELECT COALESCE(MAX(order_id), 0) + 1 FROM orders"
        ).fetchone()[0]

        next_arrival_time = connection.execute(
            "SELECT setting_value FROM settings WHERE setting_name = 'next_arrival_time'"
        ).fetchone()[0]

        customer_order = {
            "order_id": next_order_id,
            "lane": lane,
            "priority": priority,
            "items": ordered_items,
            "total_price": total_price,
            "arrival_time": next_arrival_time,
            "burst_time": burst_time,
            "status": "Pending"
        }

        connection.execute("""
            INSERT INTO orders (
                order_id, lane, priority, items, total_price,
                arrival_time, burst_time, status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            customer_order["order_id"],
            customer_order["lane"],
            customer_order["priority"],
            json.dumps(customer_order["items"]),
            customer_order["total_price"],
            customer_order["arrival_time"],
            customer_order["burst_time"],
            customer_order["status"]
        ))

        connection.execute("""
            UPDATE settings
            SET setting_value = ?
            WHERE setting_name = 'next_arrival_time'
        """, (next_arrival_time + 1,))

        connection.commit()

    return jsonify({
        "message": "Order placed successfully.",
        "order": customer_order
    }), 201


def select_next_customer(ready_customers):
    selected_customer = ready_customers[0]

    for customer in ready_customers[1:]:
        if customer["priority"] < selected_customer["priority"]:
            selected_customer = customer

        elif customer["priority"] == selected_customer["priority"]:
            if customer["arrival_time"] < selected_customer["arrival_time"]:
                selected_customer = customer

            elif customer["arrival_time"] == selected_customer["arrival_time"]:
                if customer["order_id"] < selected_customer["order_id"]:
                    selected_customer = customer

    return selected_customer


def process_orders(orders):
    waiting_customers = orders.copy()
    completed = []
    current_time = min(customer["arrival_time"] for customer in waiting_customers)

    while waiting_customers:
        ready_customers = []

        for customer in waiting_customers:
            if customer["arrival_time"] <= current_time:
                ready_customers.append(customer)

        if not ready_customers:
            current_time = min(
                customer["arrival_time"] for customer in waiting_customers
            )
            continue

        selected_customer = select_next_customer(ready_customers)

        start_time = current_time
        completion_time = start_time + selected_customer["burst_time"]

        selected_customer["start_time"] = start_time
        selected_customer["completion_time"] = completion_time
        selected_customer["turnaround_time"] = (
            completion_time - selected_customer["arrival_time"]
        )
        selected_customer["waiting_time"] = (
            start_time - selected_customer["arrival_time"]
        )

        completed.append(selected_customer)
        waiting_customers.remove(selected_customer)
        current_time = completion_time

    return completed


@app.route("/api/process", methods=["POST"])
def process_api():
    with closing(get_database_connection()) as connection:
        rows = connection.execute(
            "SELECT * FROM orders WHERE status = 'Pending' ORDER BY order_id"
        ).fetchall()

        if not rows:
            return jsonify({"error": "There are no pending orders."}), 400

        pending_orders = [convert_order(row) for row in rows]
        completed_orders = process_orders(pending_orders)

        for order in completed_orders:
            connection.execute("""
                UPDATE orders
                SET status = 'Completed',
                    start_time = ?,
                    completion_time = ?,
                    turnaround_time = ?,
                    waiting_time = ?
                WHERE order_id = ?
            """, (
                order["start_time"],
                order["completion_time"],
                order["turnaround_time"],
                order["waiting_time"],
                order["order_id"]
            ))

        last_completion_time = max(
            order["completion_time"] for order in completed_orders
        )
        next_arrival_time = connection.execute(
            "SELECT setting_value FROM settings WHERE setting_name = 'next_arrival_time'"
        ).fetchone()[0]

        connection.execute("""
            UPDATE settings
            SET setting_value = ?
            WHERE setting_name = 'next_arrival_time'
        """, (max(next_arrival_time, last_completion_time),))

        connection.commit()

    return jsonify({
        "message": "All pending orders have been processed.",
        "results": completed_orders
    })


@app.route("/api/reset", methods=["POST"])
def reset_api():
    with closing(get_database_connection()) as connection:
        connection.execute("DELETE FROM orders")

        connection.execute("""
            UPDATE settings
            SET setting_value = 0
            WHERE setting_name = 'next_arrival_time'
        """)

        connection.commit()

    return jsonify({
        "message": "All orders and scheduling records have been reset."
    })


if __name__ == "__main__":
    debug_mode = os.environ.get("FLASK_DEBUG", "0") == "1"
    app.run(debug=debug_mode)
    