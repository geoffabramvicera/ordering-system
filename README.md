# Restaurant Ordering System

A small Flask web application that takes restaurant orders and schedules them with a priority-aware, non-preemptive queue, using the same ideas as CPU scheduling algorithms.

## What problem it solves

A restaurant kitchen can only work on a limited number of orders at a time. When several orders are waiting, someone has to decide which one is cooked next. This project makes that decision explicit and repeatable:

- Priority lane customers are served before regular customers.
- Orders that arrived earlier go first when priorities are equal.
- Every processed order records when it started, when it finished, how long it waited, and how long it took overall.

The result is a small, understandable simulation of a scheduling algorithm with a real web interface and a SQLite database.

## Features

- Menu of 6 items with prices and preparation times.
- Cart-based ordering from the web interface (`index.html`).
- Two lanes: `Regular` and `Priority`.
- Orders are stored in SQLite, so they survive server restarts.
- One click processes every pending order through the scheduler.
- Each order stores scheduling metrics: `start_time`, `completion_time`, `turnaround_time`, `waiting_time`.
- Completed orders are shown sorted by completion time.
- Reset clears all orders and scheduling state.
- The backend is a single readable file (`main.py`).

## Screenshot

A screenshot placeholder: add a file named `screenshot.png` to the project root and reference it here, for example:

```markdown
![Restaurant ordering dashboard](screenshot.png)
```

The interface is served by the Flask app at `GET /`.

## Technologies

| Technology | Role |
|---|---|
| Python 3 | Backend language (tested locally on Python 3.15.2) |
| Flask 3.1.3 | Web framework and API |
| SQLite (`sqlite3`) | Local database (SQLite 3.53.4 locally) |
| HTML, CSS, JavaScript | Front end served by Flask |

## Restaurant ordering workflow

1. A customer chooses menu items and a lane in the web interface.
2. The browser sends `POST /api/orders` with the lane and the cart.
3. The server validates the cart, computes the total price, and computes the `burst_time` by adding each item's preparation minutes multiplied by its quantity.
4. The order receives the next `order_id` and the current `arrival_time`, with status `Pending`.
5. The `next_arrival_time` setting is incremented by 1, so every order arrives at a distinct logical time.
6. The kitchen triggers `POST /api/process`.
7. Every pending order is scheduled, its metrics are stored, and its status becomes `Completed`.
8. `GET /api/orders` returns pending orders plus completed orders sorted by completion time.
9. `POST /api/reset` clears all orders and resets the arrival counter.

## Priority scheduling mechanism

The scheduler is implemented by two functions in `main.py`:

- `select_next_customer(ready_customers)` chooses one order from the orders that have already arrived.
- `process_orders(orders)` repeatedly chooses and "runs" orders until the queue is empty.

### Scheduling rules

| Rule | Behavior |
|---|---|
| Priority lane | Priority value `1` (`PRIORITY_LANE_PRIORITY`) |
| Regular lane | Priority value `2` (`REGULAR_PRIORITY`) |
| Lower number wins | Priority 1 is served before priority 2 |
| Tie breaker 1 | Earlier `arrival_time` |
| Tie breaker 2 | Lower `order_id` |
| Preemption | None. Scheduling is non-preemptive |

Non-preemptive means that once an order starts cooking it always finishes, even if a higher-priority order arrives during its preparation. Priority only decides which order starts next.

Arrival times are logical sequence numbers (`0, 1, 2, ...`), not real clock times. The scheduler starts at the earliest arrival time in the queue.

### Scheduling metrics

For every order:

- `start_time`: when the order begins.
- `completion_time`: `start_time + burst_time`.
- `turnaround_time`: `completion_time - arrival_time`.
- `waiting_time`: `start_time - arrival_time`.

Worked example: two orders arrive at time 0, a regular order (burst 5) and a priority order (burst 3). The priority order runs first: start 0, completion 3. The regular order runs second: start 3, completion 8, waiting 3, turnaround 8.

## Installation and setup

Requirements: Python 3 and pip.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

On Windows PowerShell, if `Activate.ps1` is blocked, use `cmd` with `.venv\Scripts\activate.bat`, or call the interpreter directly as `.venv\Scripts\python.exe`.

## Dependency installation

All runtime dependencies are listed in `requirements.txt`:

```powershell
pip install -r requirements.txt
```

Only Flask is required. Everything else uses the Python standard library.

## How to start the application

```powershell
python main.py
```

Then open `http://127.0.0.1:5000` in a browser.

Debug mode is off by default. To enable the Flask reloader and debugger during local development:

```powershell
$env:FLASK_DEBUG=1
python main.py
```

Remove the variable (`Remove-Item Env:FLASK_DEBUG`) or open a new terminal to return to normal mode. Never enable debug mode on a publicly reachable server, because the debugger can execute code.

## API endpoints

| Method | Path | Description |
|---|---|---|
| GET | `/` | Serves the web interface (`index.html`) |
| GET | `/style.css` | Serves the stylesheet |
| GET | `/api/menu` | Returns the menu as JSON |
| GET | `/api/orders` | Returns `{"pending": [...], "completed": [...]}` |
| POST | `/api/orders` | Creates a new order |
| POST | `/api/process` | Schedules and completes all pending orders |
| POST | `/api/reset` | Deletes all orders and resets the arrival counter |

Example `POST /api/orders` body:

```json
{
  "lane": "Priority",
  "items": [
    { "id": 1, "quantity": 2 },
    { "id": 6, "quantity": 1 }
  ]
}
```

Responses: `201` when an order is created, `400` with `{"error": "..."}` for an invalid lane, empty cart, unknown menu item, invalid quantity, or malformed JSON.

`POST /api/process` returns `400` with `{"error": "There are no pending orders."}` when the queue is empty.

## SQLite database structure

The database file is `restaurant.db` in the same folder as `main.py` (the path is derived from the script location, so the working directory does not matter). It is created automatically on startup.

`orders` table:

| Column | Type | Meaning |
|---|---|---|
| `order_id` | INTEGER PRIMARY KEY | Order number |
| `lane` | TEXT | `Regular` or `Priority` |
| `priority` | INTEGER | 1 for priority lane, 2 for regular |
| `items` | TEXT | JSON list of ordered item names, quantities, and subtotals |
| `total_price` | REAL | Total cost |
| `arrival_time` | INTEGER | Logical arrival sequence |
| `burst_time` | INTEGER | Preparation minutes |
| `status` | TEXT | `Pending` or `Completed` |
| `start_time` | INTEGER | When preparation began |
| `completion_time` | INTEGER | When preparation ended |
| `turnaround_time` | INTEGER | Completion minus arrival |
| `waiting_time` | INTEGER | Start minus arrival |

`settings` table:

| Column | Type | Meaning |
|---|---|---|
| `setting_name` | TEXT PRIMARY KEY | Setting key, currently only `next_arrival_time` |
| `setting_value` | INTEGER | Next arrival counter value |

## Reset functionality

`POST /api/reset`:

1. Deletes every row from the `orders` table.
2. Sets `next_arrival_time` back to `0`.

It does not drop or recreate the tables, and it does not delete the `restaurant.db` file. The next order after a reset starts again at arrival time 0 with order ID 1.

## Tests

`tests/test_scheduling.py` covers `select_next_customer()` and `process_orders()` with fixed inputs.

Important: `main.py` creates the SQLite database as soon as it is imported. Run the tests in a disposable copy of the project, never against a folder whose database you care about:

```powershell
python -m unittest tests.test_scheduling -v
```

## Known limitations

- Single user, no authentication or authorization.
- The Flask development server runs with debug mode off by default; `FLASK_DEBUG=1` enables it for local development only.
- Data lives in a local SQLite file with no migration system.
- `POST /api/process` processes all pending orders at once, with no partial processing.
- Arrival times are logical counters, not wall-clock times.
- The priority lane does not preempt an order that is already being prepared.
- `process_orders([])` raises `ValueError` because it calls `min()` on an empty sequence. The API guards against this by returning `400` first.
- No pagination, search, or editing of orders.
- Scheduling unit tests exist, but there are no automated tests for the HTTP API or the interface.
