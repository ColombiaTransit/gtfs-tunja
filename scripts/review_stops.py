"""Consolidate source stop records and screen against the frozen 2026 working shapes.

All output is editor research, not a confirmed passenger stop inventory.
"""
import csv,json,math,hashlib
from pathlib import Path
from collections import Counter,defaultdict
from shapely.geometry import Point,LineString
from shapely.ops import transform,nearest_points
from shapely.strtree import STRtree
from osm_helpers import PROJ,INV,vector
OUT=Path("stop-review");OUT.mkdir(exist_ok=True)
def read(p):
    with open(p,encoding="utf-8") as f:return list(csv.DictReader(f))
def write(p,rows):
    keys=list(dict.fromkeys(k for r in rows for k in r))
    if not keys:return
    with (OUT/p).open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=keys);w.writeheader();w.writerows(rows)
def point(lon,lat):return transform(PROJ,Point(float(lon),float(lat)))
def xy(p):
    a,b=INV(p.x,p.y);return {"latitude":round(b,7),"longitude":round(a,7)}
def direction(g,s):
    v=vector(g,s,10)
    if not v:return ""
    return ("SN" if v[1]>0 else "NS") if abs(v[1])>=abs(v[0]) else ("WE" if v[0]>0 else "EW")
def main():
    raw=Path("osm-review/osm.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest()=="0cf3a1b812554971f43c48cede957121c1d4e185e54c4c35603cd5543822744b"
    elements=json.loads(raw)["elements"];ways={};named=defaultdict(list)
    for e in elements:
        if e["type"]!="way":continue
        pp=[(p["lon"],p["lat"]) for p in e.get("geometry",[]) if p and "lon" in p]
        if len(pp)<2:continue
        g=transform(PROJ,LineString(pp));t=e.get("tags",{})
        if g.length<1:continue
        ways[e["id"]]=(g,t)
        if t.get("name"):named[t["name"]].append((e["id"],g,t))
    fs=json.loads(Path("targeted-review/corrected-route-parts.geojson").read_text())["features"]
    assert len(fs)==52
    legs=[(f["properties"]["route"],f["properties"]["part"],transform(PROJ,LineString(f["geometry"]["coordinates"]))) for f in fs]
    candidates={};links=[];source_records=[];locators=[]
    def add(id,name,dir,p=None,method="unlocated",confidence="unresolved",notes="",way="",ref=""):
        row={"candidate_id":id,"name":name,"direction":dir,"latitude":"","longitude":"","method":method,"confidence":confidence,"osm_way":way,"location_reference":ref,"notes":notes,"gtfs_status":"editor_review_only"}
        if p is not None:row.update(xy(p))
        candidates[id]=row;return id
    def link(source,id,relation="same_stop_candidate"):
        links.append({"source_id":source,"candidate_id":id,"relationship":relation})
    def source(id,name,source_name,page,dir="",location=""):
        source_records.append({"source_id":id,"name":name,"source":source_name,"page":page,"direction":dir,"location":location})
    def dnorm(d):return d.replace("-","").strip()
    def inter(road,cross):
        matches=[]
        for i,g,t in named[road]:
            for j,h,u in named[cross]:
                if g.distance(h)>8:continue
                p,q=nearest_points(g,h)
                if p.distance(q)>8:continue
                matches.append((i,g,t,p))
        return matches
    def at_intersection(id,name,road,cross,dir="",offset=0,ref="",note=""):
        a=inter(road,cross)
        if not a:return add(id,name,dir,notes="No mapped intersection; "+note,ref=ref)
        # Multiple parallel approaches are acceptable as an area only, not a unique curb.
        if dir:
            b=[r for r in a if direction(r[1],r[1].project(r[3]))==dir or r[2].get("oneway") not in ("yes","1","-1")]
            if b:a=b
            else:return add(id,name,dir,notes="Direction does not agree with mapped roads; "+note,ref=ref)
        if max(x[3].distance(y[3]) for x in a for y in a)>80:
            return add(id,name,dir,notes="Multiple intersection areas; "+note,ref=ref)
        i,g,t,p=min(a,key=lambda r:r[0])
        if offset:
            s=g.project(p);v=vector(g,s,10)
            # offset is geographic north (+) / south (-), not along digitized geometry.
            if not v or abs(v[1])<.3:return add(id,name,dir,notes="Offset cannot be determined; "+note,ref=ref)
            q=s+offset*(1 if v[1]>0 else -1)
            if not 0<=q<=g.length:return add(id,name,dir,notes="Offset crosses OSM way boundary; "+note,ref=ref)
            p=g.interpolate(q)
        return add(id,name,dir,p,"plan_offset_road_axis" if offset else "intersection_area_road_axis","plan_supported_estimate" if offset else "area_estimate",note,way=i,ref=ref)
    def landmark(id,name,dir,lon,lat,road,ref,notes="",limit=200):
        p=point(lon,lat);opts=[]
        for i,g,t in named[road]:
            if t.get("highway") not in ("primary","secondary","tertiary","residential","unclassified"):continue
            s=g.project(p);q=g.interpolate(s)
            if dir and direction(g,s)!=dir:continue
            if t.get("oneway")=="-1":continue
            opts.append((p.distance(q),i,q))
        if not opts or min(x[0] for x in opts)>limit:return add(id,name,dir,notes="Landmark projection unavailable; "+notes,ref=ref)
        d,i,q=min(opts,key=lambda x:x[0])
        locators.append({"candidate_id":id,"landmark_lat":lat,"landmark_lon":lon,"distance_landmark_to_axis_m":round(d,2),"reference":ref})
        return add(id,name,dir,q,"landmark_to_road_axis","area_estimate",notes+"; building/landmark reference, not measured curb",way=i,ref=ref)
    # 25 source markers from the 2021 maps, retain direction-specific IDs.
    for r in read("research/avenida-norte-2021-map-candidates.csv"):
        id=r["candidate_id"];d=r["direction"]
        source(id,r["name"],"UPTC 2022 field study 2021",32,d)
        add(id,r["name"],d,point(r["longitude_road_axis_estimate"],r["latitude_road_axis_estimate"]),"2021_map_road_axis",r["status"],"Historical map estimate; not a measured boarding position",r["osm_way"],"Rodriguez Galindo 2022 p32")
        link(id,id)
    # Detailed plans: only the plan with a bridge reference has a local measured offset.
    # UPTC sign approx 23m north of the bridge; retain separate map coordinates in source CSV.
    bridge=ways[82157649][0];g,t=ways[913652786];q,b=nearest_points(g,bridge)
    s=g.project(q);ns="avn21-ns-11"
    if s>=23 and direction(g,s)=="NS":
        p=g.interpolate(s-23)
        old=candidates[ns];oldp=point(old["longitude"],old["latitude"])
        locators.append({"candidate_id":ns,"landmark_lat":xy(q)["latitude"],"landmark_lon":xy(q)["longitude"],"distance_landmark_to_axis_m":round(q.distance(b),2),"reference":"OSM footbridge 82157649; 2024 fig9 SR-40 about 23m north of bridge","old_estimate_shift_m":round(p.distance(oldp),2)})
        old.update(xy(p));old.update(method="2024_plan_bridge_offset_road_axis",confidence="plan_supported_estimate",osm_way=913652786,notes="Approx 23m north of bridge on southbound carriageway; sign/waiting area not surveyed GPS",location_reference="Gomez/Sierra 2024 p29 fig9")
    # Keep La Sexta map estimate: 2024 plan has no globally referenced dimension.
    candidates["avn21-ns-12"]["notes"]+="; 2024 fig14 confirms 19.2m bay, direction NS; no fixed geographic measurement"
    # GPS directly transcribed from 2024 field sheet.
    add("las-nieves-sn","Las Nieves","SN",point(-73.360173,5.538327),"field_gps_2024","field_gps_historical","2024-06-26; verify 2026 operation",ref="Gomez Palacios 2024 p27 fig16")
    # 2024 downtown implemented designs. Position offsets approximated from crossing edge, not its center.
    at_intersection("centro-cr12-c19","Santo Tomás / Carrera 12 Calle 19","Carrera 12","Calle 19","SN",-20,"Gomez Palacios 2024 p38 fig25 area1; Gomez/Sierra p40-43","20m bus marking, 10m south of crossing; approximate midpoint from intersection center")
    at_intersection("centro-cr12-c20","Carrera 12 Calle 20","Carrera 12","Calle 20","SN",40,"Gomez Palacios 2024 p38 fig25 area2","20m marking, 30m north of crossing; approximate midpoint")
    at_intersection("centro-cr11-c19","Carrera 11 Calle 19","Carrera 11","Calle 19","NS",15.25,"Gomez Palacios 2024 p38 fig25 area4","30.5m marked bus zone north of crossing; taxi zone area3 excluded")
    # Rosario is a known block, not a survey coordinate.
    a=inter("Carrera 9","Calle 18");b=inter("Carrera 9","Calle 19")
    if a and b and a[0][3].distance(b[0][3])<180:
        i,g,t=ways[128653784][0],None,None # fixed way verified against the two intersections below
        line=ways[128653784][0]
        if line.distance(a[0][3])<3 and line.distance(b[0][3])<3:
            add("centro-rosario","Colegio del Rosario","NS",line.interpolate((line.project(a[0][3])+line.project(b[0][3]))/2),"block_midpoint_road_axis","area_estimate","2024 p44,47: north-south block Carrera 9 between calles 18 and 19; exact SR-40 position not determined",128653784,"Gomez/Sierra 2024 fig30")
    if "centro-rosario" not in candidates:add("centro-rosario","Colegio del Rosario","NS",notes="Block midpoint not resolved")
    at_intersection("centro-cr8-c19","Carrera 8 Calle 19","Carrera 8","Calle 19","SN",0,"Gomez/Sierra 2024 p24","Direction inferred from OSM one-way, not stated by source; intersection area only")
    # Landmark coordinates are from OSM-derived references; no arbitrary curb offsets.
    for id,n,d,lon,lat,road,ref in [
        ("viva-sn","C.C. Viva","SN",-73.34629,5.557,"Avenida Universitaria","https://mapcarta.com/W615094767"),
        ("viva-ns","C.C. Viva","NS",-73.34629,5.557,"Avenida Universitaria","https://mapcarta.com/W615094767"),
        ("clinica-ns","Clínica Cancerológica","NS",-73.34628,5.55246,"Avenida Universitaria","https://mapcarta.com/W495770918"),
        ("unicentro-ns","C.C. Unicentro","NS",-73.34947,5.54588,"Avenida Universitaria","https://mapcarta.com/es/W46916946"),
        ("lumol","Lumol","NS",-73.36383,5.53053,"Carrera 11","https://mapcarta.com/es/N4549513793")]:
        landmark(id,n,d,lon,lat,road,ref,"2024 observed stop; verify sign position; direction Lumol inferred from OSM only" if id=="lumol" else "2024 observed stop")
    # Other explicit 2024 records: keep location unresolved rather than assume a nearby route is the stop.
    for id,n,d in [("hugolino","Hugolino",""),("centronorte-sn","C.C. Centro Norte","SN"),("santaines-ns","Puente Santa Inés","NS"),("las-nieves-ns","Las Nieves","NS"),("pinzon-sn","Parque Pinzón","SN"),("pinzon-ns","Parque Pinzón","NS")]:
        add(id,n,d,notes="2024 named observation; exact road/boarding position requires separate confirmation")
    # Historic explicit street references not uniquely tied to the 25 direction-specific map markers.
    for id,n,cross in [("avn-manantial","Barrio Manantial","Calle 78"),("avn-palosverdes","Barrio Palos Verdes","Calle 73"),("avn-lagranja","Barrio La Granja","Calle 54"),("avn-c48","Avenida Norte Calle 47–48","Calle 48"),("avn-c63","Avenida Norte Calle 63","Calle 63")]:
        at_intersection(id,n,"Avenida Norte",cross,"",0,"2019 inventory / 2024 matrix","Reference intersection only; unspecified side, possible overlap with other named stops")
    # Source crosswalk preserves every source row. Multiple IDs mean possible same site, not merged opposite directions.
    maps19={1:["avn-manantial"],2:["avn-palosverdes"],3:["avn21-ns-03"],4:["avn21-sn-08"],5:["avn21-ns-07"],6:["avn-lagranja"],7:["avn21-sn-06"],8:["avn21-sn-07"],9:["avn21-ns-06"],10:["avn21-sn-09","avn21-ns-05"],11:["avn-palosverdes"],13:["avn21-ns-08"],14:["avn21-sn-05"],16:["avn21-sn-04"],17:["avn21-ns-10"],18:["avn21-ns-11"],19:["avn21-sn-02"],20:["avn21-sn-01"]}
    maps24={1:["avn21-sn-01","avn21-ns-13"],2:["avn21-sn-02","avn21-ns-11"],3:["avn21-sn-03","santaines-ns"],4:["avn21-sn-04"],5:["avn21-sn-05"],6:["avn21-sn-06"],7:["avn21-sn-07"],8:["avn21-sn-08","avn21-ns-06"],9:["avn21-sn-09","avn21-ns-05"],10:["avn21-sn-10","avn21-ns-03"],11:["avn21-sn-11","avn21-ns-02"],12:["avn21-sn-12","avn21-ns-01"],14:["avn21-sn-02","avn21-ns-11"],16:["avn-c48"],18:["avn-lagranja","avn21-sn-06"],19:["avn21-ns-07"],20:["avn21-sn-08","avn21-ns-06"],21:["avn-c63"],22:["avn21-sn-09","avn21-ns-05"],23:["las-nieves-sn"]}
    sat=["hugolino","viva-sn","viva-ns","clinica-ns","unicentro-ns","centronorte-sn","avn21-sn-03","santaines-ns","avn21-sn-02","avn21-ns-11","avn21-ns-12","las-nieves-sn","las-nieves-ns","pinzon-sn","pinzon-ns","centro-rosario","centro-cr8-c19","centro-cr12-c19","lumol"]
    for typ,path,mp in [("municipal2019","research/municipal-2019-stop-inventory.csv",maps19),("uptc2024","research/uptc-2024-stop-inventory.csv",maps24),("satisfaction2024","research/uptc-2024-satisfaction-stop-inventory.csv",{i+1:[x] for i,x in enumerate(sat)})]:
        for i,r in enumerate(read(path),1):
            sid=typ+"-"+r["source_id"];d=dnorm(r.get("direction",r.get("direction_hint","")));n=r["name"]
            source(sid,n,typ,r.get("page",r.get("source_page","")),d,r.get("location_description",r.get("corridor","")))
            if i in mp:
                for id in mp[i]:link(sid,id,"probable_same_site_review" if len(mp[i])==1 else "possible_site_direction_unresolved")
            else:
                id=typ+"-"+str(i).zfill(2);add(id,n,d,notes="Unlocated source record; do not infer position");link(sid,id,"unlocated_record")
    for i,id in [(1,"centro-cr12-c19"),(2,"centro-cr12-c20"),(4,"centro-cr11-c19"),(5,"viva-ns")]:
        sid="plan24-"+str(i);source(sid,candidates[id]["name"],"Gomez Palacios 2024",38 if i!=5 else 41);link(sid,id,"plan_site_review")
    # Resolve additional documented sites using direction-specific road references.
    # These are AREA estimates, never assumed mirrored boarding positions.
    for id,n,d,lon,lat,road,ref,note,limit in [
        ("santaines-ns","Puente Santa Inés","NS",-73.352152,5.551678,"Avenida Norte","Gomez/Sierra 2024 table2; 2021 SN map; OSM bridge area","Separate 2024 north-south observation; projected near bridge, exact stop may have moved",40),
        ("las-nieves-ns","Las Nieves","NS",-73.360173,5.538327,"Avenida Maldonado","Gomez/Sierra 2024 table2; Gomez Palacios 2024 fig16 SN survey","Separate north-south observation near Calle 26; source SN GPS is only a locality reference",40),
        ("municipal2019-12","Frente a Bavaria","NS",-73.347941,5.561765,"Avenida Norte","2019 p34 Frente a Bavaria NS; 2021 map Bavaria SN","Opposite carriageway area estimate; no exact location established",40),
        ("centronorte-sn","C.C. Centro Norte","SN",-73.350601,5.5563606,"Avenida Norte","Gomez/Sierra 2024 table2; OSM node 3418137088","Distinct SN stop observation; OSM node is only a locality reference, not merged",40)]:
        landmark(id,n,d,lon,lat,road,ref,note,limit)
    # Calle 49-50 is a named stop in the 2024 matrix, but no side is recorded.
    aa=inter("Avenida Norte","Calle 49");bb=inter("Avenida Norte","Calle 50")
    if aa and bb:
        for i,g,t,p in aa:
            same=[q for j,h,u,q in bb if i==j and 30<=p.distance(q)<=250]
            if same:
                mid=g.interpolate((g.project(p)+g.project(same[0]))/2)
                add("uptc2024-17","Av Norte Calle 49-50","",mid,"block_midpoint_road_axis","area_estimate","2024 matrix, direction unknown; chosen mapped carriageway is a reference only",i,"Gomez Palacios 2024 p28 fig17")
                break
    assert len(source_records)==98
    # OSM platforms kept separate; stations and regional stops are not city boarding points.
    for r in read("osm-review/osm_stops.csv"):
        id="osm-"+r["osm_id"].replace("/","-")
        name=r["name"] or "Unnamed "+r["kind"]
        regional="villa de leyva" in name.lower()
        add(id,name,"",point(r["lon"],r["lat"]),"osm_element","regional_excluded" if regional else "station_not_platform" if r["kind"]=="station" else "osm_urban_service_unverified",r["kind"],ref="https://www.openstreetmap.org/"+r["osm_id"])
        source(id,name,"OpenStreetMap snapshot","");link(id,id)
    # Preserve all operator markers, distinguish service landmarks from endpoints.
    marker_rows=[];anchors=[]
    for i,r in enumerate(read("osm-review/operator_markers.csv"),1):
        p=point(r["lon"],r["lat"]);rr=[x for x in legs if x[0]==r["route"]]
        nearest=min((p.distance(g),part) for _,part,g in rr)
        ends=min((p.distance(Point(q)),part,k) for _,part,g in rr for k,q in [("start",g.coords[0]),("end",g.coords[-1])])
        name=r["name"];role="dispatch" if "despacho" in name.lower() else "turnaround" if "retorno" in name.lower() else "landmark"
        marker_rows.append({"marker_id":"operator-"+str(i).zfill(2),**r,"role":role,"nearest_route_m":round(nearest[0],2),"nearest_endpoint_m":round(ends[0],2),"endpoint_part":ends[1],"endpoint_side":ends[2],"status":"endpoint_candidate" if role!="landmark" and ends[0]<=30 else "review_not_boarding_stop"})
    for rid in sorted({r for r,_,_ in legs},key=lambda r:int(r[1:])):
        rr=[(part,g) for r,part,g in legs if r==rid]
        # File order is preserved from the selected source. Two junctions per circular working itinerary.
        for j,(part,g) in enumerate(rr):
            p=Point(g.coords[0]);nextp=Point(rr[1-j][1].coords[-1])
            mm=[m for m in marker_rows if m["route"]==rid and m["role"]!="landmark" and point(m["lon"],m["lat"]).distance(p)<=30]
            near=min(mm,key=lambda m:point(m["lon"],m["lat"]).distance(p)) if mm else None
            anchors.append({"anchor_id":rid+"-"+str(j+1), "route":rid,"part":part,**xy(p),"join_m":round(p.distance(nextp),2),"operator_marker_id":near["marker_id"] if near else "","name":near["name"] if near else "Unverified route junction","marker_distance_m":round(point(near["lon"],near["lat"]).distance(p),2) if near else "","status":"operator_endpoint_reference_only" if near else "shape_anchor_only"})
    # Candidate-to-pattern association: all distinct nearby passes, direction/road-side screening.
    matches=[];rejects=[];coverage=Counter()
    for r in candidates.values():
        if not r["latitude"] or r["confidence"] in ("regional_excluded","station_not_platform"):continue
        p=point(r["longitude"],r["latitude"]);dir=r["direction"]
        for rid,part,g in legs:
            if p.distance(g)>30:continue
            # Find all nearby occurrences using local segment ranges; preserve loops.
            coords=list(g.coords);along=0;hits=[]
            for a,b in zip(coords,coords[1:]):
                seg=LineString([a,b])
                if seg.length>.001 and seg.distance(p)<=30:
                    hits.append((along+seg.project(p),seg.distance(p)))
                along+=seg.length
            clusters=[]
            for h in hits:
                if clusters and h[0]-clusters[-1][-1][0]<=75:clusters[-1].append(h)
                else:clusters.append([h])
            for cluster in clusters:
                s,d=min(cluster,key=lambda x:x[1]);q=g.interpolate(s);v=vector(g,s,10)
                if not v:continue
                observed=direction(g,s)
                cross=v[0]*(p.y-q.y)-v[1]*(p.x-q.x)
                side="axis_or_indeterminate" if abs(cross)<1 else "right" if cross<0 else "left"
                # Road-axis estimates do not establish curb side. Direct GPS/OSM points do.
                direct=r["method"] in ("field_gps_2024","osm_element")
                reason="direction_mismatch" if dir and observed!=dir else "left_side_direct_point" if direct and side=="left" else ""
                m={"candidate_id":r["candidate_id"],"route":rid,"part":part,"along_m":round(s,2),"distance_m":round(d,2),"travel_direction":observed,"side_hint":side,"status":"candidate_only" if dir else "direction_unknown_review"}
                if reason:rejects.append({**m,"reason":reason});continue
                matches.append(m);coverage[rid,part]+=1
    # Record possible duplicate sites by distance, no automatic merge across different or unknown directions.
    duplicates=[];located=[r for r in candidates.values() if r["latitude"]]
    for i,a in enumerate(located):
        p=point(a["longitude"],a["latitude"])
        for b in located[i+1:]:
            d=p.distance(point(b["longitude"],b["latitude"]))
            if d<=30:
                duplicates.append({"candidate_a":a["candidate_id"],"candidate_b":b["candidate_id"],"distance_m":round(d,2),"direction_relation":"opposite_keep_separate" if a["direction"] and b["direction"] and a["direction"]!=b["direction"] else "possible_duplicate_review","status":"not_auto_merged"})
    route_summary=[{"route":rid,"part":part,"candidate_associations":coverage[rid,part],"unique_candidates":len({m["candidate_id"] for m in matches if m["route"]==rid and m["part"]==part})} for rid,part,g in legs]
    write("source-records.csv",source_records);write("source-crosswalk.csv",links)
    write("stop-candidates.csv",list(candidates.values()));write("candidate-route-associations.csv",matches);write("rejected-associations.csv",rejects);write("possible-duplicates.csv",duplicates);write("operator-marker-review.csv",marker_rows);write("route-endpoint-anchors.csv",anchors);write("route-coverage.csv",route_summary);write("landmark-locators.csv",locators)
    features=[{"type":"Feature","geometry":{"type":"Point","coordinates":[r["longitude"],r["latitude"]]},"properties":r} for r in located]
    (OUT/"stop-candidates.geojson").write_text(json.dumps({"type":"FeatureCollection","features":features},ensure_ascii=False))
    result={"document_source_records":98,"osm_source_records":10,"candidate_records":len(candidates),"located_candidates":len(located),"unlocated_candidates":len(candidates)-len(located),"method_counts":dict(Counter(r["method"] for r in candidates.values())),"confidence_counts":dict(Counter(r["confidence"] for r in candidates.values())),"source_crosswalk_links":len(links),"possible_duplicate_pairs":len(duplicates),"operator_marker_records":len(marker_rows),"operator_endpoint_candidates":sum(r["status"]=="endpoint_candidate" for r in marker_rows),"shape_junctions":len(anchors),"junctions_with_operator_marker":sum(bool(r["operator_marker_id"]) for r in anchors),"candidate_associations":len(matches),"rejected_associations":len(rejects),"routes_with_candidates":len({r["route"] for r in matches}),"parts_with_candidates":len(coverage),"parts_without_candidates":[r for r in route_summary if not r["candidate_associations"]],"limitations":"No current service or curb verification. All research points and links editor-only, no stop_times or GTFS created. Unknown direction, nearby duplicates, regional and station records retained separately. No inferred continuous pickup."}
    (OUT/"summary.json").write_text(json.dumps(result,ensure_ascii=False,indent=2));print(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=="__main__":main()
