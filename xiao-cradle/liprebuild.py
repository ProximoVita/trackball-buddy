import os
import numpy as np, trimesh, manifold3d as mf, sys
from shapely.geometry import Polygon, LineString
from shapely.ops import polygonize, unary_union
A=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'print') + '/'
SRC=sys.argv[1]; OUT=sys.argv[2]
def tm2mf(m): return mf.Manifold(mf.Mesh(np.asarray(m.vertices,np.float32),np.asarray(m.faces,np.uint32)))
def mf2tm(M): k=M.to_mesh(); return trimesh.Trimesh(k.vert_properties[:,:3],k.tri_verts)
def prism(poly,z0,z1):
    polys=[poly] if poly.geom_type=='Polygon' else list(poly.geoms)
    out=None
    for p in polys:
        rings=[np.asarray(p.exterior.coords)[:-1]]+[np.asarray(r.coords)[:-1] for r in p.interiors]
        cs=mf.CrossSection([r if Polygon(r).exterior.is_ccw==(i==0) else r[::-1] for i,r in enumerate(rings)], mf.FillRule.EvenOdd)
        m=mf.Manifold.extrude(cs,z1-z0).translate([0,0,z0]); out=m if out is None else out+m
    return out
body=trimesh.load('ref-body-in-plate-frame.stl')
s=body.section(plane_origin=[0,0,3.05],plane_normal=[0,0,1])
polys=list(polygonize([LineString(e[:,:2]) for e in s.discrete]))
fp=Polygon(max(polys,key=lambda p:Polygon(p.exterior).area).exterior)                       # body footprint (outer outline filled)
print('footprint area %.0f'%fp.area)
# smooth outline: resample the 0.2 mm offset, moving-average it (window ~4 mm), never closer than 0.15 to the body
base=fp.buffer(0.2,join_style='round',quad_segs=32).buffer(3,quad_segs=32).buffer(-3,quad_segs=32)   # closing fills notches
ext=base.exterior; L=ext.length; n=int(L/0.25)
pts=np.array([ext.interpolate(i*L/n).coords[0] for i in range(n)])
SIG=float(sys.argv[3]) if len(sys.argv)>3 else 0.1
from scipy.interpolate import splprep, splev
tck,u=splprep([pts[:,0],pts[:,1]],s=len(pts)*SIG**2,per=1)
sm=np.array(splev(np.linspace(0,1,4000,endpoint=False),tck)).T
W=SIG
S=Polygon(sm).buffer(0)
need=fp.buffer(0.15,quad_segs=32)
d=need.difference(S); push=0.0
if not d.is_empty: push=max(S.exterior.distance(Polygon(np.asarray(q.exterior.coords))) if False else 0 for q in [d])
# push = largest distance a point of 'need' lies outside S
pts_need=np.asarray(need.exterior.coords)
from shapely.geometry import Point
outs=[S.exterior.distance(Point(q)) for q in pts_need if not S.contains(Point(q))]
push=max(outs) if outs else 0.0
inner=S.buffer(push,quad_segs=64)
print('smoothing window +-%.1f mm, pushed out %.3f mm'%(W,push))
gaps=[inner.exterior.distance(Point(q)) for q in np.asarray(fp.exterior.coords)]
print('gap lip->body: min %.2f  max %.2f'%(min(gaps),max(gaps)))
outer=inner.buffer(1.2,join_style='round',quad_segs=32)
print('min gap lip->body %.3f'%inner.exterior.distance(fp.exterior) if not fp.within(inner)==False else 'body sticks out!', ' body inside:',fp.within(inner))
old=trimesh.load(SRC); O=tm2mf(old)
keep=prism(inner.buffer(-0.001),-1,3.0)+prism(fp.buffer(-0.02),3.0,20)
rim=prism(outer.difference(inner),0,4.2)
slab=prism(outer,0,3.0)-prism(inner.buffer(-0.001),-1,3.0)
new=(O^keep)+rim+slab
print('vol old %.1f new %.1f parts %d'%(O.volume(),new.volume(),len(new.decompose())))
m=mf2tm(new); m.merge_vertices(); m=max(m.split(only_watertight=False),key=lambda b:len(b.faces)); print('watertight',m.is_watertight)
m.export(OUT)
# overlap with body (shifted body sits on plate top z=3)
print('rim ^ body %.3f'%(tm2mf(m)^tm2mf(body)).volume())
