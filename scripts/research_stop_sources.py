"""Find original public UPTC stop inventory annexes and inspect downloadable PDFs."""
import json,re,hashlib
from pathlib import Path
from urllib.parse import urljoin,urlsplit,urlencode
from urllib.request import Request,urlopen
import fitz
OUT=Path("stop-source-review");OUT.mkdir(exist_ok=True)
HOST="https://repositorio.uptc.edu.co"
API=HOST+"/server/api"
PDFS={
 "inventory-2024":[HOST+"/bitstreams/bf8d7b33-191c-46cf-af9f-fcaac9ab62a1/download",API+"/core/bitstreams/bf8d7b33-191c-46cf-af9f-fcaac9ab62a1/content"],
 "avenida-norte-2021":[API+"/core/bitstreams/2a13fcce-0a11-4810-beef-760eede042d7/content"],
 "satisfaction-2024":[HOST+"/bitstreams/01ab701b-3aa4-4df9-89ac-e812ce822576/download",API+"/core/bitstreams/01ab701b-3aa4-4df9-89ac-e812ce822576/content"],
 "municipal-2019":["https://alcaldiatunja.micolombiadigital.gov.co/sites/alcaldiatunja/content/files/000692/34556_2019_22nov_informe_gestion_2016_2019_tunja_en_equipo.pdf"]
}
LOG=[]
def save(name,v):(OUT/name).write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding="utf-8")
def fetch(url,limit=80_000_000):
    try:
        req=Request(url,headers={"User-Agent":"Mozilla/5.0 (compatible; ColombiaTransitResearch/1.0)","Accept":"*/*"})
        with urlopen(req,timeout=45) as r:
            raw=r.read(limit+1);final=r.geturl();typ=r.headers.get("Content-Type","")
        if len(raw)>limit:raise ValueError("size limit")
        LOG.append({"url":url,"final_url":final,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"content_type":typ,"status":"received"})
        return raw
    except Exception as e:
        LOG.append({"url":url,"status":"failed","error":str(e)[:200]});return None
def api(url):
    if urlsplit(url).hostname!=urlsplit(HOST).hostname:raise ValueError("unexpected API host")
    raw=fetch(url,5_000_000)
    if raw is None:return {}
    try:return json.loads(raw)
    except ValueError:return {}
def href(d,key):
    return d.get("_links",{}).get(key,{}).get("href","").split("{")[0]
def pages(url,key):
    entries=[];seen=set()
    while url and url not in seen and len(seen)<20:
        seen.add(url);d=api(url)
        entries.extend(d.get("_embedded",{}).get(key,[]))
        url=href(d,"next")
    return entries
def repository():
    d=api(API+"/pid/find?"+urlencode({"id":"001/17659"}))
    save("repository-item.json",d)
    bundles=pages(href(d,"bundles"),"bundles") if href(d,"bundles") else []
    result=[]
    for b in bundles:
        if b.get("name")!="ORIGINAL":continue
        for bit in pages(href(b,"bitstreams"),"bitstreams"):
            row={"name":bit.get("name"),"uuid":bit.get("uuid"),"size":bit.get("sizeBytes"),"content_url":href(bit,"content")}
            name=row["name"] or ""
            if re.search(r"\.(kmz|kml|zip|rar|dwg|shp|xlsx|xls|csv|geojson|gpkg)$",name,re.I) and row["content_url"] and urlsplit(row["content_url"]).hostname==urlsplit(HOST).hostname:
                raw=fetch(row["content_url"])
                if raw:
                    safe=re.sub(r"[^a-zA-Z0-9._-]","_",name)
                    (OUT/("annex-"+str(row["uuid"])+"-"+safe)).write_bytes(raw)
                    row["downloaded"]=True
            result.append(row)
    save("repository-original-bitstreams.json",result)
    return {"item_resolved":bool(d.get("uuid")),"bundles":[b.get("name") for b in bundles],"original":result}
def inspect(name,urls):
    raw=None
    for url in urls:
        value=fetch(url)
        if value and value.startswith(b"%PDF-"):
            raw=value;break
    if raw is None:return {"name":name,"status":"no_pdf"}
    doc=fitz.open(stream=raw,filetype="pdf")
    (OUT/(name+".pdf")).write_bytes(raw)
    hits=[];links=[];attachments=[];rendered=[]
    for i,p in enumerate(doc):
        s=p.get_text()
        if re.search(r"parader|KMZ|georreferen",s,re.I):
            hits.append({"pdf_page":i+1,"text":s})
        for l in p.get_links():
            if l.get("uri"):links.append({"page":i+1,"uri":l["uri"]})
        # Select by actual figure text, not assumed offset between print and PDF page.
        patterns={"inventory-2024":r"Figura\s+(15|16|17|18)\s*\.",
                  "avenida-norte-2021":r"Figura\s+(12|13|14)\s*\.",
                  "satisfaction-2024":r"Figura\s+(9|14|18|22)\s*\.",
                  "municipal-2019":r"ubicación de los paraderos|Paradero Club del Comercio"}
        if re.search(patterns[name],s,re.I) and len(rendered)<20:
            filename=f"{name}-p{i+1:03}.png"
            p.get_pixmap(matrix=fitz.Matrix(2.5,2.5),alpha=False).save(OUT/filename)
            rendered.append(filename)
    for n in doc.embfile_names():
        v=doc.embfile_get(n)
        safe=re.sub(r"[^a-zA-Z0-9._-]","_",n)
        (OUT/(name+"-embedded-"+safe)).write_bytes(v)
        attachments.append({"name":n,"bytes":len(v)})
    save(name+"-relevant-pages.json",hits);save(name+"-links.json",links)
    return {"name":name,"status":"received","pages":len(doc),"relevant_pages":len(hits),"rendered":rendered,"attachments":attachments,"annex_links":[l for l in links if re.search(r"kmz|kml|anexo|drive.google|onedrive|sharepoint|\.zip|\.xlsx|\.dwg",l["uri"],re.I)]}
def main():
    report={"repository":repository(),"pdfs":[inspect(n,v) for n,v in PDFS.items()]}
    save("download-log.json",LOG);save("summary.json",report)
    print(json.dumps(report,ensure_ascii=False,indent=2))
    print(json.dumps(LOG,ensure_ascii=False,indent=2))
if __name__=="__main__":main()
