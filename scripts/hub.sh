#!/usr/bin/env bash
# ESP32-S3 button + sensor hub [C13][R86]. Plug the board's "USB" connector (not "UART") into the laptop. Installs the
# tools, then runs the same command that works on Windows, macOS and Linux (software/src/opengonio/boards.py):
#   bash scripts/hub.sh flash oct|plain      = opengonio hub flash oct|plain   erase + write the pinned MicroPython
#                                              ("oct" if the module's can says N8R8 / N16R8, "plain" otherwise) [C13]
#   bash scripts/hub.sh                      = opengonio hub install           copy firmware/hub/main.py, then PING it
#   bash scripts/hub.sh send "SCREEN ON"     = opengonio hub send "SCREEN ON"  one line to the hub, print its reply
# If flash can't connect: hold BOOT, tap RST, release BOOT (download mode), run it again.
# SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail
cd "$(dirname "$0")/.."
[ -d .venv ] || python3 -m venv .venv
. .venv/bin/activate
pip install -q -e "./software" pyserial esptool mpremote
case "${1:-}" in
  flash) exec opengonio hub flash "${2:-}" ;;
  send)  exec opengonio hub send "${2:?say what: bash scripts/hub.sh send \"SCREEN ON\"}" ;;
  "")    exec opengonio hub install ;;
  *)     sed -n 2,8p "$0"; exit 1 ;;
esac
