import json, veri
from veri import *
o=["# Menkul kıymet etiketleri"]
import collections; C=collections.Counter(); eksik=[]
K=[k for k in veri.CIK]
for k in K:
    try: g=json.loads(getir(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{int(veri.CIK[k]):010d}.json",GENEL))["facts"]["us-gaap"]
    except Exception as e: o.append(k+" yok"); continue
    son=max((r["end"] for r in g.get("Assets",{}).get("units",{}).get("USD",[])),default="")
    v={}
    for t,x in g.items():
        if ("Securities" in t or "Investments" in t) and ("Current" in t or t in("MarketableSecurities","ShortTermInvestments")) and "Noncurrent" not in t and "Liab" not in t:
            for r in x.get("units",{}).get("USD",[]):
                if r["end"]==son and "start" not in r and r["form"] in("10-Q","10-K"): v[t]=round(r["val"]/1e6)
    var=[t for t in ("MarketableSecuritiesCurrent","ShortTermInvestments","AvailableForSaleSecuritiesDebtSecuritiesCurrent") if t in v]
    if k in("UUUU","NVDA","GOOGL") or (v and not var): o.append(f"{k} {son} {v}")
open("dene_uuuu.md","w").write("\n".join(o))
