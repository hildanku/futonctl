#!/bin/bash
# futonctl-helper - privileged helper for the futonctl GUI.
# Writes a single fan level to the ThinkPad ACPI fan interface.
# Must run as root (it is invoked through pkexec).

set -euo pipefail

FAN="/proc/acpi/ibm/fan"

if [[ ! -w "$FAN" ]]; then
    echo "fan control interface not writable: $FAN" >&2
    exit 1
fi

case "${1:-}" in
auto | full | [0-7])
    echo "level $1" >"$FAN"
    ;;
*)
    echo "usage: $0 {auto|full|0-7}" >&2
    exit 2
    ;;
esac
