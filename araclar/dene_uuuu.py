import json
import veri
from veri import *
_sec_ayikla=veri._sec_ayikla
g=json.loads(getir("https://data.sec.gov/api/xbrl/companyfacts/CIK0001385849.json",GENEL))["facts"]["us-gaap"]
o=["# UUUU ham kayıt"]
for k in ["NetIncomeLoss","ProfitLoss","Revenues","RevenueFromContractWithCustomerExcludingAssessedTax","OperatingIncomeLoss"]:
    for r in g.get(k,{}).get("units",{}).get("USD",[]):
        if r["end"]>="2025-06-01": o.append(f"{k[:22]} {r.get('start')} {r['end']} {r['val']/1e6:.2f} {r['form']} {r['filed']}")
for E,x in sorted(_sec_ayikla({"facts":{"us-gaap":g}}).items())[-3:]: o.append(f"TTM {E} "+json.dumps({a:(round(b/1e6,2) if isinstance(b,(int,float)) else b) for a,b in x.items()}))
open("dene_uuuu.md","w").write("\n".join(o))
