"""api-gateway (порт 8000): единая точка входа. Раздаёт сайт и проксирует /api/<сервис>/... на микросервисы."""
import os, sys, urllib.error, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from flask import Response, jsonify, request, send_from_directory
from common import URLS, call, make_app

app = make_app("api-gateway")
FRONT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "frontend"))
ROUTES = {"menu": "menu", "customers": "customers", "employees": "staff", "shifts": "staff", "orders": "orders", "reports": "reports"}


@app.get("/api/health")
def all_health():
    res = {}
    for name, url in URLS.items():
        try:
            st, _ = call(url, "/health", timeout=1.5)
            res[name] = st == 200
        except Exception:
            res[name] = False
    return jsonify(res)


@app.route("/api/<path:path>", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
def proxy(path):
    head = path.split("/")[0]
    if head not in ROUTES:
        return jsonify(error="Неизвестный маршрут"), 404
    url = URLS[ROUTES[head]] + "/" + path + ("?" + request.query_string.decode() if request.query_string else "")
    req = urllib.request.Request(url, data=request.get_data() or None, method=request.method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return Response(r.read(), r.status, content_type="application/json")
    except urllib.error.HTTPError as e:
        return Response(e.read(), e.code, content_type="application/json")
    except Exception:
        return jsonify(error=f"Сервис «{ROUTES[head]}» недоступен"), 503


@app.get("/")
def index():
    return send_from_directory(FRONT, "index.html")


@app.get("/<path:name>")
def static_files(name):
    return send_from_directory(FRONT, name)


if __name__ == "__main__":
    app.run(host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", 8000)), threaded=True)
