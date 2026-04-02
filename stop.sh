#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT_DIR"

PID_FILE="$ROOT_DIR/.run/gqa_app.pid"

if [ ! -f "$PID_FILE" ]; then
  echo "No PID file found. The app may already be stopped."
  exit 0
fi

PID="$(cat "$PID_FILE")"

if kill -0 "$PID" 2>/dev/null; then
  kill "$PID"
  echo "Stopped GQA app (PID: $PID)."
else
  echo "Process $PID is not running. Cleaning up stale PID file."
fi

rm -f "$PID_FILE"
