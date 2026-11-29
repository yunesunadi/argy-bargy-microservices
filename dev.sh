#!/usr/bin/env bash
# Run all five services locally (each with --reload, using its own venv and .env).
# Usage: ./dev.sh   (from the project root).

cd "$(dirname "$0")" || exit 1

trap 'kill 0' EXIT

run() {
  local service="$1" port="$2"
  if [ ! -f "$service/venv/bin/activate" ]; then
    echo "[$service] no venv found at $service/venv — skipping" >&2
    return
  fi
  (
    cd "$service" &&
      source venv/bin/activate &&
      uvicorn app.main:app --reload --port "$port" 2>&1 | sed -u "s/^/[$service] /"
  ) &
}

run question-service 8000
run user-service 8001
run answer-service 8002
run interaction-service 8003
run frontend 8080

wait
