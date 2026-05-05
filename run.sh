#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT_DIR"

PID_DIR="$ROOT_DIR/.run"
PID_FILE="$PID_DIR/gqa_app.pid"
LOG_FILE="$PID_DIR/gqa_app.log"
mkdir -p "$PID_DIR"

HOST="${GQA_HOST:-0.0.0.0}"
PORT="${GQA_PORT:-5000}"
DEVICE="${GQA_DEVICE:-cpu}"
SPLIT="${GQA_SPLIT:-all}"
TOP_K="${GQA_TOP_K:-10}"
DATASET="${GQA_DATASET:-datagov}"

if [ -f "$PID_FILE" ]; then
  OLD_PID="$(cat "$PID_FILE")"
  if kill -0 "$OLD_PID" 2>/dev/null; then
    echo "GQA app is already running (PID: $OLD_PID)."
    echo "Open: http://127.0.0.1:$PORT"
    exit 0
  else
    rm -f "$PID_FILE"
  fi
fi

nohup env PYTHONUNBUFFERED=1 ./.venv/bin/python app.py   --host "$HOST"   --port "$PORT"   --device "$DEVICE"   --split "$SPLIT"   --top-k "$TOP_K"   --dataset "$DATASET"   > "$LOG_FILE" 2>&1 < /dev/null &

NEW_PID=$!
echo "$NEW_PID" > "$PID_FILE"

sleep 2
if kill -0 "$NEW_PID" 2>/dev/null; then
  echo "Starting GQA app..."
  echo "PID: $NEW_PID"
  echo "Log: $LOG_FILE"
  echo "URL: http://127.0.0.1:$PORT"
else
  echo "GQA app failed to stay running. Check log: $LOG_FILE"
  rm -f "$PID_FILE"
  exit 1
fi
