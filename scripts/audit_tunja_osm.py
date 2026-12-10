"""Audit all 26 Tunja source routes and alternate operator lines against private OSM."""
import csv,json,math,hashlib,io,zipfile
from pathlib import Path
from collections import Counter
import xml.etree.ElementTree as ET
from shapely.geometry import LineString,Point,MultiLineString
from shapely.ops import transform
from shapely.strtree import STRtree
from osm_helpers import OUT,PROJ,INV,save,write,query_osm,road_index,audit,stop_candidates,vector
def valid(p):
    return isinstance(p,list) and len(p)==2 and all(isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x) for x in p) and -73.8<=p[0]<=-72.9 and 5.1<=p[1]<=6
def kmldata(path):
    raw=path.read_bytes()
    if raw.startswith(b"PK"):
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            names=[n for n in z.namelist() if n.lower().endswith(".kml")]
            if len(names)!=1:raise ValueError("Ambiguous KMZ")
            raw=z.read(names[0])
    root=ET.fromstring(raw);folders=[];markers=[]
    for f in root.findall(".//{*}Folder"):
        lines=[]
        for pm in f.findall("{*}Placemark"):
            name=pm.findtext("{*}name","")
            for g in pm.findall(".//{*}LineString"):
                pp=[list(map(float,p.split(",")[:2])) for p in g.findtext("{*}coordinates","").split()]
                if len(pp)>=2 and all(valid(p) for p in pp):lines.append((name,pp))
                else:raise ValueError("Invalid KML geometry")
            for g in pm.findall(".//{*}Point"):
                pp=[list(map(float,p.split(",")[:2])) for p in g.findtext("{*}coordinates","").split()]
                if len(pp)==1 and valid(pp[0]):markers.append({"name":name,"lon":pp[0][0],"lat":pp[0][1]})
        if lines:folders.append((f.findtext("{*}name",""),lines))
    return folders,markers
def line(pp):return transform(PROJ,LineString(pp))
def distance(a,b):return transform(PROJ,Point(a)).distance(transform(PROJ,Point(b)))
def feature(pp,props):return {"type":"Feature","geometry":{"type":"LineString","coordinates":pp},"properties":props}
def stats(rows):
    ds=sorted(r["nearest_road_m"] for r in rows)
    return {"samples":len(rows),"sample_counts":dict(Counter(r["status"] for r in rows)),"nearest_road_p95_m":ds[math.ceil(.95*len(ds))-1] if ds else None,"nearest_road_max_m":ds[-1] if ds else None}
def main():
    OUT.mkdir(exist_ok=True)
    raw=Path("tunja-research/firebase-routes.raw.json").read_bytes()
    rr=json.loads(raw)
    if {r["nameRoute"] for r in rr if r}!={f"Ruta {i}" for i in range(1,27)}:raise ValueError("Source route set changed")
    decision=json.loads(Path("data/geometry-decisions/R7.json").read_text())
    if hashlib.sha256(raw).hexdigest()!=decision["selected"]["sha256"]:raise ValueError("Approved R7 snapshot changed")
    paths={};alternate={};allpoints=[];markers=[];gaps=[];source_features=[]
    for i in range(1,27):
        rid=f"R{i}";r=rr[i];fb=[]
        for d in ("salida","llegada"):
            orig=r.get(d) or [];pts=[p for p in orig if valid(p)]
            if len(pts)>=2:
                fb.append((d,pts))
                # Leading nulls are not route gaps. Report internal invalid spans.
                indices=[j for j,p in enumerate(orig) if valid(p)]
                for a,b in zip(indices,indices[1:]):
                    if b>a+1:gaps.append({"route":rid,"source":"firebase","part":d,"kind":"internal_invalid_entries","from_index":a,"to_index":b,"gap_m":round(distance(orig[a],orig[b]),2)})
        folders,mm=kmldata(Path(f"operator-map-review/mi-ruta-{rid}.kml-or-kmz"))
        markers.extend({"route":rid,**m} for m in mm)
        if rid=="R4":
            if len(folders)!=2 or len(folders[1][1])!=14 or "Gonzalo" not in folders[1][1][-1][0]:raise ValueError("R4 reorder snapshot mismatch")
            ll=folders[1][1];ll.insert(9,ll.pop())
        kml=[(f"{j+1}:{k+1}:{name}",pp) for j,(_,ll) in enumerate(folders) for k,(name,pp) in enumerate(ll)]
        if rid in ("R4","R16"):
            # Join only the already reviewed, continuous direction folders.
            selected=[]
            for j,(name,ll) in enumerate(folders):
                if any(distance(a[1][-1],b[1][0])>16 for a,b in zip(ll,ll[1:])):raise ValueError(f"{rid} folder still discontinuous")
                selected.append((f"folder-{j+1}",[p for _,pp in ll for p in pp]))
            source="mi-ruta-kml";alt=fb;alt_source="firebase"
        else:
            selected=fb;source="firebase";alt=kml;alt_source="mi-ruta-kml"
        if len(selected)!=2:raise ValueError(f"{rid} needs two working source parts")
        paths[rid]=(source,selected);alternate[rid]=(alt_source,alt)
        for src,parts in ((source,selected),(alt_source,alt)):
            for name,pp in parts:
                allpoints.extend(pp)
                source_features.append(feature(pp,{"route":rid,"source":src,"part":name,"selected":src==source}))
        for src,parts in (("selected",selected),("kml",kml)):
            for j,((a,pp),(b,qq)) in enumerate(zip(parts,parts[1:])):
                dd=distance(pp[-1],qq[0])
                if dd>16:gaps.append({"route":rid,"source":src,"part":a+" → "+b,"kind":"join","from_index":j,"to_index":j+1,"gap_m":round(dd,2)})
    bbox=",".join(f"{v:.6f}" for v in (min(p[1] for p in allpoints)-.01,min(p[0] for p in allpoints)-.01,max(p[1] for p in allpoints)+.01,max(p[0] for p in allpoints)+.01))
    osm=query_osm(bbox);elements=osm["elements"];roads,meta,tree=road_index(elements)
    stops=stop_candidates(elements)
    fields=["osm_id","name","ref","kind","coordinate_method","lon","lat"]
    stoprows=[r for r,p in stops];write("osm_stops.csv",stoprows,fields)
    save("osm_stops.geojson",{"type":"FeatureCollection","features":[{"type":"Feature","geometry":{"type":"Point","coordinates":[r["lon"],r["lat"]]},"properties":r} for r in stoprows]})
    relations=[{"osm_id":e["id"],"tags":e.get("tags",{}),"members":len(e.get("members",[]))} for e in elements if e["type"]=="relation" and e.get("tags",{}).get("route")=="bus"]
    save("osm_bus_routes.json",relations)
    sample_rows=[];conflicts=[];matches=[];coverage=[];selected_features=[]
    for rid,(src,parts) in paths.items():
        row={"route":rid,"selected_source":src}
        for mode,(source,legs) in (("selected",(src,parts)),("alternate",alternate[rid])):
            result=[];allrows=[]
            for name,pp in legs:
                g=line(pp);rows=audit(g,roads,meta,tree)
                if not rows and g.length>1:
                    # Tiny KML lines remain untested rather than marked clear.
                    pass
                allrows.extend(rows)
                sample_rows.extend({"route":rid,"mode":mode,"source":source,"part":name,**r} for r in rows)
                result.append({"part":name,"length_m":round(g.length,2),**stats(rows)})
                groups=[]
                for r in rows:
                    if r["status"] not in ("reverse","off_network"):continue
                    if groups and groups[-1][-1]["status"]==r["status"] and r["along_m"]-groups[-1][-1]["along_m"]<=40:groups[-1].append(r)
                    else:groups.append([r])
                for group in groups:
                    conflicts.append({"route":rid,"mode":mode,"source":source,"part":name,"status":group[0]["status"],"from_m":group[0]["along_m"],"to_m":group[-1]["along_m"],"samples":len(group),"osm_ways":"|".join(map(str,sorted({r["osm_way"] for r in group}))),"streets":"|".join(sorted({r["street"] for r in group if r["street"]}))})
                if mode=="selected":
                    selected_features.append(feature(pp,{"route":rid,"source":source,"part":name,"status":"working_candidate"}))
                    # Match each physical stop to every distinct pass, using an indexed segment search.
                    coords=list(g.coords);segments=[];offsets=[];along=0
                    for a,b in zip(coords,coords[1:]):
                        seg=LineString([a,b])
                        if seg.length>.001:segments.append(seg);offsets.append(along)
                        along+=seg.length
                    stree=STRtree(segments)
                    for r,p in stops:
                        dd=p.distance(g)
                        if dd>30:continue
                        hits=sorted((offsets[int(k)]+segments[int(k)].project(p),p.distance(segments[int(k)])) for k in stree.query(p,predicate="dwithin",distance=min(30,dd+5)))
                        clusters=[]
                        for h in hits:
                            if clusters and h[0]-clusters[-1][-1][0]<=75:clusters[-1].append(h)
                            else:clusters.append([h])
                        for c in clusters:
                            s,d=min(c,key=lambda h:h[1]);q=g.interpolate(s);v=vector(g,s)
                            cross=v[0]*(p.y-q.y)-v[1]*(p.x-q.x) if v else 0
                            side="indeterminate" if abs(cross)<1 or r["kind"]=="vehicle_stop_position" else "left" if cross>0 else "right"
                            matches.append({"route":rid,"part":name,**r,"distance_m":round(d,2),"along_m":round(s,2),"side_hint":side,"multiple_passes":len(clusters)>1,"status":"candidate_only"})
            row[mode]={"source":source,"length_m":round(sum(r["length_m"] for r in result),2),**stats(allrows),"parts":result}
        row["join_m"]=round(distance(parts[0][1][-1],parts[1][1][0]),2)
        row["closure_m"]=round(distance(parts[-1][1][-1],parts[0][1][0]),2)
        row["stop_candidates"]=len({r["osm_id"] for r in matches if r["route"]==rid})
        coverage.append(row)
    save("selected_route_parts.geojson",{"type":"FeatureCollection","features":selected_features})
    save("all_source_parts.geojson",{"type":"FeatureCollection","features":source_features})
    write("operator_markers.csv",markers,["route","name","lon","lat"])
    write("source_gaps.csv",gaps,["route","source","part","kind","from_index","to_index","gap_m"])
    write("road_samples.csv",sample_rows,["route","mode","source","part","along_m","lon","lat","nearest_road_m","matched_road_m","osm_way","street","status"])
    write("conflict_zones.csv",conflicts,["route","mode","source","part","status","from_m","to_m","samples","osm_ways","streets"])
    write("route_stop_candidates.csv",matches,["route","part",*fields,"distance_m","along_m","side_hint","multiple_passes","status"])
    report={"bbox_south_west_north_east":bbox,"osm_timestamp":osm.get("osm3s",{}).get("timestamp_osm_base"),"road_ways":len(roads),"osm_stop_elements":len(stops),"stop_kinds":dict(Counter(r["kind"] for r in stoprows)),"bus_route_relations":len(relations),"turn_restriction_relations":sum(e["type"]=="relation" and e.get("tags",{}).get("type")=="restriction" for e in elements),"selected_conflict_zones":sum(r["mode"]=="selected" for r in conflicts),"alternate_conflict_zones":sum(r["mode"]=="alternate" for r in conflicts),"stop_candidate_associations":len(matches),"matched_unique_stop_elements":len({r["osm_id"] for r in matches}),"source_sha256":hashlib.sha256(raw).hexdigest(),"osm_sha256":hashlib.sha256((OUT/"osm.json").read_bytes()).hexdigest(),"routes":coverage,"attribution":"OpenStreetMap contributors (ODbL)","limitations":"Sampled direction/proximity screening, not connected legal path or turn restriction audit. KML street lines audited separately when alternate. Stops within 30m are candidate associations only, not verified boarding stops. No route source geometry rewritten, no GTFS generated. R19 extent included; legal scope unconfirmed."}
    save("summary.json",report)
    print(json.dumps({**report,"routes":[{**r,"selected":{k:v for k,v in r["selected"].items() if k!="parts"},"alternate":{k:v for k,v in r["alternate"].items() if k!="parts"}} for r in coverage]},ensure_ascii=False,indent=2))
if __name__=="__main__":main()
