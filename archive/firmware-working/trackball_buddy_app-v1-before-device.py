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
    def __init__(self, win):
        super().__init__()
        self.win, self.lit, self.sel = win, set(), None
        try:
            self.img = cairo.ImageSurface.create_from_png(IMAGE)
        except Exception:
            self.img = None
        self.iw, self.ih = (self.img.get_width(), self.img.get_height()) if self.img else (600, 544)
        self.stick_dirs = _stick_dirs()
        self.set_content_width(int(self.iw * UI_SCALE))
        self.set_content_height(int(self.ih * UI_SCALE))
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
            cr.set_source_rgba(*((1.0, 0.85, 0.2, 0.95) if on else (0.08, 0.08, 0.1, 0.72)))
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
            cr.set_source_rgba(*((1.0, 0.85, 0.2, 0.95) if on else (0.08, 0.08, 0.1, 0.7)))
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
        lower.append(side)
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

    # ---- live view of presses
    def poll(self):
        for ln in self.port.lines():
            parts = ln.split()
            if len(parts) == 3 and parts[0] == "EV" and parts[1] in self.rows:
                self.rows[parts[1]].flash(parts[2] == "down")
                self.picture.set_lit(parts[1], parts[2] == "down")
            elif ln.startswith("ERR"):
                self.update_status("Device: " + ln)
        return True


class App(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="local.trackballbuddy.settings")

    def do_activate(self):
        (self.get_active_window() or Win(self)).present()


if __name__ == "__main__":
    sys.exit(App().run(sys.argv))
