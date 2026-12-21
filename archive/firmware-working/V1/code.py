# Trackball Buddy firmware v1 (2026-12-21). Reads /config.json (written by the settings app on the PC).
# Inputs: 5 keys (pull-up, to GND) + 4-way analog stick. Actions: keys (held while pressed), media, text.
# Data serial (boot.py): app sends RELOAD / PING; firmware sends "EV <input> down|up" and "OK ..." / "ERR ...".
import time, json, board, digitalio, analogio, usb_cdc, supervisor
from adafruit_hid.keyboard import Keyboard
from adafruit_hid.keycode import Keycode
from adafruit_hid.consumer_control import ConsumerControl
from adafruit_hid.consumer_control_code import ConsumerControlCode
import usb_hid

supervisor.runtime.autoreload = False          # the app writes config.json, then sends RELOAD

KEY_PINS = (("key1", board.D4), ("key2", board.D3), ("key3", board.D2), ("key4", board.D9), ("key5", board.D10))
ENTER, LEAVE = 14000, 9000                     # stick thresholds from centre (raw 0..65535), with hysteresis
DEFAULT = {"version": 1, "active": "Default", "profiles": [{"name": "Default", "map": {
    "up": {"type": "keys", "keys": ["UP_ARROW"]}, "down": {"type": "keys", "keys": ["DOWN_ARROW"]},
    "left": {"type": "keys", "keys": ["LEFT_ARROW"]}, "right": {"type": "keys", "keys": ["RIGHT_ARROW"]}}}]}

data = usb_cdc.data
def say(msg):
    if data is not None and data.connected:
        try: data.write((msg + "\n").encode())
        except Exception: pass
    print(msg)

kbd = Keyboard(usb_hid.devices)
cc = ConsumerControl(usb_hid.devices)
layout = None
def get_layout():
    global layout
    if layout is None:
        from adafruit_hid.keyboard_layout_us import KeyboardLayoutUS
        layout = KeyboardLayoutUS(kbd)
    return layout

keys = []
for name, pin in KEY_PINS:
    d = digitalio.DigitalInOut(pin); d.direction = digitalio.Direction.INPUT; d.pull = digitalio.Pull.UP
    keys.append((name, d))
jx, jy = analogio.AnalogIn(board.A0), analogio.AnalogIn(board.A1)
def _avg(a): return sum(a.value for _ in range(32)) // 32
cx, cy = _avg(jx), _avg(jy)                    # centre measured at start-up (stick must be untouched)
if abs(cx - 32768) > 8000 or abs(cy - 32768) > 8000: cx, cy = 32768, 32768

def compile_action(a):
    t = (a or {}).get("type", "none")
    if t == "keys":
        codes = []
        for n in a.get("keys", []):
            c = getattr(Keycode, n, None)
            if c is None: say("ERR unknown key " + n)
            else: codes.append(c)
        return ("keys", codes) if codes else ("none", None)
    if t == "media":
        c = getattr(ConsumerControlCode, a.get("code", ""), None)
        if c is None: say("ERR unknown media " + str(a.get("code"))); return ("none", None)
        return ("media", c)
    if t == "text":
        return ("text", a.get("text", ""))
    return ("none", None)

actions = {}
active_name = "?"
def load():
    global actions, active_name
    try:
        with open("/config.json") as f: cfg = json.load(f)
    except Exception as e:
        cfg = DEFAULT; say("OK no config.json, using default arrows (" + str(e) + ")")
    profs = cfg.get("profiles", [])
    prof = profs[0] if profs else DEFAULT["profiles"][0]
    for p in profs:
        if p.get("name") == cfg.get("active"): prof = p
    active_name = prof.get("name", "?")
    m = prof.get("map", {})
    actions = {n: compile_action(m.get(n)) for n in ("key1", "key2", "key3", "key4", "key5", "up", "down", "left", "right")}
    say("OK active " + active_name)

def do(name, down):
    kind, val = actions.get(name, ("none", None))
    try:
        if kind == "keys":
            if down: kbd.press(*val)
            else: kbd.release(*val)
        elif kind == "media":
            if down: cc.press(val)
            else: cc.release()
        elif kind == "text" and down and val:
            get_layout().write(val)
    except Exception as e:
        say("ERR " + name + " " + str(e))
    say("EV " + name + (" down" if down else " up"))

def stick_dir(cur):
    x, y = jx.value - cx, jy.value - cy
    mag = max(abs(x), abs(y))
    if cur and mag > LEAVE:
        if cur in ("left", "right") and abs(x) >= abs(y) * 0.7: return cur
        if cur in ("up", "down") and abs(y) >= abs(x) * 0.7: return cur
    if mag < (LEAVE if cur else ENTER): return None
    if abs(x) > abs(y): return "right" if x > 0 else "left"
    return "up" if y > 0 else "down"

load()
state = {n: False for n, _ in keys}
stick = None
buf = b""
while True:
    for n, d in keys:
        pressed = not d.value
        if pressed != state[n]:
            state[n] = pressed; do(n, pressed)
    s = stick_dir(stick)
    if s != stick:
        if stick: do(stick, False)
        if s: do(s, True)
        stick = s
    if data is not None and data.in_waiting:
        buf += data.read(data.in_waiting)
        while b"\n" in buf:
            line, buf = buf.split(b"\n", 1)
            cmd = line.decode().strip()
            if cmd == "RELOAD":
                kbd.release_all()
                try: cc.release()
                except Exception: pass
                if stick: stick = None
                for n in state: state[n] = False
                load()
            elif cmd == "PING":
                say("PONG " + active_name)
    time.sleep(0.005)
