"""order-service (порт 8004): заказы и их жизненный цикл.

Оркестрирует другие сервисы:
  staff-service     — проверка сотрудника;
  customer-service  — клиент, списание/начисление бонусов;
  menu-service      — актуальная цена и доступность позиции.
"""
import math, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from datetime import datetime
from flask import jsonify, request
from common import URLS, ApiError, body, call, connect, make_app, need_num, rows

app = make_app("order-service")
DB = "orders.db"
BONUS_RATE = 0.05          # 5% от оплаченной суммы начисляется при выдаче заказа
MAX_BONUS_SHARE = 0.5      # баллами можно оплатить не более 50% заказа (1 балл = 1 ₽)
PAYMENTS = ("cash", "card")
FLOW = {"new": ["preparing", "cancelled"], "preparing": ["ready", "cancelled"],
        "ready": ["completed", "cancelled"], "completed": [], "cancelled": []}

SCHEMA = """
CREATE TABLE IF NOT EXISTS orders (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id    INTEGER,
    customer_name  TEXT,
    employee_id    INTEGER NOT NULL,
    employee_name  TEXT NOT NULL,
    order_datetime TEXT NOT NULL,
    status         TEXT NOT NULL DEFAULT 'new' CHECK (status IN ('new','preparing','ready','completed','cancelled')),
    payment_method TEXT NOT NULL DEFAULT 'cash' CHECK (payment_method IN ('cash','card')),
    total_amount   REAL NOT NULL DEFAULT 0 CHECK (total_amount >= 0),
    bonus_spent    INTEGER NOT NULL DEFAULT 0 CHECK (bonus_spent >= 0),
    paid_amount    REAL NOT NULL DEFAULT 0 CHECK (paid_amount >= 0),
    bonus_earned   INTEGER NOT NULL DEFAULT 0,
    comment        TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS order_items (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id     INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    menu_item_id INTEGER NOT NULL,
    item_name    TEXT NOT NULL,
    category     TEXT NOT NULL,
    quantity     INTEGER NOT NULL CHECK (quantity > 0),
    unit_price   REAL NOT NULL CHECK (unit_price >= 0),
    UNIQUE (order_id, menu_item_id)
);
CREATE INDEX IF NOT EXISTS idx_orders_dt ON orders(order_datetime);
CREATE INDEX IF NOT EXISTS idx_orders_customer ON orders(customer_id);
"""

# --- демо-данные из исходной учебной БД (названия позиций/людей хранятся как «снимок») ---
MENU = {1: ("Эспрессо", "Напитки"), 2: ("Капучино", "Напитки"), 3: ("Латте", "Напитки"), 4: ("Американо", "Напитки"),
        5: ("Раф кофе", "Напитки"), 6: ("Горячий шоколад", "Напитки"), 7: ("Чизкейк", "Десерты"),
        8: ("Круассан", "Десерты"), 9: ("Маффин шоколадный", "Десерты"), 10: ("Печенье овсяное", "Десерты"),
        11: ("Сэндвич с индейкой", "Закуски"), 12: ("Салат Цезарь", "Закуски")}
CUST = {1: "Алексей Смирнов", 2: "Борис Кузнецов", 3: "Виктория Орлова", 4: "Григорий Павлов", 5: "Дарья Медведева",
        6: "Екатерина Белова", 7: "Жанна Романова", 8: "Илья Громов", 9: "Ксения Зайцева", 10: "Леонид Егоров"}
EMP = {1: "Анна Иванова", 2: "Дмитрий Петров", 3: "Елена Сидорова", 4: "Михаил Козлов", 5: "Ольга Новикова",
       6: "Сергей Морозов", 7: "Татьяна Волкова", 8: "Игорь Лебедев"}
SEED_ORDERS = [  # (клиент, сотрудник, дата, оплата, [(позиция, кол-во, цена)])
    (1, 1, "2024-10-01 09:15:00", "card", [(2, 2, 180)]),
    (2, 2, "2024-10-01 10:30:00", "cash", [(1, 1, 120), (4, 1, 150)]),
    (3, 1, "2024-10-01 11:45:00", "card", [(5, 2, 220), (7, 1, 250)]),
    (None, 3, "2024-10-01 12:20:00", "cash", [(4, 1, 150)]),
    (4, 4, "2024-10-02 08:50:00", "card", [(3, 2, 200), (10, 1, 90)]),
    (5, 2, "2024-10-02 14:10:00", "card", [(11, 2, 280), (8, 1, 140)]),
    (6, 5, "2024-10-03 16:25:00", "cash", [(6, 2, 190)]),
    (7, 6, "2024-10-03 17:40:00", "card", [(9, 1, 160), (2, 1, 180)]),
    (8, 1, "2024-10-04 09:05:00", "card", [(12, 2, 320)]),
    (9, 3, "2024-10-04 18:15:00", "card", [(5, 3, 220), (7, 1, 250)]),
    (10, 7, "2024-10-05 11:00:00", "cash", [(8, 1, 140), (1, 1, 120)]),
    (1, 8, "2024-10-05 15:30:00", "card", [(3, 2, 200), (9, 1, 160)]),
    (None, 2, "2024-10-06 13:45:00", "cash", [(4, 2, 150), (10, 1, 90)]),
    (3, 1, "2024-10-07 10:20:00", "card", [(2, 1, 180), (5, 1, 220)]),
    (5, 4, "2024-10-08 12:55:00", "card", [(11, 1, 280), (3, 1, 200), (8, 1, 140)]),
]


def init():
    with connect(DB) as c:
        c.executescript(SCHEMA)
        if c.execute("SELECT COUNT(*) FROM orders").fetchone()[0] == 0:
            for cust, emp, dt, pay, items in SEED_ORDERS:
                total = sum(q * p for _, q, p in items)
                cur = c.execute(
                    "INSERT INTO orders (customer_id, customer_name, employee_id, employee_name, order_datetime, status,"
                    " payment_method, total_amount, paid_amount) VALUES (?,?,?,?,?,'completed',?,?,?)",
                    (cust, CUST.get(cust), emp, EMP[emp], dt, pay, total, total))
                c.executemany("INSERT INTO order_items (order_id, menu_item_id, item_name, category, quantity, unit_price)"
                              " VALUES (?,?,?,?,?,?)",
                              [(cur.lastrowid, m, MENU[m][0], MENU[m][1], q, p) for m, q, p in items])


def with_items(c, order_rows):
    ids = [o["id"] for o in order_rows]
    by = {i: [] for i in ids}
    if ids:
        q = ",".join("?" * len(ids))
        for r in c.execute(f"SELECT * FROM order_items WHERE order_id IN ({q}) ORDER BY id", ids):
            by[r["order_id"]].append(dict(r))
    for o in order_rows:
        o["items"] = by[o["id"]]
    return order_rows


def load(order_id):
    with connect(DB) as c:
        r = c.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()
        if not r:
            raise ApiError("Заказ не найден", 404)
        return with_items(c, [dict(r)])[0]


@app.get("/orders")
def list_orders():
    sql, args = "SELECT * FROM orders WHERE 1=1", []
    a = request.args
    if a.get("status"):
        sql += " AND status=?"; args.append(a["status"])
    if a.get("customer_id"):
        sql += " AND customer_id=?"; args.append(a["customer_id"])
    if a.get("employee_id"):
        sql += " AND employee_id=?"; args.append(a["employee_id"])
    if a.get("from"):
        sql += " AND order_datetime >= ?"; args.append(a["from"] + " 00:00:00")
    if a.get("to"):
        sql += " AND order_datetime <= ?"; args.append(a["to"] + " 23:59:59")
    sql += " ORDER BY order_datetime DESC, id DESC LIMIT ?"
    args.append(min(int(a.get("limit", 500)), 5000))
    with connect(DB) as c:
        data = rows(c.execute(sql, args))
        if a.get("full") == "1":
            with_items(c, data)
        else:
            for o in data:
                o["items_count"] = c.execute("SELECT COALESCE(SUM(quantity),0) FROM order_items WHERE order_id=?", (o["id"],)).fetchone()[0]
    return jsonify(data)


@app.get("/orders/<int:oid>")
def get_order(oid):
    return jsonify(load(oid))


@app.post("/orders")
def create_order():
    data = body()
    raw = data.get("items")
    if not isinstance(raw, list) or not raw:
        raise ApiError("Добавьте в заказ хотя бы одну позицию")
    merged = {}
    for it in raw:
        mid = need_num(it, "menu_item_id", "Позиция", integer=True)
        qty = need_num(it, "quantity", "Количество", 1, integer=True)
        if qty > 50:
            raise ApiError("Не более 50 штук одной позиции")
        merged[mid] = merged.get(mid, 0) + qty
    pay = data.get("payment_method", "cash")
    if pay not in PAYMENTS:
        raise ApiError("Способ оплаты: cash или card")

    # 1. сотрудник
    emp_id = need_num(data, "employee_id", "Сотрудник", integer=True)
    st, emp = call(URLS["staff"], f"/employees/{emp_id}")
    if st != 200:
        raise ApiError("Сотрудник не найден", 404 if st == 404 else 502)
    if not emp["active"]:
        raise ApiError("Этот сотрудник не работает в кофейне", 409)

    # 2. клиент (необязателен — гость)
    cust, cust_id = None, data.get("customer_id") or None
    if cust_id:
        st, cust = call(URLS["customers"], f"/customers/{int(cust_id)}")
        if st != 200:
            raise ApiError("Клиент не найден", 404 if st == 404 else 502)

    # 3. позиции: актуальная цена и доступность берутся из menu-service, а не от клиента
    lines, total = [], 0.0
    for mid, qty in merged.items():
        st, m = call(URLS["menu"], f"/menu/{mid}")
        if st != 200:
            raise ApiError(f"Позиция меню №{mid} не найдена", 404 if st == 404 else 502)
        if not m["available"]:
            raise ApiError(f"«{m['item_name']}» сейчас недоступна (стоп-лист)", 409)
        lines.append((mid, m["item_name"], m["category"], qty, m["price"]))
        total += qty * m["price"]

    # 4. оплата баллами
    want = int(data.get("bonus_spent") or 0)
    if want < 0:
        raise ApiError("Количество баллов не может быть отрицательным")
    if want and not cust:
        raise ApiError("Оплата баллами доступна только клиентам программы лояльности")
    spent = 0
    if want:
        spent = min(want, cust["bonus_points"], math.floor(total * MAX_BONUS_SHARE))
        if spent < want:
            raise ApiError(f"Можно списать не более {spent} баллов (баланс клиента и лимит {int(MAX_BONUS_SHARE*100)}% заказа)", 409)
    if spent:
        st, r = call(URLS["customers"], f"/customers/{cust['id']}/bonus", "POST",
                     {"delta": -spent, "reason": "Оплата заказа баллами"})
        if st != 200:
            raise ApiError((r or {}).get("error", "Не удалось списать баллы"), 409)

    # 5. сохраняем заказ (при сбое возвращаем списанные баллы — компенсация)
    try:
        with connect(DB) as c:
            cur = c.execute(
                "INSERT INTO orders (customer_id, customer_name, employee_id, employee_name, order_datetime, payment_method,"
                " total_amount, bonus_spent, paid_amount, comment) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (cust["id"] if cust else None, cust["name"] if cust else None, emp["id"],
                 f"{emp['first_name']} {emp['last_name']}", datetime.now().strftime("%Y-%m-%d %H:%M:%S"), pay,
                 total, spent, total - spent, str(data.get("comment", ""))[:200]))
            c.executemany("INSERT INTO order_items (order_id, menu_item_id, item_name, category, quantity, unit_price)"
                          " VALUES (?,?,?,?,?,?)", [(cur.lastrowid, *l) for l in lines])
    except Exception:
        if spent:
            call(URLS["customers"], f"/customers/{cust['id']}/bonus", "POST", {"delta": spent, "reason": "Возврат: заказ не создан"})
        raise
    return jsonify(load(cur.lastrowid)), 201


@app.patch("/orders/<int:oid>/status")
def change_status(oid):
    order = load(oid)
    new = str(body().get("status", ""))
    if new not in FLOW:
        raise ApiError("Неизвестный статус")
    if new not in FLOW[order["status"]]:
        raise ApiError(f"Нельзя перевести заказ из «{order['status']}» в «{new}»", 409)
    earned = 0
    if new == "completed" and order["customer_id"]:
        earned = math.floor(order["paid_amount"] * BONUS_RATE)
        if earned > 0:
            st, _ = call(URLS["customers"], f"/customers/{order['customer_id']}/bonus", "POST",
                         {"delta": earned, "reason": f"Начисление 5% за заказ №{oid}", "order_id": oid})
            if st != 200:
                earned = 0  # клиента могли удалить — заказ всё равно выдаём
    if new == "cancelled" and order["customer_id"] and order["bonus_spent"]:
        call(URLS["customers"], f"/customers/{order['customer_id']}/bonus", "POST",
             {"delta": order["bonus_spent"], "reason": f"Возврат баллов: отмена заказа №{oid}", "order_id": oid})
    with connect(DB) as c:
        c.execute("UPDATE orders SET status=?, bonus_earned=? WHERE id=?", (new, earned, oid))
    return jsonify(load(oid))


init()
if __name__ == "__main__":
    app.run(host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", 8004)), threaded=True)
