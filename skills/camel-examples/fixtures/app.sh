#!/bin/sh
# usage: app.sh start <project> <log> [java -D options...] | app.sh stop
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../examples" && pwd)"

stop_all() {
  powershell -NoProfile -Command "Get-CimInstance Win32_Process -Filter \"Name='java.exe'\" | Where-Object { \$_.CommandLine -like '*quarkus-run.jar*' } | ForEach-Object { Stop-Process -Id \$_.ProcessId -Force }"
  sleep 1
}

case "$1" in
  stop)
    stop_all
    ;;
  build)
    stop_all
    cd "$ROOT/$2" || exit 1
    mvn -q -B clean package -DskipTests > "$TEMP/build-$2.log" 2>&1
    status=$?
    [ $status -eq 0 ] && echo "built $2" || { echo "BUILD FAILED $2"; grep "ERROR" "$TEMP/build-$2.log" | head -5 | cut -c1-250; }
    exit $status
    ;;
  start)
    project="$2"; log="$3"; shift 3
    stop_all
    cd "$ROOT/$project" || exit 1
    (java -Dquarkus.otel.sdk.disabled=true -Dquarkus.log.console.json.enabled=false "$@" -jar target/quarkus-app/quarkus-run.jar > "$log" 2>&1 &)
    for i in $(seq 1 60); do
      grep -q "started in\|Failed to start" "$log" 2>/dev/null && break
      sleep 1
    done
    if grep -q "Failed to start" "$log"; then
      echo "FAILED TO START"
      grep -n "Caused by" "$log" | tail -2 | cut -c1-300
      exit 1
    fi
    echo "started"
    ;;
esac
