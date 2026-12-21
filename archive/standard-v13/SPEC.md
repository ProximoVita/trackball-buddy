# Trackball macro dock: standard v13 (2026-12-05)

The baseline we iterate from. Regenerate with `python3 gen_dock.py 120` (writes dock-concept-all.3mf next to the script).

Reference trackball: ProtoArc EM01 NL at max tilt (20 deg hinge), right hand.

| Item | Value |
|---|---|
| Body | one piece, 145 x 157 x 35 mm, sits on the desk, fits the P2S bed |
| Section | 24 mm wide x 35 mm tall everywhere (level top), 2 mm walls; rounds 0.8 / 0.8 / 2.5 / 4 / 9 mm |
| Shape | straight thumb run parallel to the EM01 side, ~27 mm-radius arc corner, straight front run parallel to the EM01 front edge (6.9 deg); 10 mm rounded end caps |
| Thumb keys 1, 2, 4 | MX, 22 mm pitch, 57 deg face, 22 mm high, 20 mm from the EM01 (incl. hinge base) |
| Front: key 3, stick, key 5 | 75 deg face, 22 mm high, 24-26 mm apart, 7 mm from the EM01 |
| Ends | outer key centre 11 mm from the start of each end cap |
| Electronics (planned) | RP2040-Zero (or ESP32-S3 / XIAO / Pico), 5 keys + 2 analog; board + USB-C in the empty corner section |
| Accent | orange PLA line along the outer top edge; charcoal body |

Key parameters in gen_dock.py: WIDTH 24, TOP 35, LIP 9, THUMB_ANG 57, FRONT_ANG 75, THUMB_X0 -79.2, BEND_R 35, FRONT_EXT 24, END_MARGIN 11.
