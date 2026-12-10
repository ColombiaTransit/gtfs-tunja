"""Collect the public Tunja transport sources without assuming the app is current."""
import csv, json, hashlib, math, re, time
from pathlib import Path
from datetime import datetime, timezone
from collections import Counter
from urllib.request import Request, urlopen
from urllib.parse import urlencode, urljoin, urlsplit
from bs4 import BeautifulSoup
OUT=Path("tunja-research")
OUT.mkdir(exist_ok=True)
BASE="https://rutas-busetas-yopal-default-rtdb.firebaseio.com/features/tunja/rutas.json"
DATA="https://www.datos.gov.co/resource/gcrn-dac6.json"
META="https://www.datos.gov.co/api/views/gcrn-dac6.json"
SITES={
    "mi-ruta":"https://www.utmiruta.com/rutasyramalaesutmiruta",
    "hunza":"https://www.transporteshunza.com/rutasyramales",
    "tunja-en-bus":"https://www.tunjaenbus.com.co/",
    "tunja-en-bus-r22":"https://www.tunjaenbus.com.co/routes/r22"
}
SERVICE=("horarioLunVie","horarioSab","horarioDomFest","frecuenciaLunVie","frecuenciaSab","frecuenciaDomFest")
sources=[]
def save(name,obj):
    (OUT/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding="utf-8")
def fetch(url,name,max_bytes=30_000_000):
    try:
        req=Request(url,headers={"User-Agent":"ColombiaTransit-TunjaResearch/1.0","Accept":"*/*"})
        with urlopen(req,timeout=50) as r:
            raw=r.read(max_bytes+1)
            if len(raw)>max_bytes:raise ValueError("size limit")
            final=r.geturl()
            row={"url":url,"final_url":final,"status":"received","file":name,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"content_type":r.headers.get("Content-Type"),"last_modified":r.headers.get("Last-Modified")}
        (OUT/name).write_bytes(raw);sources.append(row);return raw
    except Exception as e:
        sources.append({"url":url,"status":"failed","error":type(e).__name__,"detail":str(e)[:250]});return None
def records(v):
    if isinstance(v,dict) and any(k in v for k in ("nameRoute","numRuta","salida","llegada")):return [("root",v)]
    entries=v.items() if isinstance(v,dict) else enumerate(v) if isinstance(v,list) else []
    return [(str(k),r) for k,r in entries if isinstance(r,dict) and any(f in r for f in ("nameRoute","numRuta","salida","llegada"))]
def xy(v):
    if isinstance(v,dict):
        v=[v.get("lon",v.get("lng",v.get("longitude"))),v.get("lat",v.get("latitude"))]
    if not isinstance(v,(list,tuple)) or len(v) not in (2,3):return None
    if not all(isinstance(n,(float,int)) and not isinstance(n,bool) and math.isfinite(n) for n in v[:2]):return None
    a,b=v[:2]
    # Broad screening bbox, not municipal limits.
    if -73.8<=a<=-72.9 and 5.1<=b<=6:return (a,b)
    if -73.8<=b<=-72.9 and 5.1<=a<=6:return (b,a)
    return None
def dist(p,q):
    a,b=map(math.radians,p);c,d=map(math.radians,q)
    h=math.sin((d-b)/2)**2+math.cos(b)*math.cos(d)*math.sin((c-a)/2)**2
    return 6371000*2*math.asin(math.sqrt(min(1,h)))
def geometry(v):
    items=v if isinstance(v,list) else [x for _,x in sorted(v.items(),key=lambda z:int(z[0]))] if isinstance(v,dict) and all(k.isdigit() for k in v) else []
    pp=[xy(x) for x in items]
    valid=[p for p in pp if p is not None]
    segments=[dist(p,q) for p,q in zip(pp,pp[1:]) if p and q]
    return {"items":len(items),"points":len(valid),"invalid_or_nested":len(items)-len(valid),"start":valid[0] if valid else None,"end":valid[-1] if valid else None,"length_km":round(sum(segments)/1000,3) if len(valid)>1 else None,"max_adjacent_segment_m":round(max(segments),2) if segments else None,"closure_m":round(dist(valid[0],valid[-1]),2) if len(valid)>1 else None,"value_type":type(v).__name__}
def firebase():
    raw=fetch(BASE,"firebase-routes.raw.json")
    if raw is None:return []
    try:rr=records(json.loads(raw))
    except (ValueError,TypeError):return []
    result=[]
    for key,r in rr:
        a,b=geometry(r.get("salida")),geometry(r.get("llegada"))
        join=lambda p,q:round(dist(p,q),2) if p is not None and q is not None else None
        result.append({"source_key":key,"nameRoute":r.get("nameRoute"),"numRuta":r.get("numRuta"),"enabled":r.get("enabled"),
                       "service":{k:r.get(k) for k in SERVICE},"geometry":{"salida":a,"llegada":b},
                       "salida_end_to_llegada_start_m":join(a["end"],b["start"]),
                       "llegada_end_to_salida_start_m":join(b["end"],a["start"]),
                       "fields":sorted(r),"possible_stop_fields":[k for k in r if re.search(r"parader|stop|halte",k,re.I)],
                       "velocity":r.get("velocity")})
    save("firebase-inventory.json",result)
    with (OUT/"firebase-inventory.csv").open("w",encoding="utf-8",newline="") as f:
        w=csv.writer(f);w.writerow(["source_key","nameRoute","numRuta","enabled",*SERVICE,"salida_points","salida_km","llegada_points","llegada_km","salida_end_to_llegada_start_m","llegada_end_to_salida_start_m"])
        for r in result:
            w.writerow([r["source_key"],r["nameRoute"],json.dumps(r["numRuta"],ensure_ascii=False),r["enabled"],*[r["service"][k] for k in SERVICE],r["geometry"]["salida"]["points"],r["geometry"]["salida"]["length_km"],r["geometry"]["llegada"]["points"],r["geometry"]["llegada"]["length_km"],r["salida_end_to_llegada_start_m"],r["llegada_end_to_salida_start_m"]])
    return result
def municipal():
    raw=fetch(META,"municipal-metadata.json",5_000_000)
    metadata={}
    if raw:
        try:
            d=json.loads(raw)
            metadata={k:d.get(k) for k in ("name","description","createdAt","rowsUpdatedAt","viewLastModified","publicationDate","attribution","license","metadata")}
            metadata["columns"]=[{k:c.get(k) for k in ("name","fieldName","dataTypeName","description")} for c in d.get("columns",[])]
        except (ValueError,TypeError,AttributeError):metadata={"parse_error":True}
    rows=[];complete=False
    for offset in range(0,20000,1000):
        raw=fetch(DATA+"?"+urlencode({"$limit":1000,"$offset":offset,"$order":":id"}),f"municipal-page-{offset:05d}.json")
        if raw is None:break
        try:batch=json.loads(raw)
        except ValueError:break
        if not isinstance(batch,list) or not all(isinstance(r,dict) for r in batch):break
        rows.extend(batch)
        if len(batch)<1000:complete=True;break
    save("municipal-rows.json",rows)
    fields=sorted({k for r in rows for k in r})
    if fields:
        with (OUT/"municipal-rows.csv").open("w",encoding="utf-8",newline="") as f:
            w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
            w.writerows({k:json.dumps(v,ensure_ascii=False) if isinstance(v,(dict,list)) else v for k,v in r.items()} for r in rows)
    return {"metadata":metadata,"rows":len(rows),"fields":fields,"complete":complete}
def site(name,url):
    raw=fetch(url,name+".html",10_000_000)
    if raw is None:return {"site":name,"status":"failed"}
    soup=BeautifulSoup(raw,"html.parser")
    route_links=[];other=[]
    for a in soup.select("a[href]"):
        target=urljoin(url,a["href"])
        if urlsplit(target).scheme not in ("http","https"):continue
        row={"url":target,"label":a.get_text(" ",strip=True)[:300]}
        if re.search(r"/routes/r[0-9]+[a-z]*(?:/|$)",urlsplit(target).path,re.I):route_links.append(row)
        elif re.search(r"ruta|ramal|decreto|horario|frecuencia|\.pdf|\.kml|\.kmz|\.geojson",target+" "+row["label"],re.I):other.append(row)
    data={"site":name,"title":soup.title.get_text(" ",strip=True) if soup.title else "","route_links":route_links,"other_relevant_links":other,"script_urls":[urljoin(url,s["src"]) for s in soup.select("script[src]")],"text":soup.get_text("\n",strip=True)}
    save(name+"-inventory.json",data)
    return {k:v for k,v in data.items() if k!="text"}
def main():
    rr=firebase()
    muni=municipal()
    sites=[site(k,v) for k,v in SITES.items()]
    # Only follow publicly listed same-site route pages. Never invent API endpoints.
    links=sorted({r["url"] for s in sites for r in s.get("route_links",[]) if urlsplit(r["url"]).hostname in ("tunjaenbus.com.co","www.tunjaenbus.com.co")})
    pages=[]
    for i,url in enumerate(links[:60]):
        pages.append(site(f"route-page-{i:02d}",url))
    report={"retrieved_at":datetime.now(timezone.utc).isoformat(),"firebase":{"records":len(rr),"enabled_values":dict(Counter(str(r["enabled"]) for r in rr)),"labels":[r["nameRoute"] for r in rr],"service_values":{k:dict(Counter(json.dumps(r["service"][k],ensure_ascii=False,sort_keys=True) for r in rr)) for k in SERVICE},"geometry_points":sum(r["geometry"][d]["points"] for r in rr for d in ("salida","llegada"))},"municipal":muni,"websites":sites,"route_page_count":len(pages),"limitations":"Older records may precede the April 2026 network change; no route equivalence or stop assignment inferred. Empty/failed downloads are not proof of no service. Raw snapshots kept as temporary artifacts; current operating status and reuse rights not verified."}
    save("source-log.json",sources);save("summary.json",report)
    print(json.dumps({**report,"websites":[{"site":s["site"],"route_links":len(s.get("route_links",[])),"title":s.get("title")} for s in sites]},ensure_ascii=False,indent=2))
    if not rr and not muni["rows"] and all(s.get("status")=="failed" for s in sites):raise RuntimeError("No accessible transport source")
if __name__=="__main__":main()
