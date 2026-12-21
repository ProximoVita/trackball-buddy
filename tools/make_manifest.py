#!/usr/bin/env python3
"""Writes version.json: the versions and sha256 of every file the app's update check downloads.
Run it from the top of the project after changing the app or the firmware, then commit and make a release."""
import hashlib, json, os, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def sha(p):
    with open(os.path.join(ROOT, p), "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()
app = open(os.path.join(ROOT, "app", "trackball_buddy_app.py")).read()
fw = open(os.path.join(ROOT, "firmware", "code.py")).read()
files = {"firmware": {}, "app": {}}
for name in ("boot.py", "code.py"):
    files["firmware"]["firmware/" + name] = {"as": name, "sha256": sha("firmware/" + name)}
lib = "app/bundle/lib/adafruit_hid"
for name in sorted(os.listdir(os.path.join(ROOT, lib))):
    files["firmware"][lib + "/" + name] = {"as": "lib/adafruit_hid/" + name, "sha256": sha(lib + "/" + name)}
for name in ("trackball_buddy_app.py", "device.png", "icon.png"):
    files["app"]["app/" + name] = {"as": name, "sha256": sha("app/" + name)}
man = {"app": re.search(r'^APP_VERSION = "([^"]+)"', app, re.M).group(1),
       "firmware": int(re.search(r"^FW = (\d+)", fw, re.M).group(1)), "files": files}
with open(os.path.join(ROOT, "version.json"), "w") as f:
    json.dump(man, f, indent=1)
print("version.json: app", man["app"], "firmware", man["firmware"])
