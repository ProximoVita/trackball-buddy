#!/usr/bin/env python3
"""Printable parts for the STANDARD v22 trackball macro dock.

Builds on gen_dock.py (the frozen v22 shape) and writes dock-print.3mf with every solid and every cutter
(names ending in "(hole)") as its own object; layerling does the booleans (holes grouped with solids).

Shell  : printed open side down, 2 mm walls (3 mm on the outer side, behind the body line), no supports.
Keys   : Cherry MX plate cutouts 14.0 mm square in a 1.5 mm plate; a 15.4 mm relief behind so the clips latch.
Stick  : K-Silver JS16 - 15 mm face opening; printed cradle (side walls from the build plate, roof stop, ledge) boxes the module;
         a printed clamp plate (4 x M2 self-tapping, wire window) presses it against the face.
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
KEY_T = [T(18-g["REAR_TRIM"]), T(40-g["REAR_TRIM"]), T(62-g["REAR_TRIM"]), E(49+g["FRONT_EXT"]-g["FRONT_TRIM"]), E(22.8-g["FRONT_TRIM"])]
cuts, reliefs, keepout = [], [], []
for t in KEY_T:
    p, X, N, Z = onface(t)
    cuts.append(box(add(p, mul(N, -WALL/2)), (CUT, WALL+2.0, CUT), X, N, Z))
    reliefs.append(box(add(p, mul(N, -(PLATE_T + 3.5))), (RELIEF, 7.0, RELIEF), X, N, Z))    # 1.5 mm plate left, open behind
    keepout.append((p, X, N, Z, 15.0, 5.0 + 0.5, 15.0))          # MX housing below the plate top (5.0 mm)
    keepout.append((p, X, N, Z, 11.0, 8.3 + 1.5, 11.0))          # pins (3.3 mm) + diode / wire joints
parts["MX cutouts 14 mm (hole)"] = (merge(cuts), "#202020")
parts["MX clip reliefs (hole)"] = (merge(reliefs), "#202020")

# ---------- K-Silver JS16 ----------
J = g["JS16"]
p, X, N, Z = onface(E(22.8+g["FRONT_EXT"]-g["FRONT_TRIM"]))
JS_HOLE = 15.0
parts["JS16 opening (hole)"] = (cyl(p, X, N, Z, JS_HOLE/2, JS_HOLE/2, -WALL-1, 1.0, 40), "#202020")
RAIL_T, CLAMP_T, FIT = 3.5, 2.0, 0.3
rx = J["along_run"]/2 + FIT + RAIL_T/2                       # side-wall centre line
rz = J["along_face"]/2 + FIT                                 # module edge (top -Z, bottom +Z; Z points down the face)
y_mod = -WALL - J["depth"]                                   # module underside (face normal coordinate)
FACE_IN, ROOF_Z = -1.5, -13.0                                # 0.5 mm into the face wall; inside the roof wall
def zbed(n): return (p[1] - (PY + 0.02) + N[1]*n) / -Z[1]  # Z at which the local (n, Z) line meets the body bottom
_JP, _JX, _JN, _JZ = p, X, N, Z
def P3(x, n, z): return add(add(add(_JP, mul(_JX, x)), mul(_JN, n)), mul(_JZ, z))
def prism(poly, x0, x1):                                     # convex (n, z) polygon swept along X
    return loft([[P3(x, n, z) for n, z in poly] for x in (x0, x1)])
loft = lambda *a, **k: _out(g["loft"](*a, **k))
# cradle: two side walls standing on the build plate (no supports), a roof stop above and a ledge below the module
wall_poly = [(FACE_IN, ROOF_Z), (y_mod, ROOF_Z), (y_mod, zbed(y_mod)), (-4.0, zbed(-4.0)), (FACE_IN, 16.0)]
cradle = [prism(wall_poly, s*rx - RAIL_T/2, s*rx + RAIL_T/2) for s in (-1, 1)]
xi = rx - RAIL_T/2 + 0.5                                     # 0.5 mm into each side wall
cradle.append(prism([(FACE_IN, ROOF_Z), (y_mod, ROOF_Z), (y_mod, -rz), (FACE_IN, -rz)], -xi, xi))          # roof stop
cradle.append(prism([(FACE_IN, rz), (y_mod + 3.0, rz), (y_mod + 3.0, rz + 2.0), (FACE_IN, rz + 2.0)], -xi, xi))  # ledge under the module
parts["JS16 cradle"] = (merge(cradle), "#34373C")
# wire tunnels through both side walls at the build plate, so switch wiring passes the cradle
tun = [(-4.0, zbed(-4.0) - 5.0), (-11.0, zbed(-11.0) - 5.0), (-11.0, zbed(-11.0) + 1.0), (-4.0, zbed(-4.0) + 1.0)]
parts["JS16 wire tunnels (hole)"] = (merge([prism(tun, s*rx - RAIL_T, s*rx + RAIL_T) for s in (-1, 1)]), "#202020")
SCREW_Z = (-6.0, 7.5)
pilots = [cyl(P3(s*rx, 0, z), X, N, Z, 0.8, 0.8, y_mod-0.5, y_mod+7.0, 16) for s in (-1, 1) for z in SCREW_Z]   # M2 self-tapping
parts["JS16 cradle pilots M2 (hole)"] = (merge(pilots), "#202020")
CZ0, CZ1 = -9.5, rz + 0.5                                    # clamp clears the curved back wall by 0.5 mm at the top
CLAMP = (2*rx + RAIL_T + 3.0, CLAMP_T, CZ1 - CZ0)
parts["JS16 clamp plate"] = (box(P3(0, y_mod - CLAMP_T/2, (CZ0+CZ1)/2), CLAMP, X, N, Z), "#F07A1E")
ch = [cyl(P3(s*rx, 0, z), X, N, Z, 1.15, 1.15, y_mod-CLAMP_T-1, y_mod+1, 16) for s in (-1, 1) for z in SCREW_Z]
ch.append(box(P3(0, y_mod - CLAMP_T/2, 0.5), (12.0, CLAMP_T + 2, 11.0), X, N, Z))                 # wire window
parts["JS16 clamp holes (hole)"] = (merge(ch), "#202020")
_zc = (ROOF_Z + zbed(-1.5)) / 2
keepout.append((P3(0, 0, _zc), X, N, Z, 2*rx+RAIL_T+0.6, -(y_mod-CLAMP_T)+0.6, zbed(-1.5) - ROOF_Z + 0.6))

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
    bosses.append(cyl(q, tg, (0, 1, 0), nin, BOSS_D/2, BOSS_D/2, PY+0.02, PY+BOSS_H, 28))   # 0.02 mm up: no coplanar faces with the shell's bottom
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

# ---------- reference components (not printed) ----------
def lifted(m): o = Mesh(); o.v = [(x, y+LIFT, z) for x, y, z in m.v]; o.t = m.t; return o
parts["XIAO RP2040 (ref)"] = (lifted(g["parts"]["XIAO RP2040 (inside)"][0]), "#1E6B3A")
parts["USB-C receptacle (ref)"] = (lifted(g["parts"]["USB-C receptacle"][0]), "#C8CCD0")
parts["JS16 module (ref)"] = (box(P3(0, -WALL - J["depth"]/2, 0), (J["along_run"], J["depth"], J["along_face"]), _JX, _JN, _JZ), "#9AA0A6")   # seated against the face inside

# ---------- checks ----------
def report():
    print("bosses at t =", [round(t, 3) for t in BOSS_T], " free spans:", [(round(a, 3), round(b, 3)) for a, b in spans])
    # clamp plate and rail corners must stay above the desk plate and inside the cavity's outer wall
    lows = []
    for s1 in (-1, 1):
        for s3 in (-1, 1):
            q = P3(s1*CLAMP[0]/2, y_mod-CLAMP_T, CZ0 if s3 < 0 else CZ1)
            lows.append(q)
    print("JS16 clamp lowest corner above body bottom: %.1f mm" % (min(q[1] for q in lows) - PY))
    cJ, tgJ, ninJ = frame(E(22.8+g["FRONT_EXT"]-g["FRONT_TRIM"]))
    amin = min(dot(sub(q, cJ), ninJ) for q in lows)
    print("JS16 clamp closest to outer wall: a = %.1f (cavity outer wall at %.1f)" % (amin, -g["WIDTH"]/2+GD+WALL))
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
