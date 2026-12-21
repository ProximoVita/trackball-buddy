import numpy as np, trimesh, manifold3d as mf
S='/tmp/claude-1000/s/635827899275/scratchpad/'
def tm2mf(m): return mf.Manifold(mf.Mesh(np.asarray(m.vertices,np.float32),np.asarray(m.faces,np.uint32)))
def mf2tm(M): k=M.to_mesh(); return trimesh.Trimesh(k.vert_properties[:,:3],k.tri_verts)
T=np.load(S+'g2plate.npy'); M4=np.eye(4); M4[:2,:2]=T[:,:2]; M4[:2,3]=T[:,2]
BB,BE,XS=34.6,55.6,10.8971188183396
P0=np.array([-72.21041164632038,60.996873987095086]); U=np.array([0.11127047,0.99379015]); U/=np.linalg.norm(U); AX=np.array([U[1],-U[0]])
R=np.array([[U[0],AX[0],0,P0[0]],[U[1],AX[1],0,P0[1]],[0,0,1,0],[0,0,0,1]])
plate=trimesh.load('standard-print-v15/all-parts-v16z2/base-plate-orange.stl')
rem=trimesh.creation.box(extents=[BE-0.8-(BB-2.7),21.4,5.5]); rem.apply_translation([(BE-0.8+BB-2.7)/2,XS,3.0+2.75])
rem.apply_transform(M4@R); rem.fix_normals()
new=trimesh.load(S+'cradle_gen.stl'); new.apply_transform(M4); new.fix_normals()
P=tm2mf(plate); Rm=tm2mf(rem); N=tm2mf(new)
removed=(P^Rm).volume(); print('old cradle removed: %.1f mm3'%removed)
out=(P-Rm)+N
o=mf2tm(out); print('new plate vol %.1f (was %.1f), shells %d, watertight %s'%(out.volume(),P.volume(),len(o.split(only_watertight=False)),o.is_watertight))
print('bounds', o.bounds.round(2))
o.export(S+'base-plate-xiao2.stl')
