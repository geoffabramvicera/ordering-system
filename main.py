
from flask import Flask, jsonify, request, render_template_string

app = Flask(__name__)

MENU = {
    1: {"name": "Burger", "price": 120, "prep_time": 8, "icon": "🍔"},
    2: {"name": "Pizza", "price": 250, "prep_time": 15, "icon": "🍕"},
    3: {"name": "Pasta", "price": 180, "prep_time": 12, "icon": "🍝"},
    4: {"name": "Fried Chicken", "price": 150, "prep_time": 10, "icon": "🍗"},
    5: {"name": "Fries", "price": 60, "prep_time": 5, "icon": "🍟"},
    6: {"name": "Iced Tea", "price": 40, "prep_time": 2, "icon": "🥤"}
}

REGULAR_PRIORITY = 2
PRIORITY_LANE_PRIORITY = 1

customers = []
completed_customers = []
next_order_id = 1
next_arrival_time = 0
system_time = 0


def add_customer_order(lane, selected_items):
    global next_order_id, next_arrival_time

    if lane not in ["Regular", "Priority"]:
        raise ValueError("Invalid order lane.")

    if not isinstance(selected_items, list) or not selected_items:
        raise ValueError("No items selected.")

    order_items = []
    total = 0
    burst_time = 0

    for selected in selected_items:
        item_id = int(selected["id"])
        quantity = int(selected["quantity"])

        if item_id not in MENU or quantity < 1:
            raise ValueError("Invalid order item.")

        item = MENU[item_id]
        subtotal = item["price"] * quantity

        order_items.append({
            "name": item["name"],
            "icon": item["icon"],
            "quantity": quantity,
            "subtotal": subtotal
        })

        total += subtotal
        burst_time += item["prep_time"] * quantity

    priority = REGULAR_PRIORITY if lane == "Regular" else PRIORITY_LANE_PRIORITY
    arrival_time = max(next_arrival_time, system_time)

    order = {
        "order_id": next_order_id,
        "arrival_time": arrival_time,
        "lane": lane,
        "priority": priority,
        "items": order_items,
        "total": total,
        "burst_time": burst_time
    }

    customers.append(order)

    next_order_id += 1
    next_arrival_time = arrival_time + 1

    return order


def select_next_customer(ready_customers):
    selected = ready_customers[0]

    for customer in ready_customers[1:]:
        if customer["priority"] < selected["priority"]:
            selected = customer
        elif customer["priority"] == selected["priority"]:
            if customer["arrival_time"] < selected["arrival_time"]:
                selected = customer
            elif customer["arrival_time"] == selected["arrival_time"]:
                if customer["order_id"] < selected["order_id"]:
                    selected = customer

    return selected


def process_orders(customer_orders):
    global system_time

    waiting_customers = customer_orders.copy()
    results = []
    current_time = system_time

    while waiting_customers:
        ready_customers = [
            customer for customer in waiting_customers
            if customer["arrival_time"] <= current_time
        ]

        if not ready_customers:
            current_time = min(
                customer["arrival_time"] for customer in waiting_customers
            )

            ready_customers = [
                customer for customer in waiting_customers
                if customer["arrival_time"] <= current_time
            ]

        selected = select_next_customer(ready_customers)

        start_time = current_time
        completion_time = start_time + selected["burst_time"]
        turnaround_time = completion_time - selected["arrival_time"]
        waiting_time = turnaround_time - selected["burst_time"]

        result = selected.copy()
        result["start_time"] = start_time
        result["completion_time"] = completion_time
        result["turnaround_time"] = turnaround_time
        result["waiting_time"] = waiting_time

        results.append(result)
        waiting_customers.remove(selected)
        current_time = completion_time

    system_time = current_time

    return results


@app.route("/")
def home():
    return render_template_string(HTML)


@app.route("/api/menu")
def get_menu():
    return jsonify([
        {"id": item_id, **item}
        for item_id, item in MENU.items()
    ])


@app.route("/api/data")
def get_data():
    return jsonify({
        "pending": customers,
        "completed": completed_customers
    })


@app.route("/api/orders", methods=["POST"])
def create_order():
    data = request.get_json(silent=True) or {}

    try:
        order = add_customer_order(
            data.get("lane"),
            data.get("items")
        )
        return jsonify(order), 201

    except (ValueError, TypeError, KeyError, AttributeError):
        return jsonify({"error": "Please check the order details."}), 400


@app.route("/api/process", methods=["POST"])
def process_pending_orders():
    if not customers:
        return jsonify({"error": "No pending orders."}), 400

    results = process_orders(customers)
    completed_customers.extend(results)
    customers.clear()

    return jsonify({"results": results})


@app.route("/api/reset", methods=["POST"])
def reset_system():
    global next_order_id, next_arrival_time, system_time

    customers.clear()
    completed_customers.clear()

    next_order_id = 1
    next_arrival_time = 0
    system_time = 0

    return jsonify({"message": "System reset successfully."})


HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Restaurant Ordering System</title>

<style>
* {
    box-sizing: border-box;
}

body {
    margin: 0;
    font-family: Arial, sans-serif;
    background: #f5f6f5;
    color: #26332d;
}

button {
    border: 0;
    border-radius: 7px;
    padding: 10px 14px;
    cursor: pointer;
}

.app {
    display: flex;
    min-height: 100vh;
}

.sidebar {
    width: 220px;
    padding: 25px 18px;
    background: #263b31;
    color: white;
}

.brand {
    margin-bottom: 35px;
    font-size: 20px;
    font-weight: bold;
}

.nav-button {
    display: block;
    width: 100%;
    margin-bottom: 8px;
    text-align: left;
    background: transparent;
    color: white;
}

.nav-button:hover,
.nav-button.active {
    background: #405449;
}

.main {
    flex: 1;
    min-width: 0;
}

.topbar {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 15px;
    padding: 22px 30px;
    background: white;
    border-bottom: 1px solid #e5e9e6;
}

.topbar h1 {
    margin: 0;
    font-size: 23px;
}

.content {
    max-width: 1400px;
    margin: auto;
    padding: 28px;
}

.page {
    display: none;
}

.page.active {
    display: block;
}

.stats {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 16px;
    margin-bottom: 22px;
}

.card, .panel {
    background: white;
    border: 1px solid #e5e9e6;
    border-radius: 10px;
    padding: 20px;
}

.card p {
    color: #78847d;
    font-size: 13px;
    margin: 0;
}

.card h2 {
    margin: 12px 0 0;
    font-size: 26px;
}

.dashboard-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 18px;
}

.menu-layout {
    display: grid;
    grid-template-columns: 1fr 320px;
    gap: 18px;
    align-items: start;
}

.menu-grid {
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 15px;
}

.menu-card h3 {
    margin-top: 0;
}

.menu-card p {
    color: #78847d;
    font-size: 13px;
}

.food-icon {
    font-size: 38px;
    margin-bottom: 12px;
}

.menu-card button, .primary {
    background: #d98d42;
    color: white;
}

.menu-card button:hover, .primary:hover {
    background: #c27a32;
}

.cart {
    position: sticky;
    top: 20px;
}

.cart-item, .total-row, .bill-line {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 10px;
    margin: 12px 0;
    font-size: 13px;
}

.quantity button {
    padding: 5px 9px;
    background: #edf0ed;
}

select {
    width: 100%;
    padding: 10px;
    margin: 10px 0;
    border: 1px solid #d8ded9;
    border-radius: 6px;
}

.full {
    width: 100%;
    margin-top: 12px;
}

.danger {
    background: #bd5148;
    color: white;
}

.table-wrap {
    overflow-x: auto;
}

table {
    width: 100%;
    border-collapse: collapse;
    white-space: nowrap;
}

th, td {
    padding: 13px;
    text-align: left;
    font-size: 12px;
    border-bottom: 1px solid #e8ece9;
}

th {
    background: #f1f4f1;
    color: #68756d;
}

.muted {
    color: #78847d;
    font-size: 13px;
    text-align: center;
    padding: 20px;
}

.gantt {
    display: flex;
    width: 100%;
    min-height: 55px;
    overflow: hidden;
    border-radius: 7px;
}

.gantt div {
    display: flex;
    align-items: center;
    justify-content: center;
    min-width: 0;
    color: white;
    background: #526d5e;
    border-right: 2px solid white;
    font-size: 12px;
}

.gantt .priority {
    background: #d98d42;
}

.gantt .idle {
    background: #aeb8b1;
}

.bill {
    padding: 15px 0;
    border-bottom: 1px solid #e8ece9;
}

.toast {
    position: fixed;
    right: 20px;
    bottom: 20px;
    padding: 14px 20px;
    background: #263b31;
    color: white;
    border-radius: 7px;
    display: none;
}

@media (max-width: 950px) {
    .stats {
        grid-template-columns: repeat(2, 1fr);
    }

    .menu-layout {
        grid-template-columns: 1fr;
    }

    .cart {
        position: static;
    }
}

@media (max-width: 650px) {
    .app {
        display: block;
    }

    .sidebar {
        width: 100%;
        padding: 15px;
    }

    .brand {
        margin-bottom: 15px;
    }

    .nav-button {
        display: inline-block;
        width: auto;
    }

    .content {
        padding: 18px;
    }

    .dashboard-grid, .menu-grid {
        grid-template-columns: 1fr;
    }

    .topbar {
        padding: 18px;
    }
}
</style>
</head>

<body>
<div class="app">

    <aside class="sidebar">
        <div class="brand">FoodFlow</div>

        <nav>
            <button class="nav-button active" data-page="dashboard">Dashboard</button>
            <button class="nav-button" data-page="order">New Order</button>
            <button class="nav-button" data-page="queue">Order Queue</button>
            <button class="nav-button" data-page="results">Results</button>
        </nav>
    </aside>

    <div class="main">
        <header class="topbar">
            <h1 id="pageTitle">Dashboard</h1>
            <button class="danger" id="resetButton">Clear History</button>
        </header>

        <main class="content">

            <section class="page active" id="dashboard">
                <h2>Dashboard Overview</h2>

                <div class="stats">
                    <div class="card">
                        <p>Pending Orders</p>
                        <h2 id="pendingCount">0</h2>
                    </div>

                    <div class="card">
                        <p>Completed Orders</p>
                        <h2 id="completedCount">0</h2>
                    </div>

                    <div class="card">
                        <p>Total Sales</p>
                        <h2 id="totalSales">₱0</h2>
                    </div>

                    <div class="card">
                        <p>Average Waiting Time</p>
                        <h2 id="averageWait">0</h2>
                    </div>
                </div>

                <div class="dashboard-grid">
                    <div class="panel">
                        <h3>Restaurant Menu</h3>
                        <div id="menuPreview"></div>
                    </div>

                    <div class="panel">
                        <h3>Recent Orders</h3>
                        <div id="recentOrders"></div>
                    </div>
                </div>
            </section>

            <section class="page" id="order">
                <h2>New Order</h2>

                <div class="menu-layout">
                    <div class="menu-grid" id="menuGrid"></div>

                    <div class="panel cart">
                        <h3>Customer Order</h3>
                        <div id="cartList"></div>

                        <p>Order Lane</p>
                        <select id="lane">
                            <option value="Regular">Regular</option>
                            <option value="Priority">Priority</option>
                        </select>

                        <div class="total-row">
                            <span>Preparation Time</span>
                            <strong id="prepTotal">0 min</strong>
                        </div>

                        <div class="total-row">
                            <strong>Total</strong>
                            <strong id="cartTotal">₱0</strong>
                        </div>

                        <button class="primary full" id="placeOrder">
                            Place Order
                        </button>
                    </div>
                </div>
            </section>

            <section class="page" id="queue">
                <h2>Pending Orders</h2>

                <div class="panel">
                    <div class="table-wrap">
                        <table>
                            <thead>
                                <tr>
                                    <th>Order ID</th>
                                    <th>AT</th>
                                    <th>Lane</th>
                                    <th>Order Details</th>
                                    <th>BT</th>
                                    <th>Total</th>
                                </tr>
                            </thead>
                            <tbody id="pendingTable"></tbody>
                        </table>
                    </div>

                    <button class="primary full" id="processButton">
                        Process All Orders
                    </button>
                </div>

                <h2>Completed Orders</h2>

                <div class="panel table-wrap">
                    <table>
                        <thead>
                            <tr>
                                <th>Order ID</th>
                                <th>Lane</th>
                                <th>Order Details</th>
                                <th>CT</th>
                                <th>Total</th>
                            </tr>
                        </thead>
                        <tbody id="completedTable"></tbody>
                    </table>
                </div>
            </section>

            <section class="page" id="results">
                <h2>Scheduling Results</h2>

                <div class="stats">
                    <div class="card">
                        <p>Processed Orders</p>
                        <h2 id="resultCount">0</h2>
                    </div>

                    <div class="card">
                        <p>Average Waiting Time</p>
                        <h2 id="resultWait">0</h2>
                    </div>

                    <div class="card">
                        <p>Average Turnaround Time</p>
                        <h2 id="resultTurnaround">0</h2>
                    </div>

                    <div class="card">
                        <p>Total Preparation Time</p>
                        <h2 id="totalTime">0</h2>
                    </div>
                </div>

                <div class="panel">
                    <h3>Gantt Chart</h3>
                    <div class="gantt" id="ganttChart"></div>
                    <p id="ganttScale" class="muted"></p>
                </div>

                <div class="panel table-wrap">
                    <h3>Scheduling Table</h3>
                    <table>
                        <thead>
                            <tr>
                                <th>Order ID</th>
                                <th>Priority</th>
                                <th>AT</th>
                                <th>BT</th>
                                <th>ST</th>
                                <th>CT</th>
                                <th>TAT</th>
                                <th>WT</th>
                            </tr>
                        </thead>
                        <tbody id="resultsTable"></tbody>
                    </table>
                </div>

                <div class="panel">
                    <h3>Customer Bills</h3>
                    <div id="bills"></div>
                </div>
            </section>

        </main>
    </div>
</div>

<div class="toast" id="toast"></div>

<script>
let menu = [];
let cart = {};
let pending = [];
let completed = [];

const money = amount => "₱" + amount.toLocaleString("en-PH");

function notify(message) {
    const toast = document.getElementById("toast");
    toast.textContent = message;
    toast.style.display = "block";

    setTimeout(() => {
        toast.style.display = "none";
    }, 2500);
}

function showPage(page) {
    document.querySelectorAll(".page").forEach(section => {
        section.classList.remove("active");
    });

    document.querySelectorAll(".nav-button").forEach(button => {
        button.classList.remove("active");
    });

    document.getElementById(page).classList.add("active");
    document.querySelector('[data-page="' + page + '"]').classList.add("active");

    const titles = {
        dashboard: "Dashboard",
        order: "New Order",
        queue: "Order Queue",
        results: "Scheduling Results"
    };

    document.getElementById("pageTitle").textContent = titles[page];
}

document.querySelectorAll(".nav-button").forEach(button => {
    button.addEventListener("click", () => showPage(button.dataset.page));
});

function renderMenu() {
    document.getElementById("menuGrid").innerHTML = menu.map(item => `
        <div class="card menu-card">
            <div class="food-icon">${item.icon}</div>
            <h3>${item.name}</h3>
            <p>Preparation: ${item.prep_time} minutes</p>
            <strong>${money(item.price)}</strong>
            <br><br>
            <button data-id="${item.id}">Add to Order</button>
        </div>
    `).join("");

    document.getElementById("menuPreview").innerHTML = menu.map(item => `
        <div class="total-row">
            <span>${item.icon} ${item.name}</span>
            <strong>${money(item.price)}</strong>
        </div>
    `).join("");
}

function updateCart(id, amount) {
    cart[id] = (cart[id] || 0) + amount;

    if (cart[id] <= 0) {
        delete cart[id];
    }

    renderCart();
}

document.getElementById("menuGrid").addEventListener("click", event => {
    const button = event.target.closest("[data-id]");

    if (button) {
        updateCart(Number(button.dataset.id), 1);
    }
});

document.getElementById("cartList").addEventListener("click", event => {
    const button = event.target.closest("[data-id]");

    if (button) {
        updateCart(
            Number(button.dataset.id),
            Number(button.dataset.amount)
        );
    }
});

function renderCart() {
    let total = 0;
    let prepTime = 0;

    const selectedItems = Object.entries(cart);

    if (selectedItems.length === 0) {
        document.getElementById("cartList").innerHTML =
            '<p class="muted">Your cart is empty.</p>';
    } else {
        document.getElementById("cartList").innerHTML = selectedItems.map(([id, quantity]) => {
            const item = menu.find(item => item.id === Number(id));
            const subtotal = item.price * quantity;

            total += subtotal;
            prepTime += item.prep_time * quantity;

            return `
                <div class="cart-item">
                    <span>${item.icon} ${item.name} x${quantity}</span>
                    <span class="quantity">
                        <button data-id="${id}" data-amount="-1">−</button>
                        <button data-id="${id}" data-amount="1">+</button>
                    </span>
                </div>
            `;
        }).join("");
    }

    document.getElementById("prepTotal").textContent = prepTime + " min";
    document.getElementById("cartTotal").textContent = money(total);
}

async function placeOrder() {
    const items = Object.entries(cart).map(([id, quantity]) => ({
        id: Number(id),
        quantity: quantity
    }));

    if (items.length === 0) {
        notify("Please add items to your order.");
        return;
    }

    try {
        const response = await fetch("/api/orders", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({
                lane: document.getElementById("lane").value,
                items: items
            })
        });

        const data = await response.json();

        if (!response.ok) {
            notify(data.error);
            return;
        }

        cart = {};
        renderCart();
        await loadData();
        notify("Order #" + data.order_id + " placed successfully.");

    } catch (error) {
        notify("Unable to connect to the server.");
    }
}

document.getElementById("placeOrder").addEventListener("click", placeOrder);

function orderDescription(order) {
    return order.items.map(item =>
        item.icon + " " + item.name + " x" + item.quantity
    ).join(", ");
}

function renderOrders() {
    const pendingTable = document.getElementById("pendingTable");
    const completedTable = document.getElementById("completedTable");

    pendingTable.innerHTML = pending.length
        ? pending.map(order => `
            <tr>
                <td>#${order.order_id}</td>
                <td>${order.arrival_time}</td>
                <td>${order.lane}</td>
                <td>${orderDescription(order)}</td>
                <td>${order.burst_time}</td>
                <td>${money(order.total)}</td>
            </tr>
        `).join("")
        : '<tr><td colspan="6">No pending orders.</td></tr>';

    completedTable.innerHTML = completed.length
        ? completed.map(order => `
            <tr>
                <td>#${order.order_id}</td>
                <td>${order.lane}</td>
                <td>${orderDescription(order)}</td>
                <td>${order.completion_time}</td>
                <td>${money(order.total)}</td>
            </tr>
        `).join("")
        : '<tr><td colspan="5">No completed orders.</td></tr>';
}

function renderDashboard() {
    const allOrders = [...pending, ...completed];
    const sales = allOrders.reduce((sum, order) => sum + order.total, 0);
    const totalWait = completed.reduce((sum, order) => sum + order.waiting_time, 0);

    const averageWait = completed.length
        ? totalWait / completed.length
        : 0;

    document.getElementById("pendingCount").textContent = pending.length;
    document.getElementById("completedCount").textContent = completed.length;
    document.getElementById("totalSales").textContent = money(sales);
    document.getElementById("averageWait").textContent = averageWait.toFixed(2);

    const recent = allOrders.slice().reverse().slice(0, 5);

    document.getElementById("recentOrders").innerHTML = recent.length
        ? recent.map(order => `
            <div class="total-row">
                <span>Order #${order.order_id}, ${order.lane}</span>
                <strong>${money(order.total)}</strong>
            </div>
        `).join("")
        : '<p class="muted">No orders yet.</p>';
}

function renderResults() {
    const count = completed.length;

    const totalWait = completed.reduce((sum, order) => sum + order.waiting_time, 0);
    const totalTurnaround = completed.reduce((sum, order) => sum + order.turnaround_time, 0);
    const totalTime = count ? completed[count - 1].completion_time : 0;

    const averageWait = count ? totalWait / count : 0;
    const averageTurnaround = count ? totalTurnaround / count : 0;

    document.getElementById("resultCount").textContent = count;
    document.getElementById("resultWait").textContent = averageWait.toFixed(2);
    document.getElementById("resultTurnaround").textContent = averageTurnaround.toFixed(2);
    document.getElementById("totalTime").textContent = totalTime;

    renderGantt();
    renderResultsTable();
    renderBills();
}

function renderGantt() {
    const chart = document.getElementById("ganttChart");
    let currentTime = 0;
    let blocks = [];

    completed.forEach(order => {
        if (order.start_time > currentTime) {
            blocks.push({
                name: "Idle",
                start: currentTime,
                end: order.start_time,
                type: "idle"
            });
        }

        blocks.push({
            name: "#" + order.order_id,
            start: order.start_time,
            end: order.completion_time,
            type: order.lane === "Priority" ? "priority" : "regular"
        });

        currentTime = order.completion_time;
    });

    chart.innerHTML = blocks.map(block => {
        const duration = block.end - block.start;

        return `
            <div class="${block.type}" style="flex: ${duration}">
                ${block.name}
            </div>
        `;
    }).join("");

    document.getElementById("ganttScale").textContent =
        completed.length
        ? "Start: 0 minutes, End: " + currentTime + " minutes"
        : "No scheduling results yet.";
}

function renderResultsTable() {
    document.getElementById("resultsTable").innerHTML = completed.length
        ? completed.map(order => `
            <tr>
                <td>#${order.order_id}</td>
                <td>${order.priority}</td>
                <td>${order.arrival_time}</td>
                <td>${order.burst_time}</td>
                <td>${order.start_time}</td>
                <td>${order.completion_time}</td>
                <td>${order.turnaround_time}</td>
                <td>${order.waiting_time}</td>
            </tr>
        `).join("")
        : '<tr><td colspan="8">No results yet.</td></tr>';
}

function renderBills() {
    document.getElementById("bills").innerHTML = completed.length
        ? completed.map(order => `
            <div class="bill">
                <strong>Order #${order.order_id}, ${order.lane} Lane</strong>

                ${order.items.map(item => `
                    <div class="bill-line">
                        <span>${item.icon} ${item.name} x${item.quantity}</span>
                        <span>${money(item.subtotal)}</span>
                    </div>
                `).join("")}

                <strong>Total: ${money(order.total)}</strong>
            </div>
        `).join("")
        : '<p class="muted">No customer bills yet.</p>';
}

async function loadData() {
    const response = await fetch("/api/data");
    const data = await response.json();

    pending = data.pending;
    completed = data.completed;

    renderOrders();
    renderDashboard();
    renderResults();
}

async function processOrders() {
    if (pending.length === 0) {
        notify("There are no pending orders.");
        return;
    }

    try {
        const response = await fetch("/api/process", {
            method: "POST"
        });

        const data = await response.json();

        if (!response.ok) {
            notify(data.error);
            return;
        }

        await loadData();
        showPage("results");
        notify("Orders processed successfully.");

    } catch (error) {
        notify("Unable to process orders.");
    }
}

document.getElementById("processButton").addEventListener("click", processOrders);

async function resetSystem() {
    const confirmed = confirm(
        "Clear all pending orders, completed orders, and scheduling results?"
    );

    if (!confirmed) {
        return;
    }

    try {
        const response = await fetch("/api/reset", {
            method: "POST"
        });

        if (!response.ok) {
            notify("Unable to reset the system.");
            return;
        }

        cart = {};
        renderCart();
        await loadData();
        showPage("dashboard");
        notify("System history cleared.");

    } catch (error) {
        notify("Unable to reset the system.");
    }
}

document.getElementById("resetButton").addEventListener("click", resetSystem);

async function startApp() {
    try {
        const response = await fetch("/api/menu");
        menu = await response.json();

        renderMenu();
        renderCart();
        await loadData();

    } catch (error) {
        notify("Unable to load the system.");
    }
}

startApp();
</script>

</body>
</html>
"""


if __name__ == "__main__":
    app.run(debug=True)
