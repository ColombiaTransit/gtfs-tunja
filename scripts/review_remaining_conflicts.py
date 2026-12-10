"""Apply approved R23 corridor and review only remaining directional conflicts."""
import csv,json,hashlib,math
from pathlib import Path
from collections import Counter
from shapely.geometry import LineString,Point
from shapely.ops import transform,substring
from osm_helpers import PROJ,INV,road_index,audit
from local_routing_helpers import route,compare,geo
OUT=Path("targeted-review")
TARGET={"R16","R19","R22","R26"}
def counts(g,roads,meta,tree):return Counter(r["status"] for r in audit(g,roads,meta,tree))
def splice(g,a,b,h):
    pp=[]
    if a>0:pp.extend(substring(g,0,a).coords)
    pp.extend([g.interpolate(a).coords[0],*h.coords,g.interpolate(b).coords[0]])
    if b<g.length:pp.extend(substring(g,b,g.length).coords)
    return LineString(pp)
def zones(rows):
    groups=[]
    for r in rows:
        if r["status"]!="reverse":continue
        if groups and r["along_m"]-groups[-1][-1]["along_m"]<=100:groups[-1].append(r)
        else:groups.append([r])
    return groups
def main():
    OUT.mkdir(exist_ok=True)
    raw=Path("osm-review/osm.json").read_bytes()
    if hashlib.sha256(raw).hexdigest()!="0cf3a1b812554971f43c48cede957121c1d4e185e54c4c35603cd5543822744b":raise ValueError("OSM snapshot mismatch")
    roads,meta,tree=road_index(json.loads(raw)["elements"])
    fs=json.loads(Path("local-review/corrected-route-parts.geojson").read_text())["features"]
    if len(fs)!=52 or len({(f["properties"]["route"],f["properties"]["part"]) for f in fs})!=52:raise ValueError("Unexpected input parts")
    decision=json.loads(Path("data/geometry-decisions/R23-carrera10-candidate.json").read_text())
    if decision["status"]!="approved_for_working_geometry":raise ValueError("R23 approval absent")
    kml=json.loads(Path("operator-map-review/mi-ruta-R23.json").read_text())
    segments=[kml[i] for i in decision["alternative"]["array_indices_zero_based"]]
    # KML labels can contain line breaks; compare normalized whitespace only.
    names=[" ".join(x["name"].split()) for x in segments]
    expected=[" ".join(x.split()) for x in decision["alternative"]["segment_names"]]
    if names!=expected or any(x["kind"]!="LineString" for x in segments):
        raise ValueError(f"KML source changed: expected {expected!r}, found {names!r}")
    alt=transform(PROJ,LineString([p for x in segments for p in x["coordinates"]]))
    attempts=[];features=[];reviews=[];summary=[];r23_applied=False
    for f in fs:
        p=f["properties"];rid,part=p["route"],p["part"]
        g=transform(PROJ,LineString(f["geometry"]["coordinates"]));h=g
        before=counts(g,roads,meta,tree);notes=[]
        if (rid,part)==("R23","salida"):
            a=g.project(Point(alt.coords[0]));b=g.project(Point(alt.coords[-1]))
            if abs(a-decision["splice"]["from_m"])>.1 or abs(b-decision["splice"]["to_m"])>.1 or a>=b:raise ValueError("R23 source chainage changed")
            h=splice(g,a,b,alt);after=counts(h,roads,meta,tree)
            if before["off_network"]!=3 or after["off_network"] or after["reverse"] or abs(h.length-g.length-6.95552)>.2:raise ValueError("R23 regression failed")
            r23_applied=True;notes.append({"kind":"approved_operator_kml","from_m":a,"to_m":b})
        elif rid in TARGET and before["reverse"]:
            zz=zones(audit(g,roads,meta,tree))
            replacements=[]
            for i,z in enumerate(zz):
                center_a=z[0]["along_m"];center_b=z[-1]["along_m"]
                lo=(zz[i-1][-1]["along_m"]+center_a)/2 if i else 0
                hi=(center_b+zz[i+1][0]["along_m"])/2 if i+1<len(zz) else g.length
                candidates=[];seen=set()
                for pad in (160,240,350,500):
                    a=max(lo,center_a-pad);b=min(hi,center_b+pad)
                    if b-a<20 or (a,b) in seen:continue
                    seen.add((a,b));old=substring(g,a,b)
                    for variant in ("endpoints","context_vias"):
                        via=[a,b] if variant=="endpoints" else sorted({a,b,*([a+35] if a+35<center_a-20 else []),*([b-35] if b-35>center_b+20 else [])})
                        if variant=="context_vias" and len(via)==2:continue
                        rec={"route":rid,"part":part,"zone":i+1,"streets":"|".join(sorted({r["street"] for r in z})),"way_ids":sorted({r["osm_way"] for r in z}),"pad_m":pad,"variant":variant,"from_m":round(a,2),"to_m":round(b,2),"old_length_m":round(old.length,2)}
                        try:
                            q=route([INV(g.interpolate(s).x,g.interpolate(s).y) for s in via])
                            snap=max(Point(old.coords[0]).distance(Point(q.coords[0])),Point(old.coords[-1]).distance(Point(q.coords[-1])))
                            fixed=LineString([old.coords[0],*q.coords,old.coords[-1]])
                            aa,am=compare(old,fixed);bb,bm=compare(fixed,old)
                            ca=counts(fixed,roads,meta,tree)
                            full=splice(g,a,b,fixed);fa=counts(full,roads,meta,tree)
                            ok=snap<=10 and not ca["reverse"] and not ca["off_network"] and max(aa,bb)<=35 and max(am,bm)<=80 and .7*old.length<=fixed.length<=1.5*old.length and fixed.length-old.length<=150 and fa["reverse"]<before["reverse"] and fa["off_network"]<=before["off_network"]
                            rec.update(new_length_m=round(fixed.length,2),snap_m=round(snap,2),p95_m=max(aa,bb),max_deviation_m=max(am,bm),reverse_local=ca["reverse"],off_local=ca["off_network"],reverse_full=fa["reverse"],off_full=fa["off_network"],screen_pass=ok)
                            reviews.append(geo(fixed,{"kind":"alternative",**rec}))
                            if ok:candidates.append((fa["reverse"],max(aa,bb),abs(fixed.length-old.length),a,b,fixed,rec))
                        except RuntimeError as e:rec.update(screen_pass=False,error=str(e))
                        attempts.append(rec)
                if candidates:
                    _,_,_,a,b,q,rec=min(candidates,key=lambda x:x[:3])
                    replacements.append((a,b,q));notes.append({"kind":"local_bus_route","zone":i+1,"from_m":a,"to_m":b,"p95_m":rec["p95_m"],"max_deviation_m":rec["max_deviation_m"]})
                else:notes.append({"kind":"retained_unresolved","zone":i+1,"streets":"|".join(sorted({r["street"] for r in z})),"from_m":center_a,"to_m":center_b})
            if replacements:
                coords=[];last=0
                for a,b,q in replacements:
                    if a>last:coords.extend(substring(g,last,a).coords)
                    coords.extend(q.coords);last=b
                if last<g.length:coords.extend(substring(g,last,g.length).coords)
                candidate=LineString(coords);after=counts(candidate,roads,meta,tree)
                if after["reverse"]<before["reverse"] and after["off_network"]<=before["off_network"]:h=candidate
                else:notes.append({"kind":"all_proposals_rolled_back"})
        after=counts(h,roads,meta,tree)
        changed=h is not g
        features.append(geo(h,{**p,"status":"targeted_editor_candidate"}) if changed else f)
        summary.append({"route":rid,"part":part,"changed":changed,"length_before_m":round(g.length,2),"length_after_m":round(h.length,2),"reverse_before":before["reverse"],"reverse_after":after["reverse"],"off_before":before["off_network"],"off_after":after["off_network"],"notes":notes})
    if not r23_applied:raise ValueError("Missing R23")
    if any(x["changed"] and x["route"] not in TARGET|{"R23"} for x in summary):raise ValueError("Unexpected changed route")
    if not any("new_length_m" in x for x in attempts):raise RuntimeError("No GraphHopper alternatives")
    for route_id in ("R9","R10","R15","R17","R24","R7"):
        assert [f for f in fs if f["properties"]["route"]==route_id]==[f for f in features if f["properties"]["route"]==route_id]
    (OUT/"corrected-route-parts.geojson").write_text(json.dumps({"type":"FeatureCollection","features":features},ensure_ascii=False))
    (OUT/"alternatives.geojson").write_text(json.dumps({"type":"FeatureCollection","features":reviews},ensure_ascii=False))
    keys=list(dict.fromkeys(k for r in attempts for k in r))
    with (OUT/"alternatives.csv").open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=keys);w.writeheader();w.writerows(attempts)
    report={"r23_applied":r23_applied,"attempts":len(attempts),"successful_requests":sum("new_length_m" in x for x in attempts),"local_screen_pass":sum(x.get("screen_pass",False) for x in attempts),"changed_routes":sorted({x["route"] for x in summary if x["changed"]},key=lambda r:int(r[1:])),"totals":{k:round(sum(x[k] for x in summary),2) for k in ("length_before_m","length_after_m","reverse_before","reverse_after","off_before","off_after")},"parts":summary,"limitations":"Five Carrera 10 routes retained unchanged with unresolved access; R7 unchanged. Wider local review only, no route rebuilding or OSM edits. No full turn legality verification or GTFS generation."}
    (OUT/"summary.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print(json.dumps({**report,"parts":[x for x in summary if x["changed"] or x["notes"]]},ensure_ascii=False,indent=2))
if __name__=="__main__":main()
