#!/bin/sh
# Install the bench on Linux: Python and PyYAML from the distribution (sudo only if they are missing), everything else in ~/.m2c.
#   sh install.sh                  install and check
#   sh install.sh --region eu      the same, with the region of RMIA Platform when it is not platform.rmia.io
set -eu
cd "$(dirname "$0")"

ready() { command -v python >/dev/null 2>&1 && python -c 'import sys, yaml; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; }

if ! ready; then
  if [ "$(id -u)" = 0 ]; then sudo=; else sudo=sudo; fi
  if command -v apt-get >/dev/null 2>&1; then
    $sudo apt-get update -q
    $sudo env DEBIAN_FRONTEND=noninteractive apt-get install -yq --no-install-recommends git ca-certificates procps python3 python3-yaml python-is-python3
  elif command -v dnf >/dev/null 2>&1; then
    $sudo dnf install -yq git ca-certificates procps-ng python3 python3-pyyaml python-unversioned-command
  else
    echo "Install Python 3.10 or later with PyYAML, available as 'python', then run this script again." >&2; exit 1
  fi
fi
ready || { echo "'python' must be version 3.10 or later, with PyYAML: this distribution is too old." >&2; exit 1; }

memory=$(awk '/MemAvailable/ {print int($2 / 1024)}' /proc/meminfo)
[ "$memory" -ge 3000 ] || echo "Warning: ${memory} MB of memory available, the bench needs about 3000."

python skills/bench-env/scripts/bench.py setup "$@"
python evals/run.py
