import numpy as np, sys
from shapely.geometry import Polygon, Point, LineString, box
from shapely import affinity
from shapely.ops import unary_union
M=float(sys.argv[1]) if len(sys.argv)>1 else 5.0
CL=0.05   # press fit, per side (as the key frames)
P=Polygon(np.load('bp_outline.npy')).buffer(0)
P=affinity.rotate(P,135,origin='centroid')          # chevron apex -> lower-left: L around trackball's left + front
b=P.bounds; P=affinity.translate(P,-100+M-b[0],100-M-b[3])   # y up = back; justify upper-left with margin M
pocket=P.buffer(CL,join_style='round',quad_segs=32)
plate=box(-100,-100,100,100).buffer(-23).buffer(23,quad_segs=32)
print('base plate bbox %.1f x %.1f'%(P.bounds[2]-P.bounds[0],P.bounds[3]-P.bounds[1]))
print('min wall pocket->plate edge %.2f'%plate.exterior.distance(pocket))
# notches: at back-facing edges. 1) top of thumb leg (max y); 2) back edge of front leg near its right end
ext=np.array(pocket.exterior.coords)
top=ext[ext[:,1].argmax()]
# front leg: points with y below centroid-ish; take back-facing edge points (normal +y) with largest x minus 20
def notch(c,dirv,w=16,reach=6):
    dirv=np.array(dirv)/np.linalg.norm(dirv)
    a=np.array(c)-dirv*(w/2+4); e=np.array(c)+dirv*(reach-w/2)
    return LineString([a,e]).buffer(w/2,cap_style='round',quad_segs=16)
n1=notch(top,(0,1),reach=2.5)
# find back edge of front leg: sample x near right end, highest y of lower boundary region
xs=P.bounds[2]-22
seg=LineString([(xs,-100),(xs,100)]).intersection(pocket)
ys=sorted([y for g in getattr(seg,'geoms',[seg]) for _,y in g.coords])
print('front-leg column at x=%.1f spans y %s'%(xs,[round(v,1) for v in ys]))
n2=notch((xs,ys[-1]),(0,1)) if len(ys)>=2 else None
notches=unary_union([n1]+([n2] if n2 is not None else []))
print('notch min wall to plate edge %.2f'%plate.exterior.distance(notches))
def svg(geom,fn):
    gs=getattr(geom,'geoms',[geom]); d=''
    for g in gs:
        c=np.array(g.exterior.coords); d+='M '+' L '.join('%.4f %.4f'%(x,-y) for x,y in c)+' Z '
    open(fn,'w').write('<svg xmlns="http://www.w3.org/2000/svg" viewBox="-100 -100 200 200" width="200mm" height="200mm"><path fill="black" d="%s"/></svg>'%d)
svg(pocket.simplify(0.01),"pocket.svg"); svg(notches,'notches.svg')
for nm,g in (('pocket',pocket),('notches',notches)):
    bb=g.bounds; print(nm,'centre x %.3f z %.3f size %.3f x %.3f'%((bb[0]+bb[2])/2,-(bb[1]+bb[3])/2,bb[2]-bb[0],bb[3]-bb[1]))
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
f,a=plt.subplots(figsize=(6,6))
x,y=plate.exterior.xy; a.fill(x,y,fc='#2a2a2a')
x,y=pocket.exterior.xy; a.fill(x,y,fc='#F07A1E')
for g in getattr(notches,'geoms',[notches]): x,y=g.exterior.xy; a.fill(x,y,fc='#ffd27a')
a.set_aspect('equal'); a.set_title('Pocket (orange) + lift notches (yellow); back = top'); plt.savefig('pocket.png',dpi=100,bbox_inches='tight')
