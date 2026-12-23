#!/bin/bash
# The demo without Docker, on Linux or macOS: SQLite, no Airflow, every service a local process.
#   bash scripts/dev.sh         start from fresh demo data (website :5173, console :5174, API :8000)
#   bash scripts/dev.sh stop    stop what it started
cd "$(dirname "$0")/.." || exit 1
RUN=var/dev
if [ -x .venv/bin/python ]; then PATH="$PWD/.venv/bin:$PATH"; fi

stop() {
  for file in "$RUN"/*.pid; do
    [ -f "$file" ] || continue
    pid=$(cat "$file")
    pkill -P "$pid" 2>/dev/null
    kill "$pid" 2>/dev/null
    rm -f "$file"
  done
}
start() {  # start <name> <command...>
  local name=$1; shift
  nohup "$@" > "$RUN/$name.log" 2>&1 < /dev/null &
  echo $! > "$RUN/$name.pid"
}

mkdir -p "$RUN"
stop
[ "$1" = "stop" ] && exit 0
python -m propdocs_engine.cli.reset_demo > "$RUN/reset.log" 2>&1 || { tail -20 "$RUN/reset.log"; exit 1; }
start api python -m uvicorn propdocs_api.main:APP --host 127.0.0.1 --port 8000
start engine python -m propdocs_engine
start website node node_modules/vite/bin/vite.js services/website
start admin node node_modules/vite/bin/vite.js services/admin
for _ in $(seq 60); do
  if curl -sf localhost:8000/api/health > /dev/null && curl -sf localhost:5174 > /dev/null && curl -sf localhost:5173 > /dev/null; then
    echo "Ready. Console http://localhost:5174, website http://localhost:5173. Logs in $RUN."
    exit 0
  fi
  sleep 1
done
echo "Something did not start. Look in $RUN."
exit 1
