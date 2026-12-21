# Paddle keycaps (MX / box stem): sculpted cap whose top runs out into a lip on one side (+y).
# Built as a smooth signed-distance field (numpy) -> marching cubes -> manifold, then the MX stem is cut exactly.
# Prints upright with no supports: the lip's underside is a 45 deg ramp from the rim.
import numpy as np, manifold3d as m3, trimesh
from skimage.measure import marching_cubes
H = 0.1                                  # grid step, mm
BASE = 9.1                               # half width at the rim (18.2 mm cap)
DZ = 0.0                                 # v6: double swoop at the ORIGINAL low profile (v5 was +5)
KZ = 14.5/(14.5 + DZ)                    # stretch the side taper over the taller height
def s(z):  z = z*KZ; return BASE - 0.08*z - 0.012*z*z   # side taper: 18.2 at rim -> ~14.6 at the top
# v3: the top RISES towards the lip (scoop): 6.5 mm at the back, curving up to 14.5 at the lip tip.
# The lip overhangs the front wall; its underside climbs outward at ~44 deg from vertical, so it prints upright unsupported.
Z_BACK, Z_TIP, Y_TIP, R_TIP = 6.5 + DZ, 14.5 + DZ, 14.5, 4.5
# v5: swoop on BOTH sides - the top is lowest in the middle and rises symmetrically to a lip at the front (+y) and the back (-y)
A = (Z_TIP - Z_BACK)/Y_TIP**2
def ztop(x, y): return Z_BACK + A*y*y + x*x/90.0
Z_ROOT, Y_ROOT, RISE = 4.0 + DZ, 8.0, 1.05      # underside line: leaves the wall ~4.5 up, rises 1.05 per 1 out
def zbot(y): return Z_ROOT + RISE*(np.abs(y) - Y_ROOT)
K_TOP = 1.0
def smax(a, b, k): h = np.clip(0.5 - 0.5*(b - a)/k, 0, 1); return a*h + b*(1 - h) + k*h*(1 - h)
def smin(a, b, k): return -smax(-a, -b, k)
xs = np.arange(-10.5, 10.5 + H, H); ys = np.arange(-16.5, 16.5 + H, H); zs = np.arange(-0.6, 16.6 + DZ + H, H)
X, Y, Z = np.meshgrid(xs, ys, zs, indexing="ij")
S = s(np.clip(Z, 0, None))
def rbox(px, py, hx, y0, y1, rb, rf):
    cy = (y0 + y1)/2; hy = (y1 - y0)/2; q = py - cy
    R = np.where(q > 0, rf, rb); R = np.minimum(R, np.minimum(hx, hy) - 0.01)
    qx = np.abs(px) - hx + R; qy = np.abs(q) - hy + R
    return np.minimum(np.maximum(qx, qy), 0) + np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) - R
ZT = ztop(X, Y)
RB = 1.5 + 0.12*np.clip(Z*KZ, 0, 14)
body = rbox(X, Y, S, -S, S, RB, RB)                                   # tapered walls
flap = smax(rbox(X, Y, S, -Y_TIP, Y_TIP, R_TIP, R_TIP), zbot(Y) - Z, 0.6)   # lip region above the 45 deg underside
F = smax(smin(body, flap, 1.2), Z - ZT, K_TOP)                        # one top surface over both, edges rounded
F = np.maximum(F, np.abs(X) - S)       # keep the sides on the taper (smooth union would bulge them)
F = np.maximum(F, -Z)                    # flat rim on the bed
v, f, n, _ = marching_cubes(F, 0.0, spacing=(H, H, H))
v += np.array([xs[0], ys[0], zs[0]])
tm = trimesh.Trimesh(v, f, process=True); tm.fix_normals()
outer = m3.Manifold(m3.Mesh(np.asarray(tm.vertices, np.float32), np.asarray(tm.faces, np.uint32)))
# ---- MX stem ----
CEIL = 4.6                                # cavity ceiling (housing top reaches 4.0 at bottom-out)
def rsq(h0, h1, r, z0, z1):               # tapered rounded square (half widths h0 at z0 -> h1 at z1)
    a = m3.CrossSection.square([2*h0 - 2*r, 2*h0 - 2*r], center=True).offset(r, m3.JoinType.Round, 2.0, 48)
    return m3.Manifold.extrude(a, z1 - z0, scale_top=[h1/h0, h1/h0]).translate([0, 0, z0])
cav = rsq(8.0, 7.6, 1.0, -1.0, CEIL)
col = m3.Manifold.cylinder(CEIL + 2, 2.75, 2.75, 96).translate([0, 0, -1.5])
cross = (m3.Manifold.cube([4.15, 1.30, 5.0], center=True) + m3.Manifold.cube([1.30, 4.15, 5.0], center=True)).translate([0, 0, 1.5])  # z -1..4.0
cap = outer - (cav - col) - cross
parts = cap.decompose()
print("parts", len(parts), "vol %.1f" % cap.volume(), "bbox", [round(b, 2) for b in cap.bounding_box()])
def save(M, name):
    k = M.to_mesh(); V = np.asarray(k.vert_properties)[:, :3]; T = np.asarray(k.tri_verts)
    trimesh.Trimesh(V, T, process=False).export(name)
save(cap, "keycap-4-double-swoop-low.stl")
