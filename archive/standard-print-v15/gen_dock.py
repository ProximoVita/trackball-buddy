#!/usr/bin/env python3
"""Sculpted one-piece trackball macro dock (concept) around a ProtoArc EM01 NL at 20 deg tilt.
Mirrors the three.js view-3 geometry. Writes 3MF files (one object per part, coloured) in z-up mm:
    layerling X = three x,  layerling Y = -three z,  layerling Z = three y.
"""
import math, os, sys, zipfile

OUT = os.path.dirname(os.path.abspath(__file__))
S = int(sys.argv[1]) if len(sys.argv) > 1 else 72        # sections along the body
PY = 3.0   # orange base plate thickness; the body sits on it (desk to top stays 35 mm)
R = 6.0

def add(a, b): return (a[0]+b[0], a[1]+b[1], a[2]+b[2])
def sub(a, b): return (a[0]-b[0], a[1]-b[1], a[2]-b[2])
def mul(a, k): return (a[0]*k, a[1]*k, a[2]*k)
def dot(a, b): return a[0]*b[0]+a[1]*b[1]+a[2]*b[2]
def cross(a, b): return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])
def norm(a):
    l = math.sqrt(dot(a, a)); return (a[0]/l, a[1]/l, a[2]/l)

# ---------- path (centripetal Catmull-Rom, arc-length parametrised) ----------
THUMB_X0 = float(os.environ.get("THUMB_X0", "-79.2"))   # thumb run: straight, parallel to the EM01 side; x where it crosses z = 0
_K = math.tan(0.12)                                     # EM01 yaw: its side runs x = X0 - K*z
def _L(z): return (THUMB_X0 - _K*z, z)
FRONT_K = math.tan(math.radians(6.9))                  # front run: parallel to the EM01 front edge, z = -99 + FRONT_K*(x-5)
FRONT_EXT = 24.0                                         # front run extended to the right for key 5 (trimmed below)
ARM_EXT = float(os.environ.get("ARM_EXT", "26.2"))          # v13: analog arm +20, v14: +6.2 more (arms equal from the corner); key 3, stick, key 5 ride out with the end
THUMB_CUT = float(os.environ.get("THUMB_CUT", "6.2"))        # v14: thumb arm 6.2 shorter at its rear end; keys 1, 2, 4 ride in with it (spacing kept)
BEND_R = float(os.environ.get("BEND_R", "35"))          # radius of the corner between the two straight runs
def _corner():
    x = (THUMB_X0 + _K*99 + _K*FRONT_K*5)/(1 + _K*FRONT_K); return (x, -99 + FRONT_K*(x-5))
_C = _corner(); _ut = (-_K, 1); _ut = (_ut[0]/math.hypot(*_ut), _ut[1]/math.hypot(*_ut))      # back along the thumb run
_uf = (1, FRONT_K); _uf = (_uf[0]/math.hypot(*_uf), _uf[1]/math.hypot(*_uf))                     # along the front run
_cc = (_C[0]+(_ut[0]+_uf[0])*BEND_R, _C[1]+(_ut[1]+_uf[1])*BEND_R)                            # arc centre (runs are 90 deg apart)
def _arc(k):
    a0 = math.atan2(_C[1]+_ut[1]*BEND_R-_cc[1], _C[0]+_ut[0]*BEND_R-_cc[0]); a1 = math.atan2(_C[1]+_uf[1]*BEND_R-_cc[1], _C[0]+_uf[0]*BEND_R-_cc[0])
    da = (a1-a0+math.pi) % (2*math.pi)-math.pi; a = a0+da*k; return (_cc[0]+BEND_R*math.cos(a), _cc[1]+BEND_R*math.sin(a))
def _F(x): return (x, -99 + FRONT_K*(x-5))
_zt = _C[1]+_ut[1]*BEND_R
END_MARGIN = 11.0                                        # outer key centre to where the rounded end cap starts
REAR_TRIM, FRONT_TRIM = 18-END_MARGIN, 22.8-END_MARGIN  # empty length removed past key 1 and key 5
THUMB_START = 38.0 - (REAR_TRIM + THUMB_CUT)*math.cos(0.12)   # rear end of the thumb run (z, mm)
CP = [_L(THUMB_START), _L((2*THUMB_START+_zt)/3), _L((THUMB_START+2*_zt)/3), _L(_zt)] + [_arc(k/4) for k in range(1, 4)] + [_F(_C[0]+_uf[0]*BEND_R), _F(_C[0]+_uf[0]*BEND_R+10), _F(-4), _F(28), _F(28+FRONT_EXT-FRONT_TRIM+ARM_EXT)]
def cr_segment(p0, p1, p2, p3, n=40):
    def tj(ti, a, b): return ti + math.dist(a, b) ** 0.5
    t0 = 0; t1 = tj(t0, p0, p1); t2 = tj(t1, p1, p2); t3 = tj(t2, p2, p3)
    pts = []
    for k in range(n):
        t = t1 + (t2 - t1) * k / n
        def lerp(a, b, ta, tb):
            if tb - ta < 1e-9: return a
            return ((tb - t) / (tb - ta) * a[0] + (t - ta) / (tb - ta) * b[0], (tb - t) / (tb - ta) * a[1] + (t - ta) / (tb - ta) * b[1])
        A1 = lerp(p0, p1, t0, t1); A2 = lerp(p1, p2, t1, t2); A3 = lerp(p2, p3, t2, t3)
        B1 = lerp(A1, A2, t0, t2); B2 = lerp(A2, A3, t1, t3)
        pts.append(lerp(B1, B2, t1, t2))
    return pts
ext = [(2*CP[0][0]-CP[1][0], 2*CP[0][1]-CP[1][1])] + CP + [(2*CP[-1][0]-CP[-2][0], 2*CP[-1][1]-CP[-2][1])]
dense = []
for i in range(1, len(ext) - 2): dense += cr_segment(ext[i-1], ext[i], ext[i+1], ext[i+2])
dense.append(CP[-1])
cum = [0.0]
for i in range(1, len(dense)): cum.append(cum[-1] + math.dist(dense[i-1], dense[i]))
LEN = cum[-1]
def at(t):
    s = max(0, min(1, t)) * LEN
    lo = 0
    while lo < len(cum) - 2 and cum[lo+1] < s: lo += 1
    seg = cum[lo+1] - cum[lo] or 1
    k = (s - cum[lo]) / seg
    a, b = dense[lo], dense[lo+1]
    return (a[0] + (b[0]-a[0])*k, a[1] + (b[1]-a[1])*k)
def frame(t):
    c = at(t); e = 1e-3
    a, b = at(max(0, t-e)), at(min(1, t+e))
    tg = norm((b[0]-a[0], 0, b[1]-a[1]))
    nin = (-tg[2], 0, tg[0])
    return (c[0], 0.0, c[1]), tg, nin

def ss(t): return 0 if t <= 0 else 1 if t >= 1 else t*t*(3-2*t)
def T(mm): return mm/LEN            # arc length from the rear end -> t
def E(mm): return 1-mm/LEN          # arc length from the front end -> t
TOP, LIP = 32, 6                     # body above the plate: level top 35 mm and lip 9 mm from the desk, as in standard v13
WIDTH = 24.0                          # standard body width: fits MX + hot-swap (18.5), thumbstick module (21.5), RP2040-Zero flat (23)
THUMB_ANG, FRONT_ANG = 57, 75         # key-face angles: thumb keys tilted up toward the thumb, front pod steep
ZONES = [(0, (WIDTH, LIP, TOP, THUMB_ANG)), (T(76-REAR_TRIM), (WIDTH, LIP, TOP, THUMB_ANG)), (T(106-REAR_TRIM), (WIDTH, LIP, TOP, FRONT_ANG)), (1, (WIDTH, LIP, TOP, FRONT_ANG))]
def dims0(t):
    for i in range(len(ZONES)-1):
        a, A = ZONES[i]; b, B = ZONES[i+1]
        if t <= b:
            k = ss((t-a)/(b-a)); return tuple(A[j] + (B[j]-A[j])*k for j in range(4))
    return ZONES[-1][1]
def dims(t):
    w, hl, ho, _ = dims0(t); e = ss(min(t, 1-t)/0.08)
    return w, hl, ho                   # constant width and height; only the rounded end caps close the ends
RF = (0.01, 0.01, 2.5, 4.0, 9.0)     # corner rounds: outer foot (square: prints flat on the bed, v12), inner foot, lip, face-to-top, outer top edge
NF = 6                                # points per round
def face(t):
    """key face of the section at t: (x_inner, y_inner, run) = straight line from the lip corner up to the top."""
    w, hl, ho = dims(t); ang = dims0(t)[3]
    return w/2, hl, (ho-hl)/math.tan(math.radians(ang))
def fillet_poly(P, radii, n=NF):
    out = []
    for i, (p, r) in enumerate(zip(P, radii)):
        a, b = P[i-1], P[(i+1) % len(P)]
        u = norm((a[0]-p[0], a[1]-p[1], 0)); v = norm((b[0]-p[0], b[1]-p[1], 0))
        th = math.acos(max(-1, min(1, u[0]*v[0]+u[1]*v[1])))
        d = min(r/math.tan(th/2), 0.45*math.dist(a, p), 0.45*math.dist(b, p)); rr = d*math.tan(th/2)
        p1 = (p[0]+u[0]*d, p[1]+u[1]*d); p2 = (p[0]+v[0]*d, p[1]+v[1]*d)
        bis = norm((u[0]+v[0], u[1]+v[1], 0)); h = rr/math.sin(th/2); cc = (p[0]+bis[0]*h, p[1]+bis[1]*h)
        a1 = math.atan2(p1[1]-cc[1], p1[0]-cc[0]); a2 = math.atan2(p2[1]-cc[1], p2[0]-cc[0])
        da = (a2-a1+math.pi) % (2*math.pi)-math.pi
        out += [(cc[0]+rr*math.cos(a1+da*k/(n-1)), cc[1]+rr*math.sin(a1+da*k/(n-1))) for k in range(n)]
    return out
GROOVE = (11.8, 10.2, 1.0)            # body line on the outer wall: top, bottom (above the plate), depth; 45 deg top edge prints without support
def profile(w, hl, ho, run):
    g1, g2, d = GROOVE
    P = [(-w/2, 0), (w/2, 0), (w/2, hl), (w/2-run, ho), (-w/2, ho),
         (-w/2, g1), (-w/2+d, g1-d), (-w/2+d, g2), (-w/2, g2)]
    return fillet_poly(P, RF + (0.3, 0.3, 0.2, 0.3))
def plate_profile(w):                 # base plate: same footprint as the body, small round on the desk edge
    return fillet_poly([(-w/2, -PY), (w/2, -PY), (w/2, 0), (-w/2, 0)], (0.8, 0.8, 0.01, 0.01))
def crest_pt(w, ho, run=None):  # middle of the outer top round, taken from the real (possibly squeezed) fillet
    hl = LIP; run = (ho-hl)/math.tan(math.radians(75)) if run is None else run
    P = profile(w, hl, ho, run); a = P[4*NF+NF//2-1]; b = P[4*NF+NF//2]; return ((a[0]+b[0])/2, (a[1]+b[1])/2)

# ---------- mesh helpers ----------
class Mesh:
    def __init__(s): s.v = []; s.t = []
    def quad(s, a, b, c, d): s.t += [(a, b, c), (a, c, d)]
def loft(rings, closed_ring=True):
    """rings: list of equal-length vertex loops; caps both ends with a centre fan"""
    m = Mesh(); K = len(rings[0])
    for r in rings: m.v += r
    for i in range(len(rings)-1):
        for j in range(K):
            j2 = (j+1) % K
            m.quad(i*K+j, (i+1)*K+j, (i+1)*K+j2, i*K+j2)
    for idx, flip in ((0, False), (len(rings)-1, True)):
        ring = rings[idx]; cen = mul(tuple(map(sum, zip(*ring))), 1/K); ci = len(m.v); m.v.append(cen)
        for j in range(K):
            a, b = idx*K+j, idx*K+(j+1) % K
            m.t.append((ci, b, a) if flip else (ci, a, b))
    return m
def box(cx, size, X=(1,0,0), Y=(0,1,0), Z=(0,0,1)):
    sx, sy, sz = [q/2 for q in size]; m = Mesh()
    for dx in (-1, 1):
        for dy in (-1, 1):
            for dz in (-1, 1):
                m.v.append(add(cx, add(mul(X, dx*sx), add(mul(Y, dy*sy), mul(Z, dz*sz)))))
    # vertex index = (dx>0)*4 + (dy>0)*2 + (dz>0)
    F = [(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)]
    for f in F: m.quad(*f)
    return m
def frustum(c, X, Y, Z, b, tp, h, y0=0):
    """square frustum: bottom side b at local y0, top side tp at y0+h"""
    m = Mesh()
    for (s, y) in ((b, y0), (tp, y0+h)):
        for (u, w) in ((-1,-1),(1,-1),(1,1),(-1,1)):
            m.v.append(add(c, add(mul(X, u*s/2), add(mul(Y, y), mul(Z, w*s/2)))))
    m.quad(0,3,2,1); m.quad(4,5,6,7)
    for j in range(4):
        j2 = (j+1) % 4; m.quad(j, j2, 4+j2, 4+j)
    return m
def cyl(c, X, Y, Z, r1, r2, y0, y1, n=20):
    rings = []
    for (r, y) in ((r1, y0), (r2, y1)):
        rings.append([add(c, add(mul(X, r*math.cos(2*math.pi*k/n)), add(mul(Y, y), mul(Z, -r*math.sin(2*math.pi*k/n))))) for k in range(n)])
    return loft(rings)
def tube(pts, r, n=6):
    rings = []
    for i, p in enumerate(pts):
        a, b = pts[max(0, i-1)], pts[min(len(pts)-1, i+1)]
        T = norm(sub(b, a)); U = norm(cross(T, (0,1,0)) if abs(T[1]) < 0.9 else cross(T, (1,0,0))); W = cross(T, U)
        rings.append([add(p, add(mul(U, r*math.cos(2*math.pi*k/n)), mul(W, r*math.sin(2*math.pi*k/n)))) for k in range(n)])
    return loft(rings)

# ---------- body ----------
CAP = 10.0   # rounded end caps (mm)
def ring_at(t, ext=0.0, k=1.0):
    c, tg, nin = frame(t); w, hl, ho = dims(t); c = add(c, mul(tg, ext))
    return [add(add(c, mul(nin, a*k)), (0, v*k+PY, 0)) for a, v in profile(w, hl, ho, face(t)[2])]
def along(fn):  # loft any ring function along the path, with the rounded end caps
    r = [fn(0, -CAP*(1-j/8), max(0.12, math.sqrt(1-(1-j/8)**2))) for j in range(8)]
    r += [fn(i/S) for i in range(S+1)]
    r += [fn(1, CAP*j/8, max(0.12, math.sqrt(1-(j/8)**2))) for j in range(1, 9)]
    return loft(r)
def plate_ring(t, ext=0.0, k=1.0):
    c, tg, nin = frame(t); w, hl, ho = dims(t); c = add(c, mul(tg, ext))
    return [add(add(c, mul(nin, a*k)), (0, v+PY, 0)) for a, v in plate_profile(w)]
parts = {"dock body": (along(ring_at), "#34373C"), "base plate (orange)": (along(plate_ring), "#F07A1E")}

def onface(t, a=0.0):
    c, tg, nin = frame(t); w, hl, ho = dims(t); x0, y0, run = face(t)
    slope = math.atan2(ho-y0, run); a = x0-run/2+a; h = (y0+ho)/2
    N = norm(add(mul((0,1,0), math.cos(slope)), mul(nin, math.sin(slope))))
    X = tg; Z = norm(cross(X, N))
    return add(add(c, mul(nin, a)), (0, h+PY, 0)), X, N, Z

def merge(ms):
    out = Mesh()
    for m in ms:
        o = len(out.v); out.v += m.v; out.t += [(a+o, b+o, c+o) for a, b, c in m.t]
    return out

keys, switches = [], []
for t in (T(18-REAR_TRIM), T(40-REAR_TRIM), T(62-REAR_TRIM), E(49+FRONT_EXT-FRONT_TRIM), E(22.8-FRONT_TRIM)):   # thumb keys 1, 2, 4 (22 mm pitch); key 3 (index); key 5 right of the stick
    p, X, Y, Z = onface(t)
    switches.append(frustum(p, X, Y, Z, 15.6, 15.6, 5))
    keys.append(frustum(p, X, Y, Z, 18, 12.7, 8.5, 5))
parts["keycaps 1 2 4 (thumb) + 3 + 5"] = (merge(keys), "#3C3F44")
p, X, Y, Z = onface(E(22.8+FRONT_EXT-FRONT_TRIM))
# K-Silver JS16 (TMR) thumbstick: listing envelope ~22.9 x 20.8 x 20.8 mm (incl. stick); body ~11.5 mm deep behind the face,
# stick ~9.3 mm above it. Modelled: teal dome + shaft through a round face opening, printed thumb cap on top.
JS16 = dict(along_face=20.8, along_run=22.9, depth=11.5, shaft_d=4.0, shaft_up=9.3, cap_d=17.0, cap_h=4.5, dome_d=13.0)
_j = JS16
stick = merge([cyl(p, X, Y, Z, _j["dome_d"]/2, _j["dome_d"]/2-2, -1.0, 2.5, 24),                       # teal dome in the face opening
               cyl(p, X, Y, Z, _j["shaft_d"]/2, _j["shaft_d"]/2, 2.0, _j["shaft_up"], 12),               # stick shaft
               cyl(p, X, Y, Z, _j["cap_d"]/2, _j["cap_d"]/2-1, _j["shaft_up"]-1.5, _j["shaft_up"]-1.5+_j["cap_h"], 28)])  # printed thumb cap
js16_body = box(add(p, mul(Y, -_j["depth"]/2-0.5)), (_j["along_run"], _j["depth"], _j["along_face"]), X, Y, Z)
ring_ = cyl(p, X, Y, Z, _j["cap_d"]/2+0.4, _j["cap_d"]/2+0.4, _j["shaft_up"]-1.5+_j["cap_h"]-0.6, _j["shaft_up"]-1.5+_j["cap_h"]+0.4, 28)
parts["analog stick (JS16 + cap)"] = (stick, "#3A3D40")
parts["JS16 module (inside)"] = (js16_body, "#9AA0A6")

# ---------- square port block: the thumb run continues straight past the bend and ends in a flat face ----------
# The XIAO RP2040 lies flat on the plate along the thumb run; its USB-C points straight forward (parallel to the thumb keys)
# out of that face, which sits on the outer face line of the front run.
XIAO = (21.0, 17.5, 1.0)                                   # board length, width, PCB thickness
S_T = (THUMB_START - _zt)/math.cos(0.12)                   # arc length of the straight thumb run (it ends where the bend starts)
_ts = T(S_T - 12)                                          # stub starts inside the straight run
_c0, _tgs, _nis = frame(_ts); _ws, _hls, _hos = dims(_ts); _runs = face(_ts)[2]
_nf = (math.sin(math.radians(6.9)), 0, -math.cos(math.radians(6.9)))     # outward normal of the front run's outer face
_pf = add((_F(0)[0], 0, _F(0)[1]), mul(_nf, WIDTH/2))                     # a point on that outer face
STUB_LEN = dot(sub(_pf, _c0), _nf)/dot(_tgs, _nf)          # distance along the thumb direction to the outer face
PLINTH_R = float(os.environ.get("PLINTH_R", "23"))       # = the dock's inner-corner radius (BEND_R - WIDTH/2)
BLEND_R = float(os.environ.get("BLEND_R", "14"))         # concave blend that runs the plinth's curve into the body's outer curve
XIAO_SHIFT, CORNER_WALL, USB_LIP = 1.25, 1.5, 1.0          # board moved toward the inner side; wall left at its corner; connector overhang
POCKET = (13.0, 7.5)                                        # opening for the plug's overmould (w x h)
# local plan coords of the plinth: u along the thumb direction from _c0, a across (+a toward the trackball)
_uT = 12.0                                                  # where the body's bend starts (stub starts 12 mm before it)
_RO = BEND_R + WIDTH/2; _O = (_uT, -WIDTH/2 + _RO)          # body's outer corner circle
def _plinth_outline(u1):
    """straight wall -> convex PLINTH_R arc -> concave BLEND_R -> tangent onto the body's outer curve. Returns polyline [(u,a)], T1, P"""
    C1 = (u1, -WIDTH/2 + PLINTH_R)
    r1, r2 = PLINTH_R + BLEND_R, _RO + BLEND_R               # fillet centre P: |P-C1| = r1, |P-O| = r2 (outside both)
    dx, dy = _O[0]-C1[0], _O[1]-C1[1]; d = math.hypot(dx, dy)
    x = (r1*r1 - r2*r2 + d*d)/(2*d); h = math.sqrt(max(0.0, r1*r1 - x*x))
    bx, by = C1[0] + dx*x/d, C1[1] + dy*x/d
    cands = [(bx - dy*h/d, by + dx*h/d), (bx + dy*h/d, by - dx*h/d)]
    P = max(cands, key=lambda q: q[0])                       # the one out in front (notch side)
    T1 = (C1[0] + (P[0]-C1[0])*PLINTH_R/r1, C1[1] + (P[1]-C1[1])*PLINTH_R/r1)
    T2 = (_O[0] + (P[0]-_O[0])*_RO/r2, _O[1] + (P[1]-_O[1])*_RO/r2)
    pts = [(0.0, -WIDTH/2), (u1, -WIDTH/2)]
    a0 = math.atan2(-WIDTH/2 - C1[1], 0.0); a1 = math.atan2(T1[1]-C1[1], T1[0]-C1[0])
    pts += [(C1[0] + PLINTH_R*math.cos(a0 + (a1-a0)*k/16), C1[1] + PLINTH_R*math.sin(a0 + (a1-a0)*k/16)) for k in range(1, 17)]
    b0 = math.atan2(T1[1]-P[1], T1[0]-P[0]); b1 = math.atan2(T2[1]-P[1], T2[0]-P[0]); db = (b1-b0+math.pi) % (2*math.pi) - math.pi
    pts += [(P[0] + BLEND_R*math.cos(b0 + db*k/10), P[1] + BLEND_R*math.sin(b0 + db*k/10)) for k in range(1, 11)]
    return pts, T1, C1
# push the plinth back as far as possible while the whole pocket opening still sits on the PLINTH_R curve (1 mm margin)
for _d10 in range(0, 400):
    U1 = _uT + _d10/10
    OUTLINE, _T1, _C1 = _plinth_outline(U1)
    if _T1[1] >= XIAO_SHIFT + POCKET[0]/2 + 1.0: break
STUB_LEN = OUTLINE[-1][0]
def _amin(u):
    for (u0, a0), (u1_, a1_) in zip(OUTLINE, OUTLINE[1:]):
        if u0 <= u <= u1_ and u1_ > u0: return a0 + (a1_-a0)*(u-u0)/(u1_-u0)
    return OUTLINE[-1][1] if u > OUTLINE[-1][0] else -WIDTH/2
def stub_rings(prof, lift):
    us = sorted(set([q[0] for q in OUTLINE]))
    out = []
    for u in us:
        lo = _amin(u); span = WIDTH/2 - lo
        out.append([add(add(add(_c0, mul(_tgs, u)), mul(_nis, lo + (a+WIDTH/2)/WIDTH*span)), (0, v+lift, 0)) for a, v in prof])
    return out
def _front_u(a):                                            # front surface on the PLINTH_R curve at offset a
    return _C1[0] + math.sqrt(max(0.0, PLINTH_R**2 - (a-_C1[1])**2))
USB_Y = PY + 1.5 + XIAO[2] + 1.6                           # plate + standoffs + PCB + half the connector
BLOCK_H = USB_Y + 1.6 + 2.0 + 1.3 - PY                     # top of connector + 2 mm roof + margin, above the plate
def block_profile(w):                                      # low square plinth: only as tall as the board needs
    return fillet_poly([(-w/2, 0), (w/2, 0), (w/2, BLOCK_H), (-w/2, BLOCK_H)], (0.8, 0.8, 2.0, 2.0))
# ---------- smooth outer corner: one round, tangent to both straight outer walls, that takes in the plinth ----------
def _p2(v): return (v[0], v[2])
def _w(u, a): q = add(add(_c0, mul(_tgs, u)), mul(_nis, a)); return (q[0], q[2])
_nT = (-_nis[0], -_nis[2])                                   # thumb outer normal (plan)
_ft = frame(E(30))[1:]; _nF = (-_ft[1][0], -_ft[1][2]); _tF = (_ft[0][0], _ft[0][2])
_pT = _w(0, -WIDTH/2)                                       # a point on the thumb outer wall
_pF = add(frame(E(30))[0], mul(_ft[1], -WIDTH/2)); _pF = (_pF[0], _pF[2])
_tT = (_tgs[0], _tgs[2])
def _isect(p1, d1, p2, d2):
    den = d1[0]*d2[1]-d1[1]*d2[0]; k = ((p2[0]-p1[0])*d2[1]-(p2[1]-p1[1])*d2[0])/den; return (p1[0]+d1[0]*k, p1[1]+d1[1]*k)
_K = _isect(_pT, _tT, _pF, _tF)                              # outer corner point of the L
_bis = norm((-_nT[0]-_nF[0], 0, -_nT[1]-_nF[1])); _bis = (_bis[0], _bis[2])   # into the body
def _fcentre(r): return (_K[0]+_bis[0]*r*math.sqrt(2), _K[1]+_bis[1]*r*math.sqrt(2))
_need = [_w(u, a) for u, a in OUTLINE]                       # the plinth outline must sit inside the new outer edge
OUTER_R_MAX = next(r10/10 for r10 in range(470, 20, -1) if all(math.dist(q, _fcentre(r10/10)) <= r10/10 + 1e-6 for q in _need
               if (q[0]-_fcentre(r10/10)[0])*_tT[0]+(q[1]-_fcentre(r10/10)[1])*_tT[1] > 0))
OUTER_R = min(OUTER_R_MAX, float(os.environ.get("OUTER_R", PLINTH_R)))   # = the inner-corner curve; keeps the USB pocket shallow
_F2 = _fcentre(OUTER_R)
def _inside(q):
    if (q[0]-_K[0])*_nT[0]+(q[1]-_K[1])*_nT[1] > 1e-6: return False
    if (q[0]-_K[0])*_nF[0]+(q[1]-_K[1])*_nF[1] > 1e-6: return False
    if (q[0]-_F2[0])*_tT[0]+(q[1]-_F2[1])*_tT[1] > 0 and -((q[0]-_F2[0])*_tF[0]+(q[1]-_F2[1])*_tF[1]) > 0:
        return math.dist(q, _F2) <= OUTER_R
    return True
def outer_ext(t):                                            # how far the outer wall moves out at t
    c, tg, nin = frame(t); s = WIDTH/2
    while s < WIDTH/2 + 40 and _inside((c[0]-nin[0]*(s+0.2), c[2]-nin[2]*(s+0.2))): s += 0.2
    return max(0.0, s - WIDTH/2)
def _shift(a, e): return a - e*min(1.0, max(0.0, (-a-2.0)/8.0))   # outer half moves out, centre stays
def ring_at(t, ext=0.0, k=1.0):
    c, tg, nin = frame(t); w, hl, ho = dims(t); c = add(c, mul(tg, ext)); e = outer_ext(t) if ext == 0 else 0.0
    return [add(add(c, mul(nin, _shift(a, e)*k)), (0, v*k+PY, 0)) for a, v in profile(w, hl, ho, face(t)[2])]
def plate_ring(t, ext=0.0, k=1.0):
    c, tg, nin = frame(t); w, hl, ho = dims(t); c = add(c, mul(tg, ext)); e = outer_ext(t) if ext == 0 else 0.0
    return [add(add(c, mul(nin, _shift(a, e)*k)), (0, v+PY, 0)) for a, v in plate_profile(w)]
parts["dock body"] = (along(ring_at), "#34373C"); parts["base plate (orange)"] = (along(plate_ring), "#F07A1E")
# board: as far forward as the new outer wall allows (1.5 mm wall at its outer front corner)
def _wall_u(a, wall):                                        # along the thumb direction, where the outer surface (minus wall) is at offset a
    u = 0.0
    while u < 120 and _inside(_w(u + 0.1, a - 0.0)) and math.dist(_w(u + 0.1, a), _F2) <= OUTER_R - wall + (0 if (_w(u+0.1,a)[0]-_F2[0])*_tT[0]+(_w(u+0.1,a)[1]-_F2[1])*_tT[1] > 0 else 1e9): u += 0.1
    return u
_end = add(_c0, mul(_tgs, STUB_LEN))
# USB-C at the apex of the outer round: there the surface faces straight along the thumb direction, so the opening is square and flush.
def _ua(q): d = (q[0]-_c0[0], q[1]-_c0[2]); return (d[0]*_tgs[0]+d[1]*_tgs[2], d[0]*_nis[0]+d[1]*_nis[2])
_F2u, _F2a = _ua(_F2)
XIAO_SHIFT = _F2a                                            # board (and port) centred on the apex
def _surf_u(a):                                              # outer surface along the thumb direction at offset a
    u = 0.0
    while u < 150 and _inside(_w(u + 0.05, a)): u += 0.05
    return u
def _clear(u, a, wall):                                      # point inside the body by at least `wall` (plan)
    return all(_inside(_w(u + wall*math.cos(k*math.pi/8), a + wall*math.sin(k*math.pi/8))) for k in range(16))
BOARD_END = 0.0
while all(_clear(BOARD_END + 0.1, XIAO_SHIFT + sgn*XIAO[1]/2, CORNER_WALL) for sgn in (-1, 1)): BOARD_END += 0.1
USB_FACE = BOARD_END + USB_LIP                               # connector mouth
_SURF = _surf_u(XIAO_SHIFT)
RECESS = _SURF - USB_FACE
SURF_DROP = _SURF - min(_surf_u(XIAO_SHIFT - POCKET[0]/2), _surf_u(XIAO_SHIFT + POCKET[0]/2))   # curvature across the opening
def stadium_prism(c, X, Y, Z, w, h, z0, z1, n=10):           # rounded-end slot (USB-C overmould shape), extruded along Z
    r = h/2; pts = []
    for side, cx in ((1, w/2 - r), (-1, -(w/2 - r))):
        for k in range(n+1):
            th = -math.pi/2 + math.pi*k/n
            pts.append((side*(cx*side + r*math.cos(th)), side*r*math.sin(th)))
    return loft([[add(c, add(mul(X, x), add(mul(Y, y), mul(Z, z)))) for x, y in pts] for z in (z0, z1)])
_pk0 = add(add(_c0, mul(_nis, XIAO_SHIFT)), (0, USB_Y, 0))
parts["USB-C pocket (hole)"] = (stadium_prism(_pk0, _nis, (0, 1, 0), _tgs, POCKET[0], POCKET[1], USB_FACE - 0.3, _SURF + 3.0), "#0B0B0C")
_bc = add(add(_c0, mul(_tgs, BOARD_END-XIAO[0]/2)), mul(_nis, XIAO_SHIFT))
parts["USB-C receptacle"] = (stadium_prism(_pk0, _nis, (0, 1, 0), _tgs, 8.94, 3.26, BOARD_END - 6.5, USB_FACE), "#C8CCD0")
parts["XIAO RP2040 (inside)"] = (box(add(_bc, (0, PY+1.5+XIAO[2]/2, 0)), (XIAO[0], XIAO[2], XIAO[1]), _tgs, (0, 1, 0), _nis), "#1E6B3A")

# ---------- trackball (EM01 NL, 20 deg tilt on hinge) ----------
def rot_y(v, a): c, s = math.cos(a), math.sin(a); return (c*v[0]+s*v[2], v[1], -s*v[0]+c*v[2])
def rot_z(v, a): c, s = math.cos(a), math.sin(a); return (c*v[0]-s*v[1], s*v[0]+c*v[1], v[2])
HX, TILT, YAW = 20.0, -math.radians(20), -0.12
def tbw(v):  # trackball-local -> world
    return add((HX, 0, 0), rot_y(rot_z(add(v, (-32, 0, 0)), TILT), YAW))
def ellipsoid_top(cx, sx, sy, sz, nu=22, nv=7):
    rings = []
    for iv in range(nv+1):
        ph = (math.pi/2)*iv/nv
        if iv == nv: ph = math.pi/2*0.999
        rings.append([tbw(add(cx, (sx*math.cos(ph)*math.cos(2*math.pi*k/nu), sy*math.sin(ph), -sz*math.cos(ph)*math.sin(2*math.pi*k/nu)))) for k in range(nu)])
    return loft(rings)
def sphere(cx, r, nu=18, nv=10):
    rings = []
    for iv in range(1, nv):
        ph = -math.pi/2 + math.pi*iv/nv
        rings.append([tbw(add(cx, (r*math.cos(ph)*math.cos(2*math.pi*k/nu), r*math.sin(ph), -r*math.cos(ph)*math.sin(2*math.pi*k/nu)))) for k in range(nu)])
    return loft(rings)
tb_body = merge([ellipsoid_top((0,0,0), 32, 39.3, 62.5), ellipsoid_top((4,0,-18), 25, 40.5, 34, 18, 6)])
parts["EM01 NL (reference)"] = (tb_body, "#151617")
parts["EM01 ball 34 mm"] = (sphere((-17, 21, 16), 17), "#0F6FB8")
# hinge wedge
L, W = 118, 64; hgt = W*math.sin(-TILT)
wv = []
for z in (-L/2, L/2):
    for (x, y) in ((0, 0), (-W*math.cos(TILT), 0), (-W*math.cos(TILT), hgt)):
        wv.append(add((HX, 0, 0), rot_y((x, y, z), YAW)))
wedge = Mesh(); wedge.v = wv
wedge.t = [(0,2,1),(3,4,5)]; wedge.quad(0,1,4,3); wedge.quad(1,2,5,4); wedge.quad(2,0,3,5)
parts["EM01 hinge base"] = (wedge, "#1B1C1E")

parts["switches (MX)"] = (merge(switches), "#111111")
parts["stick ring (orange)"] = (ring_, "#F07A1E")

# ---------- write 3MF (z-up) ----------
def to_z_up(v): return (v[0], -v[2], v[1])
def write_3mf(path, items):
    objs, build, cols = [], [], []
    for i, (name, (m, col)) in enumerate(items, start=1):
        vs = "".join(f'<vertex x="{x:.1f}" y="{y:.1f}" z="{z:.1f}"/>' for x, y, z in map(to_z_up, m.v))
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

EXPLODE = {"base plate (orange)": -30, "XIAO": -16, "JS16": -16, "keycaps": 26, "analog stick": 26, "stick ring": 26, "switches": 13} if os.environ.get("EXPLODE") else {}
def shifted(m, dy):
    o = Mesh(); o.v = [(x, y+dy, z) for x, y, z in m.v]; o.t = m.t; return o
if __name__ == "__main__":
    items = [(n, (shifted(m, next((d for k, d in EXPLODE.items() if n.startswith(k)), 0)), c)) for n, (m, c) in parts.items()]
    write_3mf(os.path.join(OUT, "dock-exploded.3mf" if EXPLODE else "dock-concept-all.3mf"), items)
    for name, (m, col) in items:
        xs = [to_z_up(v) for v in m.v]
        bb = [max(q[i] for q in xs)-min(q[i] for q in xs) for i in range(3)]
        print(f"{name:24s} verts={len(m.v):5d} tris={len(m.t):5d} size={bb[0]:.0f}x{bb[1]:.0f}x{bb[2]:.0f}")
    print("path length", round(LEN, 1))
