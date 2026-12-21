# Trackball Buddy

<img src="app/icon.png" width="128" alt="Trackball Buddy icon">

A 3D-printed macro dock that sits beside a thumb trackball: **5 mechanical keys and an analog thumbstick**,
driven by a **Seeed XIAO RP2040** running CircuitPython, with a desktop app to set what every key does.

**Print it:** [Trackball Buddy on MakerWorld](https://makerworld.com/en/models/3880045-trackball-buddy-macro-dock-5-keys-thumbstick), with all the print files, photos of the printed build and a Bambu Lab P2S print profile.

![Trackball Buddy settings app](pictures/app/main-window.png)

### The printed build

<p>
<img src="pictures/build/trackball-buddy-build-1.jpg" width="32%" alt="Trackball Buddy from above, with a trackball">
<img src="pictures/build/trackball-buddy-build-2.jpg" width="32%" alt="Trackball Buddy from the side">
<img src="pictures/build/trackball-buddy-build-3.jpg" width="32%" alt="Trackball Buddy, USB-C side">
</p>
<p>
<img src="pictures/build/trackball-buddy-build-4.jpg" width="32%" alt="Trackball Buddy from above">
<img src="pictures/build/trackball-buddy-build-5.jpg" width="32%" alt="Trackball Buddy keys and thumbstick close up">
</p>

## What is in here

| Folder | Contents |
|---|---|
| [`print/`](print) | The current print set (v16z2): dock body, base plate, top inlay, 5 key frames, JS16 joystick cartridge (front + back, snap-fit) and face insert, as STL. `trackball-buddyV1.3mf` is the Bambu Studio project; `gen_print.py` generates the parts. |
| [`keycaps/`](keycaps) | 4 paddle keycap styles and the JS16 thumb cap, with their generators. |
| [`under-plate/`](under-plate) | The plate the dock and trackball sit on. |
| [`xiao-cradle/`](xiao-cradle) | Base plate with a cradle and keeper for the XIAO RP2040. |
| [`firmware/`](firmware) | CircuitPython firmware (`code.py`, `boot.py`) and the default `config.json`. |
| [`app/`](app) | The settings app (Python, GTK 4) and its offline bundle: CircuitPython 11.0.0 for the XIAO RP2040, the Adafruit HID library, the firmware. |
| [`docs/`](docs) | Wiring guide (HTML + PDF), cabling and concept mock-ups. |
| [`pictures/`](pictures) | App screenshots and design renders. |
| [`archive/`](archive) | Every earlier design version (concept v1 to v22, print v1 to v16), kept for history. |

## Hardware

- Seeed Studio XIAO RP2040
- 5 MX-style switches (hot-swap), keycaps from `keycaps/`
- JS16 analog thumbstick module
- 5 M3 heat-set inserts (M3 x 6 x 5 mm, or ruthex M3 x 5.7) and 5 M3 x 8 countersunk screws for the base plate

Wiring (the default in the firmware; a different wiring is found and saved by the app's **Wiring check**):

| Input | XIAO pin |
|---|---|
| Key 1 (nearest the wrist) | D4 |
| Key 2 | D3 |
| Key 3 | D2 |
| Key 4 (left of the stick) | D9 |
| Key 5 (right of the stick) | D10 |
| Stick left–right | A0 (right = high) |
| Stick up–down | A1 (up = high) |

Keys switch to GND (internal pull-ups). The stick is powered from 3V3 and GND.

## The settings app

Linux, Python 3 with GTK 4 (PyGObject) and pycairo. Install with `app/install.sh`.

- **Profiles:** assign each key and stick direction a key or shortcut (with Record), a media key, or text to
  type. The settings are stored on the board, so the Trackball Buddy works on any computer without the app.
- **Live picture:** each key lights up on the device picture while it is pressed.
- **Device panel:**
  - *Wiring check* finds which pin each key and stick axis is on (and a reversed stick) and saves it.
  - *Key test* checks every key and direction; nothing is typed during the test.
  - *Update firmware* installs the firmware from the app; profiles and wiring stay on the board.
  - *Set up new board* installs CircuitPython, the firmware and settings on a fresh XIAO, offline, then
    runs the wiring check.

| Set up a new board | Wiring check | Key test |
|---|---|---|
| ![](pictures/app/set-up-new-board.png) | ![](pictures/app/wiring-check.png) | ![](pictures/app/key-test.png) |

## Install

Download **TrackballBuddy-x86_64.AppImage** from the [latest release](https://github.com/ProximoVita/trackball-buddy/releases/latest),
make it executable and run it. On first start it installs the app to `~/.local/share/trackball-buddy` with a menu entry,
so later updates from GitHub work. It needs Python 3 with GTK 4 (PyGObject) and pycairo. `app/install.sh` does the same from a clone.

## Updates

The app checks this project's latest **GitHub release** (at start and every 6 hours) and shows in its Device
panel whether newer firmware or a newer app is available. *Update firmware* then downloads the firmware,
checks every file against the release's `version.json` (SHA-256), and installs it; *Update app* replaces the
app the same way (the old one is kept in `backups/`) and restarts it. Without internet the app uses its stored copy.

To publish a new version: change `APP_VERSION` in the app and/or `FW` in `firmware/code.py`, copy the new
`code.py` to `app/bundle/`, run `tools/make_manifest.py`, commit, then make a release with a new tag.

## Firmware by hand

1. Hold **B** on the XIAO while plugging it in; copy `app/bundle/circuitpython-xiao-rp2040-11.0.0.uf2` to the
   `RPI-RP2` drive.
2. Copy `firmware/boot.py`, `firmware/code.py`, `firmware/config.json` and `app/bundle/lib/` to the
   `CIRCUITPY` drive, then unplug and replug it.

The firmware talks to the app over a second USB serial port (`boot.py` turns it on):
`PING`, `RELOAD`, `TEST ON/OFF`, `SCAN STICK`, `SCAN KEYS`, `SCAN END`, `WIRING`.

## Licence

Everything made for this project (3D models, generators, firmware, app, docs and pictures) is dedicated to the
public domain under [CC0 1.0](LICENSE): copy, change, sell or build on it however you like, no credit needed.

## Third-party files

These keep their own licences:


- CircuitPython (`app/bundle/*.uf2`): © Adafruit Industries and contributors, MIT licence.
- Adafruit HID library (`app/bundle/lib/adafruit_hid`): © Adafruit Industries, MIT licence.
