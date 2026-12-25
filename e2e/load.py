"""Небольшой нагрузочный тест. Создаёт временные учётные записи в отдельном локальном API."""

import argparse
import math
import os
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from statistics import median
from urllib.parse import urlparse
from uuid import uuid4

import httpx

from .test_api import wait_for_result


def upload_sample(url, rows):
    # Для каждого участника отдельная организация с одинаковой синтетической выпиской.
    client = httpx.Client(base_url=url, timeout=60)
    key = uuid4().hex[:12]
    credentials = {"email": f"load-{key}@example.org", "password": uuid4().hex}
    client.post("/users/create", json={
        "name": "Тест", "second_name": "Нагрузочный", **credentials,
    }).raise_for_status()
    tokens = client.post("/auth/login", json=credentials).raise_for_status().json()
    client.headers["Authorization"] = "Bearer " + tokens["access_token"]
    org = client.post("/organizations/create", json={
        "slug": f"load-{key}", "name": "Тест нагрузки",
    }).raise_for_status().json()
    base = f"/organizations/{org['id']}/datasets"
    path = Path(__file__).resolve().parents[1] / "frontend/public/finsight-example.csv"
    header, *body = path.read_bytes().splitlines()
    csv = b"\n".join([header] + [body[i % len(body)] for i in range(rows)])
    start = time.perf_counter()
    dataset = client.post(base + "/upload", data={"name": "Нагрузка"},
                          files={"file": ("sample.csv", csv, "text/csv")}).raise_for_status().json()
    upload_seconds = time.perf_counter() - start
    item = base + f"/{dataset['id']}"
    assert wait_for_result(client, item)["imported_rows"] == rows
    import_seconds = time.perf_counter() - start
    first = client.get(item + "/transactions?page_size=1").raise_for_status().json()["items"][0]
    paths = [
        base + "/list/", item, item + "/transactions?page_size=25&sort=amount_desc",
        item + "/analytics", item + f"/transactions/{first['id']}",
    ]
    return client, paths, upload_seconds, import_seconds, tokens["refresh_token"]


def read_pages(account, rounds):
    client, paths, *_ = account
    durations = []
    errors = 0
    for _ in range(rounds):
        for path in paths:
            start = time.perf_counter()
            try:
                client.get(path).raise_for_status()
            except httpx.HTTPError:
                errors += 1
            durations.append(time.perf_counter() - start)
    return durations, errors


def main():
    parser = argparse.ArgumentParser(description="Проверка локального FastAPI на синтетических операциях")
    parser.add_argument("--clients", type=int, default=4, choices=range(1, 17))
    parser.add_argument("--rounds", type=int, default=10)
    parser.add_argument("--rows", type=int, default=1000)
    args = parser.parse_args()
    url = os.getenv("FINSIGHT_E2E_URL", "")
    # Внутри изолированного Compose порт web доступен по имени сервиса.
    compose = url == "http://web/api" and os.getenv("FINSIGHT_TEST_DB") == "finsight_docker"
    if not compose and (urlparse(url).hostname not in ("127.0.0.1", "localhost") or urlparse(url).port == 8000):
        parser.error("Нужен отдельный локальный FINSIGHT_E2E_URL. Рабочий порт 8000 не используется.")
    if not (1 <= args.rounds <= 100 and 1 <= args.rows <= 100000):
        parser.error("Укажите 1–100 повторов и 1–100000 строк.")
    with ThreadPoolExecutor(args.clients) as pool:
        accounts = list(pool.map(lambda _: upload_sample(url, args.rows), range(args.clients)))
        start = time.perf_counter()
        try:
            stats = list(pool.map(lambda account: read_pages(account, args.rounds), accounts))
            seconds = time.perf_counter() - start
        finally:
            for client, _, _, _, refresh in accounts:
                client.post("/auth/logout", json={"refresh_token": refresh})
                client.close()

    errors = sum(count for _, count in stats)
    timings = sorted(dt * 1000 for times, _ in stats for dt in times)
    count = len(timings)
    print(f"users={args.clients}, rows/user={args.rows}, rounds={args.rounds}")
    print(f"upload p50={median(a[2] for a in accounts):.3f}s, ready p50={median(a[3] for a in accounts):.3f}s")
    print(f"requests={count}, duration={seconds:.2f}s, RPS={count / seconds:.2f}, errors={errors} ({errors / count:.1%})")
    print(f"p50={median(timings):.1f}ms, p95={timings[math.ceil(0.95 * count) - 1]:.1f}ms")
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
