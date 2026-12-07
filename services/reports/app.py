"""report-service (порт 8005): аналитика. Только читает данные других сервисов по HTTP (CQRS-подход)."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from collections import defaultdict
from flask import jsonify, request
from common import URLS, ApiError, call, make_app

app = make_app("report-service")


def fetch(service, path):
    st, data = call(URLS[service], path, timeout=10)
    if st != 200:
        raise ApiError(f"Не удалось получить данные: {service}", 502)
    return data


def period_orders():
    q = []
    if request.args.get("from"):
        q.append("from=" + request.args["from"])
    if request.args.get("to"):
        q.append("to=" + request.args["to"])
    q.append("full=1&limit=5000")
    return [o for o in fetch("orders", "/orders?" + "&".join(q)) if o["status"] == "completed"]


def top(d, n=None):
    items = sorted(d.items(), key=lambda kv: -kv[1]["revenue"])
    return items[:n] if n else items


@app.get("/reports/summary")
def summary():
    orders = period_orders()
    revenue = sum(o["paid_amount"] for o in orders)
    items_sold = sum(i["quantity"] for o in orders for i in o["items"])
    by_day, by_hour = defaultdict(lambda: {"revenue": 0, "orders": 0}), defaultdict(int)
    by_cat = defaultdict(lambda: {"revenue": 0, "qty": 0})
    by_item = defaultdict(lambda: {"revenue": 0, "qty": 0})
    by_emp = defaultdict(lambda: {"revenue": 0, "orders": 0})
    by_cust = defaultdict(lambda: {"revenue": 0, "orders": 0})
    by_pay = defaultdict(lambda: {"revenue": 0, "orders": 0})
    for o in orders:
        day, hour = o["order_datetime"][:10], int(o["order_datetime"][11:13])
        by_day[day]["revenue"] += o["paid_amount"]; by_day[day]["orders"] += 1
        by_hour[hour] += 1
        by_emp[o["employee_name"]]["revenue"] += o["paid_amount"]; by_emp[o["employee_name"]]["orders"] += 1
        by_pay[o["payment_method"]]["revenue"] += o["paid_amount"]; by_pay[o["payment_method"]]["orders"] += 1
        if o["customer_name"]:
            by_cust[o["customer_name"]]["revenue"] += o["paid_amount"]; by_cust[o["customer_name"]]["orders"] += 1
        for i in o["items"]:
            s = i["quantity"] * i["unit_price"]
            by_cat[i["category"]]["revenue"] += s; by_cat[i["category"]]["qty"] += i["quantity"]
            by_item[i["item_name"]]["revenue"] += s; by_item[i["item_name"]]["qty"] += i["quantity"]
    cust_orders = sum(1 for o in orders if o["customer_id"])
    return jsonify(
        kpi={"revenue": round(revenue, 2), "orders": len(orders), "avg_check": round(revenue / len(orders), 2) if orders else 0,
             "items_sold": items_sold, "bonus_discount": sum(o["bonus_spent"] for o in orders),
             "loyalty_share": round(100 * cust_orders / len(orders), 1) if orders else 0},
        by_day=[{"day": d, **v} for d, v in sorted(by_day.items())],
        by_hour=[{"hour": h, "orders": by_hour.get(h, 0)} for h in range(7, 22)],
        by_category=[{"name": k, **v} for k, v in top(by_cat)],
        top_items=[{"name": k, **v} for k, v in sorted(by_item.items(), key=lambda kv: -kv[1]["qty"])[:10]],
        by_employee=[{"name": k, **v} for k, v in top(by_emp)],
        top_customers=[{"name": k, **v} for k, v in top(by_cust, 10)],
        by_payment=[{"name": k, **v} for k, v in top(by_pay)])


@app.get("/reports/labor")
def labor():
    """Рабочее время и ФОТ по сменам + выручка на сотрудника."""
    q = []
    for k in ("from", "to"):
        if request.args.get(k):
            q.append(f"{k}={request.args[k]}")
    shifts = fetch("staff", "/shifts" + ("?" + "&".join(q) if q else ""))
    acc = defaultdict(lambda: {"hours": 0.0, "cost": 0.0, "shifts": 0})
    for s in shifts:
        h = (int(s["end_time"][:2]) * 60 + int(s["end_time"][3:]) - int(s["start_time"][:2]) * 60 - int(s["start_time"][3:])) / 60
        a = acc[s["employee_name"]]
        a["hours"] += h; a["cost"] += h * s["hourly_rate"]; a["shifts"] += 1
    out = [{"name": k, "hours": round(v["hours"], 1), "cost": round(v["cost"], 2), "shifts": v["shifts"]} for k, v in acc.items()]
    return jsonify(sorted(out, key=lambda r: -r["hours"]))


@app.get("/reports/inactive-customers")
def inactive_customers():
    """Клиенты без заказов (или давно не заходившие) — для рассылок и акций."""
    customers = fetch("customers", "/customers")
    last = {}
    for o in fetch("orders", "/orders?full=0&limit=5000"):
        if o["customer_id"] and o["status"] == "completed":
            last.setdefault(o["customer_id"], o["order_datetime"][:10])
    return jsonify(sorted(({"id": c["id"], "name": c["name"], "phone": c["phone"], "bonus_points": c["bonus_points"],
                            "last_order": last.get(c["id"])} for c in customers), key=lambda r: (r["last_order"] or "")))


if __name__ == "__main__":
    app.run(host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", 8005)), threaded=True)
