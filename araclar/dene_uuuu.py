import veri
from veri import *
r=bist_bilanco(["ORZAX","THYAO"])
o=["# ORZAX ham"]; d=r.get("ORZAX") if isinstance(r,dict) else r
for k in sorted(d): o.append(f"{k} "+str({a:(round(b/1e6,1) if isinstance(b,(int,float)) else b) for a,b in d[k].items()} if isinstance(d[k],dict) else d[k])[:900])
open("dene_uuuu.md","w").write("\n".join(o))
