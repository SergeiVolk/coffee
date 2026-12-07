"""customer-service (порт 8002): клиенты и программа лояльности (бонусные баллы)."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from datetime import date
from flask import jsonify, request
from common import ApiError, body, connect, make_app, need_num, need_str, rows

app = make_app("customer-service")
DB = "customers.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS customers (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    name              TEXT NOT NULL,
    phone             TEXT NOT NULL UNIQUE,
    registration_date TEXT NOT NULL,
    bonus_points      INTEGER NOT NULL DEFAULT 0 CHECK (bonus_points >= 0)
);
CREATE TABLE IF NOT EXISTS bonus_log (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id INTEGER NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    delta       INTEGER NOT NULL,
    reason      TEXT NOT NULL,
    order_id    INTEGER,
    created_at  TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);
"""
SEED = [
    ("Алексей Смирнов", "+7-900-111-22-33", "2023-01-15", 120),
    ("Борис Кузнецов", "+7-900-222-33-44", "2023-03-20", 85),
    ("Виктория Орлова", "+7-900-333-44-55", "2022-11-08", 210),
    ("Григорий Павлов", "+7-900-444-55-66", "2024-01-05", 45),
    ("Дарья Медведева", "+7-900-555-66-77", "2023-06-12", 150),
    ("Екатерина Белова", "+7-900-666-77-88", "2022-08-30", 320),
    ("Жанна Романова", "+7-900-777-88-99", "2024-05-18", 30),
    ("Илья Громов", "+7-900-888-99-00", "2023-09-25", 95),
    ("Ксения Зайцева", "+7-900-999-00-11", "2021-12-01", 480),
    ("Леонид Егоров", "+7-900-000-11-22", "2024-08-10", 15),
]


def init():
    with connect(DB) as c:
        c.executescript(SCHEMA)
        if c.execute("SELECT COUNT(*) FROM customers").fetchone()[0] == 0:
            c.executemany("INSERT INTO customers (name, phone, registration_date, bonus_points) VALUES (?,?,?,?)", SEED)


def parse(data):
    phone = need_str(data, "phone", "Телефон", 20)
    digits = "".join(ch for ch in phone if ch.isdigit())
    if len(digits) < 10:
        raise ApiError("Телефон должен содержать не менее 10 цифр")
    return need_str(data, "name", "Имя"), phone


@app.get("/customers")
def list_customers():
    sql, args = "SELECT * FROM customers", []
    if request.args.get("q"):
        sql += " WHERE name LIKE ? OR phone LIKE ?"; args += [f"%{request.args['q']}%"] * 2
    with connect(DB) as c:
        return jsonify(rows(c.execute(sql + " ORDER BY name", args)))


@app.get("/customers/<int:cid>")
def get_customer(cid):
    with connect(DB) as c:
        r = c.execute("SELECT * FROM customers WHERE id=?", (cid,)).fetchone()
    if not r:
        raise ApiError("Клиент не найден", 404)
    return jsonify(dict(r))


@app.post("/customers")
def create_customer():
    name, phone = parse(body())
    with connect(DB) as c:
        cur = c.execute("INSERT INTO customers (name, phone, registration_date) VALUES (?,?,?)",
                        (name, phone, date.today().isoformat()))
    return get_customer(cur.lastrowid), 201


@app.put("/customers/<int:cid>")
def update_customer(cid):
    get_customer(cid)
    name, phone = parse(body())
    with connect(DB) as c:
        c.execute("UPDATE customers SET name=?, phone=? WHERE id=?", (name, phone, cid))
    return get_customer(cid)


@app.delete("/customers/<int:cid>")
def delete_customer(cid):
    get_customer(cid)
    with connect(DB) as c:
        c.execute("DELETE FROM customers WHERE id=?", (cid,))
    return jsonify(ok=True)


@app.post("/customers/<int:cid>/bonus")
def change_bonus(cid):
    """Начисление (delta>0) или списание (delta<0) баллов. Баланс не может уйти в минус."""
    get_customer(cid)
    data = body()
    delta = need_num(data, "delta", "Изменение баллов", integer=True)
    if delta == 0:
        raise ApiError("Изменение баллов не может быть нулевым")
    reason = str(data.get("reason", "Корректировка")).strip()[:100] or "Корректировка"
    with connect(DB) as c:
        cur = c.execute("UPDATE customers SET bonus_points = bonus_points + ? WHERE id=? AND bonus_points + ? >= 0",
                        (delta, cid, delta))
        if cur.rowcount == 0:
            raise ApiError("Недостаточно бонусных баллов", 409)
        c.execute("INSERT INTO bonus_log (customer_id, delta, reason, order_id) VALUES (?,?,?,?)",
                  (cid, delta, reason, data.get("order_id")))
    return get_customer(cid)


@app.get("/customers/<int:cid>/bonus-log")
def bonus_log(cid):
    get_customer(cid)
    with connect(DB) as c:
        return jsonify(rows(c.execute("SELECT * FROM bonus_log WHERE customer_id=? ORDER BY id DESC LIMIT 50", (cid,))))


init()
if __name__ == "__main__":
    app.run(host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", 8002)), threaded=True)
