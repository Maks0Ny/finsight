"""Локальная разработка в Windows. Запуск из корня через start-finsight.bat."""

import argparse
import json
import msvcrt
import socket
import subprocess
import sys
import time
import webbrowser
from pathlib import Path
from urllib.request import ProxyHandler, build_opener

from backend.app.core.config import ROOT, settings
from backend.app.processing.queue import HEARTBEAT, redis, worker_status

HOST = "127.0.0.1"
API = f"http://{HOST}:8000"
WEB = f"http://{HOST}:5174"
http = build_opener(ProxyHandler({}))


def listening(host, port):
    try:
        with socket.create_connection((host, port), timeout=1):
            return True
    except OSError:
        return False


def read(url):
    try:
        with http.open(url, timeout=2) as response:
            return response.read()
    except OSError:
        return b""


def status(base):
    try:
        result = json.loads(read(base + "/health/worker"))
        return result if isinstance(result, dict) and "worker" in result else {}
    except ValueError:
        return {}


def wait_for(name, ready, process=None, timeout=45):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if process is not None and process.poll() is not None:
            raise RuntimeError(f"{name} завершился с кодом {process.returncode}.")
        if ready():
            return
        time.sleep(0.5)
    raise RuntimeError(f"{name} не ответил за {timeout} с.")


def infrastructure():
    if settings.worker_enabled and not worker_status()["redis"]:
        print("Запускаю Docker Desktop и Redis…")
        if subprocess.run(["docker", "info"], capture_output=True, timeout=15).returncode:
            subprocess.run(["docker", "desktop", "start", "--timeout", "120"], check=True)
        subprocess.run(["docker", "compose", "up", "-d", "--wait", "redis"], check=True)
        if not worker_status()["redis"]:
            raise RuntimeError("Redis недоступен. Проверьте REDIS_URL и REDIS_PORT в .env.")

    if settings.dp_host in ("localhost", HOST, "::1") and not listening(settings.dp_host, settings.dp_port):
        print("Запускаю службу PostgreSQL…")
        subprocess.run([
            "powershell.exe", "-NoProfile", "-Command",
            "$ErrorActionPreference='Stop'; $pg=@(Get-Service -Name 'postgresql*'); "
            "if ($pg.Count -ne 1) { throw 'Start the correct PostgreSQL service manually.' }; "
            "Start-Service -InputObject $pg[0]",
        ], check=True)
        wait_for("PostgreSQL", lambda: listening(settings.dp_host, settings.dp_port))


def worker_alive():
    # После остановки воркера его ключ ещё живёт до 30 с. Ждём обновления TTL.
    ttl = redis.pttl(HEARTBEAT)
    if ttl <= 0:
        return False
    print("Проверяю работающий воркер…")
    for _ in range(20):
        time.sleep(0.5)
        current = redis.pttl(HEARTBEAT)
        if current > ttl:
            return True
        if current <= 0:
            return False
        ttl = current
    return False


def start(children):
    def launch(name, args, cwd=ROOT):
        print(f"Запускаю {name}…")
        children[name] = subprocess.Popen(args, cwd=cwd)
        return children[name]

    api_running = listening(HOST, 8000)
    web_running = listening(HOST, 5174)
    if api_running and not status(API):
        raise RuntimeError("Порт 8000 занят. Проверьте, какой сервер запущен.")
    if web_running:
        page = read(WEB)
        if b"<title>FinSight</title>" not in page or b"/@vite/client" not in page:
            raise RuntimeError("Порт 5174 занят другим сайтом или демоверсией Docker.")

    infrastructure()
    if not api_running:
        print("Проверяю миграции PostgreSQL…")
        subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], check=True)
        api = launch("API", [sys.executable, "-m", "uvicorn", "backend.app.main:app",
                             "--host", HOST, "--port", "8000", "--no-access-log"])
        wait_for("API", lambda: status(API), api)

    if status(API).get("enabled") != settings.worker_enabled:
        raise RuntimeError("У API другие настройки. Перезапустите его после изменения .env.")
    if settings.worker_enabled and not worker_alive():
        worker = launch("воркер", [sys.executable, "-m", "backend.app.worker"])
        wait_for("Воркер", lambda: status(API).get("worker"), worker)

    if not web_running:
        launch("Vite", ["node", "node_modules/vite/bin/vite.js", "--host", HOST,
                        "--port", "5174", "--strictPort"], ROOT / "frontend")

    def ready():
        info = status(WEB + "/api")
        return info and (not info["enabled"] or (info["redis"] and info["worker"]))

    wait_for("FinSight", ready, children.get("Vite"))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    children = {}
    try:
        # Одновременные клики не должны запустить второй комплект процессов.
        with (Path(sys.prefix) / "finsight-start.lock").open("a+b") as lock:
            try:
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError:
                print("FinSight уже запускается.")
                return
            start(children)
        print(f"FinSight готов. {WEB}")
        if not args.no_browser:
            webbrowser.open(WEB)
        if children:
            print("Оставьте окно открытым. Для остановки нажмите Ctrl+C.")
            while True:
                time.sleep(1)
                for name, process in children.items():
                    if process.poll() is not None:
                        raise RuntimeError(f"{name} завершился. Смотрите сообщения выше.")
    except KeyboardInterrupt:
        print("\nОстанавливаю запущенные здесь процессы…")
    except (OSError, RuntimeError, subprocess.SubprocessError) as error:
        sys.exit(f"FinSight — {error}")
    finally:
        for process in reversed(children.values()):
            if process.poll() is None:
                process.terminate()
            process.wait()


if __name__ == "__main__":
    main()
