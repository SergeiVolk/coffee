"""Сквозной тест: поднимает все сервисы на чистой временной БД и проходит основные сценарии.
Запуск:  python tests/test_e2e.py
"""
import json, os, signal, subprocess, sys, tempfile, time, urllib.error, urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BASE = "http://127.0.0.1:8000/api"


def req(method, path, payload=None):
    r = urllib.request.Request(BASE + path, method=method, data=json.dumps(payload).encode() if payload is not None else None,
                               headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(r, timeout=15) as resp:
            return resp.status, json.load(resp)
    except urllib.error.HTTPError as e:
        return e.code, json.load(e)


def check(name, cond):
    print(("  ✔ " if cond else "  ✘ ") + name)
    if not cond:
        raise SystemExit(f"FAILED: {name}")


def main():
    data_dir = tempfile.mkdtemp()
    env = {**os.environ, "DATA_DIR": data_dir}
    procs = []
    for name, port in [("menu", 8001), ("customers", 8002), ("staff", 8003), ("orders", 8004), ("reports", 8005), ("gateway", 8000)]:
        procs.append(subprocess.Popen([sys.executable, f"{ROOT}/services/{name}/app.py"], env={**env, "PORT": str(port)},
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
    try:
        for _ in range(40):
            try:
                if all(req("GET", "/health")[1].values()):
                    break
            except Exception:
                pass
            time.sleep(0.25)
        print("Здоровье сервисов"); check("все 5 сервисов отвечают", all(req("GET", "/health")[1].values()))

        print("Меню")
        s, m = req("GET", "/menu"); check("12 позиций в меню", s == 200 and len(m) == 12)
        s, _ = req("POST", "/menu", {"item_name": "Тест", "category": "Напитки", "price": -5}); check("отрицательная цена отклонена", s == 400)
        s, _ = req("POST", "/menu", {"item_name": "Эспрессо", "category": "Напитки", "price": 100}); check("дубль названия → 409", s == 409)
        s, new = req("POST", "/menu", {"item_name": "Флэт уайт", "category": "Напитки", "price": 210}); check("создание позиции", s == 201)
        s, _ = req("PATCH", f"/menu/{new['id']}/availability", {"available": False}); check("стоп-лист", s == 200)

        print("Заказы")
        s, o = req("POST", "/orders", {"employee_id": 1, "items": [{"menu_item_id": new["id"], "quantity": 1}]}); check("позиция из стоп-листа нельзя заказать", s == 409)
        s, o = req("POST", "/orders", {"employee_id": 1, "items": []}); check("пустой заказ отклонён", s == 400)
        s, c0 = req("GET", "/customers/1"); before = c0["bonus_points"]
        s, o = req("POST", "/orders", {"employee_id": 1, "customer_id": 1, "payment_method": "card", "bonus_spent": 50,
                                       "items": [{"menu_item_id": 2, "quantity": 2}, {"menu_item_id": 8, "quantity": 1}]})
        check("заказ создан, сумма = 2×180+140 = 500", s == 201 and o["total_amount"] == 500 and o["paid_amount"] == 450)
        s, c1 = req("GET", "/customers/1"); check("50 баллов списано", c1["bonus_points"] == before - 50)
        s, _ = req("POST", "/orders", {"employee_id": 1, "customer_id": 1, "bonus_spent": 9999, "items": [{"menu_item_id": 1, "quantity": 1}]}); check("лимит баллов соблюдается", s == 409)
        s, _ = req("PATCH", f"/orders/{o['id']}/status", {"status": "completed"}); check("нельзя перескочить new → completed", s == 409)
        for st in ("preparing", "ready", "completed"):
            s, o2 = req("PATCH", f"/orders/{o['id']}/status", {"status": st}); check(f"статус → {st}", s == 200)
        check("начислено 5% от оплаченного (22 балла)", o2["bonus_earned"] == 22)
        s, c2 = req("GET", "/customers/1"); check("баланс клиента = было − 50 + 22", c2["bonus_points"] == before - 50 + 22)

        print("Отмена возвращает баллы")
        s, o3 = req("POST", "/orders", {"employee_id": 2, "customer_id": 1, "bonus_spent": 20, "items": [{"menu_item_id": 5, "quantity": 1}]})
        s, _ = req("PATCH", f"/orders/{o3['id']}/status", {"status": "cancelled"})
        s, c3 = req("GET", "/customers/1"); check("после отмены баллы вернулись", c3["bonus_points"] == c2["bonus_points"])
        s, log = req("GET", "/customers/1/bonus-log"); check("история баллов ведётся", s == 200 and len(log) >= 3)

        print("Клиенты и персонал")
        s, _ = req("POST", "/customers", {"name": "X", "phone": "123"}); check("короткий телефон отклонён", s == 400)
        s, cu = req("POST", "/customers", {"name": "Тест Тестов", "phone": "+7-911-000-00-01"}); check("клиент создан", s == 201 and cu["bonus_points"] == 0)
        s, _ = req("POST", f"/customers/{cu['id']}/bonus", {"delta": -10}); check("баланс не уходит в минус", s == 409)
        s, _ = req("POST", "/shifts", {"employee_id": 9, "shift_date": "2026-12-07", "start_time": "08:00", "end_time": "16:00"}); check("смена создана", s == 201)
        s, _ = req("POST", "/shifts", {"employee_id": 9, "shift_date": "2026-12-07", "start_time": "12:00", "end_time": "18:00"}); check("пересечение смен запрещено", s == 409)

        print("Отчёты")
        s, r = req("GET", "/reports/summary"); check("сводка считается (16 выданных заказов)", s == 200 and r["kpi"]["orders"] == 16)
        check("есть топ товаров и разбивка по часам", len(r["top_items"]) > 0 and len(r["by_hour"]) == 15)
        s, r = req("GET", "/reports/summary?from=2024-10-01&to=2024-10-01"); check("фильтр по периоду", r["kpi"]["orders"] == 4)
        s, r = req("GET", "/reports/labor"); check("отчёт по рабочему времени", s == 200 and len(r) > 0 and r[0]["hours"] > 0)
        s, r = req("GET", "/reports/inactive-customers"); check("неактивные клиенты", s == 200 and len(r) >= 10)
        print("\nВсе проверки пройдены ✔")
    finally:
        for p in procs:
            p.send_signal(signal.SIGTERM)


if __name__ == "__main__":
    main()
