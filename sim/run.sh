#!/bin/bash
# Run the relay simulation in Docker (Docker Desktop on a Mac works: its VM has /dev/uinput).
#   sim/run.sh          run the end-to-end checks
#   sim/run.sh live     type and see the HID reports the console would get
set -euo pipefail
cd "$(dirname "$0")/.."
docker build -q -t hidrelay-sim -f sim/Dockerfile . >/dev/null
if [ "${1:-}" = live ]; then
  exec docker run --rm -it --privileged -v /dev/input:/dev/input hidrelay-sim sim/live.py
fi
exec docker run --rm --privileged -v /dev/input:/dev/input hidrelay-sim sim/test_relay.py
