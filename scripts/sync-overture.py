import json, re, subprocess, tempfile
from pathlib import Path
from datetime import datetime, timezone

OUT = Path("public/data/stores.verified.json")
EDITORIAL = Path("data/editorial-salem.json")
BBOX = "-123.40,44.75,-122.70,45.10"
CITIES = {"salem","keizer","dallas","stayton","independence","monmouth","silverton"}
RULES = [
 ("Free","used",["free_clothing","clothing_bank"]),
 ("Consignment","used",["consignment","used_clothing","resale_clothing"]),
 ("Thrift","used",["thrift","charity_shop","secondhand_store","second_hand_store"]),
 ("Vintage","used",["vintage_clothing","vintage_store"]),
 ("Footwear","both",["shoe_store","footwear","sneaker_store","boot_store"]),
 ("Kids","both",["children_s_clothing","children_clothing","childrens_clothing","baby_clothing","maternity"]),
 ("Off-Price","new",["off_price_clothing","discount_clothing","clothing_outlet"]),
 ("Boutique","new",["clothing_boutique","women_s_clothing","womens_clothing","bridal","formal_wear"]),
 ("New Retail","new",["clothing","apparel","fashion_accessories","department_store","sportswear","lingerie"])]
def obj(v, default):
    if isinstance(v,str):
        try: return json.loads(v)
        except ValueError: return default
    return v if v is not None else default
def norm(v):
    return re.sub(r"[^a-z0-9]+","_",str(v).lower()).strip("_")
def classify(p,name):
    t=obj(p.get("taxonomy"),{})
    legacy=obj(p.get("categories"),{})
    values=[t.get("primary"),p.get("basic_category"),legacy.get("primary"),*(t.get("alternates") or []),*(t.get("hierarchy") or []),*(legacy.get("alternate") or [])]
    hay=[norm(v) for v in values if v]+[norm(name)]
    for cat,cond,words in RULES:
        if any(w in h for h in hay for w in words): return cat,cond
    return None
def hub(address,city):
    a=address.lower()
    if city.lower()=="salem":
        for name,pattern in [("Reed Opera House","189 liberty"),("The Forge","285 liberty"),("Salem Center","401 center"),("Willamette Town Center","831 lancaster")]:
            if pattern in a: return name
    return None
def main():
    with tempfile.TemporaryDirectory() as tmp:
        raw=Path(tmp)/"places.geojson"
        subprocess.run(["overturemaps","download","--bbox="+BBOX,"-f","geojson","--type=place","-o",str(raw)],check=True)
        features=json.loads(raw.read_text()).get("features",[])
    if not features: raise RuntimeError("Empty source: refusing to replace directory")
    now=datetime.now(timezone.utc).date().isoformat()
    records={}
    for f in features:
        p=f.get("properties",{})
        if p.get("operating_status") in ("closed","temporarily_closed","permanently_closed"): continue
        if (p.get("confidence") or 0)<.55: continue
        name=obj(p.get("names"),{}).get("primary")
        if not name: continue
        match=classify(p,name)
        if not match: continue
        addresses=obj(p.get("addresses"),[])
        if not addresses: continue
        a=addresses[0]; city=(a.get("locality") or "").strip()
        if city.lower() not in CITIES or (a.get("region") or "").upper() not in ("OR","US-OR"): continue
        street=(a.get("freeform") or "").strip()
        coords=(f.get("geometry") or {}).get("coordinates",[])
        if not street or len(coords)!=2: continue
        lng,lat=coords
        if not (-123.40<=lng<=-122.70 and 44.75<=lat<=45.10): continue
        address=", ".join([street,city,("OR "+(a.get("postcode") or "")).strip()])
        key=norm(name)+"_"+norm(street)+"_"+norm(city)
        cat,cond=match
        websites=obj(p.get("websites"),[])
        website=next((v for v in websites if isinstance(v,str) and v.startswith("https://")),None)
        records[key]={"id":str(p.get("id") or f.get("id") or key),"name":name,"address":address,"city":city,"lat":lat,"lng":lng,"category":cat,"condition":cond,"website":website,"buildingHub":hub(address,city),"isSurroundingTown":city.lower() not in ("salem","keizer"),"isLocalIndie":None,"rating":None,"reviews":0,"sources":["Overture Maps"],"sourceDetails":obj(p.get("sources"),[]),"confidence":p.get("confidence"),"importedAt":now}
    if len(records)<10: raise RuntimeError(f"Only {len(records)} matches: refusing to publish suspiciously small import")
    if EDITORIAL.exists():
        for e in json.loads(EDITORIAL.read_text()):
            key=norm(e["name"])+"_"+norm(e["street"])+"_"+norm(e["city"])
            if e.get("exclude"):
                records.pop(key,None)
            elif key in records:
                records[key].update({k:v for k,v in e.items() if k not in ("id","street","sources","sourceDetails")})
            elif all(k in e for k in ("lat","lng","address","category","condition","verifiedAt","sources")):
                records[key]=dict(e,id=e.get("id",key))
    result=sorted(records.values(),key=lambda s:(s.get("isSurroundingTown",False),s["name"].lower()))
    if OUT.exists() and len(result)<.7*len(json.loads(OUT.read_text())): raise RuntimeError("Large listing drop: manual review required")
    OUT.parent.mkdir(parents=True,exist_ok=True)
    OUT.write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n")
    print(f"Imported {len(result)} candidate listings; independent verification not implied")
if __name__=="__main__":
    main()
