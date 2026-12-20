#!/usr/bin/env bash
set -euo pipefail

ENV_FILE="${1:-.env.agent}"

if [[ ! -f "$ENV_FILE" ]]; then
  echo "Ошибка: файл '$ENV_FILE' не найден." >&2
  exit 1
fi

API_KEY="$(
  grep -E '^[[:space:]]*NVIDIA_API_KEY[[:space:]]*=' "$ENV_FILE" \
    | head -n 1 \
    | sed -E 's/^[^=]*=[[:space:]]*//' \
    | tr -d '\r' \
    | sed -E 's/^["'\''](.*)["'\'']$/\1/'
)"

if [[ -z "$API_KEY" ]]; then
  echo "Ошибка: NVIDIA_API_KEY пуст в '$ENV_FILE'." >&2
  exit 1
fi

echo "Запрашиваю список моделей с integrate.api.nvidia.com..."
RESPONSE="$(curl -sS https://integrate.api.nvidia.com/v1/models -H "Authorization: Bearer ${API_KEY}")"

if command -v jq >/dev/null 2>&1; then
  echo "$RESPONSE" | jq -r '.data[].id' | sort
else
  echo "$RESPONSE"
fi