"""Inspect public operator My Maps KML exports, without assuming map labels are stops."""
import csv,json,re,io,zipfile,hashlib
from pathlib import Path
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse,parse_qs,urlencode
from urllib.request import Request,urlopen
import xml.etree.ElementTree as ET
from bs4 import BeautifulSoup
OUT=Path("operator-map-review")
OUT.mkdir(exist_ok=True)
def inventory():
    rows=[]
    for source in ("mi-ruta","hunza"):
        soup=BeautifulSoup(Path(f"tunja-research/{source}.html").read_bytes(),"html.parser")
        rid=None
        for e in soup.descendants:
            if isinstance(e,str) and re.fullmatch(r"R\d+",e.strip()):rid=e.strip()
            if getattr(e,"name",None)!="a":continue
            u=urlparse(e.get("href",""))
            if u.hostname!="www.google.com" or not u.path.startswith("/maps/d/"):continue
            mid=parse_qs(u.query).get("mid",[""])[0]
            if not rid or not re.fullmatch(r"[A-Za-z0-9_-]+",mid):raise ValueError("Unassociated map link")
            rows.append({"source":source,"route":rid,"map_id":mid,"published_url":e["href"]})
        subset=[r for r in rows if r["source"]==source]
        if len(subset)!=26 or {r["route"] for r in subset}!={f"R{i}" for i in range(1,27)}:raise ValueError("Unexpected map inventory")
    return rows
def parse_kml(raw):
    if raw.startswith(b"PK"):
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            names=[n for n in z.namelist() if n.lower().endswith(".kml")]
            if len(names)!=1 or z.getinfo(names[0]).file_size>20_000_000:raise ValueError("Unexpected KMZ contents")
            raw=z.read(names[0])
    root=ET.fromstring(raw)
    if root.tag.split("}")[-1]!="kml":raise ValueError("Not KML")
    features=[]
    for pm in root.findall(".//{*}Placemark"):
        name=pm.findtext("{*}name","")
        for typ in ("LineString","Point","Polygon"):
            for g in pm.findall(".//{*}"+typ):
                coords=g.findtext(".//{*}coordinates","")
                points=[]
                for p in coords.split():
                    try:
                        x,y=map(float,p.split(",")[:2])
                        if not (-180<=x<=180 and -90<=y<=90):raise ValueError()
                        points.append([x,y])
                    except ValueError:continue
                if points:features.append({"kind":typ,"name":name,"coordinates":points})
    return features
def retrieve(row):
    url="https://www.google.com/maps/d/kml?"+urlencode({"mid":row["map_id"],"forcekml":1})
    result={**row,"export_url":url}
    try:
        req=Request(url,headers={"User-Agent":"ColombiaTransit-TunjaResearch/1.0"})
        with urlopen(req,timeout=35) as f:
            raw=f.read(20_000_001)
            if len(raw)>20_000_000:raise ValueError("Size limit")
        features=parse_kml(raw)
        stem=f'{row["source"]}-{row["route"]}'
        (OUT/(stem+".kml-or-kmz")).write_bytes(raw)
        (OUT/(stem+".json")).write_text(json.dumps(features,ensure_ascii=False),encoding="utf-8")
        result.update(status="received",sha256=hashlib.sha256(raw).hexdigest(),geometry_counts=dict(Counter(f["kind"] for f in features)),line_vertices=sum(len(f["coordinates"]) for f in features if f["kind"]=="LineString"),point_names=[f["name"] for f in features if f["kind"]=="Point"])
    except Exception as e:result.update(status="failed",error=str(e)[:200])
    return result
def main():
    rows=inventory()
    with (OUT/"map-inventory.csv").open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    with ThreadPoolExecutor(max_workers=4) as pool:result=list(pool.map(retrieve,rows))
    report={"maps":result,"received":sum(r["status"]=="received" for r in result),"lines":sum(r.get("geometry_counts",{}).get("LineString",0) for r in result),"points":sum(r.get("geometry_counts",{}).get("Point",0) for r in result),"limitations":"A point placemark is not automatically a passenger stop. Map exports and source rights must be inspected. No private maps or authentication attempted."}
    (OUT/"summary.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=="__main__":main()
