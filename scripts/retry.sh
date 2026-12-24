#!/bin/bash
# Run a command, and if it fails run it again after a wait. Used for the updater's git calls, so a
# short network outage does not lose a day's push.
# usage: retry.sh <tries> <seconds between tries> <command...>
tries="$1"; wait_s="$2"; shift 2
for attempt in $(seq 1 "$tries"); do
  "$@" && exit 0
  rc=$?
  [ "$attempt" -lt "$tries" ] || break
  echo "failed (attempt $attempt of $tries): $1 $2; trying again in ${wait_s}s" >&2
  sleep "$wait_s"
done
exit "$rc"
