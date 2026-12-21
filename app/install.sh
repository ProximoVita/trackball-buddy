#!/bin/sh
# Installs the Trackball Buddy settings app for the current user (Linux, GTK 4 + PyGObject + pycairo).
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
DEST="$HOME/.local/share/trackball-buddy"
mkdir -p "$DEST" "$HOME/.local/share/applications"
cp "$HERE/trackball_buddy_app.py" "$HERE/device.png" "$DEST/"
cp -r "$HERE/bundle" "$DEST/"
cat > "$HOME/.local/share/applications/trackball-buddy.desktop" <<DESK
[Desktop Entry]
Type=Application
Name=Trackball Buddy
Comment=Trackball Buddy settings
Exec=python3 -I $DEST/trackball_buddy_app.py
Icon=input-keyboard
Categories=Settings;HardwareSettings;
Terminal=false
DESK
echo "Installed. Start it from the application menu: Trackball Buddy."
