#!/usr/bin/env bash
# Simulates traffic on the board: create, move and delete tasks (generates metrics for Grafana).
# usage: scripts/loadgen.sh [base-url] [seconds]
set -u
URL=${1:-http://localhost:30080}
DURATION=${2:-300}
end=$((SECONDS + DURATION))
words=(Fix Write Review Deploy Test Design Plan Refactor Document Release)
things=(login\ page pipeline dashboard API docs alerts Helm\ chart database backup UI)
prios=(low medium high)
n=0
while [ $SECONDS -lt $end ]; do
  title="${words[RANDOM % 10]} ${things[RANDOM % 10]}"
  id=$(curl -s -X POST -H 'Content-Type: application/json' \
        -d "{\"title\":\"$title\",\"priority\":\"${prios[RANDOM % 3]}\"}" "$URL/api/tasks" | sed -n 's/.*"id":\([0-9]*\).*/\1/p')
  curl -s -o /dev/null "$URL/"
  curl -s -o /dev/null "$URL/api/tasks"
  if [ -n "$id" ]; then
    [ $((RANDOM % 2)) -eq 0 ] && curl -s -o /dev/null -X PATCH -H 'Content-Type: application/json' -d '{"status":"doing"}' "$URL/api/tasks/$id"
    [ $((RANDOM % 3)) -eq 0 ] && curl -s -o /dev/null -X PATCH -H 'Content-Type: application/json' -d '{"status":"done"}' "$URL/api/tasks/$id"
    # clean up after itself so the board only shows the tasks real users created
    curl -s -o /dev/null -X DELETE "$URL/api/tasks/$id"
  fi
  n=$((n + 1))
  sleep 0.2
done
echo "loadgen finished: $n iterations"
