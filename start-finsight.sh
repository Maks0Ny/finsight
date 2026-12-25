#!/usr/bin/env bash
# Независимая установка из Git на Linux. Секреты и база остаются на этом ПК.
set -euo pipefail
cd -- "$(dirname -- "$0")"
umask 077
compose=(docker compose -p finsight-demo --env-file .env.docker -f compose.yaml -f compose.full.yaml)

if [[ ${1:-} == stop ]]; then
    "${compose[@]}" down
    exit 0
fi

if [[ ! -e .env.docker ]]; then
    echo "Создаю локальные настройки .env.docker"
    password=$(openssl rand -hex 16)
    secret=$(openssl rand -hex 32)
    (set -C; printf '%s\n' "DP_PASSWORD=$password" "AUTH_SECRET_KEY=$secret" \
        REDIS_PORT=6389 API_PORT=8001 WEB_PORT=5174 > .env.docker)
fi

docker info >/dev/null || { echo "Проверьте, что Docker запущен и доступен." >&2; exit 1; }
"${compose[@]}" build api web
"${compose[@]}" up -d --wait --wait-timeout 180
url="http://$("${compose[@]}" port web 80)"
curl --fail --silent --show-error --max-time 10 "$url/api/health/worker"
printf '\nFinSight готов. %s\n' "$url"
if [[ -n ${DISPLAY:-}${WAYLAND_DISPLAY:-} ]] && command -v xdg-open >/dev/null; then
    xdg-open "$url" >/dev/null 2>&1 || true
fi
