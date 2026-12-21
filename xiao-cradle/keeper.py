import numpy as np, trimesh, manifold3d as mf
from shapely.geometry import Polygon
S='/tmp/claude-1000/s/635827899275/scratchpad/'
def tm2mf(m): return mf.Manifold(mf.Mesh(np.asarray(m.vertices,np.float32),np.asarray(m.faces,np.uint32)))
def mf2tm(M): k=M.to_mesh(); t=trimesh.Trimesh(k.vert_properties[:,:3],k.tri_verts); t.fix_normals(); return t
T=np.load(S+'g2plate.npy'); M4=np.eye(4); M4[:2,:2]=T[:,:2]; M4[:2,3]=T[:,2]
BB,BE,XS=34.6,55.6,10.8971188183396
P0=np.array([-72.21041164632038,60.996873987095086]); U=np.array([0.11127047,0.99379015]); U/=np.linalg.norm(U); AX=np.array([U[1],-U[0]])
R=np.array([[U[0],AX[0],0,P0[0]],[U[1],AX[1],0,P0[1]],[0,0,1,0],[0,0,0,1]]); W=M4@R      # board frame (u,a,z) -> plate STL
def place(M): return tm2mf(mf2tm(M.transform(W[:3])))
PY=3.0; PCB0=5.8; PT=7.0; SHIELD=PCB0+3.21; HOUSE=PT+2.5
U0,U1=BB+14.2,BB+16.2                    # bridge over the USB-C shell (starts BB+14.7), tooth face 0.05 off the shield's end (BB+14.0)
USBTOP=PCB0+4.41; TOOTH_T=0.6; TOOTH_Z=PCB0+1.7   # tooth bottom 0.2 over the USB rear pads (PCB0+1.49)
LEG_IN,LEG_T=9.35,1.6                      # leg inner face 0.6 outside the PCB edge
FIT=0.10; SOCK_D=2.2
TOP=USBTOP+2.0                        # 2 mm over the USB-C shell
# keeper profile in the (a, z) plane, then extruded along u
LO=PY-SOCK_D+0.15                          # leg tip 0.15 above the socket floor
a_o=LEG_IN+LEG_T
UR=0.5                                     # room round the USB-C shell (top and sides)
TI,TO=4.47+UR,6.2                          # teeth: beside the shell, against the shield's end corners (shield +-6.0), inside the header strips (6.48)
TB=PCB0+1.2                                 # teeth rest on the PCB top
UB=USBTOP                                  # bridge rests flush on the USB-C shell
prof=[(-a_o,LO),(-LEG_IN,LO),(-LEG_IN,UB),(-TO,UB),(-TO,TB),(-TI,TB),(-TI,UB),(TI,UB),(TI,TB),(TO,TB),(TO,UB),(LEG_IN,UB),(LEG_IN,LO),(a_o,LO),(a_o,TOP),(-a_o,TOP)]
poly=Polygon(prof); assert poly.is_valid
cs=mf.CrossSection([np.array(poly.exterior.coords)[:-1][::(1 if poly.exterior.is_ccw else -1)]])
K=mf.Manifold.extrude(cs,U1-U0)                          # profile x=a, y=z, extruded along +Z (=u)
   # tooth: shield width, hangs in front of its end face
# leg-tip lead-in chamfer 0.4 on the outer/inner edges: trim with planes
for s in (-1,1):
    for side in (-1,1):
        pass
Kb=K.transform(np.array([[0,0,1,U0],[1,0,0,XS],[0,1,0,0]],float))   # (a,z,u)->(u,a+XS,z)
keeper=place(Kb)
# sockets in the plate: leg footprint + FIT, depth SOCK_D, 0.4 mouth chamfer
socks=[]
for s in (-1,1):
    a0,a1=sorted((XS+s*LEG_IN,XS+s*a_o))
    box=mf.Manifold.cube([U1-U0+FIT,a1-a0+FIT,SOCK_D+1]).translate([U0-FIT/2,a0-FIT/2,PY-SOCK_D])
    mouth=mf.Manifold.hull(mf.Manifold.batch_boolean([mf.Manifold.cube([U1-U0+FIT,a1-a0+FIT,0.01]).translate([U0-FIT/2,a0-FIT/2,PY-0.4]),
                                                      mf.Manifold.cube([U1-U0+FIT+0.8,a1-a0+FIT+0.8,0.01]).translate([U0-FIT/2-0.4,a0-FIT/2-0.4,PY])],mf.OpType.Add))
    socks.append(box+mouth.translate([0,0,0]))
sock=place(mf.Manifold.batch_boolean(socks,mf.OpType.Add))
plate=tm2mf(trimesh.load(S+'base-plate-smoothlip-0.05.stl'))
newp=plate-sock
print('plate parts',len(newp.decompose()),'vol %.1f -> %.1f'%(plate.volume(),newp.volume()))
body=tm2mf(trimesh.load(S+'ref-body-in-plate-frame.stl')); xiao=trimesh.load(S+'ref-xiao-rp2040-official.stl')
print('keeper vol %.1f, ^body %.3f, ^plate(after sockets) %.3f'%(keeper.volume(),(keeper^body).volume(),(keeper^newp).volume()))
kt=mf2tm(keeper); print('xiao verts inside keeper', kt.contains(xiao.vertices).sum())
# header housing envelope (if headers sit on top): a +-6.48..9.02, u BB+1.61..BB+19.39, z PT..PT+2.5
hb=place(mf.Manifold.batch_boolean([mf.Manifold.cube([17.78,2.54,2.5]).translate([BB+1.61,XS+s*7.75-1.27,PT]) for s in (-1,1)],mf.OpType.Add))
print('keeper ^ header housings %.3f'%(keeper^hb).volume())
mf2tm(newp).export(S+'base-plate-final.stl')
# keeper for printing: lay on its u face (profile flat on the bed)
kp=mf2tm(K); kp.apply_translation(-kp.bounds[0]); kp.export(S+'xiao-keeper-print.stl'); print('keeper print size',kp.extents.round(2))
kt.export(S+'xiao-keeper-in-place.stl')
pq=trimesh.proximity.ProximityQuery(kt)
d=-pq.signed_distance(xiao.vertices); print('closest board point to keeper: %.3f mm'%d.min())
bt=trimesh.load(S+'ref-body-in-plate-frame.stl'); d2=-trimesh.proximity.ProximityQuery(bt).signed_distance(kt.vertices); print('closest keeper vertex to body: %.3f mm'%d2.min())
