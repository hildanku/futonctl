#!/bin/bash
# Install the futonctl helper and desktop entry.

set -euo pipefail

if [[ $EUID -ne 0 ]]; then
    echo "Run with sudo: sudo ./install.sh" >&2
    exit 1
fi

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PREFIX="${PREFIX:-/usr/local}"

install -Dm755 "$HERE/futonctl-helper.sh" "$PREFIX/libexec/futonctl-helper"
install -Dm644 "$HERE/io.github.hildanku.futonctl.policy" \
    "$PREFIX/share/polkit-1/actions/io.github.hildanku.futonctl.policy"
install -Dm755 "$HERE/futonctl-gui.py" "$PREFIX/bin/futonctl-gui"

install -Dm644 "$HERE/futonctl.desktop" "$PREFIX/share/applications/futonctl.desktop"

echo "Installed to $PREFIX"
echo "Launch with: futonctl-gui"
