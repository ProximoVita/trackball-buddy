# Trackball Buddy firmware v2 (2026-12-21). Reads /config.json (written by the settings app on the PC).
# Inputs: 5 keys (pull-up, to GND) + 4-way analog stick. Actions: keys (held while pressed), media, text.
# The wiring (which pin is which key, which analog pin is which stick axis) is in config.json "wiring",
# so a board wired differently is fixed from the app's Wiring check, without editing this file.
# Data serial (boot.py) commands from the app:
#   PING            -> "PONG <active profile> fw=2 mode=<run|test|stick|keys>"
#   RELOAD          re-read config.json (profiles and wiring)
#   TEST ON / OFF   key test: report presses ("EV ...") but send nothing to the computer
#   SCAN STICK      stream "AN a0 a1 a2 a3" (raw analog of A0..A3) about 20 times a second
#   SCAN KEYS A0,A1 report "PIN Dn down|up" for every digital pin except the ones listed (the stick)
#   SCAN END        back to normal use (also after 10 s without any command from the app)
import time, json, board, digitalio, analogio, usb_cdc, supervisor, usb_hid
from adafruit_hid.keyboard import Keyboard
from adafruit_hid.keycode import Keycode
from adafruit_hid.consumer_control import ConsumerControl
from adafruit_hid.consumer_control_code import ConsumerControlCode

FW = 2
supervisor.runtime.autoreload = False          # the app writes config.json, then sends RELOAD

INPUT_NAMES = ("key1", "key2", "key3", "key4", "key5", "up", "down", "left", "right")
DIGITAL = ("D0", "D1", "D2", "D3", "D4", "D5", "D6", "D7", "D8", "D9", "D10")
ANALOG = ("A0", "A1", "A2", "A3")
A_TO_D = {"A0": "D0", "A1": "D1", "A2": "D2", "A3": "D3"}   # on the XIAO RP2040 these are the same pins
WIRING_DEFAULT = {"key1": "D4", "key2": "D3", "key3": "D2", "key4": "D9", "key5": "D10",
                  "x": "A0", "y": "A1", "flip_x": False, "flip_y": False}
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

# ---------------------------------------------------------------- pins
held = []                                      # every pin object in use, so a mode change can free them all
def free_pins():
    global held
    for p in held:
        try: p.deinit()
        except Exception: pass
    held = []

def dig(name):
    d = digitalio.DigitalInOut(getattr(board, name))
    d.direction = digitalio.Direction.INPUT
    d.pull = digitalio.Pull.UP
    held.append(d)
    return d

def ana(name):
    a = analogio.AnalogIn(getattr(board, name))
    held.append(a)
    return a

def check_wiring(w):
    w2 = dict(WIRING_DEFAULT)
    w2.update(w or {})
    used = []
    for k in ("key1", "key2", "key3", "key4", "key5"):
        if w2[k] not in DIGITAL: raise ValueError(k + " pin " + str(w2[k]))
        used.append(w2[k])
    for k in ("x", "y"):
        if w2[k] not in ANALOG: raise ValueError(k + " pin " + str(w2[k]))
        used.append(A_TO_D[w2[k]])
    if len(set(used)) != len(used): raise ValueError("a pin is used twice")
    return w2

keys, jx, jy, cx, cy, wiring = [], None, None, 32768, 32768, dict(WIRING_DEFAULT)
def setup_run():
    global keys, jx, jy, cx, cy
    free_pins()
    keys = [(k, dig(wiring[k])) for k in ("key1", "key2", "key3", "key4", "key5")]
    jx, jy = ana(wiring["x"]), ana(wiring["y"])
    cx = sum(jx.value for _ in range(32)) // 32   # centre measured now (stick must be untouched)
    cy = sum(jy.value for _ in range(32)) // 32
    if abs(cx - 32768) > 8000 or abs(cy - 32768) > 8000: cx, cy = 32768, 32768

# ---------------------------------------------------------------- profiles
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
    global actions, active_name, wiring
    try:
        with open("/config.json") as f: cfg = json.load(f)
    except Exception as e:
        cfg = DEFAULT; say("OK no config.json, using default arrows (" + str(e) + ")")
    try:
        wiring = check_wiring(cfg.get("wiring"))
    except Exception as e:
        wiring = dict(WIRING_DEFAULT); say("ERR wiring in config.json ignored: " + str(e))
    profs = cfg.get("profiles", [])
    prof = profs[0] if profs else DEFAULT["profiles"][0]
    for p in profs:
        if p.get("name") == cfg.get("active"): prof = p
    active_name = prof.get("name", "?")
    m = prof.get("map", {})
    actions = {n: compile_action(m.get(n)) for n in INPUT_NAMES}
    setup_run()
    say("OK active " + active_name)

mode = "run"                                   # run | test | stick | keys
def release_all():
    kbd.release_all()
    try: cc.release()
    except Exception: pass

def do(name, down):
    if mode == "run":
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
    if wiring["flip_x"]: x = -x
    if wiring["flip_y"]: y = -y
    mag = max(abs(x), abs(y))
    if cur and mag > LEAVE:
        if cur in ("left", "right") and abs(x) >= abs(y) * 0.7: return cur
        if cur in ("up", "down") and abs(y) >= abs(x) * 0.7: return cur
    if mag < (LEAVE if cur else ENTER): return None
    if abs(x) > abs(y): return "right" if x > 0 else "left"
    return "up" if y > 0 else "down"

# ---------------------------------------------------------------- scan modes (wiring check)
scan_an, scan_pins, scan_state, scan_t = [], [], {}, 0.0
def start_scan_stick():
    global scan_an, scan_t
    free_pins()
    scan_an = [ana(a) for a in ANALOG]
    scan_t = 0.0

def start_scan_keys(exclude):
    global scan_pins, scan_state
    free_pins()
    skip = [A_TO_D.get(e, e) for e in exclude]
    scan_pins = [(n, dig(n)) for n in DIGITAL if n not in skip]
    time.sleep(0.02)
    scan_state = {n: d.value for n, d in scan_pins}

state, stick = {}, None
def reset_inputs():
    global state, stick
    release_all()
    state = {n: False for n, _ in keys}
    stick = None

last_cmd = time.monotonic()
def handle(cmd):
    global mode, last_cmd
    last_cmd = time.monotonic()
    parts = cmd.split()
    if not parts: return
    c = parts[0]
    if c == "RELOAD":
        mode = "run" if mode in ("stick", "keys") else mode
        release_all(); load(); reset_inputs()
    elif c == "PING":
        say("PONG " + active_name + " fw=" + str(FW) + " mode=" + mode)
    elif c == "TEST" and len(parts) > 1:
        if mode in ("stick", "keys"): setup_run()
        mode = "test" if parts[1] == "ON" else "run"
        reset_inputs(); say("OK mode " + mode)
    elif c == "SCAN" and len(parts) > 1:
        release_all()
        if parts[1] == "STICK":
            mode = "stick"; start_scan_stick()
        elif parts[1] == "KEYS":
            mode = "keys"; start_scan_keys(parts[2].split(",") if len(parts) > 2 else [])
        else:
            mode = "run"; setup_run(); reset_inputs()
        say("OK mode " + mode)
    elif c == "WIRING":
        say("WIRING " + json.dumps(wiring))
    else:
        say("ERR unknown command " + cmd)

load()
reset_inputs()
buf = b""
while True:
    if mode in ("run", "test"):
        for n, d in keys:
            pressed = not d.value
            if pressed != state[n]:
                state[n] = pressed; do(n, pressed)
        s = stick_dir(stick)
        if s != stick:
            if stick: do(stick, False)
            if s: do(s, True)
            stick = s
    elif mode == "stick":
        now = time.monotonic()
        if now - scan_t >= 0.05:
            scan_t = now
            say("AN " + " ".join(str(sum(a.value for _ in range(8)) // 8) for a in scan_an))
    elif mode == "keys":
        for n, d in scan_pins:
            v = d.value
            if v != scan_state[n]:
                time.sleep(0.01)                   # debounce: must still be changed 10 ms later
                if d.value == v:
                    scan_state[n] = v
                    say("PIN " + n + (" up" if v else " down"))
    if mode != "run" and time.monotonic() - last_cmd > 10:
        handle("SCAN END"); say("OK back to normal use: the app stopped answering")   # never stay silent
    if data is not None and data.in_waiting:
        buf += data.read(data.in_waiting)
        while b"\n" in buf:
            line, buf = buf.split(b"\n", 1)
            try:
                handle(line.decode().strip())
            except Exception as e:
                say("ERR " + str(e))
    time.sleep(0.005)
