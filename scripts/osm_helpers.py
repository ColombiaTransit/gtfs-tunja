"""Shared OSM geometric screening helpers for Tunja."""
import csv,json,math,os,hashlib
from collections import Counter,defaultdict
from pathlib import Path
from urllib.parse import urlencode,urlsplit
from urllib.request import Request,build_opener,HTTPRedirectHandler
from pyproj import Transformer
from shapely.geometry import Point,LineString,Polygon
from shapely.ops import transform
from shapely.strtree import STRtree

OUT=Path("osm-review")
PROJ=Transformer.from_crs("EPSG:4326","EPSG:32618",always_xy=True).transform
INV=Transformer.from_crs("EPSG:32618","EPSG:4326",always_xy=True).transform
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
def save(name,v):
    (OUT/name).write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding="utf-8")
def write(name,rows,fields):
    with (OUT/name).open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
def query_osm(bbox):
    base=os.environ.get("API_OVERPASS","").strip().rstrip("/")
    if urlsplit(base).scheme!="https":raise RuntimeError("API_OVERPASS not configured")
    url=base if base.endswith("/interpreter") else base+"/interpreter"
    query=f'''[out:json][timeout:180];
(
 way["highway"]({bbox});
 nwr["highway"="bus_stop"]({bbox});
 nwr["public_transport"~"^(platform|stop_position|station)$"]({bbox});
 nwr["amenity"="bus_station"]({bbox});
 rel["public_transport"="stop_area"]({bbox});
 rel["type"="route"]["route"="bus"]({bbox});
 rel["type"="restriction"]({bbox});
);
out geom;'''
    (OUT/"query.overpass").write_text(query)
    headers={"Accept":"application/json","Content-Type":"application/x-www-form-urlencoded","User-Agent":"ColombiaTransit-Tunja-Research/1.0"}
    for k in ("CF_ACCESS_CLIENT_ID","CF_ACCESS_CLIENT_SECRET"):
        if os.environ.get(k):headers[k.replace("_","-")]=os.environ[k]
    try:
        req=Request(url,data=urlencode({"data":query}).encode(),headers=headers,method="POST")
        with build_opener(NoRedirect()).open(req,timeout=240) as r:raw=r.read(100_000_001)
        if len(raw)>100_000_000:raise ValueError("Oversized response")
        data=json.loads(raw)
        if data.get("remark") or not data.get("elements"):raise ValueError("Incomplete OSM response")
    except Exception as e:
        raise RuntimeError(f"Overpass request failed: {type(e).__name__} HTTP {getattr(e,'code','n/a')}") from None
    (OUT/"osm.json").write_bytes(raw)
    return data
def geom_coords(e):
    return [(v["lon"],v["lat"]) for v in e.get("geometry",[]) if v and "lon" in v and "lat" in v]
def road_index(elements):
    gs=[];meta=[]
    exclude={"footway","path","cycleway","steps","pedestrian","bridleway","construction","proposed","corridor","platform","raceway"}
    for e in elements:
        t=e.get("tags",{})
        if e["type"]!="way" or not t.get("highway") or t["highway"] in exclude:continue
        access=next((t[k] for k in ("bus","psv","motor_vehicle","vehicle","access") if k in t),"yes")
        if access in ("no","private"):continue
        p=geom_coords(e)
        if len(p)<2:continue
        g=transform(PROJ,LineString(p))
        if g.length<2:continue
        one=t.get("oneway:bus",t.get("oneway:psv",t.get("oneway")))
        if one is None and (t.get("junction")=="roundabout" or t.get("highway")=="motorway"):one="yes"
        sign=1 if one in ("yes","1","true") else -1 if one=="-1" else 0
        conditional=one in ("reversible","alternating") or any("conditional" in k or k.startswith(("busway","lanes:bus","lanes:psv")) for k in t)
        gs.append(g);meta.append({"way":e["id"],"name":t.get("name",""),"sign":sign,"conditional":conditional})
    if not gs:raise ValueError("No eligible roads")
    return gs,meta,STRtree(gs)
def vector(g,s,delta=4):
    a=g.interpolate(max(0,s-delta));b=g.interpolate(min(g.length,s+delta))
    x,y=b.x-a.x,b.y-a.y;h=math.hypot(x,y)
    return (x/h,y/h) if h>.1 else None
def audit(g,roads,meta,tree):
    rows=[]
    for s in range(10,int(g.length),20):
        p=g.interpolate(s);v=vector(g,s)
        nearest=int(tree.nearest(p));dist=p.distance(roads[nearest])
        choices=[]
        for i in tree.query(p,predicate="dwithin",distance=12):
            i=int(i);road=roads[i];rv=vector(road,road.project(p))
            if not v or not rv:continue
            dot=v[0]*rv[0]+v[1]*rv[1]
            if abs(dot)<.85:continue
            t=meta[i];status="conditional" if t["conditional"] else "two_way_or_unknown" if not t["sign"] else "forward" if dot*t["sign"]>0 else "reverse"
            choices.append((p.distance(road),i,status))
        choices.sort()
        status="off_network" if dist>30 else "no_aligned_match"
        idx=nearest;matchdist=dist
        if choices and choices[0][0]<=8:
            matchdist,idx,status=choices[0]
            if any(c[0]<=matchdist+4 and c[2]!=status for c in choices[1:]):status="ambiguous"
        lon,lat=INV(p.x,p.y)
        rows.append({"along_m":s,"lon":round(lon,8),"lat":round(lat,8),"nearest_road_m":round(dist,2),"matched_road_m":round(matchdist,2),"osm_way":meta[idx]["way"],"street":meta[idx]["name"],"status":status})
    return rows
def stop_candidates(elements):
    stops=[]
    for e in elements:
        t=e.get("tags",{})
        if not (t.get("highway")=="bus_stop" or t.get("public_transport") in ("platform","stop_position","station") or t.get("amenity")=="bus_station"):continue
        if e["type"]=="node" and "lon" in e and "lat" in e:p=Point(e["lon"],e["lat"]);method="node"
        elif e["type"]=="way":
            pp=geom_coords(e)
            if len(pp)<2:continue
            p=Polygon(pp).representative_point() if len(pp)>=4 and pp[0]==pp[-1] and Polygon(pp).is_valid else LineString(pp).interpolate(.5,normalized=True)
            method="way_representative_point"
        else:continue
        if t.get("amenity")=="bus_station" or t.get("public_transport")=="station":kind="station"
        elif t.get("public_transport")=="stop_position":kind="vehicle_stop_position"
        else:kind="platform_or_bus_stop"
        stops.append(({"osm_id":f'{e["type"]}/{e["id"]}',"name":t.get("name",""),"ref":t.get("ref",""),"kind":kind,"coordinate_method":method,"lon":p.x,"lat":p.y},transform(PROJ,p)))
    return stops
