#!/usr/bin/env bash
# Checks the image with the limits of the runner pods. Needs only Docker.
set -euo pipefail
image=${1:?usage: smoke-test.sh IMAGE}

docker run --rm -i --read-only --cap-drop ALL --network none \
  --security-opt no-new-privileges:true \
  --tmpfs /tmp --tmpfs /home/runner:uid=1000,gid=1000 \
  --tmpfs /run/user/1000:uid=1000,gid=1000,mode=0700 \
  --env HOME=/home/runner --env XDG_RUNTIME_DIR=/run/user/1000 \
  --entrypoint /bin/bash "$image" -s <<'TEST'
set -euo pipefail
expect() {
  printf '%s: %s\n' "$1" "$3"
  [[ "$3" == "$2" ]] || { printf 'expected %s %s\n' "$1" "$2" >&2; exit 1; }
}
expect user 1000:1000 "$(id -u):$(id -g)"
expect weston 'weston 15.0.1' "$(weston --version)"
expect node v26.12.0 "$(node --version)"
git --version
ssh -V
jq --version
ps --version

weston --backend=headless --socket=smoke --idle-time=0 > /tmp/weston.log 2>&1 &
pid=$!
sleep 5
if ! kill -0 "$pid" || [[ ! -S "$XDG_RUNTIME_DIR/smoke" ]]; then
  cat /tmp/weston.log >&2
  echo 'Weston does not run.' >&2
  exit 1
fi
kill "$pid"
wait "$pid" || true
echo 'Weston ran for 5 seconds.'
TEST
