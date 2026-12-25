#!/bin/sh
set -eu
if [ "$(id -u)" -eq 0 ]; then
  echo "Run this installer as your normal user, without sudo." >&2
  exit 1
fi
base=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
command -v python3 >/dev/null || { echo "Install python3 first."; exit 1; }
destination="$HOME/.local/bin"
mkdir -p "$destination"
if [ -e "$destination/cyph4n" ] || [ -L "$destination/cyph4n" ]; then
  echo "Existing cyph4n executable found. Remove or back it up before installing." >&2
  exit 1
fi
install -m 0755 "$base/cyph4n.py" "$destination/cyph4n"
echo "Installed: $destination/cyph4n"
echo "Run: $destination/cyph4n"
