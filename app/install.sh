#!/bin/sh
# Installs the Trackball Buddy settings app for the current user (Linux, GTK 4 + PyGObject + pycairo).
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
DEST="$HOME/.local/share/trackball-buddy"
mkdir -p "$DEST" "$HOME/.local/share/applications"
cp "$HERE/trackball_buddy_app.py" "$HERE/device.png" "$DEST/"
cp -r "$HERE/bundle" "$DEST/"
# icon: the Trackball Buddy itself, in the usual sizes
python3 - "$HERE/icon.png" <<'PY' || { mkdir -p "$HOME/.local/share/icons/hicolor/512x512/apps"; cp "$HERE/icon.png" "$HOME/.local/share/icons/hicolor/512x512/apps/trackball-buddy-tb.png"; }
import os, sys
from PIL import Image
im = Image.open(sys.argv[1])
for s in (16, 24, 32, 48, 64, 128, 256, 512):
    d = os.path.expanduser("~/.local/share/icons/hicolor/%dx%d/apps" % (s, s))
    os.makedirs(d, exist_ok=True)
    im.resize((s, s), Image.LANCZOS).save(os.path.join(d, "trackball-buddy-tb.png"))
PY
cat > "$HOME/.local/share/applications/trackball-buddy.desktop" <<DESK
[Desktop Entry]
Type=Application
Name=Trackball Buddy
Comment=Trackball Buddy settings
Exec=python3 -I $DEST/trackball_buddy_app.py
Icon=trackball-buddy-tb
Categories=Settings;HardwareSettings;
Terminal=false
StartupWMClass=local.trackballbuddy.settings
DESK
# the same entry under the app's own id, hidden, so the taskbar shows the icon too
sed 's/^Terminal=false$/Terminal=false\nNoDisplay=true/' "$HOME/.local/share/applications/trackball-buddy.desktop" \
    > "$HOME/.local/share/applications/local.trackballbuddy.settings.desktop"
echo "Installed. Start it from the application menu: Trackball Buddy."
