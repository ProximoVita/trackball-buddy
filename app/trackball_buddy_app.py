#!/usr/bin/env python3
"""Trackball Buddy settings app (GTK 4).

Edits profiles for the 5 keys and the 4 joystick directions and saves them as
config.json on the XIAO's CIRCUITPY drive, then tells the firmware to reload
over its second USB serial channel. The settings live on the device, so the
Trackball Buddy keeps them without this app.
"""
import glob, json, math, os, subprocess, sys, termios, time

import cairo

import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

INPUTS = [("key1", "Key 1"), ("key2", "Key 2"), ("key3", "Key 3"),
          ("key4", "Key 4"), ("key5", "Key 5"), ("up", "Stick up"), ("down", "Stick down"),
          ("left", "Stick left"), ("right", "Stick right")]
TYPES = [("none", "Nothing"), ("keys", "Key / shortcut"), ("media", "Media key"), ("text", "Type text")]
MEDIA = [("PLAY_PAUSE", "Play / pause"), ("SCAN_NEXT_TRACK", "Next track"),
         ("SCAN_PREVIOUS_TRACK", "Previous track"), ("STOP", "Stop"), ("MUTE", "Mute"),
         ("VOLUME_INCREMENT", "Volume up"), ("VOLUME_DECREMENT", "Volume down"),
         ("BRIGHTNESS_INCREMENT", "Brightness up"), ("BRIGHTNESS_DECREMENT", "Brightness down"),
         ("FAST_FORWARD", "Fast forward"), ("REWIND", "Rewind"), ("EJECT", "Eject")]
UI_SCALE = 0.78   # whole window size; 1.0 = the original V1 size
HERE = os.path.dirname(os.path.abspath(__file__))
IMAGE = os.path.join(HERE, "device.png")
# device.png (700 x 288): v15 body seen from the front, from the user's chosen angle in Layerling,
# with a thumb cap on the stick. Key openings as 4 corners (key 1 nearest the wrist).
QUADS = {"key1": [(63.4, 154.4), (97.8, 135.8), (124.5, 184.5), (90.7, 204.6)],   # inner edge of each
         "key2": [(109.3, 129.8), (140.7, 112.8), (166.3, 159.7), (134.7, 177.3)], # orange frame, sides
         "key3": [(151.2, 107.3), (180.1, 91.9), (204.4, 136.7), (176.0, 153.7)],  # fitted as straight lines
         "key4": [(443.8, 66.1), (489.8, 74.3), (481.7, 122.5), (436.7, 114.1)],
         "key5": [(594.9, 93.1), (645.4, 101.8), (636.2, 153.1), (585.8, 143.1)]}
STICK = (527, 108)
DIRS = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}


def _face_axes(q):
    """Unit vector along a key's bottom edge (left to right) and its 'up' vector along the sides."""
    edges = [(q[i], q[(i + 1) % 4]) for i in range(4)]
    bi = max(range(4), key=lambda i: edges[i][0][1] + edges[i][1][1])
    a, b = edges[bi]
    if a[0] > b[0]:
        a, b = b, a
    blen = math.hypot(b[0] - a[0], b[1] - a[1])
    ux, uy = (b[0] - a[0]) / blen, (b[1] - a[1]) / blen
    # side edges: the two edges touching the bottom one, each pointed away from it
    l1, l2 = edges[(bi + 1) % 4], edges[(bi + 3) % 4]
    sx = (l1[1][0] - l1[0][0]) + (l2[0][0] - l2[1][0])
    sy = (l1[1][1] - l1[0][1]) + (l2[0][1] - l2[1][1])
    slen = math.hypot(sx, sy)
    k = max(0.8, min(1.25, (slen / 2) / blen))
    return ux, uy, sx / slen * k, sy / slen * k


def _stick_dirs():
    """Stick directions turned to the face plate, taken from keys 4 and 5 beside it."""
    a4, a5 = _face_axes(QUADS["key4"]), _face_axes(QUADS["key5"])
    ux, uy = a4[0] + a5[0], a4[1] + a5[1]
    vx, vy = a4[2] + a5[2], a4[3] + a5[3]
    lu, lv = math.hypot(ux, uy), math.hypot(vx, vy)
    ux, uy, vx, vy = ux / lu, uy / lu, vx / lv, vy / lv
    return {"up": (vx, vy), "down": (-vx, -vy), "left": (-ux, -uy), "right": (ux, uy)}


def _inside(pt, q):
    x, y = pt
    sign = 0
    for i in range(4):
        (x1, y1), (x2, y2) = q[i], q[(i + 1) % 4]
        c = (x2 - x1) * (y - y1) - (y2 - y1) * (x - x1)
        if c != 0:
            if sign and (c > 0) != (sign > 0):
                return False
            sign = c
    return True
ARROWS = {"up": "UP_ARROW", "down": "DOWN_ARROW", "left": "LEFT_ARROW", "right": "RIGHT_ARROW"}

# friendly name <-> adafruit_hid Keycode name
MODS = [("Ctrl", "LEFT_CONTROL"), ("Shift", "LEFT_SHIFT"), ("Alt", "LEFT_ALT"), ("AltGr", "RIGHT_ALT"),
        ("Super", "GUI")]
NAMED = {"Enter": "ENTER", "Esc": "ESCAPE", "Tab": "TAB", "Space": "SPACEBAR", "Backspace": "BACKSPACE",
         "Delete": "DELETE", "Insert": "INSERT", "Home": "HOME", "End": "END", "PageUp": "PAGE_UP",
         "PageDown": "PAGE_DOWN", "Up": "UP_ARROW", "Down": "DOWN_ARROW", "Left": "LEFT_ARROW",
         "Right": "RIGHT_ARROW", "PrintScreen": "PRINT_SCREEN", "ScrollLock": "SCROLL_LOCK",
         "Pause": "PAUSE", "CapsLock": "CAPS_LOCK", "Menu": "APPLICATION",
         "-": "MINUS", "=": "EQUALS", "[": "LEFT_BRACKET", "]": "RIGHT_BRACKET", "\\": "BACKSLASH",
         ";": "SEMICOLON", "'": "QUOTE", ",": "COMMA", ".": "PERIOD", "/": "FORWARD_SLASH", "`": "GRAVE_ACCENT"}
DIGITS = ["ZERO", "ONE", "TWO", "THREE", "FOUR", "FIVE", "SIX", "SEVEN", "EIGHT", "NINE"]
for _i, _n in enumerate(DIGITS):
    NAMED[str(_i)] = _n
for _c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
    NAMED[_c] = _c
for _f in range(1, 25):
    NAMED["F%d" % _f] = "F%d" % _f
ALIASES = {"control": "Ctrl", "ctl": "Ctrl", "win": "Super", "meta": "Super", "cmd": "Super",
           "return": "Enter", "escape": "Esc", "del": "Delete", "pgup": "PageUp", "pgdn": "PageDown",
           "spacebar": "Space"}
TO_HID = {k.lower(): v for k, v in NAMED.items()}
TO_HID.update({k.lower(): v for k, v in MODS})
TO_HID.update({a: TO_HID[b.lower()] for a, b in ALIASES.items()})
FROM_HID = {v: k for k, v in list(NAMED.items()) + MODS}
FROM_HID.update({"LEFT_CONTROL": "Ctrl", "RIGHT_CONTROL": "Ctrl", "RIGHT_SHIFT": "Shift"})

# GDK key names -> friendly names (for Record)
GDK = {"Return": "Enter", "KP_Enter": "Enter", "Escape": "Esc", "Tab": "Tab", "ISO_Left_Tab": "Tab",
       "space": "Space", "BackSpace": "Backspace", "Delete": "Delete", "Insert": "Insert", "Home": "Home",
       "End": "End", "Page_Up": "PageUp", "Prior": "PageUp", "Page_Down": "PageDown", "Next": "PageDown",
       "Up": "Up", "Down": "Down", "Left": "Left", "Right": "Right", "Print": "PrintScreen",
       "Scroll_Lock": "ScrollLock", "Pause": "Pause", "Caps_Lock": "CapsLock", "Menu": "Menu",
       "minus": "-", "equal": "=", "bracketleft": "[", "bracketright": "]", "backslash": "\\",
       "semicolon": ";", "apostrophe": "'", "comma": ",", "period": ".", "slash": "/", "grave": "`"}
MOD_KEYVALS = {"Shift_L", "Shift_R", "Control_L", "Control_R", "Alt_L", "Alt_R", "Super_L", "Super_R",
               "Meta_L", "Meta_R", "ISO_Level3_Shift", "Hyper_L", "Hyper_R"}


def keys_to_text(names):
    return "+".join(FROM_HID.get(n, n) for n in names)


def text_to_keys(text):
    out = []
    for part in [p.strip() for p in text.replace(" + ", "+").split("+") if p.strip()]:
        hid = TO_HID.get(part.lower())
        if hid is None:
            raise ValueError('"%s" is not a key I know' % part)
        out.append(hid)
    if not out:
        raise ValueError("no key given")
    return out


def default_map():
    m = {n: {"type": "none"} for n, _ in INPUTS}
    for d, k in ARROWS.items():
        m[d] = {"type": "keys", "keys": [k]}
    return m


def default_config():
    return {"version": 1, "active": "Default", "profiles": [{"name": "Default", "map": default_map()}]}


# ---------------------------------------------------------------- device access
def find_drive():
    try:
        out = subprocess.run(["lsblk", "-J", "-o", "PATH,LABEL,MOUNTPOINTS"], capture_output=True, text=True).stdout
        for dev in json.loads(out).get("blockdevices", []):
            for d in [dev] + dev.get("children", []):
                if d.get("label") == "CIRCUITPY":
                    mps = [m for m in (d.get("mountpoints") or []) if m]
                    if mps:
                        return mps[0]
                    r = subprocess.run(["udisksctl", "mount", "-b", d["path"]], capture_output=True, text=True)
                    if r.returncode == 0 and " at " in r.stdout:
                        return r.stdout.strip().split(" at ", 1)[1].rstrip(".")
    except Exception:
        pass
    return None


class DataPort:
    def __init__(self):
        self.fd, self.buf = None, b""

    def ensure(self):
        if self.fd is not None:
            return True
        ports = glob.glob("/dev/serial/by-id/*XIAO*-if02")
        if not ports:
            return False
        try:
            fd = os.open(ports[0], os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
            a = termios.tcgetattr(fd)
            a[0] = a[1] = a[3] = 0
            termios.tcsetattr(fd, termios.TCSANOW, a)
            self.fd = fd
            return True
        except OSError:
            return False

    def close(self):
        if self.fd is not None:
            try:
                os.close(self.fd)
            except OSError:
                pass
        self.fd, self.buf = None, b""

    def send(self, line):
        if not self.ensure():
            return False
        try:
            os.write(self.fd, (line + "\n").encode())
            return True
        except OSError:
            self.close()
            return False

    def lines(self):
        if not self.ensure():
            return []
        try:
            while True:
                chunk = os.read(self.fd, 4096)
                if not chunk:
                    break
                self.buf += chunk
        except BlockingIOError:
            pass
        except OSError:
            self.close()
            return []
        out = []
        while b"\n" in self.buf:
            ln, self.buf = self.buf.split(b"\n", 1)
            out.append(ln.decode(errors="replace").strip())
        return out


# ---------------------------------------------------------------- UI
class Row:
    def __init__(self, win, grid, r, name, label):
        self.win, self.name = win, name
        self.label = Gtk.Label(label=label, xalign=0, width_chars=9)
        if name == "key1":
            self.label.set_tooltip_text("Key 1 is the one nearest the wrist")
        chip = {"up": "↑", "down": "↓", "left": "←", "right": "→"}.get(name, name[-1])
        self.light = Gtk.Label(label=chip, valign=Gtk.Align.CENTER)
        self.light.add_css_class("chip")
        self.light.add_css_class("idle")
        self.kind = Gtk.DropDown.new_from_strings([t[1] for t in TYPES])
        self.entry = Gtk.Entry(hexpand=True)
        self.media = Gtk.DropDown.new_from_strings([m[1] for m in MEDIA])
        self.record = Gtk.Button(label="Record")
        self.record.connect("clicked", lambda *_: win.start_record(self))
        self.kind.connect("notify::selected", lambda *_: self.refresh())
        self.entry.connect("changed", lambda *_: win.mark_dirty())
        self.media.connect("notify::selected", lambda *_: win.mark_dirty())
        for w in (self.kind, self.entry, self.media, self.record):
            fc = Gtk.EventControllerFocus()
            fc.connect("enter", lambda *_: win.picture.select(name))
            w.add_controller(fc)
        self.entry.set_hexpand(True)
        self.entry.set_width_chars(10)
        self.media.set_hexpand(True)
        stack = Gtk.Box(hexpand=True)
        stack.append(self.entry)
        stack.append(self.media)
        for c, w in enumerate((self.light, self.label, self.kind, stack, self.record)):
            grid.attach(w, c, r, 1, 1)

    def refresh(self):
        t = TYPES[self.kind.get_selected()][0]
        self.entry.set_visible(t in ("keys", "text"))
        self.media.set_visible(t == "media")
        self.record.set_visible(t == "keys")
        self.entry.set_placeholder_text({"keys": "e.g. Ctrl+C, F13, Super+Shift+S", "text": "text to type"}.get(t, ""))
        self.win.mark_dirty()

    def load(self, a):
        t = a.get("type", "none")
        idx = [x[0] for x in TYPES].index(t) if t in [x[0] for x in TYPES] else 0
        self.kind.set_selected(idx)
        self.entry.set_text(keys_to_text(a.get("keys", [])) if t == "keys" else a.get("text", "") if t == "text" else "")
        codes = [m[0] for m in MEDIA]
        self.media.set_selected(codes.index(a["code"]) if t == "media" and a.get("code") in codes else 0)
        self.refresh()

    def dump(self):
        t = TYPES[self.kind.get_selected()][0]
        if t == "keys":
            return {"type": "keys", "keys": text_to_keys(self.entry.get_text())}
        if t == "media":
            return {"type": "media", "code": MEDIA[self.media.get_selected()][0]}
        if t == "text":
            return {"type": "text", "text": self.entry.get_text()}
        return {"type": "none"}

    def flash(self, down):
        self.light.remove_css_class("idle" if down else "lit")
        self.light.add_css_class("lit" if down else "idle")


class Picture(Gtk.DrawingArea):
    """Top view of the device; keys and stick light up while pressed; click a key to jump to its row."""
    def __init__(self, win, clickable=True, scale=1.0):
        super().__init__()
        self.win, self.lit, self.sel, self.done, self.clickable = win, set(), None, set(), clickable
        try:
            self.img = cairo.ImageSurface.create_from_png(IMAGE)
        except Exception:
            self.img = None
        self.iw, self.ih = (self.img.get_width(), self.img.get_height()) if self.img else (600, 544)
        self.stick_dirs = _stick_dirs()
        self.set_content_width(int(self.iw * UI_SCALE * scale))
        self.set_content_height(int(self.ih * UI_SCALE * scale))
        self.set_draw_func(self.draw)
        click = Gtk.GestureClick()
        click.connect("pressed", self.on_click)
        self.add_controller(click)

    def geom(self, w, h):
        sc = min(w / self.iw, h / self.ih)
        return sc, (w - self.iw * sc) / 2, (h - self.ih * sc) / 2

    def draw(self, area, cr, w, h):
        sc, ox, oy = self.geom(w, h)
        cr.translate(ox, oy)
        cr.scale(sc, sc)
        if self.img:
            cr.set_source_surface(self.img, 0, 0)
            cr.paint()
        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(17)
        for i, (n, q) in enumerate(QUADS.items()):
            on = n in self.lit
            cx, cy = sum(p[0] for p in q) / 4, sum(p[1] for p in q) / 4
            cr.new_path()
            for j, (x, y) in enumerate(q):
                pass
                (cr.move_to if j == 0 else cr.line_to)(x, y)
            cr.close_path()
            cr.set_source_rgba(*((1.0, 0.85, 0.2, 0.95) if on else (0.18, 0.62, 0.3, 0.92) if n in self.done
                                 else (0.08, 0.08, 0.1, 0.72)))
            cr.fill_preserve()
            cr.set_line_width(3 if n == self.sel else 1.0)
            cr.set_source_rgba(*((0.25, 0.7, 1, 1) if n == self.sel else (1, 1, 1, 0.85)))
            cr.stroke()
            t = str(i + 1)
            ux, uy, vx, vy = _face_axes(q)
            cr.save()
            # text x runs along the bottom edge, text "up" along the sides: numbers sit on the key face
            cr.transform(cairo.Matrix(ux, uy, -vx, -vy, cx, cy))
            ext = cr.text_extents(t)
            cr.move_to(-ext.width / 2 - ext.x_bearing, -ext.height / 2 - ext.y_bearing)
            cr.set_source_rgb(*((0.1, 0.1, 0.1) if on else (1, 1, 1)))
            cr.show_text(t)
            cr.restore()
        x, y = STICK
        for d, (dx, dy) in self.stick_dirs.items():
            on = d in self.lit
            tip, base, half = 40, 27, 8
            px, py = -dy, dx
            cr.new_path()
            cr.move_to(x + dx * tip, y + dy * tip)
            cr.line_to(x + dx * base + px * half, y + dy * base + py * half)
            cr.line_to(x + dx * base - px * half, y + dy * base - py * half)
            cr.close_path()
            cr.set_source_rgba(*((1.0, 0.85, 0.2, 0.95) if on else (0.18, 0.62, 0.3, 0.92) if d in self.done
                                 else (0.08, 0.08, 0.1, 0.7)))
            cr.fill_preserve()
            cr.set_line_width(3 if d == self.sel else 1.2)
            cr.set_source_rgba(*((0.25, 0.7, 1, 1) if d == self.sel else (1, 1, 1, 0.85)))
            cr.stroke()

    def set_lit(self, name, on):
        (self.lit.add if on else self.lit.discard)(name)
        self.queue_draw()

    def select(self, name):
        self.sel = name
        self.queue_draw()

    def on_click(self, g, n, wx, wy):
        if not self.clickable:
            return
        sc, ox, oy = self.geom(self.get_width(), self.get_height())
        x, y = (wx - ox) / sc, (wy - oy) / sc
        best = next((n for n, q in QUADS.items() if _inside((x, y), q)), None)
        bd = 16
        for d, (dx, dy) in self.stick_dirs.items():
            dist = math.hypot(x - (STICK[0] + dx * 33), y - (STICK[1] + dy * 33))
            if best is None and dist < bd:
                best, bd = d, dist
        if best:
            self.win.focus_row(best)


class Win(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Trackball Buddy  ·  V1")
        self.set_default_size(700, -1)
        self.add_css_class("tb")
        self.port, self.drive, self.cfg, self.cur = DataPort(), None, default_config(), 0
        self.loading, self.dirty, self.recording = False, False, None
        self.listener, self.fw, self.last_ping, self.last_pong = None, None, 0.0, 0.0

        css = Gtk.CssProvider()
        css.load_from_string("""
            window.tb { font-size: 9pt; }
            window.tb button, window.tb dropdown > button { min-height: 22px; padding: 2px 8px; }
            window.tb entry { min-height: 24px; }
            .hero { background-image: linear-gradient(to bottom, alpha(white,0.07), alpha(white,0.0));
                    border-radius: 14px; padding: 6px 0; }
            .section { background-color: alpha(white,0.035); border: 1px solid alpha(white,0.07);
                       border-radius: 10px; padding: 8px 10px; }
            .section-title { font-size: 7.5pt; font-weight: bold; letter-spacing: 1px; opacity: 0.55; }
            .chip { background-color: #17181c; color: white; border: 1px solid alpha(white,0.75);
                    border-radius: 4px; min-width: 18px; min-height: 18px; font-weight: bold; }
            .chip.lit { background-color: #ffd933; color: #111; border-color: #ffd933; }
            button.brand { background-image: none; background-color: #f28a2e; color: #1a1a1a;
                           font-weight: bold; border: none; }
            button.brand:hover { background-color: #ff9d47; }
            button.brand:active { background-color: #d97520; }
            .active-pill { background-color: alpha(#f28a2e,0.14); color: #ffb169; border-radius: 999px;
                           padding: 4px 10px; }
            .status { opacity: 0.75; }
            button.danger { color: #ff7b72; }
            .step-title { font-size: 10.5pt; font-weight: bold; }
            .ok { color: #5fd068; } .bad { color: #ff7b72; } .pending { opacity: 0.45; }
            .current { color: #ffb169; font-weight: bold; }
            .dev-info { opacity: 0.85; }
            button.rec { background-image: none; background-color: #c0392b; color: white; }
        """)
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css,
                                                  Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin_top=8, margin_bottom=8,
                      margin_start=8, margin_end=8)
        self.set_child(box)

        def section(title):
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            v.add_css_class("section")
            t = Gtk.Label(label=title, xalign=0)
            t.add_css_class("section-title")
            v.append(t)
            return v

        # picture
        hero = Gtk.Box(halign=Gtk.Align.FILL)
        hero.add_css_class("hero")
        self.picture = Picture(self)
        self.picture.set_hexpand(True)
        self.picture.set_halign(Gtk.Align.CENTER)
        hero.append(self.picture)
        box.append(hero)

        # keys + joystick on the left, profile on the right
        lower = Gtk.Box(spacing=8)
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, hexpand=True)
        grids = {}
        for title in ("KEYS", "JOYSTICK"):
            sec = section(title)
            g = Gtk.Grid(column_spacing=8, row_spacing=4, hexpand=True)
            sec.append(g)
            left.append(sec)
            grids[title] = g
        lower.append(left)

        side = section("PROFILE")
        side.set_valign(Gtk.Align.START)
        side.set_size_request(180, -1)
        self.prof = Gtk.DropDown.new_from_strings([])
        self.prof.connect("notify::selected", self.on_profile)
        side.append(self.prof)
        self.active_btn = Gtk.Button(label="Use this profile")
        self.active_btn.connect("clicked", self.on_activate)
        self.active_btn.add_css_class("brand")
        side.append(self.active_btn)
        pair1, pair2 = Gtk.Box(spacing=6, homogeneous=True), Gtk.Box(spacing=6, homogeneous=True)
        for i, (label, cb) in enumerate((("New", self.on_new), ("Duplicate", self.on_dup),
                                         ("Rename", self.on_rename), ("Delete", self.on_delete))):
            b = Gtk.Button(label=label)
            b.connect("clicked", cb)
            if label == "Delete":
                b.add_css_class("danger")
            (pair1 if i < 2 else pair2).append(b)
        side.append(pair1)
        side.append(pair2)
        self.active_lbl = Gtk.Label(xalign=0, wrap=True, margin_top=6, halign=Gtk.Align.START)
        self.active_lbl.add_css_class("active-pill")
        side.append(self.active_lbl)
        dev = section("DEVICE")
        self.dev_lbl = Gtk.Label(xalign=0, wrap=True)
        self.dev_lbl.add_css_class("dev-info")
        dev.append(self.dev_lbl)
        dgrid = Gtk.Grid(column_spacing=6, row_spacing=6, column_homogeneous=True)
        for i, (label, cb) in enumerate((("Wiring check", self.on_wiring), ("Key test", self.on_keytest),
                                         ("Update firmware", self.on_update), ("Set up new board", self.on_setup))):
            b = Gtk.Button(label=label)
            b.connect("clicked", cb)
            dgrid.attach(b, i % 2, i // 2, 1, 1)
        dev.append(dgrid)
        self.app_btn = Gtk.Button(label="Update app")
        self.app_btn.add_css_class("brand")
        self.app_btn.connect("clicked", self.on_update_app)
        self.app_btn.set_visible(False)
        dev.append(self.app_btn)
        self.online = None          # latest GitHub release info, False when GitHub could not be reached
        GLib.timeout_add_seconds(2, lambda: (self.check_online(), False)[1])
        GLib.timeout_add_seconds(6 * 3600, lambda: (self.check_online(), True)[1])
        sidecol = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        sidecol.append(side)
        sidecol.append(dev)
        lower.append(sidecol)
        box.append(lower)
        self.rows = {}
        for n, l in INPUTS:
            g = grids["KEYS" if n.startswith("key") else "JOYSTICK"]
            r = sum(1 for k in self.rows if (k.startswith("key")) == n.startswith("key"))
            self.rows[n] = Row(self, g, r, n, l)

        bottom = Gtk.Box(spacing=8)
        self.status = Gtk.Label(xalign=0, hexpand=True, wrap=True)
        self.status.add_css_class("status")
        bottom.append(self.status)
        self.reload_btn = Gtk.Button(label="Reload from device")
        self.reload_btn.connect("clicked", lambda *_: self.load_from_device())
        bottom.append(self.reload_btn)
        self.save_btn = Gtk.Button(label="Save to Trackball Buddy")
        self.save_btn.add_css_class("brand")
        self.save_btn.connect("clicked", self.on_save)
        bottom.append(self.save_btn)
        box.append(bottom)

        keyc = Gtk.EventControllerKey()
        keyc.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        keyc.connect("key-pressed", self.on_key)
        self.add_controller(keyc)

        self.load_from_device()
        GLib.timeout_add(40, self.poll)

    # ---- data
    def load_from_device(self):
        self.drive = find_drive()
        cfg = None
        if self.drive:
            try:
                with open(os.path.join(self.drive, "config.json")) as f:
                    cfg = json.load(f)
            except (OSError, ValueError):
                cfg = None
        self.cfg = cfg if cfg and cfg.get("profiles") else default_config()
        for p in self.cfg["profiles"]:
            m = p.setdefault("map", {})
            for n, _ in INPUTS:
                m.setdefault(n, default_map()[n])
        names = [p["name"] for p in self.cfg["profiles"]]
        self.cur = names.index(self.cfg.get("active")) if self.cfg.get("active") in names else 0
        self.refresh_profiles()
        self.dirty = False
        self.update_status("Loaded from the device." if self.drive else
                           "Trackball Buddy drive not found: plug it in, then press Reload.")

    def refresh_profiles(self):
        self.loading = True
        self.prof.set_model(Gtk.StringList.new([p["name"] for p in self.cfg["profiles"]]))
        self.prof.set_selected(self.cur)
        self.show_profile()
        self.loading = False

    def show_profile(self):
        was = self.loading
        self.loading = True
        p = self.cfg["profiles"][self.cur]
        for n, row in self.rows.items():
            row.load(p["map"].get(n, {"type": "none"}))
        self.loading = was
        active = self.cfg.get("active")
        self.active_lbl.set_markup("● On the device: <b>%s</b>%s" % (
            GLib.markup_escape_text(active or "?"),
            "" if p["name"] == active else "\nEditing: <b>%s</b>" % GLib.markup_escape_text(p["name"])))

    def store_current(self):
        p = self.cfg["profiles"][self.cur]
        for n, row in self.rows.items():
            p["map"][n] = row.dump()

    def mark_dirty(self):
        if not self.loading:
            self.dirty = True
            self.update_status()

    def update_status(self, msg=None):
        dev = "connected" if self.port.ensure() else "not connected"
        txt = "Device %s.%s" % (dev, "  Unsaved changes." if self.dirty else "")
        self.status.set_text((msg + "  " if msg else "") + txt)

    # ---- profile actions
    def try_store(self):
        try:
            self.store_current()
            return True
        except ValueError as e:
            self.update_status("Fix this first: %s." % e)
            return False

    def on_profile(self, *_):
        if self.loading:
            return
        sel = self.prof.get_selected()
        if sel == self.cur or sel == Gtk.INVALID_LIST_POSITION:
            return
        if not self.try_store():
            self.loading = True
            self.prof.set_selected(self.cur)
            self.loading = False
            return
        self.cur = sel
        self.show_profile()

    def ask_name(self, title, initial, done):
        d = Gtk.Window(title=title, transient_for=self, modal=True, default_width=320)
        b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin_top=12, margin_bottom=12,
                    margin_start=12, margin_end=12)
        e = Gtk.Entry(text=initial)
        b.append(e)
        hb = Gtk.Box(spacing=6, halign=Gtk.Align.END)
        cancel, ok = Gtk.Button(label="Cancel"), Gtk.Button(label="OK")
        ok.add_css_class("suggested-action")
        hb.append(cancel)
        hb.append(ok)
        b.append(hb)
        d.set_child(b)

        def finish(*_):
            name = e.get_text().strip()
            if not name:
                return
            if name in [p["name"] for p in self.cfg["profiles"]] and name != initial:
                e.add_css_class("error")
                return
            d.destroy()
            done(name)
        ok.connect("clicked", finish)
        e.connect("activate", finish)
        cancel.connect("clicked", lambda *_: d.destroy())
        d.present()

    def unique(self, base):
        names = [p["name"] for p in self.cfg["profiles"]]
        n, i = base, 2
        while n in names:
            n, i = "%s %d" % (base, i), i + 1
        return n

    def add_profile(self, name, m):
        self.cfg["profiles"].append({"name": name, "map": m})
        self.cur = len(self.cfg["profiles"]) - 1
        self.refresh_profiles()
        self.dirty = True
        self.update_status()

    def on_new(self, *_):
        if self.try_store():
            self.ask_name("New profile", self.unique("Profile"), lambda n: self.add_profile(n, default_map()))

    def on_dup(self, *_):
        if self.try_store():
            src = self.cfg["profiles"][self.cur]
            self.ask_name("Duplicate profile", self.unique(src["name"] + " copy"),
                          lambda n: self.add_profile(n, json.loads(json.dumps(src["map"]))))

    def on_rename(self, *_):
        if not self.try_store():
            return
        p = self.cfg["profiles"][self.cur]

        def done(n):
            if self.cfg.get("active") == p["name"]:
                self.cfg["active"] = n
            p["name"] = n
            self.refresh_profiles()
            self.dirty = True
            self.update_status()
        self.ask_name("Rename profile", p["name"], done)

    def on_delete(self, *_):
        if len(self.cfg["profiles"]) <= 1:
            self.update_status("The last profile cannot be deleted.")
            return
        p = self.cfg["profiles"].pop(self.cur)
        if self.cfg.get("active") == p["name"]:
            self.cfg["active"] = self.cfg["profiles"][0]["name"]
        self.cur = 0
        self.refresh_profiles()
        self.dirty = True
        self.update_status('Deleted "%s" (not saved yet).' % p["name"])

    def on_activate(self, *_):
        if not self.try_store():
            return
        self.cfg["active"] = self.cfg["profiles"][self.cur]["name"]
        self.save()

    def on_save(self, *_):
        if self.try_store():
            self.save()

    def save(self):
        self.drive = find_drive()
        if not self.drive:
            self.update_status("Not saved: the Trackball Buddy drive was not found.")
            return
        path = os.path.join(self.drive, "config.json")
        try:
            with open(path + ".tmp", "w") as f:
                json.dump(self.cfg, f, indent=1)
                f.flush()
                os.fsync(f.fileno())
            os.replace(path + ".tmp", path)
            os.sync()
        except OSError as e:
            self.update_status("Not saved: %s" % e)
            return
        self.dirty = False
        ok = self.port.send("RELOAD")
        self.show_profile()
        self.update_status("Saved on the device." + ("" if ok else " Unplug and replug it to apply."))

    # ---- record a shortcut
    def start_record(self, row):
        if self.recording:
            self.recording.record.remove_css_class("rec")
            self.recording.record.set_label("Record")
        self.recording = row
        row.record.add_css_class("rec")
        row.record.set_label("Press keys…")
        self.update_status("Press the shortcut now (Esc alone cancels).")

    def on_key(self, ctl, keyval, keycode, state):
        row = self.recording
        if not row:
            return False
        name = Gdk.keyval_name(keyval) or ""
        if name in MOD_KEYVALS:
            return True
        ok, base, *_ = Gdk.Display.get_default().translate_key(keycode, 0, 0)
        bname = Gdk.keyval_name(base) if ok else name
        mods = []
        if state & Gdk.ModifierType.CONTROL_MASK:
            mods.append("Ctrl")
        if state & Gdk.ModifierType.SHIFT_MASK:
            mods.append("Shift")
        if state & Gdk.ModifierType.ALT_MASK:
            mods.append("Alt")
        if state & Gdk.ModifierType.SUPER_MASK or state & Gdk.ModifierType.META_MASK:
            mods.append("Super")
        key = GDK.get(bname) or (bname.upper() if len(bname) == 1 and bname.isalnum() else
                                 bname if bname.startswith("F") and bname[1:].isdigit() else None)
        row.record.remove_css_class("rec")
        row.record.set_label("Record")
        self.recording = None
        if key == "Esc" and not mods:
            self.update_status("Recording cancelled.")
            return True
        if not key:
            self.update_status('The key "%s" cannot be sent by the Trackball Buddy.' % name)
            return True
        row.entry.set_text("+".join(mods + [key]))
        return True

    def focus_row(self, name):
        row = self.rows[name]
        self.picture.select(name)
        (row.entry if row.entry.get_visible() else row.kind).grab_focus()

    # ---- device panel
    def show_device(self):
        if self.fw is None:
            txt = "<span color='#ff7b72'>○</span>  Not connected"
        else:
            cpv = cp_version(self.drive) if self.drive else None
            txt = "<span color='#5fd068'>●</span>  Connected · firmware v%d%s%s" % (
                self.fw, "\n" + GLib.markup_escape_text(cpv) if cpv else "",
                "\n<span color='#ffb169'>Update available (v%d)</span>" % bundle_fw() if self.fw < bundle_fw() else "")
        on = getattr(self, "online", None)
        if on is None:
            txt += "\n<span alpha='60%'>GitHub: checking…</span>"
        elif on is False:
            txt += "\n<span alpha='60%%'>GitHub: not reachable · stored firmware v%d</span>" % bundle_fw()
        else:
            news = []
            if on["firmware"] > bundle_fw():
                news.append("firmware v%d" % on["firmware"])
            if vtuple(on["app"]) > vtuple(APP_VERSION):
                news.append("app %s" % on["app"])
            txt += ("\n<span color='#ffb169'>GitHub: %s available</span>" % " and ".join(news) if news else
                    "\n<span alpha='60%%'>GitHub: up to date · app %s</span>" % APP_VERSION)
        if getattr(self, "_dev_txt", None) != txt:
            self._dev_txt = txt
            self.dev_lbl.set_markup(txt)

    def need_fw(self, what):
        if self.fw is None:
            self.update_status("%s needs the Trackball Buddy plugged in." % what)
            return False
        if self.fw < bundle_fw():
            self.update_status("%s needs firmware v%d: press Update firmware first." % (what, bundle_fw()))
            return False
        return True

    def on_wiring(self, *_):
        if self.need_fw("The wiring check"):
            WiringCheck(self).present()

    def on_keytest(self, *_):
        if self.need_fw("The key test"):
            KeyTest(self).present()

    def on_setup(self, *_):
        SetupBoard(self).present()

    def check_online(self):
        def done(r):
            self.online = False if isinstance(r, Exception) else r
            newer = bool(self.online) and vtuple(self.online["app"]) > vtuple(APP_VERSION)
            self.app_btn.set_visible(newer)
            if newer:
                self.app_btn.set_label("Update app to %s" % self.online["app"])
            self._dev_txt = None
        run_bg(check_github, done)

    def on_update(self, *_):
        self.drive = find_drive()
        if not self.drive:
            self.update_status("Update firmware: the Trackball Buddy drive was not found.")
            return
        self.update_status("Checking GitHub for the latest firmware…")
        run_bg(check_github, self.after_check)

    def after_check(self, r):
        self.online = False if isinstance(r, Exception) else r
        self._dev_txt = None
        if self.online and self.online["firmware"] > bundle_fw():
            self.confirm("Update firmware",
                         "GitHub has firmware v%d (release %s).\n\nDownload it, check it, and install it on the "
                         "connected Trackball Buddy? Your profiles and wiring stay on the board. It restarts by "
                         "itself." % (self.online["firmware"], self.online["tag"]), "Download and install",
                         self.do_online_update)
            return
        where = ("GitHub has nothing newer, so the stored copy is used." if self.online else
                 "GitHub could not be reached, so the stored copy is used.")
        self.confirm("Update firmware",
                     "Install firmware v%d on the connected Trackball Buddy?\n\nYour profiles and wiring stay on "
                     "the board. It restarts by itself.\n\n%s" % (bundle_fw(), where), "Update", self.do_update)

    def do_online_update(self):
        man, drive = self.online, self.drive
        self.update_status("Downloading firmware v%d from GitHub…" % man["firmware"])
        self.fw = None

        def work():
            src = download_group(man, "firmware")
            if fw_version_of(os.path.join(src, "code.py")) != man["firmware"]:
                raise ValueError("the downloaded firmware is not v%d" % man["firmware"])
            adopt_firmware(src)
            return install_software(drive)
        run_bg(work, self.after_update)

    def on_update_app(self, *_):
        man = self.online
        if not man:
            return
        self.confirm("Update app",
                     "Download Trackball Buddy app %s from GitHub (release %s) and restart the app?\n\nYour "
                     "profiles are on the board and are not touched. The current app is kept in a backups "
                     "folder." % (man["app"], man["tag"]), "Download and restart", self.do_update_app)

    def do_update_app(self):
        man = self.online
        self.update_status("Downloading the app from GitHub…")

        def work():
            src = download_group(man, "app")
            compile(open(os.path.join(src, "trackball_buddy_app.py")).read(), "app", "exec")   # must be valid
            adopt_app(src)
            adopt_firmware(download_group(man, "firmware"))
            return True

        def done(r):
            if isinstance(r, Exception):
                self.update_status("App update failed: %s" % r)
                return
            self.port.close()
            os.execv(sys.executable, [sys.executable, "-I", os.path.join(HERE, "trackball_buddy_app.py")])
        run_bg(work, done)

    def do_update(self):
        drive = self.drive
        self.update_status("Updating the firmware…")
        self.fw = None
        run_bg(lambda: install_software(drive), self.after_update)

    def after_update(self, r):
        if isinstance(r, Exception):
            self.update_status("Update failed: %s" % r)
            return
        (hard_restart if r else soft_restart)()
        self.port.close()
        self.update_status("Firmware installed; the board is restarting.")

    def confirm(self, title, text, ok_label, cb):
        d = Gtk.Window(title=title, transient_for=self, modal=True, default_width=360)
        d.add_css_class("tb")
        b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, margin_top=12, margin_bottom=12,
                    margin_start=12, margin_end=12)
        lbl = Gtk.Label(label=text, xalign=0, wrap=True)
        b.append(lbl)
        hb = Gtk.Box(spacing=6, halign=Gtk.Align.END)
        cancel, ok = Gtk.Button(label="Cancel"), Gtk.Button(label=ok_label)
        ok.add_css_class("brand")
        hb.append(cancel)
        hb.append(ok)
        b.append(hb)
        d.set_child(b)
        cancel.connect("clicked", lambda *_: d.destroy())
        ok.connect("clicked", lambda *_: (d.destroy(), cb()))
        d.present()

    # ---- live view of presses
    def poll(self):
        now = time.time()
        if now - self.last_ping > 3:                  # also keeps test and scan modes alive on the board
            self.last_ping = now
            self.port.send("PING")
        if now - self.last_pong > 7 and self.fw is not None:
            self.fw = None
        self.show_device()
        for ln in self.port.lines():
            parts = ln.split()
            if parts[:1] == ["PONG"]:
                fw = [x for x in parts if x.startswith("fw=")]
                self.fw = int(fw[0][3:]) if fw else 1
                self.last_pong = now
                continue
            if self.listener and self.listener(ln):
                continue
            if len(parts) == 3 and parts[0] == "EV" and parts[1] in self.rows:
                self.rows[parts[1]].flash(parts[2] == "down")
                self.picture.set_lit(parts[1], parts[2] == "down")
            elif ln.startswith("ERR"):
                self.update_status("Device: " + ln)
        return True


# ---------------------------------------------------------------- board setup, firmware, wiring
BUNDLE = os.path.join(HERE, "bundle")                  # offline copies: CircuitPython, boot.py, code.py, lib
BACKUPS = os.path.expanduser("~/.local/share/trackball-buddy/backups")
APP_VERSION = "1.1.0"
REPO = "ProximoVita/trackball-buddy"                    # updates come only from this GitHub project
DOWNLOADS = os.path.expanduser("~/.local/share/trackball-buddy/downloads")


def fw_version_of(path):
    """The firmware version written in a code.py ("FW = 2"), or 0."""
    try:
        with open(path) as f:
            for ln in f:
                if ln.startswith("FW = "):
                    return int(ln.split("=")[1].split("#")[0])
    except (OSError, ValueError):
        pass
    return 0


def bundle_fw():
    return fw_version_of(os.path.join(BUNDLE, "code.py"))


def vtuple(v):
    import re
    return tuple(int(x) for x in re.findall(r"\d+", str(v))[:3])


def http_get(url, timeout=12):
    import urllib.request
    req = urllib.request.Request(url, headers={"User-Agent": "trackball-buddy-app/" + APP_VERSION,
                                               "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def check_github():
    """Latest release on GitHub: its tag and its version.json (versions + sha256 of every file)."""
    rel = json.loads(http_get("https://api.github.com/repos/%s/releases/latest" % REPO))
    tag = rel["tag_name"]
    man = json.loads(http_get("https://raw.githubusercontent.com/%s/%s/version.json" % (REPO, tag)))
    man["tag"] = tag
    return man


def download_group(man, group):
    """Download one group of files ("firmware" or "app") from the release and check each one's sha256.
    Returns the folder they were saved in, laid out like the app's bundle (boot.py, code.py, lib/...)."""
    import hashlib, shutil
    dest = os.path.join(DOWNLOADS, man["tag"], group)
    tmp = dest + ".part"
    shutil.rmtree(tmp, ignore_errors=True)
    for path, info in man["files"][group].items():
        data = http_get("https://raw.githubusercontent.com/%s/%s/%s" % (REPO, man["tag"], path), timeout=30)
        if hashlib.sha256(data).hexdigest() != info["sha256"]:
            raise ValueError("download of %s is damaged (checksum does not match)" % path)
        out = os.path.join(tmp, info["as"])
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "wb") as f:
            f.write(data)
    shutil.rmtree(dest, ignore_errors=True)
    os.replace(tmp, dest)
    return dest


def adopt_firmware(src):
    """Make downloaded firmware the app's own offline copy (the CircuitPython .uf2 stays as it is)."""
    import shutil
    for name in ("boot.py", "code.py"):
        if os.path.exists(os.path.join(src, name)):
            write_file(os.path.join(src, name), os.path.join(BUNDLE, name))
    if os.path.isdir(os.path.join(src, "lib", "adafruit_hid")):
        shutil.copytree(os.path.join(src, "lib", "adafruit_hid"), os.path.join(BUNDLE, "lib", "adafruit_hid"),
                        dirs_exist_ok=True)


def adopt_app(src):
    """Replace this app's own files with the downloaded ones; the old ones are kept in backups/."""
    import shutil
    bk = os.path.join(HERE, "backups", "app-%s-%s" % (APP_VERSION, time.strftime("%Y%m%d-%H%M%S")))
    os.makedirs(bk, exist_ok=True)
    for name in os.listdir(src):
        if os.path.exists(os.path.join(HERE, name)):
            shutil.copy2(os.path.join(HERE, name), os.path.join(bk, name))
        write_file(os.path.join(src, name), os.path.join(HERE, name))
ANALOG_PINS = ("A0", "A1", "A2", "A3")
WIRING_DEFAULT = {"key1": "D4", "key2": "D3", "key3": "D2", "key4": "D9", "key5": "D10",
                  "x": "A0", "y": "A1", "flip_x": False, "flip_y": False}
KEY_ORDER = ("key1", "key2", "key3", "key4", "key5")


def find_label(label):
    """(device path, mount point or None) of the first drive with this label."""
    try:
        out = subprocess.run(["lsblk", "-J", "-o", "PATH,LABEL,MOUNTPOINTS"], capture_output=True, text=True).stdout
        for dev in json.loads(out).get("blockdevices", []):
            for d in [dev] + dev.get("children", []):
                if d.get("label") == label:
                    mps = [m for m in (d.get("mountpoints") or []) if m]
                    return d["path"], (mps[0] if mps else None)
    except Exception:
        pass
    return None, None


def mount_label(label):
    path, mp = find_label(label)
    if not path or mp:
        return mp
    r = subprocess.run(["udisksctl", "mount", "-b", path], capture_output=True, text=True)
    if r.returncode == 0 and " at " in r.stdout:
        return r.stdout.strip().split(" at ", 1)[1].rstrip(".")
    return find_label(label)[1]


def console_write(chunks):
    """Type into the CircuitPython console (the board's first serial port)."""
    ports = glob.glob("/dev/serial/by-id/*XIAO*-if00")
    if not ports:
        return False
    try:
        fd = os.open(ports[0], os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
        a = termios.tcgetattr(fd)
        a[0] = a[1] = a[3] = 0
        termios.tcsetattr(fd, termios.TCSANOW, a)
        for c, wait in chunks:
            os.write(fd, c)
            time.sleep(wait)
        os.close(fd)
        return True
    except OSError:
        return False


def soft_restart():      # restarts code.py (enough when only code.py or the library changed)
    return console_write([(b"\x03\x03", 0.4), (b"\x04", 0.2)])


def hard_restart():      # full reset (needed when boot.py changed, e.g. on a new board)
    return console_write([(b"\x03\x03", 0.5), (b"\r\nimport microcontroller\r\n", 0.3),
                          (b"microcontroller.reset()\r\n", 0.2)])


def cp_version(drive):
    try:
        with open(os.path.join(drive, "boot_out.txt")) as f:
            first = f.readline()
        return first.split(" on ")[0].replace("Adafruit ", "").strip()
    except OSError:
        return None


def write_file(src, dst):
    import shutil
    shutil.copyfile(src, dst + ".tmp")
    with open(dst + ".tmp", "rb+") as f:
        os.fsync(f.fileno())
    os.replace(dst + ".tmp", dst)


def install_software(drive):
    """Copy boot.py, code.py and the HID library from the bundle. Returns True if boot.py changed."""
    import filecmp, shutil
    boot_changed = not (os.path.exists(os.path.join(drive, "boot.py")) and
                        filecmp.cmp(os.path.join(BUNDLE, "boot.py"), os.path.join(drive, "boot.py"), shallow=False))
    os.makedirs(os.path.join(drive, "lib"), exist_ok=True)
    shutil.copytree(os.path.join(BUNDLE, "lib", "adafruit_hid"), os.path.join(drive, "lib", "adafruit_hid"),
                    dirs_exist_ok=True)
    if boot_changed:
        write_file(os.path.join(BUNDLE, "boot.py"), os.path.join(drive, "boot.py"))
    write_file(os.path.join(BUNDLE, "code.py"), os.path.join(drive, "code.py"))
    os.sync()
    return boot_changed


def backup_config(drive):
    src = os.path.join(drive, "config.json")
    if not os.path.exists(src):
        return None
    import shutil
    os.makedirs(BACKUPS, exist_ok=True)
    dst = os.path.join(BACKUPS, "config-%s.json" % time.strftime("%Y%m%d-%H%M%S"))
    shutil.copyfile(src, dst)
    return dst


def run_bg(work, done):
    """Run work() in a thread, then done(result or exception) on the UI thread."""
    import threading

    def go():
        try:
            r = work()
        except Exception as e:  # noqa: BLE001
            r = e
        GLib.idle_add(lambda: (done(r), False)[1])
    threading.Thread(target=go, daemon=True).start()


class Panel(Gtk.Window):
    """A small window in the app's style, with the device picture on top."""
    def __init__(self, win, title):
        super().__init__(title=title, transient_for=win, modal=True, default_width=560)
        self.win = win
        self.add_css_class("tb")
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin_top=8, margin_bottom=8,
                           margin_start=8, margin_end=8)
        self.set_child(self.box)
        hero = Gtk.Box()
        hero.add_css_class("hero")
        self.picture = Picture(win, clickable=False, scale=0.7)
        self.picture.set_hexpand(True)
        self.picture.set_halign(Gtk.Align.CENTER)
        hero.append(self.picture)
        self.box.append(hero)
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        card.add_css_class("section")
        self.box.append(card)
        self.card = card
        self.step = Gtk.Label(xalign=0, wrap=True)
        self.step.add_css_class("step-title")
        card.append(self.step)
        self.hint = Gtk.Label(xalign=0, wrap=True)
        self.hint.add_css_class("status")
        card.append(self.hint)
        self.buttons = Gtk.Box(spacing=6, halign=Gtk.Align.END)
        self.box.append(self.buttons)
        self.connect("close-request", lambda *_: (self.cleanup(), False)[1])

    def button(self, label, cb, brand=False):
        b = Gtk.Button(label=label)
        b.connect("clicked", lambda *_: cb())
        if brand:
            b.add_css_class("brand")
        self.buttons.append(b)
        return b

    def say(self, step, hint=""):
        self.step.set_text(step)
        self.hint.set_text(hint)
        self.hint.set_visible(bool(hint))

    def cleanup(self):
        pass


class KeyTest(Panel):
    """Press everything once; each input turns green when the board reports it. Nothing is typed."""
    def __init__(self, win):
        super().__init__(win, "Key test")
        self.done = set()
        self.button("Start over", self.restart)
        self.button("Close", self.close, brand=True)
        win.listener = self.on_line
        win.port.send("TEST ON")
        self.update()

    def restart(self):
        self.done.clear()
        self.picture.done.clear()
        self.update()

    def update(self):
        left = [lbl for n, lbl in INPUTS if n not in self.done]
        if left:
            self.say("Press every key once and push the stick in all four directions.",
                     "%d of 9 work.  Still to do: %s.  Nothing is sent to the computer during the test."
                     % (9 - len(left), ", ".join(left)))
        else:
            self.say("✓  All 9 inputs work.", "Every key and all four stick directions answered.")
        self.picture.queue_draw()

    def on_line(self, ln):
        p = ln.split()
        if len(p) == 3 and p[0] == "EV" and p[1] in dict(INPUTS):
            self.picture.set_lit(p[1], p[2] == "down")
            if p[2] == "down":
                self.done.add(p[1])
                self.picture.done.add(p[1])
                self.update()
            return True
        return ln.startswith("OK mode")

    def cleanup(self):
        self.win.port.send("TEST OFF")
        self.win.listener = None


class WiringCheck(Panel):
    """Finds which pin is which: the stick's two analog pins first, then each key's pin."""
    def __init__(self, win):
        super().__init__(win, "Wiring check")
        self.save_btn = None
        self.button("Start over", self.start)
        self.cancel_btn = self.button("Cancel", self.close)
        self.save_btn = self.button("Save wiring", self.save, brand=True)
        self.test_btn = self.button("Key test", self.to_test, brand=True)
        win.listener = self.on_line
        self.start()

    def start(self):
        self.found, self.samples, self.hold, self.tries = {}, [], 0, 0
        self.flip = {"flip_x": False, "flip_y": False}
        self.kidx, self.waiting_up, self.phase = 0, False, "centre"
        self.picture.done.clear()
        self.picture.select(None)
        self.save_btn.set_visible(False)
        self.test_btn.set_visible(False)
        self.cancel_btn.set_label("Cancel")
        self.say("Leave the stick alone for a moment…", "Measuring the stick's centre. Nothing is sent to the "
                 "computer during the check.")
        self.win.port.send("SCAN STICK")

    def on_line(self, ln):
        p = ln.split()
        if p[:1] == ["AN"] and len(p) == 5:
            self.on_an([int(v) for v in p[1:]])
            return True
        if p[:1] == ["PIN"] and len(p) == 3:
            self.on_pin(p[1], p[2])
            return True
        return ln.startswith("OK mode") or ln.startswith("EV ")

    def on_an(self, v):
        if self.phase == "centre":
            self.samples.append(v)
            if len(self.samples) < 24:
                return
            n = len(self.samples)
            self.base = [sum(s[i] for s in self.samples) / n for i in range(4)]
            rng = [max(s[i] for s in self.samples) - min(s[i] for s in self.samples) for i in range(4)]
            self.stable = [i for i in range(4) if rng[i] < 4000 and 6000 < self.base[i] < 60000]
            self.samples = []
            if len(self.stable) < 2:
                self.tries += 1
                self.say("Leave the stick alone for a moment…",
                         "No steady stick found yet (try %d). If this keeps repeating, check the stick's "
                         "power, ground and its two signal wires to A0–A3." % self.tries)
                return
            self.phase = "right"
            self.picture.select("right")
            self.say("Push the stick fully RIGHT and hold it.", "This finds the left–right pin.")
        elif self.phase in ("right", "up"):
            cands = [i for i in self.stable if ANALOG_PINS[i] not in self.found.values()]
            dev = {i: v[i] - self.base[i] for i in cands}
            best = max(cands, key=lambda i: abs(dev[i]))
            self.hold = self.hold + 1 if abs(dev[best]) > 15000 else 0
            if self.hold >= 4:
                axis = "x" if self.phase == "right" else "y"
                self.found[axis] = ANALOG_PINS[best]
                self.flip["flip_" + axis] = dev[best] < 0
                self.picture.done.add(self.phase)
                self.hold = 0
                self.phase = "release_" + self.phase
                self.picture.select(None)
                self.say("Let go of the stick.", "%s found on %s." % (
                    "Left–right" if axis == "x" else "Up–down", ANALOG_PINS[best]))
        elif self.phase.startswith("release_"):
            idx = [ANALOG_PINS.index(self.found[a]) for a in ("x", "y") if a in self.found]
            if all(abs(v[i] - self.base[i]) < 6000 for i in idx):
                if self.phase == "release_right":
                    self.phase = "up"
                    self.picture.select("up")
                    self.say("Push the stick fully UP (towards the top of the Trackball Buddy) and hold it.", "This finds the up–down pin.")
                else:
                    self.phase = "keys"
                    self.picture.done.update(("left", "down"))
                    self.win.port.send("SCAN KEYS %s,%s" % (self.found["x"], self.found["y"]))
                    self.ask_key()

    def ask_key(self):
        k = KEY_ORDER[self.kidx]
        self.picture.select(k)
        self.say("Press key %d." % (self.kidx + 1), "Press it once and let go.")

    def on_pin(self, pin, st):
        if self.phase != "keys":
            return
        if st == "down" and not self.waiting_up:
            owner = next((k for k, v in self.found.items() if v == pin), None)
            if owner:
                self.say("Press key %d." % (self.kidx + 1),
                         "That was %s again (pin %s). Press key %d." % (
                             owner.replace("key", "key "), pin, self.kidx + 1))
                return
            k = KEY_ORDER[self.kidx]
            self.found[k] = pin
            self.picture.done.add(k)
            self.picture.set_lit(k, True)
            self.waiting_up = True
        elif st == "up" and self.waiting_up:
            self.waiting_up = False
            self.picture.set_lit(KEY_ORDER[self.kidx], False)
            self.kidx += 1
            if self.kidx < 5:
                self.ask_key()
            else:
                self.finish()

    def finish(self):
        self.win.port.send("SCAN END")
        self.phase = "done"
        self.picture.select(None)
        self.wiring = dict(self.found)
        self.wiring.update(self.flip)
        old = dict(WIRING_DEFAULT)
        old.update(self.win.cfg.get("wiring") or {})
        lines, changed = [], False
        for i, k in enumerate(KEY_ORDER):
            same = old[k] == self.wiring[k]
            changed |= not same
            lines.append("Key %d → %s%s" % (i + 1, self.wiring[k], "" if same else "   (was %s)" % old[k]))
        for a, lbl in (("x", "Stick left–right"), ("y", "Stick up–down")):
            same = old[a] == self.wiring[a] and old["flip_" + a] == self.wiring["flip_" + a]
            changed |= not same
            lines.append("%s → %s%s%s" % (lbl, self.wiring[a], ", reversed" if self.wiring["flip_" + a] else "",
                                          "" if same else "   (changed)"))
        self.say("Wiring found." + ("  It differs from what the board uses now." if changed else
                                    "  It matches what the board uses now."), "\n".join(lines))
        self.save_btn.set_visible(True)

    def save(self):
        self.win.cfg["wiring"] = self.wiring
        self.win.save()
        self.save_btn.set_visible(False)
        self.test_btn.set_visible(True)
        self.cancel_btn.set_label("Close")
        self.say("✓  Wiring saved on the board.", "Now run the key test to check every key and direction "
                 "with the new wiring.")

    def to_test(self):
        self.close()
        KeyTest(self.win).present()

    def cleanup(self):
        if self.phase != "done":
            self.win.port.send("SCAN END")
        self.win.listener = None


class SetupBoard(Panel):
    """New board: bootloader, CircuitPython, Trackball Buddy software, settings, restart, then wiring."""
    STEPS = ("Put the board in bootloader mode", "Install CircuitPython 11.0.0",
             "Install the Trackball Buddy software", "Write the settings", "Restart the board",
             "Check the wiring")

    def __init__(self, win):
        super().__init__(win, "Set up a new board")
        self.picture.set_visible(True)
        self.marks = []
        steps = Gtk.Grid(column_spacing=8, row_spacing=3, margin_top=4)
        for i, s in enumerate(self.STEPS):
            m = Gtk.Label(label="○", width_chars=2)
            m.add_css_class("pending")
            t = Gtk.Label(label="%d.  %s" % (i + 1, s), xalign=0)
            t.add_css_class("pending")
            steps.attach(m, 0, i, 1, 1)
            steps.attach(t, 1, i, 1, 1)
            self.marks.append((m, t))
        self.card.append(steps)
        opts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, margin_top=6)
        self.opt_default = Gtk.CheckButton(label="Settings: the defaults (joystick as arrow keys)")
        self.opt_copy = Gtk.CheckButton(label="Settings: a copy of my current profiles")
        self.opt_copy.set_group(self.opt_default)
        self.opt_default.set_active(True)
        opts.append(self.opt_default)
        opts.append(self.opt_copy)
        self.opts = opts
        self.card.append(opts)
        self.button("Cancel", self.close)
        self.skip_btn = self.button("It already has CircuitPython 11", self.skip)
        self.start_btn = self.button("Start", self.start, brand=True)
        self.wire_btn = self.button("Wiring check", self.to_wiring, brand=True)
        self.wire_btn.set_visible(False)
        self.timer, self.cur = None, -1
        self.say("Set up a new XIAO RP2040, or reinstall one.",
                 "Plug in only the board you want to set up. Everything needed is stored with this app, "
                 "so no internet is used. Any settings already on the board are backed up on this computer "
                 "first. The wiring is checked at the end, because each board can be wired differently.")

    def mark(self, i, state):
        m, t = self.marks[i]
        for c in ("pending", "ok", "bad", "current"):
            m.remove_css_class(c)
            t.remove_css_class(c)
        sym = {"pending": "○", "current": "●", "ok": "✓", "bad": "✗"}[state]
        m.set_text(sym)
        m.add_css_class(state)
        t.add_css_class(state)

    def go(self, i):
        for j in range(len(self.STEPS)):
            if j < i:
                self.mark(j, "ok")
        self.cur = i
        self.mark(i, "current")

    def fail(self, msg):
        self.mark(self.cur, "bad")
        self.say("Stopped: " + msg, "Fix the problem, then press Start again.")
        self.start_btn.set_visible(True)
        self.start_btn.set_label("Start again")
        self.skip_btn.set_visible(True)
        self.stop_timer()

    def stop_timer(self):
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = None

    def every(self, ms, fn):
        self.stop_timer()
        self.t0 = time.time()
        self.timer = GLib.timeout_add(ms, fn)

    def lock(self):
        self.start_btn.set_visible(False)
        self.skip_btn.set_visible(False)
        self.opts.set_sensitive(False)

    # step 1: wait for the bootloader drive
    def start(self):
        self.lock()
        self.go(0)
        self.say("Hold the B button on the XIAO and plug it in.",
                 "Or, if it is already plugged in: hold B, tap R, then let go of B. A drive named RPI-RP2 "
                 "appears; the app continues by itself.")
        self.every(500, self.wait_bootloader)

    def wait_bootloader(self):
        mp = mount_label("RPI-RP2")
        if not mp:
            return True
        try:
            with open(os.path.join(mp, "INFO_UF2.TXT")) as f:
                info = f.read()
        except OSError:
            return True
        if "RPI-RP2" not in info:
            self.fail("the RPI-RP2 drive does not look like an RP2040 bootloader.")
            return False
        self.timer = None
        self.install_cp(mp)
        return False

    # step 2: CircuitPython
    def install_cp(self, mp):
        self.go(1)
        self.say("Installing CircuitPython…", "The board restarts by itself afterwards. Do not unplug it.")
        uf2 = glob.glob(os.path.join(BUNDLE, "*.uf2"))
        if not uf2:
            self.fail("the CircuitPython file is missing from the app's bundle folder.")
            return

        def work():
            import shutil
            try:
                shutil.copyfile(uf2[0], os.path.join(mp, os.path.basename(uf2[0])))
                os.sync()
            except OSError:
                pass            # the board often restarts before the copy has fully closed: that is normal
            return True
        run_bg(work, lambda r: self.every(700, self.wait_circuitpy))

    def wait_circuitpy(self):
        if time.time() - self.t0 > 90:
            self.fail("the CIRCUITPY drive did not appear within 90 seconds. Unplug and replug the board.")
            return False
        if find_label("RPI-RP2")[0]:
            return True
        mp = mount_label("CIRCUITPY")
        if not mp or not os.path.exists(os.path.join(mp, "boot_out.txt")):
            return True
        self.timer = None
        self.install_sw(mp)
        return False

    def skip(self):
        mp = mount_label("CIRCUITPY")
        v = cp_version(mp) if mp else None
        if not mp:
            self.say("No CircuitPython board found.", "Plug the board in normally (without holding B), wait a "
                     "few seconds, then try again. Otherwise press Start.")
            return
        if not v or "11." not in v:
            self.say("This board runs %s." % (v or "an unknown version"),
                     "Press Start to install CircuitPython 11.0.0 instead.")
            return
        self.lock()
        self.mark(0, "ok")
        self.mark(1, "ok")
        self.install_sw(mp)

    # step 3 + 4: software and settings
    def install_sw(self, mp):
        self.go(2)
        v = cp_version(mp) or "?"
        self.say("Installing the Trackball Buddy software…", "Board: %s." % v)
        if self.opt_copy.get_active():
            cfg = {"version": 1, "active": self.win.cfg.get("active"),
                   "profiles": json.loads(json.dumps(self.win.cfg["profiles"]))}
        else:
            cfg = default_config()

        def work():
            bk = backup_config(mp)
            install_software(mp)
            GLib.idle_add(lambda: (self.go(3), False)[1])
            path = os.path.join(mp, "config.json")
            with open(path + ".tmp", "w") as f:       # the wiring is left out: it is checked at the end
                json.dump(cfg, f, indent=1)
                f.flush()
                os.fsync(f.fileno())
            os.replace(path + ".tmp", path)
            os.sync()
            return bk
        run_bg(work, self.after_sw)

    def after_sw(self, r):
        if isinstance(r, Exception):
            self.fail("copying to the board failed: %s" % r)
            return
        self.backup = r
        # step 5: restart
        self.go(4)
        self.say("Restarting the board…", "Backup of its old settings: %s" % r if r else "")
        hard_restart()
        self.win.fw = None
        self.every(1000, self.wait_ready)

    def wait_ready(self):
        if time.time() - self.t0 > 40:
            self.fail("the board did not answer after restarting. Unplug and replug it, then use "
                      "Update firmware.")
            return False
        if not glob.glob("/dev/serial/by-id/*XIAO*-if02"):
            return True
        self.win.port.close()
        self.win.port.send("PING")
        if self.win.fw == bundle_fw():
            self.timer = None
            self.win.load_from_device()
            self.go(5)
            self.say("The board is ready. Now check its wiring.",
                     "Each board can be wired differently. The wiring check finds which pin each key and "
                     "the stick are on, then the key test proves every input works.")
            self.wire_btn.set_visible(True)
            return False
        return True

    def to_wiring(self):
        self.mark(5, "ok")
        self.close()
        WiringCheck(self.win).present()

    def cleanup(self):
        self.stop_timer()


class App(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="local.trackballbuddy.settings")
        Gtk.Window.set_default_icon_name("trackball-buddy-tb")

    def do_activate(self):
        (self.get_active_window() or Win(self)).present()


if __name__ == "__main__":
    sys.exit(App().run(sys.argv))
