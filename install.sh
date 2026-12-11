#!/usr/bin/env bash
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_ID="dev.antigravity.pirate_strip"
APPS_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
DESK_FILE="$APPS_DIR/${APP_ID}.desktop"
DESKTOP_SHORTCUT="$HOME/Desktop/Pirate Strip.desktop"
PYTHON_BIN="${PYTHON:-$(command -v python3)}"

if [[ "${1:-}" == "--uninstall" ]]; then
    rm -f "$DESK_FILE" "$DESKTOP_SHORTCUT"
    echo "Removed Pirate Strip desktop launchers."
    exit 0
fi

if [[ -z "$PYTHON_BIN" ]]; then
    echo "Error: python3 not found in PATH." >&2
    exit 1
fi

mkdir -p "$APPS_DIR"

DESKTOP_CONTENT="[Desktop Entry]
Version=1.0
Type=Application
Name=Pirate Strip
GenericName=Ocean Roguelike Strip Game
Comment=Roguelike semi-idle pirate ship desktop strip game
Exec=$PYTHON_BIN $APP_DIR/main.py
Path=$APP_DIR
Icon=$APP_DIR/pirate_strip.svg
Terminal=false
Categories=Game;
Keywords=pirate;ship;roguelike;idle;
StartupNotify=true
StartupWMClass=${APP_ID}
"

printf '%s' "$DESKTOP_CONTENT" > "$DESK_FILE"
chmod 755 "$DESK_FILE"

if [[ -d "$HOME/Desktop" ]]; then
    printf '%s' "$DESKTOP_CONTENT" > "$DESKTOP_SHORTCUT"
    chmod 755 "$DESKTOP_SHORTCUT"
fi

if command -v desktop-file-validate >/dev/null 2>&1; then
    desktop-file-validate "$DESK_FILE"
fi

echo "Installed Pirate Strip launcher:"
echo "  Menu entry: $DESK_FILE"
if [[ -f "$DESKTOP_SHORTCUT" ]]; then
    echo "  Desktop icon: $DESKTOP_SHORTCUT"
fi
echo "Run directly with: $PYTHON_BIN $APP_DIR/main.py"
