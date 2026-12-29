import json, veri
from veri import *
o=["# Büyük kalemler"]
for k in ("UUUU","NVDA"):
    for ns,G in json.loads(getir(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{int(veri.CIK[k]):010d}.json",GENEL))["facts"].items():
        son=max(r["end"] for r in G["Assets"]["units"]["USD"]) if "Assets" in G else son
        for t,x in G.items():
            for r in x.get("units",{}).get("USD",[]):
                if r["end"]==son and "start" not in r and r["form"]=="10-Q" and abs(r["val"])>(5e7 if k=="UUUU" else 1e10): o.append(f"{k} {ns} {t} {r['val']/1e6:.0f}")
open("dene_uuuu.md","w").write("\n".join(o))
