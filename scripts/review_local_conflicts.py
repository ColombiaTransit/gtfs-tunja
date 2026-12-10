"""Review local OSM conflict zones without rebuilding entire Tunja routes."""
import csv,json,hashlib,math
from pathlib import Path
from collections import Counter,defaultdict
from shapely.geometry import LineString,Point
from shapely.ops import transform,substring
from osm_helpers import PROJ,INV,road_index,audit
from local_routing_helpers import route,compare,geo
OUT=Path("local-review")
def counts(g,roads,meta,tree):
    return Counter(r["status"] for r in audit(g,roads,meta,tree))
def main():
    OUT.mkdir(exist_ok=True)
    source=Path("osm-review/selected_route_parts.geojson").read_bytes()
    osm=Path("osm-review/osm.json").read_bytes()
    if hashlib.sha256(osm).hexdigest()!="0cf3a1b812554971f43c48cede957121c1d4e185e54c4c35603cd5543822744b":raise ValueError("OSM snapshot mismatch")
    roads,meta,tree=road_index(json.loads(osm)["elements"])
    fs=json.loads(source)["features"]
    if len(fs)!=52:raise ValueError("Unexpected route parts")
    by=defaultdict(list)
    with open("osm-review/conflict_zones.csv",encoding="utf-8") as f:
        for z in csv.DictReader(f):
            if z["mode"]=="selected":by[z["route"],z["part"]].append(z)
    if sum(map(len,by.values()))!=36:raise ValueError("Unexpected conflict inventory")
    attempts=[];review=[];composites=[];parts_report=[];zone_report=[]
    for f in fs:
        p=f["properties"];rid,part=p["route"],p["part"]
        g=transform(PROJ,LineString(f["geometry"]["coordinates"]))
        zz=sorted(by.get((rid,part),[]),key=lambda z:float(z["from_m"]))
        before=counts(g,roads,meta,tree)
        if not zz:
            composites.append(f)
            parts_report.append({"route":rid,"part":part,"zones":0,"accepted":0,"length_before_m":round(g.length,2),"length_after_m":round(g.length,2),"reverse_before":before["reverse"],"reverse_after":before["reverse"],"off_before":before["off_network"],"off_after":before["off_network"],"status":"unchanged"})
            continue
        replacements=[];last=0;selected=[]
        for i,z in enumerate(zz):
            a0,b0=float(z["from_m"]),float(z["to_m"])
            lo=(float(zz[i-1]["to_m"])+a0)/2 if i else 0
            hi=(b0+float(zz[i+1]["from_m"]))/2 if i+1<len(zz) else g.length
            candidates=[];seen=set()
            for pad in (40,80,120):
                a=max(lo,last,a0-pad);b=min(hi,g.length,b0+pad)
                if b-a<20 or (a,b) in seen:continue
                seen.add((a,b));old=substring(g,a,b)
                for variant in ("endpoints","context_vias"):
                    # Additional via points stay outside the flagged interval.
                    via=[a,b] if variant=="endpoints" else sorted({a,b,*([a+20] if a+20<a0-10 else []),*([b-20] if b-20>b0+10 else [])})
                    if variant=="context_vias" and len(via)==2:continue
                    rec={"route":rid,"part":part,"zone":i+1,"status":z["status"],"street":z["streets"],"pad_m":pad,"variant":variant,"from_m":round(a,2),"to_m":round(b,2),"old_length_m":round(old.length,2)}
                    try:
                        new=route([INV(g.interpolate(s).x,g.interpolate(s).y) for s in via])
                        start=Point(old.coords[0]).distance(Point(new.coords[0]));end=Point(old.coords[-1]).distance(Point(new.coords[-1]))
                        # Include the exact original splice endpoints and audit connectors.
                        fixed=LineString([old.coords[0],*new.coords,old.coords[-1]])
                        p95a,maxa=compare(old,fixed);p95b,maxb=compare(fixed,old)
                        after=counts(fixed,roads,meta,tree)
                        ok=max(start,end)<=10 and not after["reverse"] and not after["off_network"] and max(p95a,p95b)<=35 and max(maxa,maxb)<=80 and .7*old.length<=fixed.length<=1.5*old.length and fixed.length-old.length<=150
                        rec.update(new_length_m=round(fixed.length,2),start_snap_m=round(start,2),end_snap_m=round(end,2),p95_m=max(p95a,p95b),max_deviation_m=max(maxa,maxb),reverse_after=after["reverse"],off_after=after["off_network"],screen_pass=ok)
                        review.append(geo(fixed,{"kind":"alternative",**rec}))
                        if ok:candidates.append((max(p95a,p95b),abs(fixed.length-old.length),a,b,fixed,rec))
                    except RuntimeError as e:rec.update(screen_pass=False,error=str(e))
                    attempts.append(rec)
            zr={"route":rid,"part":part,"zone":i+1,"status":z["status"],"street":z["streets"],"original_from_m":a0,"original_to_m":b0,"original_samples":int(z["samples"]),"accepted":False}
            if candidates:
                _,_,a,b,h,rec=min(candidates,key=lambda x:(x[0],x[1]))
                replacements.append((a,b,h));last=b;rec["selected_local"]=True
                zr.update(accepted=True,replacement_from_m=round(a,2),replacement_to_m=round(b,2),length_delta_m=round(h.length-(b-a),2),p95_m=rec["p95_m"],max_deviation_m=rec["max_deviation_m"])
            selected.append(zr)
        coords=[];last=0
        for a,b,h in replacements:
            if a>last:coords.extend(substring(g,last,a).coords)
            coords.extend(h.coords);last=b
        if last<g.length:coords.extend(substring(g,last,g.length).coords)
        candidate=LineString(coords) if replacements else g
        after=counts(candidate,roads,meta,tree)
        # Re-screen complete part to catch splice artifacts and sampling shift.
        keep=bool(replacements) and after["reverse"]<=before["reverse"] and after["off_network"]<=before["off_network"] and after["reverse"]+after["off_network"]<before["reverse"]+before["off_network"]
        if not keep:
            candidate=g;after=before
            for z in selected:
                if z["accepted"]:z.update(accepted=False,reason="full_part_screen_not_improved")
        for z in selected:
            if not z["accepted"] and "reason" not in z:z["reason"]="no_local_candidate_passed"
        zone_report.extend(selected)
        accepted=sum(z["accepted"] for z in selected)
        if keep:
            composites.append(geo(candidate,{**p,"status":"locally_corrected_editor_candidate","accepted_zones":accepted}))
        else:composites.append(f)
        parts_report.append({"route":rid,"part":part,"zones":len(zz),"accepted":accepted,"length_before_m":round(g.length,2),"length_after_m":round(candidate.length,2),"reverse_before":before["reverse"],"reverse_after":after["reverse"],"off_before":before["off_network"],"off_after":after["off_network"],"status":"corrected" if keep else "unchanged"})
    if not any("new_length_m" in x for x in attempts):raise RuntimeError("No GraphHopper alternatives received")
    def writecsv(name,rows):
        keys=list(dict.fromkeys(k for r in rows for k in r))
        with (OUT/name).open("w",encoding="utf-8",newline="") as f:
            w=csv.DictWriter(f,fieldnames=keys);w.writeheader();w.writerows(rows)
    writecsv("alternatives.csv",attempts);writecsv("zone-decisions.csv",zone_report);writecsv("part-review.csv",parts_report)
    (OUT/"review-alternatives.geojson").write_text(json.dumps({"type":"FeatureCollection","features":review},ensure_ascii=False))
    (OUT/"corrected-route-parts.geojson").write_text(json.dumps({"type":"FeatureCollection","features":composites},ensure_ascii=False))
    result={"attempts":len(attempts),"successful_requests":sum("new_length_m" in x for x in attempts),"local_screen_pass":sum(x.get("screen_pass",False) for x in attempts),"zones":len(zone_report),"accepted_zones":sum(x["accepted"] for x in zone_report),"changed_routes":sorted({x["route"] for x in parts_report if x["accepted"]},key=lambda r:int(r[1:])),"totals":{k:round(sum(x[k] for x in parts_report),2) for k in ("length_before_m","length_after_m","reverse_before","reverse_after","off_before","off_after")},"parts":parts_report,"zone_decisions":zone_report,"source_sha256":hashlib.sha256(source).hexdigest(),"osm_sha256":hashlib.sha256(osm).hexdigest(),"limitations":"Conservative local routing screen; not current operator itinerary or legal turn verification. Unaccepted zones retain exact source geometry. Stop candidates must be reprojected after geometry changes. R7 unchanged; no GTFS generated."}
    (OUT/"summary.json").write_text(json.dumps(result,ensure_ascii=False,indent=2))
    print(json.dumps({k:v for k,v in result.items() if k!="parts"},ensure_ascii=False,indent=2))
if __name__=="__main__":main()
