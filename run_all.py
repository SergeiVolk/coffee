"""Запуск всех микросервисов одной командой:  python run_all.py   →  http://localhost:8000"""
import os, signal, subprocess, sys, time

ROOT = os.path.dirname(os.path.abspath(__file__))
SERVICES = [("menu", 8001), ("customers", 8002), ("staff", 8003), ("orders", 8004), ("reports", 8005), ("gateway", 8000)]


def main():
    procs = []
    for name, port in SERVICES:
        env = {**os.environ, "PORT": str(port)}
        procs.append(subprocess.Popen([sys.executable, os.path.join(ROOT, "services", name, "app.py")], env=env))
        print(f"  ▸ {name:<10} http://127.0.0.1:{port}")
    print("\n☕ Кофейня запущена: http://localhost:8000   (Ctrl+C — остановить)\n")
    try:
        while all(p.poll() is None for p in procs):
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        for p in procs:
            p.send_signal(signal.SIGTERM)


if __name__ == "__main__":
    main()
