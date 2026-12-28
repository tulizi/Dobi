#!/usr/bin/env bash
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PORT="${1:-8815}"
HOST="${2:-127.0.0.1}"
LOG_FILE="$DIR/server.log"
PID_FILE="$DIR/server.pid"

# 1. Check if port is occupied and clean up existing processes
PIDS="$(lsof -tiTCP:"$PORT" -sTCP:LISTEN 2>/dev/null || true)"
if [ -n "$PIDS" ]; then
  echo "端口 $PORT 已被占用 (PID: $(echo "$PIDS" | tr '\n' ' '))，正在清理..."
  echo "$PIDS" | xargs kill 2>/dev/null || true
  sleep 1
  REMAINING="$(lsof -tiTCP:"$PORT" -sTCP:LISTEN 2>/dev/null || true)"
  if [ -n "$REMAINING" ]; then
    echo "强制结束残留进程 (PID: $(echo "$REMAINING" | tr '\n' ' '))..."
    echo "$REMAINING" | xargs kill -9 2>/dev/null || true
    sleep 0.5
  fi
fi

# 2. Start server in background
cd "$DIR"
nohup python3 -u "$DIR/server.py" --host "$HOST" --port "$PORT" >> "$LOG_FILE" 2>&1 < /dev/null &
NEW_PID=$!
echo "$NEW_PID" > "$PID_FILE"

# 3. Verify startup
sleep 0.8
if kill -0 "$NEW_PID" 2>/dev/null && lsof -tiTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1; then
  echo "启动成功！PID: $NEW_PID"
  echo "本机访问: http://127.0.0.1:$PORT/"
  echo "日志文件: $LOG_FILE"
else
  echo "启动失败，请查看日志: $LOG_FILE" >&2
  tail -n 20 "$LOG_FILE" >&2 || true
  exit 1
fi
