"""staff-service (порт 8003): сотрудники и график смен."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from datetime import date, datetime
from flask import jsonify, request
from common import ApiError, body, connect, make_app, need_num, need_str, rows

app = make_app("staff-service")
DB = "staff.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS employees (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    first_name  TEXT NOT NULL,
    last_name   TEXT NOT NULL,
    position    TEXT NOT NULL,
    hire_date   TEXT NOT NULL,
    hourly_rate REAL NOT NULL CHECK (hourly_rate > 0),
    active      INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0,1))
);
CREATE TABLE IF NOT EXISTS shifts (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    employee_id INTEGER NOT NULL REFERENCES employees(id) ON DELETE CASCADE,
    shift_date  TEXT NOT NULL,
    start_time  TEXT NOT NULL,
    end_time    TEXT NOT NULL,
    UNIQUE (employee_id, shift_date, start_time)
);
"""
SEED = [
    ("Анна", "Иванова", "Бариста", "2022-03-15", 300),
    ("Дмитрий", "Петров", "Бариста", "2021-11-01", 300),
    ("Елена", "Сидорова", "Старший бариста", "2020-06-20", 400),
    ("Михаил", "Козлов", "Кассир", "2023-01-10", 300),
    ("Ольга", "Новикова", "Менеджер смены", "2019-09-05", 350),
    ("Сергей", "Морозов", "Бариста", "2023-07-22", 300),
    ("Татьяна", "Волкова", "Пекарь", "2022-12-01", 400),
    ("Игорь", "Лебедев", "Бариста", "2024-02-14", 300),
    ("Мария", "Соколова", "Администратор", "2018-04-18", 300),
    ("Артём", "Фёдоров", "Стажёр-бариста", "2024-09-01", 250),
]


def init():
    with connect(DB) as c:
        c.executescript(SCHEMA)
        if c.execute("SELECT COUNT(*) FROM employees").fetchone()[0] == 0:
            c.executemany("INSERT INTO employees (first_name,last_name,position,hire_date,hourly_rate) VALUES (?,?,?,?,?)", SEED)
        if c.execute("SELECT COUNT(*) FROM shifts").fetchone()[0] == 0:
            # демо-график на текущую неделю: две смены в день (утро/вечер), сотрудники по кругу
            from datetime import timedelta
            monday = date.today() - timedelta(days=date.today().weekday())
            crew = [1, 2, 3, 4, 5, 6, 7, 8]
            for d in range(7):
                day = (monday + timedelta(days=d)).isoformat()
                for n, (a, b) in enumerate((("08:00", "15:00"), ("14:00", "21:00"))):
                    for k in range(2):
                        c.execute("INSERT OR IGNORE INTO shifts (employee_id, shift_date, start_time, end_time) VALUES (?,?,?,?)",
                                  (crew[(d * 2 + n * 4 + k) % len(crew)], day, a, b))


def parse(data):
    hd = str(data.get("hire_date") or date.today().isoformat())
    try:
        d = datetime.strptime(hd, "%Y-%m-%d").date()
    except ValueError:
        raise ApiError("Дата найма должна быть в формате ГГГГ-ММ-ДД")
    if d > date.today():
        raise ApiError("Дата найма не может быть в будущем")
    return (need_str(data, "first_name", "Имя", 50), need_str(data, "last_name", "Фамилия", 50),
            need_str(data, "position", "Должность", 80), hd, need_num(data, "hourly_rate", "Ставка", 0, allow_zero=False),
            1 if data.get("active", True) else 0)


@app.get("/employees")
def list_employees():
    sql, args = "SELECT * FROM employees WHERE 1=1", []
    if request.args.get("active") in ("0", "1"):
        sql += " AND active=?"; args.append(int(request.args["active"]))
    if request.args.get("q"):
        sql += " AND (first_name LIKE ? OR last_name LIKE ? OR position LIKE ?)"; args += [f"%{request.args['q']}%"] * 3
    with connect(DB) as c:
        return jsonify(rows(c.execute(sql + " ORDER BY last_name, first_name", args)))


@app.get("/employees/<int:eid>")
def get_employee(eid):
    with connect(DB) as c:
        r = c.execute("SELECT * FROM employees WHERE id=?", (eid,)).fetchone()
    if not r:
        raise ApiError("Сотрудник не найден", 404)
    return jsonify(dict(r))


@app.post("/employees")
def create_employee():
    v = parse(body())
    with connect(DB) as c:
        cur = c.execute("INSERT INTO employees (first_name,last_name,position,hire_date,hourly_rate,active) VALUES (?,?,?,?,?,?)", v)
    return get_employee(cur.lastrowid), 201


@app.put("/employees/<int:eid>")
def update_employee(eid):
    get_employee(eid)
    v = parse(body())
    with connect(DB) as c:
        c.execute("UPDATE employees SET first_name=?,last_name=?,position=?,hire_date=?,hourly_rate=?,active=? WHERE id=?", (*v, eid))
    return get_employee(eid)


@app.delete("/employees/<int:eid>")
def delete_employee(eid):
    get_employee(eid)
    with connect(DB) as c:
        c.execute("DELETE FROM employees WHERE id=?", (eid,))
    return jsonify(ok=True)


# ---- смены ----
@app.get("/shifts")
def list_shifts():
    sql = ("SELECT s.*, e.first_name || ' ' || e.last_name AS employee_name, e.position, e.hourly_rate "
           "FROM shifts s JOIN employees e ON e.id = s.employee_id WHERE 1=1")
    args = []
    if request.args.get("from"):
        sql += " AND s.shift_date >= ?"; args.append(request.args["from"])
    if request.args.get("to"):
        sql += " AND s.shift_date <= ?"; args.append(request.args["to"])
    if request.args.get("employee_id"):
        sql += " AND s.employee_id = ?"; args.append(request.args["employee_id"])
    with connect(DB) as c:
        return jsonify(rows(c.execute(sql + " ORDER BY s.shift_date, s.start_time", args)))


@app.post("/shifts")
def create_shift():
    data = body()
    eid = need_num(data, "employee_id", "Сотрудник", integer=True)
    emp = get_employee(eid).get_json()
    if not emp["active"]:
        raise ApiError("Сотрудник не работает в кофейне", 409)
    try:
        d = datetime.strptime(str(data.get("shift_date")), "%Y-%m-%d")
        s = datetime.strptime(str(data.get("start_time")), "%H:%M")
        e = datetime.strptime(str(data.get("end_time")), "%H:%M")
    except ValueError:
        raise ApiError("Проверьте дату (ГГГГ-ММ-ДД) и время (ЧЧ:ММ)")
    if e <= s:
        raise ApiError("Время окончания смены должно быть позже начала")
    with connect(DB) as c:
        clash = c.execute("SELECT 1 FROM shifts WHERE employee_id=? AND shift_date=? AND start_time < ? AND end_time > ?",
                          (eid, data["shift_date"], data["end_time"], data["start_time"])).fetchone()
        if clash:
            raise ApiError("У сотрудника уже есть пересекающаяся смена", 409)
        cur = c.execute("INSERT INTO shifts (employee_id, shift_date, start_time, end_time) VALUES (?,?,?,?)",
                        (eid, data["shift_date"], data["start_time"], data["end_time"]))
    return jsonify(id=cur.lastrowid), 201


@app.delete("/shifts/<int:sid>")
def delete_shift(sid):
    with connect(DB) as c:
        cur = c.execute("DELETE FROM shifts WHERE id=?", (sid,))
    if cur.rowcount == 0:
        raise ApiError("Смена не найдена", 404)
    return jsonify(ok=True)


init()
if __name__ == "__main__":
    app.run(host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", 8003)), threaded=True)
