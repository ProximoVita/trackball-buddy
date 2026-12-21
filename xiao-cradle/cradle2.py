import numpy as np, trimesh, manifold3d as mf, sys
D='/tmp/claude-1000/s/635827899275/scratchpad/xiao.VLBE/'
A='standard-print-v15/all-parts-v16z2/'
BB,BE,XS=34.6,55.6,10.8971188183396
P0=np.array([-72.21041164632038,60.996873987095086]); U=np.array([0.11127047,0.99379015]); AX=np.array([0.99379015,-0.11127047])
U/=np.linalg.norm(U); AX/=np.linalg.norm(AX)
def G(du,a): return P0+du*U+a*AX
def tm2mf(m): return mf.Manifold(mf.Mesh(np.asarray(m.vertices,np.float32),np.asarray(m.faces,np.uint32)))
def mf2tm(M): k=M.to_mesh(); return trimesh.Trimesh(k.vert_properties[:,:3],k.tri_verts)
# board-frame box: du0..du1, a0..a1, z0..z1 -> manifold in gen z-up frame
R=np.array([[U[0],AX[0],0,P0[0]],[U[1],AX[1],0,P0[1]],[0,0,1,0]])
def bx(du0,du1,a0,a1,z0,z1): return mf.Manifold.cube([du1-du0,a1-a0,z1-z0]).translate([du0,a0,z0])
def cy(du,a,r,z0,z1): return mf.Manifold.cylinder(z1-z0,r,r,48).translate([du,a,z0])
def toG(M): return M.transform(R)   # board frame (du,a,z) -> gen; note (U,AX) is left-handed -> mirror; fix winding below
det=np.linalg.det(R[:2,:2]); print('det',round(det,3))

PCB0=5.8; PCBT=1.2; PT=PCB0+PCBT; HALF=8.75; CL=0.35
cr=[]
POST_P=float(sys.argv[1]) if len(sys.argv)>1 else 9.6
for du in (BB+2.5, BE-7.5):
    for s in (-1,1): cr.append(cy(du,XS+s*4.5,1.5,2.8,PCB0))                       # posts, clear of header tails (a=+-7.62)
for s in (-1,1):
    a0=XS+s*(HALF+CL); cr.append(bx(BB,BB+9,min(a0,a0+s*1.6),max(a0,a0+s*1.6),2.8,PT))  # side fences
cr.append(bx(BB-0.3-2.2,BB-0.3,XS-(HALF+CL+1.6),XS+POST_P,2.8,PT+1.4))     # rear clip post, full width, ties the fences
for s in (-1,1):                                                                   # corner fingers over the bare PCB corners
    a_in, a_out = XS+s*6.3, (XS+POST_P if s>0 else XS-(HALF+CL+1.6))
    cr.append(bx(BB-0.3-2.2,BB+1.2,min(a_in,a_out),max(a_in,a_out),PT+0.15,PT+1.4))
C=mf.Manifold.batch_boolean(cr,mf.OpType.Add)
Cg=toG(C)
# reference board from the official STEP, placed: a = XS + x, du = centre + y, z = PCB0 + z
x=trimesh.load(D+'xiao.stl'); xv=x.vertices.copy()
xb=trimesh.Trimesh(np.c_[(BB+BE)/2+xv[:,1], XS+xv[:,0], PCB0+xv[:,2]], x.faces)
xg_v=(R[:,:3]@xb.vertices.T).T+R[:,3]; xg=trimesh.Trimesh(xg_v,x.faces); xg.fix_normals()
body=trimesh.load(A+'dock-body-charcoal.stl'); body.apply_translation([-85.34+(-94.17)+85.34-(-85.34)-85.34, 0,0]) if False else None
bv=body.vertices+np.array([-94.17+85.34, -35.0+76.73, 3.0]); bodyg=trimesh.Trimesh(bv,body.faces)
Bm=tm2mf(bodyg); 
cm=mf2tm(Cg); cm.fix_normals(); Cg=tm2mf(cm)
print('cradle vol',round(Cg.volume(),1),'body vol',round(Bm.volume(),1))
print('cradle ^ body overlap', round((Cg^Bm).volume(),3))
Xm=tm2mf(xg) if xg.is_volume else None
print('xiao watertight', xg.is_watertight)
xs=trimesh.Trimesh(xg.vertices,xg.faces); parts=xs.split(only_watertight=False)
ov_b=ov_c=0
for p in parts:
    if not p.is_volume: continue
    pm=tm2mf(p); ov_b+=(pm^Bm).volume(); ov_c+=(pm^Cg).volume()
print('xiao ^ body', round(ov_b,3), ' xiao ^ cradle', round(ov_c,3), ' parts', len(parts))
# old cradle (from plate STL frame later); save new cradle in gen frame
trimesh.Trimesh(*[cm.vertices,cm.faces]).export('/tmp/claude-1000/s/635827899275/scratchpad/cradle_gen.stl')
xg.export('/tmp/claude-1000/s/635827899275/scratchpad/xiao_gen.stl'); bodyg.export('/tmp/claude-1000/s/635827899275/scratchpad/body_gen.stl')

pq=trimesh.proximity.ProximityQuery(bodyg)
cv=cm.vertices; dd=pq.signed_distance(cv)   # positive = inside body
print('closest cradle vertex to body: %.2f mm (neg = outside)'%(-dd.max()))
