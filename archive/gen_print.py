#!/usr/bin/env python3
"""Printable parts for the STANDARD v22 trackball macro dock.

Builds on gen_dock.py (the frozen v22 shape) and writes dock-print.3mf with every solid and every cutter
(names ending in "(hole)") as its own object; layerling does the booleans (holes grouped with solids).

Shell  : printed open side down, 2 mm walls (3 mm on the outer side, behind the body line), no supports.
Keys   : Cherry MX plate cutouts 14.0 mm square in a 1.5 mm plate; a 15.4 mm relief behind so the clips latch.
Stick  : K-Silver JS16 (datasheet sizes) loaded from the FRONT: drops onto a printed back wall (leg holes, pin slot) and a flush
         printed bezel holds it down with 2 x M2 countersunk self-tapping screws driven from outside.
XIAO   : RP2040 board in a bay behind the USB-C slot; base plate carries 4 support posts, 2 side fences and a rear hook.
Fixing : M3 brass heat-set inserts (4.0 mm hole, 6.7 deep) in bosses on the outer wall; M3 x 8 countersunk from below.
"""
import math, os, runpy, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.argv = [sys.argv[0], sys.argv[1] if len(sys.argv) > 1 else "120"]
g = runpy.run_path(os.path.join(HERE, "gen_dock.py"), run_name="lib")
add, sub, mul, dot, norm, cross = g["add"], g["sub"], g["mul"], g["dot"], g["norm"], g["cross"]
Mesh, merge = g["Mesh"], g["merge"]
frame, dims, face, onface, T, E = g["frame"], g["dims"], g["face"], g["onface"], g["T"], g["E"]
fillet_poly, outer_ext, _shift = g["fillet_poly"], g["outer_ext"], g["_shift"]
def _sv(m):
    v = 0.0
    for a, b, c in m.t:
        p, q, r = m.v[a], m.v[b], m.v[c]
        v += p[0]*(q[1]*r[2]-q[2]*r[1]) - p[1]*(q[0]*r[2]-q[2]*r[0]) + p[2]*(q[0]*r[1]-q[1]*r[0])
    return v
def _out(m):                                                 # every primitive outward-facing, whatever the axis handedness
    if _sv(m) < 0: m.t = [(a, c, b) for a, b, c in m.t]
    return m
cyl = lambda *a, **k: _out(g["cyl"](*a, **k))
box = lambda *a, **k: _out(g["box"](*a, **k))
loft = lambda *a, **k: _out(g["loft"](*a, **k))
stadium_prism = lambda *a, **k: _out(g["stadium_prism"](*a, **k))
PY, CAP, S, NF = g["PY"], g["CAP"], g["S"], g["NF"]
GD = g["GROOVE"][2]

WALL = 2.0
CEIL_DROP = 0.8                                           # v15: top wall 2.8 so the inlay pocket (1.2 deep) leaves a 1.6 mm floor
PLATE_T, CUT, RELIEF = 1.5, 14.0, 15.4                  # MX: plate thickness at the cutout, cutout, relief behind it
parts = {}

# ---------- shell: outer body minus a cavity offset WALL inside it, open at the bottom ----------
def offset_in(P, d):                                      # CCW polygon, inward miter offset
    out = []
    for i, p in enumerate(P):
        a, b = P[i-1], P[(i+1) % len(P)]
        e1 = norm((p[0]-a[0], p[1]-a[1], 0)); e2 = norm((b[0]-p[0], b[1]-p[1], 0))
        n1 = (-e1[1], e1[0]); n2 = (-e2[1], e2[0]); m = norm((n1[0]+n2[0], n1[1]+n2[1], 0))
        c = m[0]*n1[0]+m[1]*n1[1]; out.append((p[0]+m[0]*d/c, p[1]+m[1]*d/c))
    return out
def cav_profile(w, hl, ho, run, k=1.0):
    P = [(-w/2+GD, 0), (w/2, 0), (w/2, hl), (w/2-run, ho), (-w/2+GD, ho)]      # outer wall taken at the groove's depth
    P = [(a*k, v*k) for a, v in P]
    Q = offset_in(P, WALL)
    Q[0] = (Q[0][0], -0.6); Q[1] = (Q[1][0], -0.6)                               # open at the bottom
    dy = CEIL_DROP * k                                                           # v15: thicker top wall -> 1.6 mm floor under the inlay pocket
    Q[3] = (Q[3][0] - dy * (Q[3][0] - Q[2][0]) / (Q[3][1] - Q[2][1]), Q[3][1] - dy)   # slide down along the inner face (face wall unchanged)
    Q[4] = (Q[4][0], Q[4][1] - dy)
    return fillet_poly(Q, (0.3, 0.3, 0.5, 2.0, 7.0))
def cav_ring(t, ext=0.0, k=1.0):
    c, tg, nin = frame(t); w, hl, ho = dims(t); run = face(t)[2]; c = add(c, mul(tg, ext))
    e = outer_ext(t) if ext == 0 else 0.0
    return [add(add(c, mul(nin, _shift(a, e))), (0, v+PY, 0)) for a, v in cav_profile(w, hl, ho, run, k)]
CAV_END = CAP - 5.5
def kcap(x): return max(0.12, math.sqrt(1-(x/CAP)**2))
rings = [cav_ring(0, -CAV_END*(1-j/8), kcap(CAV_END*(1-j/8))) for j in range(8)]
rings += [cav_ring(i/S) for i in range(S+1)]
rings += [cav_ring(1, CAV_END*j/8, kcap(CAV_END*j/8)) for j in range(1, 9)]
parts["dock shell"] = (g["parts"]["dock body"][0], "#34373C")
parts["cavity (hole)"] = (loft(rings), "#202020")

# ---------- accent inlay in the top: the top 1.2 mm of the crown is a separate press-fit print in another colour ----------
# Cross-section: the body's own top surface above a flat floor INL_D below the top, cut off sideways where the surface has
# dropped to INL_D - INL_EDGE (so the inlay edge is never thinner than INL_EDGE); vertical pocket walls; ends rounded.
INL_D, INL_EDGE, INL_FIT, INL_NS, INL_END = 1.2, 0.8, 0.025, 28, 4.0   # v16r: ends 4 mm in (were 2: slicer slivers at the ends)    # v16n: fit 0.025+0.025 = 0.05/side like the key frames (was 0.1/side)
INL_DEEP = 0.1                                   # v16n: pocket floor 0.1 deeper than the inlay is thick, so it seats fully (user: did not snap in)
INL_FLAT = True                                  # v16o: user: keep FLAT (prints top-face down, same layers); v16h: user: inlay prints with a flat top (straight 1.2 mm prism; edges up to 0.4 proud of the crown)
profile_fn, LEN = g["profile"], g["LEN"]
def _vtop(P, a):
    best = None
    for i in range(len(P)):
        (x1, y1), (x2, y2) = P[i-1], P[i]
        if (x1 - a) * (x2 - a) <= 0 and x1 != x2:
            y = y1 + (y2 - y1) * (a - x1) / (x2 - x1); best = y if best is None or y > best else best
    return best
def _band(t):
    w, hl, ho = dims(t); P = profile_fn(w, hl, ho, face(t)[2]); lim = ho - INL_D + INL_EDGE
    xs = [-w/2 + k * w / 600 for k in range(601)]; ok = [x for x in xs if (_vtop(P, x) or -1) >= lim]
    return P, ho, min(ok), max(ok)
def inlay_ring(t, s, grow):                      # s: end rounding 0..1 ; grow: + for the pocket, - for the insert
    c, tg, nin = frame(t); e = outer_ext(t); P, ho, a0, a1 = _band(t)
    am, h = (a0 + a1) / 2, (a1 - a0) / 2 * s + grow; a0, a1 = am - h, am + h
    if grow > 0: sec = [(a0, ho - INL_D), (a0, ho + 1.0), (a1, ho + 1.0), (a1, ho - INL_D)]
    elif INL_FLAT: sec = [(a0, ho - INL_D)] + [(a0 + (a1 - a0) * k / (INL_NS - 1), ho) for k in range(INL_NS)] + [(a1, ho - INL_D)]   # v16h: flat top, every layer the same outline
    else: sec = [(a0, ho - INL_D)] + [(a0 + (a1 - a0) * k / (INL_NS - 1), _vtop(P, a0 + (a1 - a0) * k / (INL_NS - 1))) for k in range(INL_NS)] + [(a1, ho - INL_D)]
    if grow > 0: sec = [(a0, ho - INL_D - INL_DEEP)] + [(a0 + (a1 - a0) * k / (INL_NS - 1), ho + 1.0) for k in range(INL_NS)] + [(a1, ho - INL_D - INL_DEEP)]
    return [add(add(c, mul(nin, _shift(a, e))), (0, v + PY, 0)) for a, v in sec]
def inlay(grow):
    t0, t1 = INL_END / LEN, 1 - INL_END / LEN; R = 3.5 / LEN                   # rounded ends over 3.5 mm
    ts = sorted(set([t0 + (t1 - t0) * i / 160 for i in range(161)] + [t0 + R * (k / 10) for k in range(10)] + [t1 - R * (k / 10) for k in range(10)]))
    def sf(t): d = min(t - t0, t1 - t) / R; return 1.0 if d >= 1 else max(0.12, math.sqrt(1 - (1 - d) ** 2))
    return loft([inlay_ring(t, sf(t), grow) for t in ts])
parts["top inlay pocket (hole)"] = (inlay(INL_FIT), "#202020")
parts["PRINT top inlay (accent)"] = (inlay(-INL_FIT), "#F07A1E")
# v16q: the crown is raised IN the body's own surface (no separate land piece: its near-coincident union left slivers
# at the stripe ends). Each body section's top is resampled densely and lifted by raise(x, t): inside the stripe
# (+ fit gap) up to the inlay's flat (ho); outside it the raise fades with a cubic Hermite, flat at the stripe edge and
# tangent to the original crown at the far end. Zero raise outside the stripe's length. Finer sections along the body.
LAND_MIN_L, SHELL_S = 3.0, 360
NFd = g["NF"]
LAND_TIP = 2.5                                       # v16r: raise fades out over 2.5 mm past each stripe tip (was a hard stop)
def crown_raise(t):
    t0, t1 = INL_END / LEN, 1 - INL_END / LEN; R = 3.5 / LEN
    dl = max(t0 - t, t - t1, 0.0) * LEN                 # mm past the tip
    if dl >= LAND_TIP: return None
    fade = 1.0 if dl == 0 else (lambda u: 2*u**3 - 3*u**2 + 1)(dl / LAND_TIP)
    if dl > 0: t = t0 + 1e-6 if t < t0 else t1 - 1e-6
    d = min(t - t0, t1 - t) / R; s = 1.0 if d >= 1 else max(0.12, math.sqrt(max(0.0, 1 - (1 - d) ** 2)))   # same tip as the inlay/pocket
    P, ho, a0, a1 = _band(t); w = dims(t)[0]
    V = lambda x: _vtop(P, min(max(x, -w/2 + 0.001), w/2 - 0.001))
    am, h = (a0 + a1) / 2, (a1 - a0) / 2 * s + (INL_FIT + 0.05) * s; b0, b1 = am - h, am + h
    def side(xe, sg):
        r0 = max(ho - V(xe), 0.0); sl = (V(xe + sg*0.02) - V(xe - sg*0.02)) / 0.04
        k = -sl / r0 if r0 > 1e-4 else 0.0
        L = max(LAND_MIN_L, 3.0 / k if k > 0 else 0.0)
        return r0, k, L
    S0, S1 = side(b0, -1), side(b1, 1)
    def f0(x):
        if b0 <= x <= b1: return ho - V(x)
        r0, k, L = S0 if x < b0 else S1; dd = (b0 - x) if x < b0 else (x - b1)
        if dd >= L: return 0.0
        u = dd / L; return r0 * max(0.0, min(1.0, (2*u**3 - 3*u**2 + 1) + (u**3 - 2*u**2 + u) * (-k * L)))
    if dl > 0: return lambda x: f0(x) * fade          # past the tip: the tip section's raise, faded to 0 (zero slope at both ends)
    return f0
def _resample_top(Q, i0, i1, n=None):           # keep every vertex of Q[i0..i1]; subdivide its segments (fixed counts -> same ring size)
    out = list(Q[:i0])
    for i in range(i0, i1):
        a, b = Q[i], Q[i+1]; m = 48 if i == 4*NFd - 1 else (16 if i == 3*NFd - 1 else 4)   # flat top / face / rounds
        out += [(a[0] + (b[0] - a[0]) * j / m, a[1] + (b[1] - a[1]) * j / m) for j in range(m)]
    return out + list(Q[i1:])
def shell_ring(t, ext=0.0, k=1.0):
    c, tg, nin = frame(t); w, hl, ho = dims(t); c = add(c, mul(tg, ext)); e = outer_ext(t) if ext == 0 else 0.0
    Q = profile_fn(w, hl, ho, face(t)[2])
    i0, i1 = 2*NFd + NFd//2, 5*NFd - 1; n0 = len(Q)
    Q = _resample_top(Q, i0, i1); i1n = i1 + (len(Q) - n0)        # from mid lip round over the face and both top rounds
    f = crown_raise(t) if ext == 0 else None
    if f: Q = Q[:i0] + [(a, v + f(a)) for a, v in Q[i0:i1n + 1]] + Q[i1n + 1:]
    return [add(add(c, mul(nin, _shift(a, e)*k)), (0, v*k+PY, 0)) for a, v in Q]
def _along_fine(fn):
    CAPd = g["CAP"]
    r = [fn(0, -CAPd*(1-j/8), max(0.12, math.sqrt(1-(1-j/8)**2))) for j in range(8)]
    r += [fn(i/SHELL_S) for i in range(SHELL_S+1)]
    r += [fn(1, CAPd*j/8, max(0.12, math.sqrt(1-(j/8)**2))) for j in range(1, 9)]
    return loft(r)
parts["dock shell"] = (_along_fine(shell_ring), "#34373C")

# ---------- USB-C: bay for the XIAO, notch for the receptacle, slot for the plug ----------
_c0, _tgs, _nis = g["_c0"], g["_tgs"], g["_nis"]
LIFT = 1.5                                                  # board raised so a full wall stays under the USB slot
XIAO, XS, BE, UF = g["XIAO"], g["XIAO_SHIFT"], g["BOARD_END"], g["USB_FACE"]; USB_Y = g["USB_Y"] + LIFT
POCKET, SURF = g["POCKET"], g["_SURF"]
def P(u, a, y): return add(add(add(_c0, mul(_tgs, u)), mul(_nis, a)), (0, y, 0))
def ubox(u0, u1, a0, a1, y0, y1):                         # box in the plinth's (u along, a across, y up) frame
    return box(P((u0+u1)/2, (a0+a1)/2, (y0+y1)/2), (u1-u0, y1-y0, a1-a0), _tgs, (0, 1, 0), _nis)
BOARD_BACK = BE - XIAO[0]
BOARD_Y0 = PY + 1.5 + LIFT                                 # PCB underside, 3 mm above the base plate
parts["XIAO bay (hole)"] = (ubox(BOARD_BACK-0.6, BE+0.3, XS-XIAO[1]/2-0.3, XS+XIAO[1]/2+0.3, PY-1, BOARD_Y0+XIAO[2]+4.0), "#202020")
parts["receptacle notch (hole)"] = (ubox(BE, UF+0.25, XS-5.0, XS+5.0, PY-1, USB_Y+1.63+0.4), "#202020")
parts["USB-C slot (hole)"] = (stadium_prism(P(0, XS, USB_Y), _nis, (0, 1, 0), _tgs, POCKET[0], POCKET[1], UF+0.15, SURF+3.0), "#202020")

# ---------- Cherry MX switches ----------
KEY_T = [T(18-g["REAR_TRIM"]), T(40-g["REAR_TRIM"]), T(62-g["REAR_TRIM"]), E(49+g["FRONT_EXT"]-g["FRONT_TRIM"]), E(20.6-g["FRONT_TRIM"])]
cuts, reliefs, keepout = [], [], []
for t in KEY_T:
    p, X, N, Z = onface(t)
    cuts.append(box(add(p, mul(N, -WALL/2)), (CUT, WALL+2.0, CUT), X, N, Z))
    reliefs.append(box(add(p, mul(N, -(PLATE_T + 3.5))), (RELIEF, 7.0, RELIEF), X, N, Z))    # 1.5 mm plate left, open behind
    keepout.append((p, X, N, Z, 15.0, 5.0 + 0.5, 15.0))          # MX housing below the plate top (5.0 mm)
    keepout.append((p, X, N, Z, 11.0, 8.3 + 1.5, 11.0))          # pins (3.3 mm) + diode / wire joints
parts["MX cutouts 14 mm (hole)"] = (merge(cuts), "#202020")
parts["MX clip reliefs (hole)"] = (merge(reliefs), "#202020")

# ---------- removable accent frames around the keys: press-fit rings in a 0.8 mm pocket, outside the switch's top flange ----------
KF_HO, KF_HI, KF_RO, KF_RI, KF_D, KF_FIT, KF_K = 9.8, 8.2, 2.0, 1.0, 1.16, 0.08, 6   # v16t: frames 1.16 thick (layer-exact), 0.08/side + 0.3 chamfers (fit test #1 in printed body)    # outer/inner half size, radii, depth, fit
KF_PROUD = 0.0                                           # v16j: frames 1.4 thick and FLUSH (pockets 1.4 deep; v16f had them 0.6 proud)
KF_DEEP, KF_LOOSE = 0.34, 0.0                          # v16v: pockets 1.5 deep (user); v16r 1.4 pocket gave flush with 1.16 frame -> expect ~0.1 below
KF_BACK = 0.8                                            # v16j: backing ring behind each pocket so the floor stays 1.4 thick
KF_RIBS_ON = False                                       # v16j: crush ribs off (testing a plain press fit)
FI_PROUD = 0.6                                           # stick insert keeps 1.4 / 0.6 proud (JS16 bezel is only 1.6 thick)
def _rr(h, r, k=KF_K):                                   # rounded square, CCW, 4*k points, x across, z down the face
    out = []
    for cx, cz, a0 in ((h-r, h-r, 0), (-(h-r), h-r, 90), (-(h-r), -(h-r), 180), (h-r, -(h-r), 270)):
        out += [(cx + r*math.cos(math.radians(a0 + 90*j/(k-1))), cz + r*math.sin(math.radians(a0 + 90*j/(k-1)))) for j in range(k)]
    return out
def _kpt(fr, x, n, z): p, X, N, Z = fr; return add(add(add(p, mul(X, x)), mul(N, n)), mul(Z, z))
def kring(fr, A, B, n0, n1):                             # closed band between loops A (outer) and B (inner)
    m = Mesh(); k = len(A)
    for i in range(k):
        m.v += [_kpt(fr, A[i][0], n0, A[i][1]), _kpt(fr, B[i][0], n0, B[i][1]), _kpt(fr, B[i][0], n1, B[i][1]), _kpt(fr, A[i][0], n1, A[i][1])]
    for i in range(k):
        j = (i+1) % k
        for q in range(4): q2 = (q+1) % 4; m.quad(4*i+q, 4*i+q2, 4*j+q2, 4*j+q)
    return _out(m)
def _earclip(P):
    idx = list(range(len(P))); tris = []
    A = sum(P[i-1][0]*P[i][1]-P[i][0]*P[i-1][1] for i in range(len(P)))
    sg = 1 if A > 0 else -1
    def cross3(a, b, c): return ((b[0]-a[0])*(c[1]-a[1]) - (b[1]-a[1])*(c[0]-a[0])) * sg
    def inside(p, a, b, c): return cross3(a, b, p) >= -1e-12 and cross3(b, c, p) >= -1e-12 and cross3(c, a, p) >= -1e-12
    guard = 0
    while len(idx) > 3 and guard < 100000:
        guard += 1
        for k in range(len(idx)):
            i0, i1, i2 = idx[k-1], idx[k], idx[(k+1) % len(idx)]
            a, b, c = P[i0], P[i1], P[i2]
            if cross3(a, b, c) <= 1e-12: continue
            if any(inside(P[j], a, b, c) for j in idx if j not in (i0, i1, i2)): continue
            tris.append((i0, i1, i2)); idx.pop(k); break
    tris.append(tuple(idx)); return tris
def kprism(fr, P, n0, n1):                               # any simple polygon swept along N
    m = Mesh(); k = len(P)
    m.v = [_kpt(fr, x, n0, z) for x, z in P] + [_kpt(fr, x, n1, z) for x, z in P]
    for a, b, c in _earclip(P): m.t += [(a, c, b), (k+a, k+b, k+c)]
    for i in range(k): j = (i+1) % k; m.quad(i, j, k+j, k+i)
    return _out(m)
def _cframe(ho, hi, xe, ro, ri, k=KF_K):                  # C-shaped frame open towards -x, ends at x = xe
    def arc(cx, cz, r, a0, a1): return [(cx + r*math.cos(math.radians(a0 + (a1-a0)*j/(k-1))), cz + r*math.sin(math.radians(a0 + (a1-a0)*j/(k-1)))) for j in range(k)]
    P = [(xe, -ho)] + arc(ho-ro, -(ho-ro), ro, 270, 360) + arc(ho-ro, ho-ro, ro, 0, 90) + [(xe, ho), (xe, hi)]
    P += arc(hi-ri, hi-ri, ri, 90, 0) + arc(hi-ri, -(hi-ri), ri, 360, 270) + [(xe, -hi)]
    return P
# v16: CRUSH RIBS so the frames are a firm press fit in the existing (v15) pockets: small trapezoid ribs on the frame's
# outer wall (2 per side, at +-KF_RIB_AT) and inner wall (1 per side, centred) that stand KF_RIB past the pocket walls
# (0.2 mm interference) and crush when pressed in. Bottom KF_RIB_LEAD mm of each rib left off as a lead-in.
KF_RIB, KF_RIB_AT, KF_RIB_LEAD = 0.20, 4.5, 0.2
def kf_ribs():
    out = []
    def rot(P, q): return [(x, z) if q == 0 else (-z, x) if q == 1 else (-x, -z) if q == 2 else (z, -x) for x, z in P]
    xo, xi = KF_HO - KF_FIT, KF_HI + KF_FIT                                # frame outer / inner wall
    for q in range(4):
        for zc in (-KF_RIB_AT, KF_RIB_AT):                                 # outer ribs, reaching to KF_HO + KF_RIB
            out.append(rot([(xo - 0.3, zc - 0.6), (KF_HO + KF_RIB, zc - 0.2), (KF_HO + KF_RIB, zc + 0.2), (xo - 0.3, zc + 0.6)], q))
        out.append(rot([(xi + 0.3, 0.6), (KF_HI - KF_RIB, 0.2), (KF_HI - KF_RIB, -0.2), (xi + 0.3, -0.6)], q))   # inner rib
    return [P if sum(P[i-1][0]*P[i][1] - P[i][0]*P[i-1][1] for i in range(4)) > 0 else P[::-1] for P in out]
KF_DROOP = 0.05                                          # v16w: extra room on the downward-facing (overhang) pocket walls, which sag in print
def _droop(fr, P, side):                                 # side +1: outer loop (pocket grows outward), -1: inner loop (grows inward)
    p, X, N, Z = fr; ux, uz = X[1], Z[1]; L = math.hypot(ux, uz)   # print-up = model +y, projected onto the face
    if L < 1e-6 or KF_DROOP == 0: return P
    ux, uz = ux/L, uz/L; k = len(P); out = []
    for i in range(k):
        a, b, c = P[i-1], P[i], P[(i+1) % k]
        nx, nz = (b[1]-a[1]) + (c[1]-b[1]), -((b[0]-a[0]) + (c[0]-b[0]))   # outward normal of a CCW loop
        l = math.hypot(nx, nz); nx, nz = side*nx/l, side*nz/l               # normal pointing out of the pocket into material
        w = KF_DROOP * max(0.0, nx*ux + nz*uz)                             # only where that material lies above the cavity
        out.append((b[0] + w*nx, b[1] + w*nz))
    return out
KF_OPEN = {}                                           # all frames are full rings (key 5 moved 2.2 mm outward in v10)
kpock, kins, kback = [], [], []
for i, t in enumerate(KEY_T):
    fr = onface(t)
    if i in KF_OPEN:
        kpock.append(kprism(fr, _cframe(KF_HO + KF_LOOSE, KF_HI - KF_LOOSE, KF_OPEN[i] - KF_LOOSE, KF_RO + KF_LOOSE, max(KF_RI - KF_LOOSE, 0.01)), -KF_D - KF_DEEP, 1.0))
        kins.append(kprism(fr, _cframe(KF_HO - KF_FIT, KF_HI + KF_FIT, KF_OPEN[i] + KF_FIT, KF_RO - KF_FIT, KF_RI + KF_FIT), -KF_D, 0.0))
    else:
        kpock.append(kring(fr, _droop(fr, _rr(KF_HO + KF_LOOSE, KF_RO + KF_LOOSE), 1), _droop(fr, _rr(KF_HI - KF_LOOSE, KF_RI - KF_LOOSE), -1), -KF_D - KF_DEEP, 1.0))
        kins.append(kring(fr, _rr(KF_HO - KF_FIT, KF_RO - KF_FIT), _rr(KF_HI + KF_FIT, KF_RI + KF_FIT), -KF_D, KF_PROUD))
    if KF_RIBS_ON:
        for rb in kf_ribs(): kins.append(kprism(fr, rb, -KF_D + KF_RIB_LEAD, 0.0))   # v16: crush ribs (frames fell out)
    kback.append(kring(fr, _rr(KF_HO + 1.0, KF_RO + 1.0), _rr(RELIEF/2 + 0.05, 0.3), -WALL - KF_BACK, -WALL + 0.2))   # v16j: backing ring
    p, X, N, Z = fr
    kpock.append(box(_kpt(fr, 0, (-(KF_D + KF_DEEP) + 1.0)/2, KF_HO + 0.4), (3.0, 1.0 + KF_D + KF_DEEP, 1.2), X, N, Z))   # v16u: notch to pocket floor      # pry notch below each frame
parts["key accent pockets (hole)"] = (merge(kpock), "#202020")
parts["PRINT key accent frames (accent)"] = (merge(kins), "#F07A1E")
parts["key pocket backing rings"] = (merge(kback), "#34373C")

# ---------- K-Silver JS16 ----------
J = g["JS16"]
p, X, N, Z = onface(E(22.8+g["FRONT_EXT"]-g["FRONT_TRIM"]))
# Datasheet (K-Silver JS16, 2026-12-05 screenshot): housing 16.5 (X: -8.00..+8.50 from the stick) x 15.4 (Y: +7.75 legs side,
# -7.65 pin side) x 7.50 +-0.3 above its PCB; stick top 18.95 above the PCB (11.45 above the housing), 30 deg tilt;
# 2 locating legs (PCB holes 1.70) at X -7.00 / +7.50, Y +7.55; 5 pins (holes 0.8) in a row at Y -10.50, 2.7 below the PCB.
# Mount: the module drops in from the FRONT onto a printed back wall (stand-in for its PCB: leg holes + pin slot), and a
# flush printed bezel holds it down with 2 x M2 countersunk self-tapping screws driven from outside.
# Local frame: X along the run, N out of the face, Z down the face; module Y = -Z (legs towards the roof, pins towards the bed).
HX0, HX1, HZ0, HZ1, HH = -8.00, 8.50, -7.75, 7.65, 7.50
PINZ, LEGS = 10.50, ((-7.00, -7.55), (7.50, -7.55))
PIN_XC, PIN_P, PIN_CW, PIN_CH = 2.25, 2.0, 10.2, 4.2   # PIN_CH: carrier height above the module's bottom face (user, calipers)
#                              # v16x (photo 2026-12-08): pitch 2.0 -> pins at x -1.75..6.25, red carrier ~10.2 wide
#PIN_XC = 2.25                                                        # v16x: pin row RIGHT of the stick axis: pins 1-5 at x 0.25..4.25 (datasheet 2.25 / 4.00 / 8.00)
FIT, BEZ_T = 0.3, 1.6
OX0, OX1, OZ0, OZ1 = HX0-FIT, HX1+FIT, HZ0-FIT, PINZ+0.95             # face opening: housing + the pin side block
FL_TOP = -BEZ_T - HH - 0.1                                           # back wall face (module seat), 0.1 mm play
# the user's own JS16 TMR mount (js16-mount-user.stl): its plate (3 leg holes, wire hole, pin slot, 4 mm locating rim) is
# excised from the ball and set in as the module seat; plate axes: x -> X, y -> -Z, z -> N (a rotation, not a mirror)
UM_SEAT, UM_CUT = 18.48, 15.13                                         # plate top (module seat) / cut below the disc (ball and neck go)
def user_mount():
    import struct as _st
    b = open(os.path.join(HERE, "js16-mount-user.stl"), "rb").read(); n = _st.unpack("<I", b[80:84])[0]
    m = Mesh(); idx = {}; raw = []
    for i in range(n):
        d = _st.unpack("<12f", b[84+50*i:84+50*i+48]); tri = []
        for k in range(3):
            v = d[3+3*k:6+3*k]; raw.append(v); key = tuple(round(c, 4) for c in v)
            if key not in idx: idx[key] = len(m.v); m.v.append(key)
            tri.append(idx[key])
        if len(set(tri)) == 3: m.t.append(tuple(tri))
    cx = (min(v[0] for v in raw) + max(v[0] for v in raw)) / 2; cy = (min(v[1] for v in raw) + max(v[1] for v in raw)) / 2
    m.v = [P3(x - cx, z - UM_SEAT + FL_TOP, -(y - cy)) for x, y, z in m.v]
    return _out(m)
FL_BOT = FL_TOP - (UM_SEAT - UM_CUT)                                  # underside of the plate
SX = (OX0 - 3.3, OX1 + 3.3)                                          # bezel screw centres
SZ = (OZ0 + OZ1) / 2
WALL_T = 6.5
FACE_IN, ROOF_Z = -1.5, -13.0                                        # 0.5 mm into the face wall; inside the roof wall
_JP, _JX, _JN, _JZ = p, X, N, Z
def P3(x, n, z): return add(add(add(_JP, mul(_JX, x)), mul(_JN, n)), mul(_JZ, z))
def zbed(n): return (_JP[1] - (PY + 0.02) + _JN[1]*n) / -_JZ[1]    # Z at which the local (n, Z) line meets the body bottom
loft = lambda *a, **k: _out(g["loft"](*a, **k))
def prism(poly, x0, x1):                                             # convex (n, z) polygon swept along X
    return loft([[P3(x, n, z) for n, z in poly] for x in (x0, x1)])
def prism_xz(poly, n0, n1):                                          # convex (x, z) polygon swept along N
    return loft([[P3(x, n, z) for x, z in poly] for n in (n0, n1)])
def rrect(x0, x1, z0, z1, r, k=6):
    pts = []
    for cx, cz, a0 in ((x1-r, z0+r, -90), (x1-r, z1-r, 0), (x0+r, z1-r, 90), (x0+r, z0+r, 180)):
        for i in range(k+1):
            a = math.radians(a0 + 90*i/k); pts.append((cx + r*math.cos(a), cz + r*math.sin(a)))
    return pts
def ncyl(x, z, r, n0, n1, sides=24): return cyl(P3(x, 0, z), X, N, Z, r, r, n0, n1, sides)
def _bx(x0, x1, z0, z1, n0, n1): return box(P3((x0+x1)/2, (n0+n1)/2, (z0+z1)/2), (x1-x0, n1-n0, z1-z0), X, N, Z)
UM_TOP = FL_TOP + (22.49 - UM_SEAT)                                  # top of the user plate's rim (n -5.19)
# ---- removable JS16 cartridge, wired on the bench: BACK = the user's plate (squared, trimmed to the cartridge outline),
#      FRONT = flush face panel + short walls around the housing; 2 x M2 x 8 pan head from the back join them.
#      The cartridge slides into the face opening from outside (wires first) and 2 x M2 x 8 countersunk hold it to the body.
PX0, PX1, PZ0, PZ1 = -10.8, 10.8, -10.8, 13.0                         # v11 compact cartridge: walls 2.5 / 2.0 / 2.75 / 1.55 round the opening
CL = 0.2
BX0, BX1, BZ0, BZ1 = PX0 - CL, PX1 + CL, PZ0 - CL, PZ1 + CL          # body opening
FLG_W = 0.8                                                          # flush lip round the cartridge (positive stop, hides the gap)
FLG = [rrect(PX0 - FLG_W, PX1 + FLG_W, PZ0 - FLG_W, PZ1 + FLG_W, 1.5)]
FLG_R = [rrect(PX0 - FLG_W - CL, PX1 + FLG_W + CL, PZ0 - FLG_W - CL, PZ1 + FLG_W + CL, 1.7)]
# retention: 2 x M2 x 8 pan head driven UP the face (local +Z is almost straight down) from the open bottom, before the base
# plate goes on: head on the body's lower rim, through a tab of the BACK plate, threading into a boss of the FRONT.
BSX, BSN = 7.5, -5.0
BSX_P = 9.0                                                          # v16x: +X screw moved out (pin carrier 4.2 tall, 10.2 wide reaches x 7.35)
def _bsx(sx): return BSX_P if sx > 0 else -BSX
#                                               # screw axis x = +-7.5, n = -5.0 (head + driver clear the face wall)
BS_HEAD = BZ1 + 3.0                                                  # underside of the lower rim (screw head seat)
BS_TIP = 8.3                                                         # thread ends 0.35 above the housing's lower edge
TAB_Z0 = OZ1 + 0.05                                                  # back-plate tabs fill the front's lower corners
WALL_N = -10.5
# body: side walls standing on the build plate, rims above/below the opening, a back-stop behind the top of the back plate
wall_poly = [(FACE_IN, ROOF_Z), (WALL_N, ROOF_Z), (WALL_N, zbed(WALL_N) + 1.0), (-4.0, zbed(-4.0) + 1.0), (FACE_IN, 16.0)]   # 1 mm under the bed, trimmed flat
cradle = [prism(wall_poly, -18.0, BX0), prism(wall_poly, BX1, 16.0)]
cradle.append(prism([(FACE_IN, ROOF_Z), (-4.0, ROOF_Z), (-4.0, BZ0 + 0.5), (FACE_IN, BZ0 + 0.5)], BX0 - 0.5, BX1 + 0.5))   # rim above
# v12: rim and screw lands stand on the bed (they started 1.5-3.5 mm up, on a 15 deg slope); the heads sit in open counterbores
cradle.append(prism([(FACE_IN, BZ1 - 0.5), (-4.0, BZ1 - 0.5), (-4.0, zbed(-4.0) + 1.0), (FACE_IN, zbed(FACE_IN) + 1.0)], BX0 - 0.5, BX1 + 0.5))   # rim below
LAND_N = BSN - 3.4                                                    # 1.2 mm of wall behind the counterbore
for sx in ():   # v16y: snap-fit cartridge, no screws -> screw lands removed
    cradle.append(_bx(min(sx*(BSX - 3.4), sx*(BX1 + 0.5)), max(sx*(BSX - 3.4), sx*(BX1 + 0.5)), BZ1 - 0.5, max(zbed(LAND_N), zbed(FACE_IN)) + 1.0, LAND_N, FACE_IN))   # screw lands, merged into the side walls
cradle.append(_bx(-6.0, 6.0, ROOF_Z - 1.0, -9.6, FL_BOT - CL - 2.5, FL_BOT - CL))              # back-stop behind the back plate's top
_n1 = FL_BOT - CL; _n0 = _n1 - 2.5                                   # v16y: 2nd back-stop, bottom-left corner of the back plate (pins are bottom-right)
# v16z3: user: open the wiring path -> post + tie removed (the user's back stops at z 7.0, it never reached the post)
if False: cradle.append(prism([(_n1, 7.5), (_n0, 7.5), (_n0, zbed(_n0) + 1.0), (_n1, zbed(_n1) + 1.0)], -10.5, -5.5))
if False: cradle.append(prism([(WALL_N + 0.5, 7.5), (_n0, 7.5), (_n0, zbed(_n0) + 1.0), (WALL_N + 0.5, zbed(WALL_N + 0.5) + 1.0)], -18.0, -10.0))   # v16y: ties the post into the -X side wall (was a loose island)
parts["JS16 cradle"] = (merge(cradle), "#34373C")
parts["JS16 pod opening + flange recess (hole)"] = (merge([_bx(BX0, BX1, BZ0, BZ1, FL_BOT - CL, 1.0)] + [prism_xz(r, -BEZ_T, 1.0) for r in FLG_R]), "#202020")
def zcyl(x, n, r, z0, z1, sides=24): return cyl(P3(x, n, 0), X, Z, N, r, r, z0, z1, sides)
if False: parts["JS16 body screw holes (hole)"] = (merge([zcyl(_bsx(sx), BSN, 1.2, BZ1 - 1.0, BS_HEAD + 0.5) for sx in (-1, 1)] +
    [zcyl(_bsx(sx), BSN, 2.2, BS_HEAD, BS_HEAD + 6.0, 28) for sx in (-1, 1)]), "#202020")   # head counterbores, open to the bed
tun = [(-3.5, zbed(-3.5) - 3.6), (-9.4, zbed(-9.4) - 3.6), (-9.4, zbed(-9.4) + 1.0), (-3.5, zbed(-3.5) + 1.0)]
# v12: side wire tunnels removed (the lands now fill their mouths; the stick wires leave through the back of the cartridge)
# cartridge FRONT: panel + walls down to the rim of the back + 2 screw bosses in the opening's lower corners (beside the pin block)
# v16e: the front/back split moved down 1.6 mm to the bottom of the screw bosses, so the front's back side is ONE flat plane
# (prints face-up, sitting flat); the back loses the same 1.6 mm off the top of its rim (SPLIT trim below). Outside unchanged.
SPLIT = UM_TOP - 1.6
FIT_F = 0.1                                                                         # v16m: front's walls hug the JS16 housing (0.1/side; was FIT 0.3, front loose on the housing)
FX0, FX1, FZ0 = HX0 - FIT_F, HX1 + FIT_F, HZ0 - FIT_F
front = [prism_xz(r, -BEZ_T, 0.0) for r in FLG] + [
         _bx(PX0, FX0, PZ0, PZ1, SPLIT, -BEZ_T + 0.01), _bx(FX1, PX1, PZ0, PZ1, SPLIT, -BEZ_T + 0.01),
         _bx(FX0 - 0.01, FX1 + 0.01, PZ0, FZ0, SPLIT, -BEZ_T + 0.01), _bx(FX0 - 0.01, FX1 + 0.01, OZ1, PZ1, SPLIT, -BEZ_T + 0.01)]
if False: front += [_bx(sx*5.4, sx*(PX1 + 0.01), BS_TIP - 0.3, OZ1 + 0.3, SPLIT, -BEZ_T + 0.01) for sx in (-1, 1)]   # v16e: top runs 0.3 into the tab room (0.01 made a bad CSG wedge)
if False: front += [_bx(sx*5.4, sx*8.5, BS_TIP - 0.3, OZ1 + 0.3, UM_TOP - 1.6, UM_TOP + 0.01) for sx in (-1, 1)]   # bosses reach 1.6 mm into the back plate's open pin-side pocket
# v16y SNAP FIT: two cantilever beams in the front's top wall (along X: layers run along them, the front prints face-up),
# free ends meet at the middle; each carries a barb that clicks in behind the body's top rim (n -4.0).
# Insertion ramp ~21 deg, retaining face 45 deg (pulls out with force; a broken beam = reprint the front only).
SN_T, SN_GAP, SN_MID, SN_APEX, SN_RET = 1.0, 0.8, 0.4, BZ0 - 0.6, -4.1     # beam 1.0 thick; barb apex 0.6 past the rim; retaining face crosses z=BZ0 at n -4.1
SN_BX = ((-4.4, -SN_MID - 0.2), (SN_MID + 0.2, 4.4))                         # barbs near the free ends
def _barb(x0, x1):
    za = SN_APEX; zt = PZ0; na = SN_RET - (BZ0 - za)                          # apex n (45 deg face)
    nf = SN_RET + (zt - BZ0)                                                   # face meets the top surface
    poly = [(nf, zt + 0.2), (SPLIT, zt + 0.2), (SPLIT, zt), (na, za), (nf, zt)]
    _ar = lambda q: sum(q[i-1][0]*q[i][1] - q[i][0]*q[i-1][1] for i in range(len(q)))
    if (_ar(poly) > 0) != (_ar(wall_poly) > 0): poly = poly[::-1]        # same winding as the cradle prisms
    return prism(poly, x0, x1)
front += [_barb(a, b) for a, b in SN_BX]
# v16z: the same beams + barbs in the BOTTOM wall (mirror in z): barbs click in behind the body's lower rim
SN_BOT = True
def _zm(m):                                                                    # mirror a front mesh about z = (PZ0 + PZ1)/2
    o = Mesh(); _zs = PZ0 + PZ1
    o.v = [None]*len(m.v)
    for i, q in enumerate(m.v):
        d = sub(q, _JP); lx, ln, lz = dot(d, _JX), dot(d, _JN), dot(d, _JZ)
        o.v[i] = P3(lx, ln, _zs - lz)
    o.t = [(a, c, b) for a, b, c in m.t]; return o
if SN_BOT: front += [_zm(_barb(a, b)) for a, b in SN_BX]
FI_D = 1.4                                                                          # v16k: face insert 1.4 thick at its edges (over the front's solid walls), FLUSH
FI_D0 = 0.8                                                                         # v16k: ... and 0.8 over the module opening (the bezel floor there stays 0.8)
FI_FL = (OX0 - 0.3, OX1 + 0.3, OZ0 - 0.3, PZ1 + 1.0)                               # v16k: bezel floor kept at 0.8 over the opening + 0.3 onto the walls
parts["JS16 pod front"] = (merge(front), "#34373C")
FI_H, FI_R = 9.8, 2.0                                                               # face insert = the key frames' 19.6 mm square
fh = [ncyl(0, 0, 7.0, -BEZ_T - 1, 1, 40),
      prism_xz(rrect(-FI_H - 0.05, FI_H + 0.05, -FI_H - 0.05, FI_H + 0.05, FI_R + 0.05), -FI_D0, 1.0),  # insert pocket (top 0.8)
      _bx(-FI_H - 0.05, FI_FL[0], -FI_H - 0.05, FI_H + 0.05, -FI_D, -FI_D0 + 0.01),                  # v16k: 1.4 deep band, left
      _bx(FI_FL[1], FI_H + 0.05, -FI_H - 0.05, FI_H + 0.05, -FI_D, -FI_D0 + 0.01),                   # v16k: right
      _bx(FI_FL[0] - 0.01, FI_FL[1] + 0.01, -FI_H - 0.05, FI_FL[2], -FI_D, -FI_D0 + 0.01),           # v16k: top
      _bx(-2.0, 2.0, FI_H - 0.3, FI_H + 1.6, -FI_D0, 1.0)]                                                # pry notch at the bottom edge
if False: fh += [_bx(sx*5.15, sx*(PX1 + 2.0), TAB_Z0, PZ1 + 2.0, SPLIT - 1.0, -BEZ_T - 0.05) for sx in (-1,)]   # v16z: user back has no tab -> corner left solid   # v16y: left tab only (locating key)   # room for the back's tabs (v16l: 0.05 gap like the key frames; was 0.2 sideways / 0.1 up = front wobbled on the back)
# v16e: the pin-wire slot and the rim-top slot stay in the back only (5.8 mm high below SPLIT): no ceilings in the face-up front
SN_NF = SN_RET + 0.2 + 0.1                                                         # beam's front face (just past the barb face)
fh += [_bx(FX0, FX1, PZ0 + SN_T, FZ0 + 0.01, SPLIT - 0.5, SN_NF + 0.5),              # flex room under the beams (opens into the module cavity)
       _bx(FX0, FX1, PZ0 - 1.0, FZ0 + 0.01, SN_NF, SN_NF + 0.5),                     # slot in front of the beams
       _bx(-SN_MID, SN_MID, PZ0 - 1.0, FZ0 + 0.01, SPLIT - 0.5, SN_NF + 0.5)]        # slot between the free ends
if SN_BOT: fh += [_bx(FX0, FX1, OZ1 - 0.01, PZ1 - SN_T, SPLIT - 0.5, SN_NF + 0.5),        # v16z: bottom beams 1.0 thick (wall was 1.55), flex into the opening
       _bx(FX0, FX1, OZ1 - 0.01, PZ1 + 1.0, SN_NF, SN_NF + 0.5),                         # slot in front of the bottom beams
       _bx(-SN_MID, SN_MID, OZ1 - 0.01, PZ1 + 1.0, SPLIT - 0.5, SN_NF + 0.5)]            # slot between their free ends
if False: fh += [_bx(PIN_XC - PIN_CW/2 - 0.3, min(PIN_XC + PIN_CW/2 + 0.2, BSX_P - 0.8 - 0.15), PINZ - 1.6 - 1.6 - 0.3, PINZ + 0.3, SPLIT - 0.5, FL_TOP + 0.1 + PIN_CH + 0.3)]   # v16x: notch under the +X boss for the pin carrier (10.2 wide, 4.2 tall measured) + 0.3; stays 0.15 clear of the M2 pilot                                 # M2 pilots (self-tapping)
NOTCH = []
# v16y CLIPS front<->back: one arm per side of the back plate (z -3..3), rising in a channel of the front's side wall;
# its barb clicks into a pocket. In the body the arms have only 0.2 mm to flex (need 0.3+): locked once installed.
CL_Z, CL_X0, CL_X1, CL_ROOT, CL_TIP = 5.0, 9.6, PX1, -10.5, -2.4        # v16z2: user: more purchase -> 10 wide (was 6), 1.2 thick (was 0.9)
CL_LEDGE = -4.0                                                        # v16z2: barb underside starts at n -4.0 (was -3.8)
#        # arm: x 9.9..10.8 (0.9 thick), root n -10.5 (8.1 long)
CL_BI = 9.0 # v16z2: 0.6 engagement (was 9.5 = 0.4)
#CL_BI = 9.5                                                            # barb tip x (0.4 engagement)
for sx in (-1, 1):
    def _sx(a, b): return (min(sx*a, sx*b), max(sx*a, sx*b))
    fh += [_bx(*_sx(CL_X0 - 0.1, PX1 + 0.7), -CL_Z - 0.2, CL_Z + 0.2, SPLIT - 0.5, CL_TIP + 0.2),        # channel for the arm
           _bx(*_sx((FX1 - 0.01) if sx > 0 else (CL_BI - 0.1), CL_X0 - 0.09), -CL_Z - 0.2, CL_Z + 0.2, CL_LEDGE, CL_TIP + 0.2)]   # v16z2: +X pocket opens into the module cavity (0.3 sliver otherwise; barb tip 0.5 clear of the housing)           # pocket for the barb (ledge at n -3.8)
parts["JS16 pod front holes (hole)"] = (merge(fh), "#202020")
parts["PRINT JS16 face insert (accent)"] = (prism_xz(rrect(-FI_H, FI_H, -FI_H, FI_H, FI_R), -FI_D, 0.0), "#F07A1E")   # v16k: flush   # v16i: 1.4 thick, 0.6 proud like the key frames
parts["JS16 face insert stick hole (hole)"] = (merge([ncyl(0, 0, 7.0, -FI_D - 1, 1, 40),
    _bx(FI_FL[0] - 0.1, FI_FL[1] + 0.1, FI_FL[2] - 0.1, FI_FL[3], -FI_D - 1, -FI_D0)]), "#202020")   # v16k: step recess under the insert over the opening (0.1 clear of the bezel floor)
# cartridge BACK: the user's plate, squared off and trimmed to the cartridge outline
parts["JS16 mount plate (user)"] = (user_mount(), "#34373C")
parts["JS16 ball + neck removal (hole)"] = (merge([box(P3(0, FL_BOT - 15.0, 0), (34.0, 30.0, 34.0), X, N, Z)]), "#202020")   # v16f: rim-slot sliver cut dropped (slot filled)
UM_HALF = 13.0
parts["JS16 plate corners"] = (box(P3(0, (FL_BOT + UM_TOP)/2, 0), (2*UM_HALF, UM_TOP - FL_BOT, 2*UM_HALF), X, N, Z), "#34373C")
parts["JS16 plate corners round (hole)"] = (cyl(P3(0, 0, 0), X, N, Z, 12.9, 12.9, FL_BOT - 1, UM_TOP + 1, 96), "#202020")
parts["JS16 plate corners keep-open (hole)"] = (merge([
    _bx(-2.5, 13.6, 7.0, 10.5, FL_BOT - 1, UM_TOP + 1),               # pin-row slot runs out through the side (v16d: from 7.0 = the mount's slot, no sliver at the +X edge)
    _bx(-8.75, 8.75, 7.0, 13.6, FL_TOP, UM_TOP + 1)]), "#202020")     # pocket stays open on the pin side (v16f: rim-top slot no longer kept open)
bk = [_bx(-20, PX0, -20, 20, FL_BOT - 1, UM_TOP + 1), _bx(PX1, 20, -20, 20, FL_BOT - 1, UM_TOP + 1),
      _bx(-20, 20, -20, PZ0, FL_BOT - 1, UM_TOP + 1), _bx(-20, 20, PZ1, 20, FL_BOT - 1, UM_TOP + 1)]   # trim to the cartridge outline
parts["JS16 rim side-hole fill"] = (merge([_bx(8.8, 12.9, -1.6, 1.6, FL_BOT + 0.01, UM_TOP - 0.2), _bx(-12.9, -8.8, -1.6, 1.6, FL_BOT + 0.01, UM_TOP - 0.2),
    _bx(-12.9, -8.8, 4.8, 9.0, FL_BOT + 0.01, UM_TOP - 0.2),
    _bx(0.2, 3.4, PZ0 - 1.0, -8.758, FL_TOP - 0.01, SPLIT + 0.5)]), "#34373C")   # v16g: flush with the pocket wall (-8.5 left a 0.26 bump); v16f: + the mount's rim-top wire slot filled (wires exit at the pin end)   # v16c: + the half hole on the -X side (pin end) left by the trim   # v16b: down to the back face (was floating 0.6 above the floor: overhang)
bk += [_bx(-20, 20, -20, TAB_Z0, SPLIT, UM_TOP + 1), _bx(-5.15, 5.15, TAB_Z0 - 0.1, 20, SPLIT, UM_TOP + 1)]
PIN_WIN = (-5.0, PX1 + 1.0, 7.0, PZ1 + 1.0)   # v16y: open out the bottom AND the +X side: pins fully free; back slides on after soldering
#PIN_WIN = (-5.0, PX1 + 1.0, 7.0, 11.6)                              # v16x: pin slot deepened: bottom edge 10.5 -> 11.6 (pins sat on the edge), x from -5.0 out the +X side; 1.4 mm bar left to tie both tabs
bk += [_bx(PIN_WIN[0], PIN_WIN[1], PIN_WIN[2], PIN_WIN[3], FL_BOT - 1.0, UM_TOP + 1.0)]
bk += [_bx(-20, 20, 7.0, 20, FL_BOT - 1.0, UM_TOP + 1.0)]   # v16z: USER's back (testbackclip.stl): cut straight across at z 7.0, left leg + press tab gone   # v16y: through the rim top too (the old +X tab's rim corner would float)   # v16x: frees the pin row + solder joints   # v16e: rim top 1.6 mm now belongs to the front (tabs kept)
for sx in (-1, 1):                                                     # v16y: free the clip arms (U slot, attached at n -10.5 only)
    _a = lambda a, b: (min(sx*a, sx*b), max(sx*a, sx*b))
    bk += [_bx(*_a(8.3, CL_X0), -CL_Z - 0.5, CL_Z + 0.5, CL_ROOT, UM_TOP + 1.0),          # gap opens into the module pocket (no 0.55 sliver)
           _bx(*_a(8.3, PX1 + 1.0), CL_Z, CL_Z + 0.5, CL_ROOT, UM_TOP + 1.0),
           _bx(*_a(8.3, PX1 + 1.0), -CL_Z - 0.5, -CL_Z, CL_ROOT, UM_TOP + 1.0)]
parts["JS16 pod back trim + screw holes (hole)"] = (merge(bk), "#202020")
# the back's 2 tabs reach forward into the front's lower corners; the screws pass through them (clamped between body and boss)
def xn_prism(poly, z0, z1):                                            # (x, n) polygon swept along Z (winding as zdrop)
    poly = poly[::-1] if sum(poly[i-1][0]*poly[i][1] - poly[i][0]*poly[i-1][1] for i in range(len(poly))) < 0 else poly
    return loft([[P3(x, n, z) for x, n in poly] for z in (z0, z1)])
_clips = []
for sx in (-1, 1):
    _clips.append(_bx(min(sx*CL_X0, sx*CL_X1), max(sx*CL_X0, sx*CL_X1), -CL_Z, CL_Z, CL_ROOT - 0.01, CL_TIP))          # arm
    _bp = [(CL_X0 + 0.1, CL_LEDGE), (CL_X0 + 0.1, CL_TIP), (CL_X0, CL_TIP), (CL_BI, CL_TIP - (CL_X0 - CL_BI)*4/3), (CL_BI, CL_LEDGE + (CL_X0 - CL_BI)), (CL_X0, CL_LEDGE)]   # v16z2: 45 deg underside, ~37 deg lead-in ramp   # barb: 45 deg underside (prints), ramp on top
    _clips.append(xn_prism([(sx*x, n) for x, n in _bp], -CL_Z, CL_Z))
parts["JS16 back tabs"] = (merge([_bx(sx*5.2, sx*PX1, TAB_Z0 + 0.05, PZ1, FL_TOP - 0.01, -BEZ_T - 0.15) for sx in ()] + _clips), "#34373C")   # v16z: user removed the left tab   # v16y: left tab only   # v16b: tabs stand on the pocket floor (were 4 mm up: overhang)
def zdrop(x, n, r, z0, z1, k=24):                    # v16b: teardrop hole along Z, point towards +N (up when the back prints back-face down)
    pts = [(x + r*math.cos(math.radians(a)), n + r*math.sin(math.radians(a))) for a in [135 + 270*i/k for i in range(k+1)]] + [(x, n + r*math.sqrt(2))]
    pts = pts[::-1] if sum(pts[i-1][0]*pts[i][1] - pts[i][0]*pts[i-1][1] for i in range(len(pts))) < 0 else pts
    return loft([[P3(px, pn, z) for px, pn in pts] for z in (z0, z1)])
if False: parts["JS16 back tab screw holes (hole)"] = (merge([zdrop(_bsx(sx), BSN, 1.2, TAB_Z0 - 0.5, PZ1 + 0.5) for sx in (-1, 1)]), "#202020")
# not printed: the screw heads and the driver's way in from the open bottom (checked against the body)
if False: parts["JS16 screw heads + driver path (ref)"] = (merge([zcyl(_bsx(sx), BSN, 1.9, BS_HEAD + 0.05, BS_HEAD + 1.6) for sx in (-1, 1)] +
    [zcyl(_bsx(sx), BSN, 1.5, BS_HEAD + 1.6, BS_HEAD + 12.0) for sx in (-1, 1)]), "#C8CCD0")
_zc = (ROOF_Z + zbed(-1.5)) / 2
keepout.append((P3(0, 0, _zc), X, N, Z, 36.6, -FL_BOT + 0.6, zbed(-1.5) - ROOF_Z + 0.6))

# ---------- M3 heat-set insert bosses on the outer wall, countersunk screws through the base plate ----------
BOSS_D, BOSS_H, INS_D, INS_L = 7.5, 11.0, 4.0, 6.7
WIDTH = g["WIDTH"]
BOSS_A = -WIDTH/2 + GD + WALL + BOSS_D/2 - 0.8                 # overlaps the cavity wall by 0.8 mm
def in_box(q, ko):
    c, X, N, Z, sx, sy, sz = ko; d = sub(q, c)
    return abs(dot(d, X)) <= sx/2 and -sy <= dot(d, N) <= 0.6 and abs(dot(d, Z)) <= sz/2
def boss_ok(t):
    c, tg, nin = frame(t)
    if outer_ext(t) > 0.05: return False                      # keep out of the swollen corner (the XIAO lives there)
    for k in range(24):
        for y in (PY, PY+BOSS_H/2, PY+BOSS_H):
            for r in (BOSS_D/2+0.6, BOSS_D/4):
                q = add(add(add(c, mul(nin, BOSS_A + r*math.cos(k*math.pi/12))), mul(tg, r*math.sin(k*math.pi/12))), (0, y, 0))
                if any(in_box(q, ko) for ko in keepout): return False
    return True
cand = [i/400 for i in range(0, 401) if boss_ok(i/400)]
groups = []
for t in cand:
    if groups and t - groups[-1][-1] <= 1.5/400: groups[-1].append(t)
    else: groups.append([t])
spans = [(gr[0], gr[-1]) for gr in groups]
WANT = [0.0, 0.18, 0.36, 0.7, 1.0]                                  # rear end, mid thumb run, after the corner, front end
BOSS_T = []
for w in WANT:
    best = min(cand, key=lambda t: abs(t-w)) if cand else None
    if best is not None and all(abs(best-b) > 0.1 for b in BOSS_T): BOSS_T.append(best)
bosses, inserts, plate_holes = [], [], []
for t in BOSS_T:
    c, tg, nin = frame(t); q = add(c, mul(nin, BOSS_A))
    bosses.append(cyl(q, tg, (0, 1, 0), nin, BOSS_D/2, BOSS_D/2, PY-1.0, PY+BOSS_H, 28))    # down through the bed level, trimmed flat by 'bed trim'
    inserts.append(cyl(q, tg, (0, 1, 0), nin, INS_D/2, INS_D/2, PY-0.5, PY+INS_L, 24))
    plate_holes.append(cyl(q, tg, (0, 1, 0), nin, 1.7, 1.7, -1, PY+1, 32))               # M3 clearance 3.4
    plate_holes.append(cyl(q, tg, (0, 1, 0), nin, 3.4, 1.4, -0.01, 1.99, 32))             # 90 deg countersink, 6.8 at the desk
parts["M3 insert bosses"] = (merge(bosses), "#34373C")
parts["M3 insert holes (hole)"] = (merge(inserts), "#202020")

# ---------- base plate with the XIAO cradle ----------
parts["base plate"] = (g["parts"]["base plate (orange)"][0], "#F07A1E")
parts["plate screw holes + countersinks (hole)"] = (merge(plate_holes), "#202020")
cr = []
for du in (BOARD_BACK+2.5, BE-2.5):
    for da in (-XIAO[1]/2+2.0, XIAO[1]/2-2.0):
        cr.append(cyl(P(du, XS+da, 0), _tgs, (0, 1, 0), _nis, 1.5, 1.5, PY-0.2, BOARD_Y0, 16))        # support posts
for s in (-1, 1):
    a0 = XS + s*(XIAO[1]/2+0.25)
    cr.append(ubox(BOARD_BACK, BOARD_BACK+9, min(a0, a0+s*1.6), max(a0, a0+s*1.6), PY-0.2, BOARD_Y0+XIAO[2]))   # side fences
cr.append(ubox(BOARD_BACK-0.3-2.2, BOARD_BACK-0.3, XS-5, XS+5, PY-0.2, BOARD_Y0+XIAO[2]+1.4))        # rear hook post
cr.append(ubox(BOARD_BACK-0.3-2.2, BOARD_BACK+1.2, XS-5, XS+5, BOARD_Y0+XIAO[2]+0.15, BOARD_Y0+XIAO[2]+1.4))   # hook lip over the PCB
parts["XIAO cradle"] = (merge(cr), "#F07A1E")

# ---------- footprint bands (plate lip) ----------
def _footprint():
    rg = g["ring_at"]; rings = [rg(0, -CAP*(1-j/8), max(0.12, math.sqrt(1-(1-j/8)**2))) for j in range(8)]
    rings += [rg(i/S) for i in range(S+1)] + [rg(1, CAP*j/8, max(0.12, math.sqrt(1-(j/8)**2))) for j in range(1, 9)]
    L, R = [], []
    for k, r in enumerate(rings):
        t = 0 if k < 8 else 1 if k > 8 + S else (k-8)/S
        _, _, nin = frame(t); d = [p[0]*nin[0] + p[2]*nin[2] for p in r]
        L.append((r[d.index(min(d))][0], r[d.index(min(d))][2])); R.append((r[d.index(max(d))][0], r[d.index(max(d))][2]))
    P = L + R[::-1]; Q = [P[0]]
    for p in P[1:]:
        if math.dist(p, Q[-1]) > 0.05: Q.append(p)
    if math.dist(Q[0], Q[-1]) < 0.05: Q.pop()
    A = sum(Q[i-1][0]*Q[i][1] - Q[i][0]*Q[i-1][1] for i in range(len(Q)))
    return Q if A > 0 else Q[::-1]
def _off(P, d):                                                # inward offset that keeps the shape: miter, capped
    out = []
    for i, p in enumerate(P):
        a, b = P[i-1], P[(i+1) % len(P)]
        e1 = norm((p[0]-a[0], p[1]-a[1], 0)); e2 = norm((b[0]-p[0], b[1]-p[1], 0))
        n1 = (-e1[1], e1[0]); n2 = (-e2[1], e2[0]); m = norm((n1[0]+n2[0], n1[1]+n2[1], 0))
        c = max(0.5, m[0]*n1[0]+m[1]*n1[1]); out.append((p[0]+m[0]*d/c, p[1]+m[1]*d/c))
    return out
def band(d0, d1, y0, y1):                                      # closed band between two inward offsets of the footprint
    P = _footprint(); A, B = _off(P, d0), _off(P, d1); m = Mesh(); n = len(P)
    for i in range(n):
        m.v += [(A[i][0], y0, A[i][1]), (B[i][0], y0, B[i][1]), (B[i][0], y1, B[i][1]), (A[i][0], y1, A[i][1])]
    for i in range(n):
        j = (i+1) % n
        for k in range(4):
            k2 = (k+1) % 4; m.quad(4*i+k, 4*i+k2, 4*j+k2, 4*j+k)
    return _out(m)
# v12: the body's bottom is flat on the bed (the v8 tongue lifted everything else 1 mm into the air and broke up the first layer).
# The base plate receives the body instead: a low lip round the outside of the plate, the body drops inside it.
LIP_W, LIP_H, LIP_CL = 1.2, 1.2, 0.2                              # lip width, height above the plate top, clearance to the body
parts["plate lip"] = (merge([band(-(LIP_CL + LIP_W), 1.0, 0.0, PY),                # plate widened under the lip (square desk edge), overlaps the plate
                             band(-(LIP_CL + LIP_W), -LIP_CL, PY - 0.4, PY + LIP_H)]), "#F07A1E")
# everything meant to stand on the bed reaches 1 mm below it and is trimmed here, so the whole bottom is one flat first layer
parts["bed trim (hole)"] = (box((0, PY - 10.0, 0), (600.0, 20.0, 600.0), (1, 0, 0), (0, 1, 0), (0, 0, 1)), "#202020")

# ---------- reference components (not printed) ----------
def lifted(m): o = Mesh(); o.v = [(x, y+LIFT, z) for x, y, z in m.v]; o.t = m.t; return o
parts["XIAO RP2040 (ref)"] = (lifted(g["parts"]["XIAO RP2040 (inside)"][0]), "#1E6B3A")
parts["USB-C receptacle (ref)"] = (lifted(g["parts"]["USB-C receptacle"][0]), "#C8CCD0")
parts["JS16 module (ref)"] = (merge([box(P3((HX0+HX1)/2, -BEZ_T - HH/2, (HZ0+HZ1)/2), (HX1-HX0, HH, HZ1-HZ0), _JX, _JN, _JZ),
    box(P3(PIN_XC, FL_TOP + 0.1 + PIN_CH/2, PINZ - 1.6), (PIN_CW, PIN_CH, 3.2), _JX, _JN, _JZ),                            # v16x: pin carrier 8.0 wide, centred on the pin row (datasheet), was centred at 0.5
    ] + [box(P3(PIN_XC + PIN_P*(k-2), FL_TOP - 2.7/2 + 0.75, PINZ), (1.2, 2.7 + 1.5, 0.3), _JX, _JN, _JZ) for k in range(5)] + [   # v16x: tabs 1.2 wide x 0.3 (datasheet t=0.3), pitch 2.0 (user photo)   # v16x: 5 pins, pitch 1.0, 2.7 below the PCB
    cyl(P3(0, 0, 0), _JX, _JN, _JZ, 2.0, 2.0, -BEZ_T - 1.0, -BEZ_T + 11.45, 16)]), "#9AA0A6")              # stick shaft

# ---------- checks ----------
def report():
    print("bosses at t =", [round(t, 3) for t in BOSS_T], " free spans:", [(round(a, 3), round(b, 3)) for a, b in spans])
    print("JS16 cartridge: outline x %.2f..%.2f z %.2f..%.2f, depth to n %.2f; body opening x %.2f..%.2f z %.2f..%.2f; retention %s %s" % (
        PX0, PX1, PZ0, PZ1, FL_BOT, BX0, BX1, BZ0, BZ1, "snap barbs", SN_BX))
    for i, t in enumerate(KEY_T):
        pp, Xk, Nk, Zk = onface(t); ck, tgk, nink = frame(t)
        lo = [add(add(pp, mul(Nk, -5.0)), mul(Zk, s*7)) for s in (-1, 1)] + [add(add(pp, mul(Nk, -9.8)), mul(Zk, s*5.5)) for s in (-1, 1)]
        print("key %d switch bottom: lowest %.1f mm above body bottom, closest a %.1f" % (i+1, min(q[1] for q in lo)-PY, min(dot(sub(q, ck), nink) for q in lo)))

# 3MF writer at 0.001 mm (gen_dock's rounds to 0.1 mm, which breaks small features)
import zipfile
def to_z_up(v): return (v[0], -v[2], v[1])
def write_3mf(path, items):
    objs, build, cols = [], [], []
    for i, (name, (m, col)) in enumerate(items, start=1):
        vs = "".join(f'<vertex x="{x:.3f}" y="{y:.3f}" z="{z:.3f}"/>' for x, y, z in map(to_z_up, m.v))
        ts = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in m.t)
        cols.append(f'<m:colorgroup id="{1000+i}"><m:color color="{col}FF"/></m:colorgroup>')
        objs.append(f'<object id="{i}" name="{name}" type="model" pid="{1000+i}" pindex="0"><mesh><vertices>{vs}</vertices><triangles>{ts}</triangles></mesh></object>')
        build.append(f'<item objectid="{i}"/>')
    model = ('<?xml version="1.0" encoding="UTF-8"?><model unit="millimeter" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
             'xmlns:m="http://schemas.microsoft.com/3dmanufacturing/material/2015/02">'
             f'<resources>{"".join(cols)}{"".join(objs)}</resources><build>{"".join(build)}</build></model>')
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        z.writestr("[Content_Types].xml", '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
        z.writestr("_rels/.rels", '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
        z.writestr("3D/3dmodel.model", model)

def signed_volume(m):
    v = 0.0
    for a, b, c in m.t:
        p, q, r = m.v[a], m.v[b], m.v[c]
        v += p[0]*(q[1]*r[2]-q[2]*r[1]) - p[1]*(q[0]*r[2]-q[2]*r[0]) + p[2]*(q[0]*r[1]-q[1]*r[0])
    return v/6
def outward(m):                                              # helpers can come out inside-out with a left-handed axis set
    if signed_volume(m) < 0: m.t = [(a, c, b) for a, b, c in m.t]
    return m
if __name__ == "__main__":
    report()
    print("wall under USB slot: %.2f mm; slot top %.1f (body line groove starts %.1f)" % (USB_Y - POCKET[1]/2 - PY, USB_Y + POCKET[1]/2, PY + g["GROOVE"][1]))
    flipped = [n for n, (m, c) in parts.items() if signed_volume(m) < 0]
    for n in flipped: outward(parts[n][0])
    print("flipped inside-out parts:", flipped)
    items = list(parts.items())
    write_3mf(os.path.join(HERE, "dock-print.3mf"), items)
    for name, (m, col) in items:
        print(f"{name:42s} verts={len(m.v):5d} tris={len(m.t):5d}")
