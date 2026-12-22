#!/bin/sh
# Runs the doctor from this plugin's own copy. Needs Python 3.9 or newer and nothing else.
root=$(cd "$(dirname "$0")/../.." && pwd) || exit 2
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$root/src" exec python3 -m unattended_agents "$@"
