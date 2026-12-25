#!/bin/sh
set -eu
if [ "$(id -u)" -eq 0 ]; then echo "Run without sudo." >&2; exit 1; fi
target="$HOME/.local/bin/cyph4n"
if [ ! -f "$target" ] || [ -L "$target" ]; then echo "No regular user-local installation found."; exit 0; fi
printf 'Remove %s? Type YES: ' "$target"
read -r answer
[ "$answer" = YES ] || exit 0
rm -- "$target"
echo "Removed executable. NetworkManager profiles and local activity logs were retained."
