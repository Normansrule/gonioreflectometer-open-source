#!/usr/bin/env bash
# BTT SKR Pico V1.0 running grblHAL, over USB-C [C12][R83][R85]. Installs the tools, then runs the same command that
# works on Windows, macOS and Linux (software/src/opengonio/boards.py):
#   bash scripts/controller.sh flash      = opengonio controller flash      how to put grblHAL on the board (drag and drop)
#   bash scripts/controller.sh settings   = opengonio controller settings   send firmware/grblhal/settings.txt, list them back
#   bash scripts/controller.sh pins       = opengonio controller pins       the board's pin / output-port map ($PINS)
#   bash scripts/controller.sh test       = opengonio controller test       motor test (the same steps as stage 02)
# SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail
cd "$(dirname "$0")/.."
[ -d .venv ] || python3 -m venv .venv
. .venv/bin/activate
case "${1:-}" in flash|settings|pins|test) ;; *) sed -n 2,7p "$0"; exit 1 ;; esac
pip install -q -e "./software" pyserial
exec opengonio controller "$1"
