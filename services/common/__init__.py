"""Мини-библиотека, общая для всех микросервисов (БД, ошибки, HTTP-клиент)."""
import json
import os
import sqlite3
import urllib.error
import urllib.request

from flask import Flask, jsonify, request

DATA_DIR = os.environ.get("DATA_DIR", os.path.join(os.path.dirname(__file__), "..", "..", "data"))


class ApiError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.message, self.status = message, status


def make_app(name):
    app = Flask(name)
    app.json.ensure_ascii = False

    @app.errorhandler(ApiError)
    def _api_error(e):
        return jsonify(error=e.message), e.status

    @app.errorhandler(404)
    def _nf(_):
        return jsonify(error="Не найдено"), 404

    @app.errorhandler(405)
    def _na(_):
        return jsonify(error="Метод не поддерживается"), 405

    @app.errorhandler(sqlite3.IntegrityError)
    def _integrity(e):
        msg = str(e)
        if "UNIQUE" in msg:
            return jsonify(error="Такая запись уже существует (нарушена уникальность)"), 409
        if "FOREIGN KEY" in msg:
            return jsonify(error="Запись связана с другими данными"), 409
        return jsonify(error="Данные не прошли проверку: " + msg), 400

    @app.get("/health")
    def _health():
        return jsonify(status="ok", service=name)

    return app


def connect(db_name):
    os.makedirs(DATA_DIR, exist_ok=True)
    conn = sqlite3.connect(os.path.join(DATA_DIR, db_name))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def rows(cur):
    return [dict(r) for r in cur.fetchall()]


def body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ApiError("Ожидается JSON-объект в теле запроса")
    return data


def need_str(data, key, label, max_len=100):
    v = str(data.get(key, "")).strip()
    if not v:
        raise ApiError(f"Поле «{label}» обязательно")
    if len(v) > max_len:
        raise ApiError(f"Поле «{label}» слишком длинное (макс. {max_len})")
    return v


def need_num(data, key, label, minimum=None, integer=False, allow_zero=True):
    try:
        v = int(data[key]) if integer else float(data[key])
    except (KeyError, TypeError, ValueError):
        raise ApiError(f"Поле «{label}» должно быть числом")
    if minimum is not None and (v < minimum or (not allow_zero and v == minimum)):
        raise ApiError(f"Поле «{label}» должно быть {'больше' if not allow_zero else 'не меньше'} {minimum}")
    return v


def call(base_url, path, method="GET", payload=None, timeout=5):
    """Синхронный вызов другого микросервиса. Возвращает (status, json)."""
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(base_url + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"null")
        except Exception:
            return e.code, {"error": "Ошибка сервиса"}
    except Exception:
        raise ApiError("Сервис временно недоступен: " + base_url, 503)


URLS = {
    "menu": os.environ.get("MENU_URL", "http://127.0.0.1:8001"),
    "customers": os.environ.get("CUSTOMERS_URL", "http://127.0.0.1:8002"),
    "staff": os.environ.get("STAFF_URL", "http://127.0.0.1:8003"),
    "orders": os.environ.get("ORDERS_URL", "http://127.0.0.1:8004"),
    "reports": os.environ.get("REPORTS_URL", "http://127.0.0.1:8005"),
}
