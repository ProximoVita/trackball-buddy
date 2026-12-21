#!/bin/sh
# Trackball Buddy AppImage launcher.
# The app lives in ~/.local/share/trackball-buddy (so it can update itself from GitHub); this AppImage
# installs or upgrades it there when the AppImage carries a newer version, adds a menu entry, then starts it.
SRC="$APPDIR/usr/share/trackball-buddy"
DEST="$HOME/.local/share/trackball-buddy"
ver() { sed -n 's/^APP_VERSION = "\(.*\)"$/\1/p' "$1" 2>/dev/null | head -n1; }
have=$(ver "$DEST/trackball_buddy_app.py"); ship=$(ver "$SRC/trackball_buddy_app.py")
newest=$(printf '%s\n%s\n' "${have:-0}" "$ship" | sort -V | tail -n1)
if [ -z "$have" ] || { [ "$newest" = "$ship" ] && [ "$have" != "$ship" ]; }; then
    mkdir -p "$DEST" "$HOME/.local/share/applications"
    cp "$SRC/trackball_buddy_app.py" "$SRC/device.png" "$SRC/icon.png" "$DEST/"
    cp -r "$SRC/bundle" "$DEST/"
    for d in "$APPDIR"/usr/share/icons/hicolor/*/apps; do
        s=$(basename "$(dirname "$d")"); mkdir -p "$HOME/.local/share/icons/hicolor/$s/apps"
        cp "$d/trackball-buddy-tb.png" "$HOME/.local/share/icons/hicolor/$s/apps/"
    done
    for f in trackball-buddy local.trackballbuddy.settings; do
        {
            echo "[Desktop Entry]"; echo "Type=Application"; echo "Name=Trackball Buddy"
            echo "Comment=Settings for the Trackball Buddy macro dock"
            echo "Exec=python3 -I $DEST/trackball_buddy_app.py"; echo "Icon=trackball-buddy-tb"
            echo "Categories=Settings;HardwareSettings;"; echo "Terminal=false"
            echo "StartupWMClass=local.trackballbuddy.settings"
            [ "$f" = local.trackballbuddy.settings ] && echo "NoDisplay=true"
        } > "$HOME/.local/share/applications/$f.desktop"
    done
fi
if ! python3 -c "import gi, cairo; gi.require_version('Gtk', '4.0'); from gi.repository import Gtk" 2>/dev/null; then
    msg="Trackball Buddy needs Python 3 with GTK 4 (PyGObject) and pycairo.
Fedora: sudo dnf install python3-gobject python3-cairo gtk4
Debian/Ubuntu: sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-4.0"
    echo "$msg" >&2
    command -v notify-send >/dev/null && notify-send "Trackball Buddy" "$msg"
    exit 1
fi
exec python3 -I "$DEST/trackball_buddy_app.py" "$@"
