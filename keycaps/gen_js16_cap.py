# JS16 thumbstick cap with its own stem, styled to sit with the paddle keycaps.
# JS16 datasheet: DOUBLE-D shaft d4.0, two flats 3.00 across (+-1.5 from axis), 5.0 long; stick tilts 30 deg; bezel hole 14 mm.
# Prints upright, no supports: the flare under the dish is 45 deg.
import sys, numpy as np, manifold3d as m3, trimesh
# v6: usage: gen_js16_cap.py <radial fit mm> <dimples 1-3> <out.stl>
SHAFT_D, SHAFT_FLAT, SHAFT_L = 4.0, 3.0, 10.5   # v13: bore 2.5 mm deeper (10.8 deep; 1.7 roof under the dish)
FIT = float(sys.argv[1]) if len(sys.argv) > 1 else 0.05   # radial clearance on the bore (v6 sizes: 0.10 / 0.15 / 0.20)
N_DIMPLE = int(sys.argv[2]) if len(sys.argv) > 2 else 0
OUT = sys.argv[3] if len(sys.argv) > 3 else 'js16-thumb-cap.stl'
STEM_R, STEM_H = 5.0, 6.5      # v13: stem 2.5 mm shorter (was 9); neck still 10 mm across
CAP_R = 10.0                   # v2: flared out to a 20 mm dish (was 16)
RIM_H, DISH = 1.6, 1.25        # rim band height, dish depth
z_flare = STEM_H + (CAP_R - STEM_R)          # 45 deg flare
z_top = z_flare + RIM_H + 0.65
# v4: raised LIP round the dish - the rim band rises LIP_H above the dish edge, rounded top, sloped inner wall
LIP_H, LIP_W, LIP_RO, LIP_RI = 1.2, 1.4, 0.6, 0.6
z_lip = z_top + LIP_H                          # top of the lip
pts = [(0, 0), (STEM_R - 0.4, 0), (STEM_R, 0.4), (STEM_R, STEM_H), (CAP_R, z_flare)]
for a in np.linspace(0, np.pi/2, 8):           # outer top corner of the lip
    pts.append((CAP_R - LIP_RO + LIP_RO*np.cos(a), z_lip - LIP_RO + LIP_RO*np.sin(a)))
for a in np.linspace(np.pi/2, np.pi, 8)[1:]:   # inner top corner of the lip
    pts.append((CAP_R - LIP_W + LIP_RI + LIP_RI*np.cos(a), z_lip - LIP_RI + LIP_RI*np.sin(a)))
R_IN = CAP_R - LIP_W - 0.6                     # inner wall slopes down to the dish edge
for r in np.linspace(R_IN, 0, 30):             # concave dish
    pts.append((r, z_top - DISH*(1 - (r/R_IN)**2)))
pts = [(max(r, 0.0), z) for r, z in pts]
cap = m3.Manifold.revolve(m3.CrossSection([[(r, z) for r, z in pts]]), 192)
# v5: DOUBLE-D bore (two flats, 3.00 across) per the JS16 datasheet - v4 had a single D, wrong
br = SHAFT_D/2 + FIT
fh = SHAFT_FLAT/2 + FIT                         # each flat sits 1.5 (+fit) from the axis
def dd(r, h, z0, f):                            # round bar r with two flats at +-f along x
    c = m3.Manifold.cylinder(h, r, r, 96).translate([0, 0, z0])
    return c ^ m3.Manifold.cube([2*f, 20, h + 2]).translate([-f, -10, z0 - 1])
bore = dd(br, SHAFT_L + 0.3 + 1, -1, fh)
lead = m3.Manifold.cylinder(0.5, br + 0.4, br, 96) ^ m3.Manifold.cube([2*(fh + 0.4), 20, 2]).translate([-(fh + 0.4), -10, -1])  # 0.4 lead-in chamfer
cap = cap - bore - lead
# ---- v3 grip texture ----
# v5: dish grooves REMOVED (smooth dish, lip kept); flutes round the rim band kept
N_FLUTE, FR = 40, 0.45
flutes = [m3.Manifold.cylinder(z_lip - LIP_RO - z_flare - 0.25, FR, FR, 16).translate([CAP_R, 0, z_flare + 0.25]).rotate([0, 0, i*360/N_FLUTE]) for i in range(N_FLUTE)]
cap = cap - m3.Manifold.batch_boolean(flutes, m3.OpType.Add)
# v6: size marks = N_DIMPLE dimples in a vertical row on the stem's +y side (v6b: turned 90 deg, over the round part of the bore; wall there 1.55, dimple 0.45 deep leaves 1.1), ball r 0.7 sunk 0.45
if N_DIMPLE:
    zs = [STEM_H/2 + (i - (N_DIMPLE - 1)/2)*2.0 for i in range(N_DIMPLE)]
    dim = [m3.Manifold.sphere(0.7, 32).translate([STEM_R + 0.7 - 0.45, 0, z]).rotate([0, 0, 45]) for z in zs]   # v12: dimples at 45 deg, clear of the +x fin slot and the +y notch
    cap = cap - m3.Manifold.batch_boolean(dim, m3.OpType.Add)
# v8: orientation notches - a vertical V-groove up the stem on BOTH flat sides of the bore (+x and -x), 1.4 wide, 0.7 deep, full stem height
NOTCH_W, NOTCH_D = 1.4, 0.7
v = m3.CrossSection([[(STEM_R + 0.5, NOTCH_W/2 + 0.5*NOTCH_W/NOTCH_D), (STEM_R - NOTCH_D, 0), (STEM_R + 0.5, -NOTCH_W/2 - 0.5*NOTCH_W/NOTCH_D)]])
assert v.area() > 0, v.area()
g = m3.Manifold.extrude(v, STEM_H + 0.01).translate([0, 0, -0.005])
g = g.rotate([0, 0, 90])   # v9: notches turned 90 deg - now over the ROUND sides of the bore (the bore turned 90 deg relative to the notches)
_v0 = cap.volume(); cap = cap - (g + g.rotate([0, 0, 180])); print('notch removed %.2f mm3' % (_v0 - cap.volume()))
# v10: slots for the JS16's two FINS at the foot of the shaft: fins 10 across tip-to-tip, 1.5 thick, 2 tall, 90 deg to the flats (+-y).
# Slot = fin + 0.15 per side (1.8 wide), 2.3 tall from the stem bottom, running out through the 10 mm neck wall.
FIN_W, FIN_H, FIN_C = 1.5, 2.0, 0.15
slot = m3.Manifold.cube([FIN_W + 2*FIN_C, 2*STEM_R + 2, FIN_H + 0.3 + 1]).translate([-(FIN_W + 2*FIN_C)/2, -(STEM_R + 1), -1])
slot = slot.rotate([0, 0, 90])   # v12: fin slots turned 90 deg - now on the FLAT sides of the bore (+-x), 90 deg from the notches (+-y)
_v1 = cap.volume(); cap = cap - slot; print('fin slots removed %.2f mm3' % (_v1 - cap.volume()))
print("fit", FIT, "dimples", N_DIMPLE, "parts", len(cap.decompose()), "vol %.1f" % cap.volume(), "bbox", [round(b, 2) for b in cap.bounding_box()])
k = cap.to_mesh(); V = np.asarray(k.vert_properties)[:, :3]; T = np.asarray(k.tri_verts)
trimesh.Trimesh(V, T, process=False).export(OUT)
