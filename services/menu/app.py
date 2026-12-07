"""menu-service (порт 8001): позиции меню, категории, стоп-лист."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from flask import jsonify, request
from common import ApiError, body, connect, make_app, need_num, need_str, rows

app = make_app("menu-service")
DB = "menu.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS menu (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    item_name   TEXT NOT NULL UNIQUE,
    category    TEXT NOT NULL,
    price       REAL NOT NULL CHECK (price > 0),
    description TEXT NOT NULL DEFAULT '',
    available   INTEGER NOT NULL DEFAULT 1 CHECK (available IN (0, 1))
);
"""
SEED = [
    ("Эспрессо", "Напитки", 120, "Классический, 30 мл"),
    ("Капучино", "Напитки", 180, "Эспрессо, молоко, плотная пенка"),
    ("Латте", "Напитки", 200, "Много молока, нежная пенка"),
    ("Американо", "Напитки", 150, "Эспрессо с горячей водой"),
    ("Раф кофе", "Напитки", 220, "Сливки, ванильный сахар"),
    ("Горячий шоколад", "Напитки", 190, "Густой, на молоке"),
    ("Чизкейк", "Десерты", 250, "Нью-Йорк, ягодный соус"),
    ("Круассан", "Десерты", 140, "Свежая выпечка, масло"),
    ("Маффин шоколадный", "Десерты", 160, "С шоколадной крошкой"),
    ("Печенье овсяное", "Десерты", 90, "Домашний рецепт"),
    ("Сэндвич с индейкой", "Закуски", 280, "Ржаной хлеб, индейка, овощи"),
    ("Салат Цезарь", "Закуски", 320, "Курица, пармезан, соус цезарь"),
]


def init():
    with connect(DB) as c:
        c.executescript(SCHEMA)
        if c.execute("SELECT COUNT(*) FROM menu").fetchone()[0] == 0:
            c.executemany("INSERT INTO menu (item_name, category, price, description) VALUES (?,?,?,?)", SEED)


def parse(data):
    return (need_str(data, "item_name", "Название"), need_str(data, "category", "Категория", 50),
            need_num(data, "price", "Цена", 0, allow_zero=False), str(data.get("description", "")).strip()[:200],
            1 if data.get("available", True) else 0)


@app.get("/menu")
def list_menu():
    sql, args = "SELECT * FROM menu WHERE 1=1", []
    if request.args.get("category"):
        sql += " AND category = ?"; args.append(request.args["category"])
    if request.args.get("q"):
        sql += " AND item_name LIKE ?"; args.append(f"%{request.args['q']}%")
    if request.args.get("available") in ("0", "1"):
        sql += " AND available = ?"; args.append(int(request.args["available"]))
    with connect(DB) as c:
        return jsonify(rows(c.execute(sql + " ORDER BY CASE category WHEN 'Напитки' THEN 0 WHEN 'Десерты' THEN 1 WHEN 'Закуски' THEN 2 ELSE 3 END, category, item_name", args)))


@app.get("/menu/categories")
def categories():
    with connect(DB) as c:
        return jsonify([r[0] for r in c.execute("SELECT DISTINCT category FROM menu ORDER BY CASE category WHEN 'Напитки' THEN 0 WHEN 'Десерты' THEN 1 WHEN 'Закуски' THEN 2 ELSE 3 END, category")])


@app.get("/menu/<int:item_id>")
def get_item(item_id):
    with connect(DB) as c:
        r = c.execute("SELECT * FROM menu WHERE id=?", (item_id,)).fetchone()
    if not r:
        raise ApiError("Позиция меню не найдена", 404)
    return jsonify(dict(r))


@app.post("/menu")
def create_item():
    v = parse(body())
    with connect(DB) as c:
        cur = c.execute("INSERT INTO menu (item_name, category, price, description, available) VALUES (?,?,?,?,?)", v)
    return get_item(cur.lastrowid), 201


@app.put("/menu/<int:item_id>")
def update_item(item_id):
    get_item(item_id)
    v = parse(body())
    with connect(DB) as c:
        c.execute("UPDATE menu SET item_name=?, category=?, price=?, description=?, available=? WHERE id=?", (*v, item_id))
    return get_item(item_id)


@app.patch("/menu/<int:item_id>/availability")
def set_availability(item_id):
    get_item(item_id)
    with connect(DB) as c:
        c.execute("UPDATE menu SET available=? WHERE id=?", (1 if body().get("available") else 0, item_id))
    return get_item(item_id)


@app.delete("/menu/<int:item_id>")
def delete_item(item_id):
    get_item(item_id)
    with connect(DB) as c:
        c.execute("DELETE FROM menu WHERE id=?", (item_id,))
    return jsonify(ok=True)


init()
if __name__ == "__main__":
    app.run(host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", 8001)), threaded=True)
