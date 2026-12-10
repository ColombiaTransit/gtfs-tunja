"""Local GraphHopper routing and bidirectional geometry comparisons."""
import csv,json,math,os
from collections import Counter
from urllib.parse import urlencode,urlsplit
from urllib.request import Request,build_opener
from shapely.geometry import LineString,Point
from shapely.ops import transform,substring
from osm_helpers import PROJ,INV,NoRedirect,road_index,audit,write
from pathlib import Path
OUT=Path("local-review")
def route(points):
    base=os.environ.get("GRAPHHOPPER_URL","").strip().rstrip("/")
    if urlsplit(base).scheme!="https":raise RuntimeError("GRAPHHOPPER_URL not configured")
    url=base if base.endswith("/route") else base+"/route"
    params=[("point",f"{lat:.8f},{lon:.8f}") for lon,lat in points]+[("profile","bus"),("points_encoded","false"),("instructions","false"),("calc_points","true")]
    try:
        req=Request(url+"?"+urlencode(params),headers={"User-Agent":"ColombiaTransit-Tunja/1.0"})
        with build_opener(NoRedirect()).open(req,timeout=60) as r:d=json.load(r)
        p=d["paths"][0]["points"]["coordinates"]
        return transform(PROJ,LineString([x[:2] for x in p]))
    except Exception as e:raise RuntimeError(f"GraphHopper {type(e).__name__} HTTP {getattr(e,'code','n/a')}") from None
def sample(g):
    n=max(1,math.ceil(g.length/10))
    return [g.interpolate(i/n,normalized=True) for i in range(n+1)]
def compare(a,b):
    v=sorted(p.distance(b) for p in sample(a))
    return round(v[math.ceil(.95*len(v))-1],2),round(v[-1],2)
def geo(g,props):return {"type":"Feature","geometry":{"type":"LineString","coordinates":[INV(x,y) for x,y in g.coords]},"properties":props}
