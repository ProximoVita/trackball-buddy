# Trackball Buddy - PIN SCAN: watches every free digital pin (pull-up), prints changes. No keystrokes.
import time, board, digitalio
NAMES = ["D2", "D3", "D4", "D5", "D6", "D7", "D8", "D9", "D10"]
pins = {}
for n in NAMES:
    d = digitalio.DigitalInOut(getattr(board, n)); d.direction = digitalio.Direction.INPUT; d.pull = digitalio.Pull.UP
    pins[n] = d
print("PIN SCAN ready")
last = {}
while True:
    now = {n: d.value for n, d in pins.items()}
    for n, v in now.items():
        if last.get(n) is not None and last[n] != v:
            print(n, "->", "LOW (pressed)" if not v else "high (released)")
    last = now
    time.sleep(0.01)
