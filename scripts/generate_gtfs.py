"""Build a strictly provisional GTFS for editing, not passenger publication.

Only direction-specific stop candidates from the audited association table are
used for provisional boarding. Technical start/turn/end points prohibit boarding.
"""
import csv,json,math,hashlib,zipfile
from pathlib import Path
from collections import defaultdict,Counter
from datetime import date
import holidays
from shapely.geometry import LineString,Point
from shapely.ops import transform
from osm_helpers import PROJ,INV
OUT=Path("build");OUT.mkdir(exist_ok=True)
START=date(2026,12,10);END=date(2027,12,31)
def read(p):
    with open(p,encoding="utf-8") as f:return list(csv.DictReader(f))
def index(rows,key):
    result={r[key]:r for r in rows}
    assert len(result)==len(rows)
    return result
def sec(s):
    h,m=map(int,s.split(":"));return h*3600+m*60
def clock(s):
    s=int(s);return f"{s//3600:02}:{s//60%60:02}:{s%60:02}"
def dt(d):return d.strftime("%Y%m%d")
def fmt(x):return f"{x:.3f}"
def writecsv(p,fields,rows):
    with open(p,"w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
def main():
    geom_path=Path("targeted-review/corrected-route-parts.geojson")
    fs=json.loads(geom_path.read_text())["features"];legs=defaultdict(list)
    for f in fs:
        p=f["properties"];legs[p["route"]].append((p["part"],f["geometry"]["coordinates"]))
    assert len(fs)==52 and len(legs)==26 and all(len(v)==2 for v in legs.values())
    profiles=index(read("service-review/route-service-profiles.csv"),"route")
    candidates=index(read("stop-review/stop-candidates.csv"),"candidate_id")
    anchors={(r["route"],r["part"]):r for r in read("stop-review/route-endpoint-anchors.csv")}
    matches=defaultdict(list);excluded=[]
    for r in read("stop-review/candidate-route-associations.csv"):
        c=candidates[r["candidate_id"]]
        if not c["direction"]:
            excluded.append({**r,"reason":"unknown_boarding_direction"})
            continue
        assert c["direction"]==r["travel_direction"] and c["latitude"] and c["longitude"]
        assert c["confidence"] not in ("regional_excluded","station_not_platform")
        matches[r["route"],r["part"]].append(r)
    assert len(matches)==52 and sum(map(len,matches.values()))==442
    knots=defaultdict(list)
    for r in read("service-review/timing-knots.csv"):knots[r["route"],r["part"]].append(r)
    assert len(knots)==52
    def elapsed(rid,part,s,day):
        rows=knots[rid,part];x=next((x for x in rows if s<=float(x["to_m"])+.002),rows[-1])
        a,b=float(x["from_m"]),float(x["to_m"])
        k=max(0,min(1,(s-a)/(b-a)))
        t0,t1=int(x[day+"_start_s"]),int(x[day+"_end_s"])
        return round(t0+k*(t1-t0))
    agency=[dict(agency_id="mi-ruta",agency_name="Mi Ruta",agency_url="https://www.utmiruta.com/",agency_timezone="America/Bogota",agency_lang="es")]
    feed=[dict(feed_publisher_name="ColombiaTransit",feed_publisher_url="https://github.com/ColombiaTransit/gtfs-tunja",feed_lang="es",feed_start_date=dt(START),feed_end_date=dt(END),feed_version="editor-0.1.0")]
    routes=[];trips=[];stops={};shapes=[];times=[];freq=[];reviews=[];pattern=[]
    h=holidays.country_holidays("CO",years=[2026,2027])
    calendar=[dict(service_id="mon_sat",monday=1,tuesday=1,wednesday=1,thursday=1,friday=1,saturday=1,sunday=0,start_date=dt(START),end_date=dt(END)),dict(service_id="sun_holiday",monday=0,tuesday=0,wednesday=0,thursday=0,friday=0,saturday=0,sunday=1,start_date=dt(START),end_date=dt(END))]
    dates=[];holiday_rows=[]
    for d,name in sorted(h.items()):
        if START<=d<=END:
            holiday_rows.append(dict(date=dt(d),name=name,weekday=d.weekday()))
            if d.weekday()!=6:
                dates.extend([dict(service_id="mon_sat",date=dt(d),exception_type=2),dict(service_id="sun_holiday",date=dt(d),exception_type=1)])
    for rid in sorted(legs,key=lambda r:int(r[1:])):
        p=profiles[rid];itinerary=p["current_itinerary"].strip().rstrip(".")
        routes.append(dict(route_id=rid,agency_id="mi-ruta",route_short_name=rid,route_long_name=itinerary,route_type=3,continuous_pickup=1,continuous_drop_off=1))
        shape_id=rid+"-circuit"
        parts=legs[rid];glist=[transform(PROJ,LineString(pp)) for _,pp in parts]
        # Preserve source points in original order. Include only the already reviewed
        # tiny connector at the leg boundary; no rerouting or artificial closure.
        allcoords=[];lengths=[];offsets=[]
        prev=None;d=0
        for (part,pp),g in zip(parts,glist):
            projected=[Point(q) for q in g.coords]
            if prev is not None:
                gap=prev.distance(projected[0]);assert gap<=16
                d+=gap
            offsets.append(d)
            for i,(ll,q) in enumerate(zip(pp,projected)):
                if i:d+=projected[i-1].distance(q)
                if allcoords and q.distance(prev)<.00001:continue
                allcoords.append((ll,d));prev=q
            lengths.append(g.length)
        for i,(ll,s) in enumerate(allcoords,1):
            shapes.append(dict(shape_id=shape_id,shape_pt_lat=ll[1],shape_pt_lon=ll[0],shape_pt_sequence=i,shape_dist_traveled=fmt(s)))
        assert Point(glist[-1].coords[-1]).distance(Point(glist[0].coords[0]))<=16
        events=[]
        for j,((part,pp),g,base) in enumerate(zip(parts,glist,offsets)):
            a=anchors[rid,part];aid="anchor-"+a["anchor_id"]
            assert Point(g.coords[0]).distance(transform(PROJ,Point(float(a["longitude"]),float(a["latitude"]))))<.1
            stops[aid]=dict(stop_id=aid,stop_name=(a["name"].strip() if a["operator_marker_id"] else ("Inicio técnico" if j==0 else "Retorno técnico"))+" ["+rid+"]",stop_lat=pp[0][1],stop_lon=pp[0][0],location_type=0)
            events.append(dict(id=aid,part=part,local=0,along=base,boarding=False,method=a["status"],side="",distance=0))
            for m in sorted(matches[rid,part],key=lambda r:float(r["along_m"])):
                c=candidates[m["candidate_id"]];sid=c["candidate_id"];s=float(m["along_m"])
                assert 0<s<=g.length+.02
                # Preserve candidate coordinates as researched; do not fabricate curb positions.
                stops[sid]=dict(stop_id=sid,stop_name=c["name"]+" ("+c["direction"]+")",stop_lat=c["latitude"],stop_lon=c["longitude"],location_type=0)
                events.append(dict(id=sid,part=part,local=min(s,g.length),along=base+min(s,g.length),boarding=True,method=c["method"],side=m["side_hint"],distance=float(m["distance_m"])))
        lastpart=parts[-1][0];firstpart=parts[0][0]
        events.append(dict(id="anchor-"+anchors[rid,firstpart]["anchor_id"],part=lastpart,local=glist[-1].length,along=offsets[-1]+glist[-1].length,boarding=False,method="technical_circuit_end",side="",distance=0))
        events.sort(key=lambda e:e["along"])
        # Stable ordered events, preserving duplicate site review rather than silently merging.
        assert events[0]["along"]==0 and events[0]["id"]==events[-1]["id"]
        assert sum(e["boarding"] for e in events)>=2
        for i,e in enumerate(events,1):
            reviews.append(dict(route=rid,stop_sequence=i,stop_id=e["id"],part=e["part"],part_chainage_m=fmt(e["local"]),shape_dist_m=fmt(e["along"]),provisional_boarding=int(e["boarding"]),method=e["method"],side_hint=e["side"],source_shape_distance_m=e["distance"],status="editor_only"))
        for day in ("mon_sat","sun_holiday"):
            head=p[day+"_headway_min"]
            if not head:continue
            runtime=int(p["estimated_"+day+"_roundtrip_min"])*60
            start=sec(p[day+"_start"]);end=sec(p[day+"_end"])
            # Conservative interpretation: complete the last modeled circuit inside
            # published operating hours. Unknown actual last departure remains unresolved.
            latest=end-runtime
            assert latest>=start
            count=(latest-start)//(int(head)*60)+1
            last=start+(count-1)*int(head)*60
            # GTFS end_time is exclusive; +1s includes the last modeled start.
            exclusive=last+1
            trip_id=rid+"-"+day
            trips.append(dict(route_id=rid,service_id=day,trip_id=trip_id,shape_id=shape_id,direction_id=0,trip_headsign=itinerary))
            prev=-1
            for i,e in enumerate(events,1):
                t=elapsed(rid,e["part"],e["local"],day)
                assert t>=prev
                if i==1:assert t==0
                if i==len(events):assert t==runtime
                prev=t
                times.append(dict(trip_id=trip_id,arrival_time=clock(start+t),departure_time=clock(start+t),stop_id=e["id"],stop_sequence=i,pickup_type=0 if e["boarding"] else 1,drop_off_type=0 if e["boarding"] else 1,shape_dist_traveled=fmt(e["along"]),timepoint=0))
            freq.append(dict(trip_id=trip_id,start_time=clock(start),end_time=clock(exclusive),headway_secs=int(head)*60,exact_times=0))
            pattern.append(dict(route=rid,service_id=day,window_start=clock(start),window_end=clock(end),frequency_end_exclusive=clock(exclusive),last_modeled_start=clock(last),last_modeled_finish=clock(last+runtime),roundtrip_seconds=runtime,headway_min=head,estimated_departures=count,intermediate_candidates=sum(e["boarding"] for e in events),runtime_confidence=p["runtime_confidence"],window_policy="complete_circuit_within_published_hours",status="editor_only"))
    assert len(routes)==26 and len(trips)==48 and len(freq)==48 and len(stops)==92
    assert {t["route_id"] for t in trips if t["service_id"]=="mon_sat"}==set(legs)
    assert {t["route_id"] for t in trips if t["service_id"]=="sun_holiday"}==set(legs)-{"R7","R12","R14","R25"}
    assert all(t["pickup_type"]==t["drop_off_type"]==1 for t in times if t["stop_id"].startswith("anchor-"))
    assert all(r["continuous_pickup"]==r["continuous_drop_off"]==1 for r in routes)
    files={"agency.txt":agency,"feed_info.txt":feed,"routes.txt":routes,"trips.txt":trips,"stops.txt":list(stops.values()),"shapes.txt":shapes,"stop_times.txt":times,"frequencies.txt":freq,"calendar.txt":calendar,"calendar_dates.txt":dates}
    for name,rows in files.items():writecsv(OUT/name,list(rows[0]),rows)
    with zipfile.ZipFile(OUT/"gtfs-tunja-editor-draft.zip","w",zipfile.ZIP_DEFLATED) as z:
        for name in files:z.write(OUT/name,name)
    for name,rows in [("pattern-review.csv",pattern),("stop-time-provenance.csv",reviews),("excluded-unknown-direction-associations.csv",excluded),("colombian-holidays.csv",holiday_rows)]:
        writecsv(OUT/name,list(rows[0]),rows)
    summary={"counts":{k:len(v) for k,v in files.items()},"provisional_boarding_candidates":40,"technical_no_boarding_anchors":52,"directional_candidate_associations":442,"excluded_unknown_direction_associations":len(excluded),"known_sunday_routes":22,"unknown_sunday_routes":["R7","R12","R14","R25"],"source_geometry_sha256":hashlib.sha256(geom_path.read_bytes()).hexdigest(),"calendar_start":dt(START),"calendar_end":dt(END),"holiday_dates":len(holiday_rows),"editor_only":True,"window_policy":"Estimated complete circuit within published hours; actual last departure unknown. Frequency is approximate.","limitations":"Not a passenger-ready GTFS. All boarding candidates and route patterns unverified for current operations; no blanket continuous pickup, technical anchors prohibit boarding. One circuit per departure is a working hypothesis; historical runtime proxies; four missing Sunday headways omitted, not asserted closed. No source geometry reconstruction or public release."}
    (OUT/"build-summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2));print(json.dumps(summary,ensure_ascii=False,indent=2))
if __name__=="__main__":main()
