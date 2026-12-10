"""Research service windows and calibrated travel-time profiles; no GTFS publication."""
import csv,json,math,hashlib,os,re,statistics
from pathlib import Path
from collections import defaultdict,Counter
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode,urlsplit
from urllib.request import Request,build_opener
from shapely.geometry import LineString,Point
from shapely.ops import transform,substring
from osm_helpers import PROJ,INV,NoRedirect
from local_routing_helpers import compare
OUT=Path("service-review")
OUT.mkdir(exist_ok=True)
CROSS={22:"R2T",23:"R4A",24:"R8AF",25:"R8AT",26:"R15A"}
def write(name,rows):
    keys=list(dict.fromkeys(k for r in rows for k in r))
    with (OUT/name).open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=keys);w.writeheader();w.writerows(rows)
def op_schedule(name):
    txt=json.loads(Path(f"tunja-research/{name}-inventory.json").read_text())["text"]
    parts=re.split(r"(?m)^R(\d+)\s*$",txt)
    result={}
    for i in range(1,len(parts),2):
        r=int(parts[i]);body=parts[i+1]
        dates=re.findall(r"(\d\d:\d\d):\d\d\s+a\s+(\d\d:\d\d):\d\d",body)
        freq=re.findall(r"Frecuencia\s*:\s*(\d*)\s*min",body)
        if len(dates)!=2 or len(freq)!=2 or r in result:raise ValueError(f"{name} invalid route {r}")
        result[r]={"mon_sat":list(dates[0]),"sun_holiday":list(dates[1]),"mon_sat_headway":int(freq[0]) if freq[0] else None,"sun_holiday_headway":int(freq[1]) if freq[1] else None}
    if set(result)!=set(range(1,27)):raise ValueError("Incomplete operator route set")
    return result
def frequency(s):
    if re.fullmatch(r"\s*Sin información\s*",s,re.I):return None
    m=re.fullmatch(r"\s*Cada\s+(\d+)\s+minutos?\s*",s,re.I)
    if not m:raise ValueError(f"Unknown headway field: {s}")
    return int(m.group(1))
def times(v):
    start,end=v
    h,m=map(int,end.split(":"))
    if h not in (9,10):raise ValueError("Unexpected Firebase closing time")
    return [start,f"{h+12:02}:{m:02}"]
def request_chunk(task):
    rid,part,g,a,b=task;old=substring(g,a,b)
    rec={"route":rid,"part":part,"from_m":round(a,3),"to_m":round(b,3),"source_length_m":round(b-a,3),"accepted":False}
    base=os.environ.get("GRAPHHOPPER_URL","").strip().rstrip("/")
    if urlsplit(base).scheme!="https":raise RuntimeError("GraphHopper URL absent")
    url=base if base.endswith("/route") else base+"/route"
    pp=[g.interpolate(a+(b-a)*i/4) for i in range(5)]
    params=[("point",f"{lat:.8f},{lon:.8f}") for lon,lat in (INV(p.x,p.y) for p in pp)]+[("profile","bus"),("points_encoded","false"),("instructions","false"),("calc_points","true")]
    try:
        req=Request(url+"?"+urlencode(params),headers={"User-Agent":"ColombiaTransit-Tunja/1.0"})
        with build_opener(NoRedirect()).open(req,timeout=60) as f:d=json.load(f)
        path=d["paths"][0];new=transform(PROJ,LineString([p[:2] for p in path["points"]["coordinates"]]))
        t=float(path["time"])/1000
        da,ma=compare(old,new);db,mb=compare(new,old)
        snap=max(Point(old.coords[0]).distance(Point(new.coords[0])),Point(old.coords[-1]).distance(Point(new.coords[-1])))
        ratio=new.length/old.length
        ok=t>0 and snap<=25 and max(da,db)<=35 and max(ma,mb)<=80 and .85<=ratio<=1.15
        rec.update(graphhopper_seconds=round(t,3),graphhopper_length_m=round(new.length,3),p95_m=max(da,db),max_m=max(ma,mb),endpoint_snap_m=round(snap,2),accepted=ok)
    except Exception as e:rec["error"]=f"{type(e).__name__} HTTP {getattr(e,'code','n/a')}"
    return rec
def main():
    raw=Path("tunja-research/firebase-routes.raw.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest()=="a3bfc32162f6402a9e421d643f96b8c0a4cb710747959c4414c9dde867c73571"
    rr=json.loads(raw)
    a,b=op_schedule("mi-ruta"),op_schedule("hunza")
    assert a==b
    schedules={}
    for i in range(1,27):
        r=rr[i];assert r["enabled"] and r["nameRoute"]==f"Ruta {i}" and r["numRuta"]==[i]
        f=frequency(r["frecuenciaLunVie"])
        expected={"mon_sat":times(r["horarioLunVie"]),"sun_holiday":times(r["horarioDomFest"]),"mon_sat_headway":f,"sun_holiday_headway":frequency(r["frecuenciaDomFest"])}
        assert expected==a[i] and times(r["horarioSab"])==a[i]["mon_sat"] and frequency(r["frecuenciaSab"])==f
        schedules[f"R{i}"]=expected
    old_rows=json.loads(Path("tunja-research/municipal-rows.json").read_text())
    old={r["cod"]:r for r in old_rows if r["sentido"]=="IDA"}
    assert len(old)==26
    fs=json.loads(Path("targeted-review/corrected-route-parts.geojson").read_text())["features"]
    legs=defaultdict(list);tasks=[]
    for f in fs:
        rid,part=f["properties"]["route"],f["properties"]["part"]
        g=transform(PROJ,LineString(f["geometry"]["coordinates"]));legs[rid].append((part,g))
        n=math.ceil(g.length/2000)
        tasks.extend((rid,part,g,g.length*j/n,g.length*(j+1)/n) for j in range(n))
    assert len(fs)==52 and all(len(v)==2 for v in legs.values())
    with ThreadPoolExecutor(max_workers=2) as pool: chunks=list(pool.map(request_chunk,tasks))
    write("graphhopper-chunks.csv",chunks)
    # Use GraphHopper only for relative time weighting; retain all source geometries.
    good=[r for r in chunks if r["accepted"]]
    if not good:raise RuntimeError("No matching GraphHopper timing chunks")
    global_median=statistics.median(r["graphhopper_seconds"]/r["source_length_m"] for r in good)
    grouped=defaultdict(list)
    for r in chunks:grouped[r["route"]].append(r)
    profiles=[];timing=[];service=[]
    for i in range(1,27):
        rid=f"R{i}";s=schedules[rid];h=old[CROSS.get(i,rid)]
        # Historic round-trip duration and distance appear identically on IDA/VUELTA; count once.
        km=float(h["distancia_en_km"]);mins=int(h["tiempo_total_en_minutos_lun"])
        historic_sun=h.get("tiempo_total_en_minutos_dom")
        historic_sun=int(historic_sun) if historic_sun and historic_sun.isdigit() else None
        dist=sum(g.length for _,g in legs[rid]);factor=dist/(km*1000)
        ratio=round((factor-1)*100,2)
        confidence="historical_itinerary_proxy"
        if i in (4,5,8,19,24) or abs(ratio)>20:confidence="changed_itinerary_low_confidence"
        total=math.ceil(mins*factor)
        sunday=math.ceil((historic_sun or mins)*factor) if s["sun_holiday_headway"] is not None else None
        rs=grouped[rid];accepted=[r for r in rs if r["accepted"]]
        median=statistics.median(r["graphhopper_seconds"]/r["source_length_m"] for r in accepted) if accepted else global_median
        for r in rs:
            r["weight_s"]=r["graphhopper_seconds"] if r["accepted"] else r["source_length_m"]*median
            r["weight_method"]="matching_graphhopper" if r["accepted"] else "length_times_route_median" if accepted else "length_times_network_median"
        weights=sum(r["weight_s"] for r in rs)
        # One complete circuit hypothesis: headway applies once per circuit, not separately to both legs.
        # Integer cumulative time knots; force monotonic, exact circuit total, no extra dwell added
        # because historic total already includes operational delay of unknown composition.
        elapsed=0
        for part,g in legs[rid]:
            sub=[r for r in rs if r["part"]==part]
            start_sec=round(total*60*elapsed/weights)
            start_sun=round(sunday*60*elapsed/weights) if sunday is not None else None
            for r in sub:
                t0=round(total*60*elapsed/weights)
                u0=round(sunday*60*elapsed/weights) if sunday is not None else None
                elapsed+=r["weight_s"]
                t1=round(total*60*elapsed/weights)
                u1=round(sunday*60*elapsed/weights) if sunday is not None else None
                timing.append({"route":rid,"part":part,"from_m":r["from_m"],"to_m":r["to_m"],"weight_method":r["weight_method"],"mon_sat_start_s":t0,"mon_sat_end_s":t1,"sun_holiday_start_s":u0,"sun_holiday_end_s":u1})
            end_sec=round(total*60*elapsed/weights);end_sun=round(sunday*60*elapsed/weights) if sunday is not None else None
            service.append({"route":rid,"part":part,"length_m":round(g.length,3),"mon_sat_travel_s":end_sec-start_sec,"sun_holiday_travel_s":end_sun-start_sun if sunday is not None else None})
        assert timing[-1]["mon_sat_end_s"]==total*60
        if sunday is not None:assert timing[-1]["sun_holiday_end_s"]==sunday*60
        profiles.append({"route":rid,"mon_sat_start":s["mon_sat"][0],"mon_sat_end":s["mon_sat"][1],"mon_sat_headway_min":s["mon_sat_headway"],"sun_holiday_start":s["sun_holiday"][0],"sun_holiday_end":s["sun_holiday"][1],"sun_holiday_headway_min":s["sun_holiday_headway"],"sun_holiday_status":"published_headway" if s["sun_holiday_headway"] else "unknown_headway_do_not_generate","historical_route":h["cod"],"historical_itinerary":h["nombre"],"current_itinerary":rr[i]["sitios"],"historical_km":km,"historical_mon_sat_roundtrip_min":mins,"historical_sun_holiday_roundtrip_min":historic_sun,"historical_speed_kmh":round(km*60/mins,2),"current_length_km":round(dist/1000,3),"length_change_pct":ratio,"estimated_mon_sat_roundtrip_min":total,"estimated_sun_holiday_roundtrip_min":sunday,"sunday_runtime_basis":"historical_sunday_scaled" if historic_sun and sunday is not None else "weekday_speed_proxy" if sunday is not None else "unknown_headway","runtime_confidence":confidence,"graphhopper_matched_length_pct":round(sum(r["source_length_m"] for r in accepted)/dist*100,2),"graphhopper_matched_chunks":len(accepted),"graphhopper_total_chunks":len(rs),"trip_model":"circuit_hypothesis_needs_review","window_semantics":"published_operating_window_last_departure_not_confirmed"})
    write("route-service-profiles.csv",profiles);write("part-runtime-estimates.csv",service);write("timing-knots.csv",timing)
    report={"routes":26,"parts":52,"operator_schedule_matches":26,"mon_sat_headway_distribution":dict(Counter(r["mon_sat_headway_min"] for r in profiles)),"sunday_known":sum(r["sun_holiday_headway_min"] is not None for r in profiles),"sunday_unknown":[r["route"] for r in profiles if r["sun_holiday_headway_min"] is None],"graphhopper_requests":len(chunks),"graphhopper_responses":sum("graphhopper_seconds" in r for r in chunks),"matched_chunks":len(good),"matched_length_pct":round(100*sum(r["source_length_m"] for r in good)/sum(r["source_length_m"] for r in chunks),2),"runtime_range_min":[min(r["estimated_mon_sat_roundtrip_min"] for r in profiles),max(r["estimated_mon_sat_roundtrip_min"] for r in profiles)],"profiles":[{k:r[k] for k in ("route","historical_route","mon_sat_headway_min","sun_holiday_headway_min","current_length_km","estimated_mon_sat_roundtrip_min","estimated_sun_holiday_roundtrip_min","runtime_confidence","graphhopper_matched_length_pct")} for r in profiles],"limitations":"Current frequencies and hours match sources, not field observations. Runtimes are model estimates from historical average speed and matching GH time weights, not current measured schedules. No Sunday service generated for unknown headways; unknown is not no service. End-of-window semantics, layovers and circuit dispatch model unconfirmed. No geometry change or GTFS generation."}
    (OUT/"summary.json").write_text(json.dumps(report,ensure_ascii=False,indent=2));print(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=="__main__":main()
