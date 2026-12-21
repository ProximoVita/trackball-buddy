# JS16 thumbstick cap with its own stem, styled to sit with the paddle keycaps.
# JS16 datasheet: D-shaft d4.0, flat 3.00 across, 5.0 long; stick tilts 30 deg; bezel hole 14 mm.
# Prints upright, no supports: the flare under the dish is 45 deg.
import numpy as np, manifold3d as m3, trimesh
SHAFT_D, SHAFT_FLAT, SHAFT_L = 4.0, 3.0, 5.0
FIT = 0.05                     # radial press-fit clearance on the D bore
STEM_R, STEM_H = 3.75, 9.0     # v2: stem 5 mm longer (was 4)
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
# D bore
br = SHAFT_D/2 + FIT
bore = m3.Manifold.cylinder(SHAFT_L + 0.3 + 1, br, br, 96).translate([0, 0, -1])
flat_y = SHAFT_FLAT - SHAFT_D/2 + FIT       # flat plane sits 1.0 (+fit) from the axis
bore = bore - m3.Manifold.cube([10, 10, 20]).translate([-5, flat_y, -5])
lead = m3.Manifold.cylinder(0.5, br + 0.4, br, 96).translate([0, 0, 0])   # 0.4 lead-in chamfer
cap = cap - bore - (lead - m3.Manifold.cube([10, 10, 20]).translate([-5, flat_y + 0.4, -5]))
# ---- v3 grip texture ----
# concentric grooves in the dish (0.45 deep, 0.6 wide, 1.4 pitch) + a knurl of 40 vertical flutes round the rim band
def zd(r): return z_top - DISH*(1 - (r/R_IN)**2)
grooves = []
for rc in np.arange(1.6, R_IN - 0.9, 1.4):
    w = 0.3
    poly = [(rc - w, zd(rc - w) - 0.45), (rc + w, zd(rc + w) - 0.45), (rc + w, zd(rc + w) + 1.0), (rc - w, zd(rc - w) + 1.0)]
    grooves.append(m3.Manifold.revolve(m3.CrossSection([poly]), 192))
cap = cap - m3.Manifold.batch_boolean(grooves, m3.OpType.Add)
N_FLUTE, FR = 40, 0.45
flutes = [m3.Manifold.cylinder(z_lip - LIP_RO - z_flare - 0.25, FR, FR, 16).translate([CAP_R, 0, z_flare + 0.25]).rotate([0, 0, i*360/N_FLUTE]) for i in range(N_FLUTE)]
cap = cap - m3.Manifold.batch_boolean(flutes, m3.OpType.Add)
print("parts", len(cap.decompose()), "vol %.1f" % cap.volume(), "bbox", [round(b, 2) for b in cap.bounding_box()])
k = cap.to_mesh(); V = np.asarray(k.vert_properties)[:, :3]; T = np.asarray(k.tri_verts)
trimesh.Trimesh(V, T, process=False).export("js16-thumb-cap.stl")
