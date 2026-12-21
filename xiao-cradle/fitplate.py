import numpy as np, trimesh
from scipy.cluster.vq import kmeans2
p=trimesh.load('standard-print-v15/all-parts-v16z2/base-plate-orange.stl')
v=p.vertices; t=v[np.abs(v[:,2]-6.0)<0.01][:,:2]
c,l=kmeans2(t,4,minit='++',seed=1); c=np.array([t[l==i].mean(0) for i in range(4)])
BB,BE,XS=34.6,55.6,10.8971188183396
P0=np.array([-72.21041164632038,60.996873987095086]); U=np.array([0.11127047,0.99379015]); U/=np.linalg.norm(U); AX=np.array([U[1],-U[0]])
g=np.array([P0+du*U+(XS+s*6.75)*AX for du in (BB+2.5,BE-2.5) for s in (-1,1)])
# match by brute force permutations, rigid (allow reflection)
import itertools
best=None
for perm in itertools.permutations(range(4)):
    S=c[list(perm)]; gm,sm=g.mean(0),S.mean(0)
    H=(g-gm).T@(S-sm); Uu,_,Vt=np.linalg.svd(H); Rm=Vt.T@Uu.T
    err=np.abs((g-gm)@Rm.T+sm-S).max()
    if best is None or err<best[0]: best=(err,Rm,gm,sm)
err,Rm,gm,sm=best; print('fit err %.3f det %.2f'%(err,np.linalg.det(Rm))); print(Rm, gm, sm)
np.save('/tmp/claude-1000/s/635827899275/scratchpad/g2plate.npy',np.r_[np.c_[Rm, sm-Rm@gm]])
