#!/usr/bin/env bash
set -euo pipefail

ENV_FILE="${1:-.env.agent}"

if [[ ! -f "$ENV_FILE" ]]; then
  echo "Ошибка: файл '$ENV_FILE' не найден." >&2
  exit 1
fi

get_env() {
  local key="$1"
  grep -E "^[[:space:]]*${key}[[:space:]]*=" "$ENV_FILE" \
    | head -n 1 \
    | sed -E 's/^[^=]*=[[:space:]]*//' \
    | tr -d '\r' \
    | sed -E 's/^["'\''](.*)["'\'']$/\1/' || true
}

API_KEY="$(get_env NVIDIA_API_KEY)"
BASE_URL="$(get_env LLM_BASE_URL)"
LLM_MODEL="$(get_env LLM_MODEL)"
VISION_MODEL="$(get_env VISION_MODEL)"

BASE_URL="${BASE_URL:-https://integrate.api.nvidia.com/v1}"
BASE_URL="${BASE_URL%/}"

if [[ -z "$API_KEY" ]]; then
  echo "Ошибка: NVIDIA_API_KEY пуст или не найден в '$ENV_FILE'." >&2
  exit 1
fi

echo "Файл:     $ENV_FILE"
echo "Base URL: $BASE_URL"
echo "Ключ:     ${API_KEY:0:8}...${API_KEY: -4}"
echo "----------------------------------------"

test_model() {
  local label="$1"
  local model="$2"

  if [[ -z "$model" ]]; then
    echo "[$label] пропущено — модель не задана."
    return 0
  fi

  local body_file
  body_file="$(mktemp)"
  trap 'rm -f "$body_file"' RETURN

  local payload
  payload=$(cat <<EOF
{
  "model": "${model}",
  "messages": [
    {"role": "user", "content": "Reply with OK if you are working."}
  ],
  "max_tokens": 32,
  "temperature": 0
}
EOF
)

  local http_code
  http_code="$(
    curl -sS -o "$body_file" -w "%{http_code}" \
      --connect-timeout 10 \
      --max-time 35 \
      -X POST "${BASE_URL}/chat/completions" \
      -H "Authorization: Bearer ${API_KEY}" \
      -H "Content-Type: application/json" \
      -d "$payload"
  )"

  echo "[$label] model=$model | HTTP=$http_code"

  if [[ "$http_code" -ge 200 && "$http_code" -lt 300 ]]; then
    echo "[$label] СТАТУС: OK"
    if command -v jq >/dev/null 2>&1; then
      jq -r '.choices[0].message.content // .' "$body_file"
    else
      cat "$body_file"
      echo
    fi
  else
    echo "[$label] СТАТУС: ОШИБКА" >&2
    if command -v jq >/dev/null 2>&1; then
      jq . "$body_file" >&2 || cat "$body_file" >&2
    else
      cat "$body_file" >&2
    fi
    return 1
  fi
  echo "----------------------------------------"
}

EXIT_CODE=0
test_model "LLM" "$LLM_MODEL" || EXIT_CODE=1
test_model "VISION" "$VISION_MODEL" || EXIT_CODE=1

exit "$EXIT_CODE"