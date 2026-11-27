#!/bin/bash
set -euo pipefail

/usr/bin/screen -S minecraft -p 0 -X stuff "$(printf 'stop\r')"
while kill -0 "$1" 2>/dev/null; do
  sleep 1
done
