import sys, json, urllib.parse; sys.path.insert(0, "araclar"); import veri as V
R = []
for k in ("BIMAS", "FROTO", "TUPRS", "KCHOL", "MGROS", "TOASO", "THYAO"):
    for grup in ([(2026, 9), (2026, 6), (2026, 3), (2025, 12)], [(2025, 9), (2025, 6), (2025, 3), (2024, 12)], [(2024, 9), (2024, 6), (2024, 3), (2023, 12)], [(2023, 9), (2023, 6), (2023, 3), (2022, 12)]):
        q = {"companyCode": k, "exchange": "TRY", "financialGroup": "XI_29"}
        for i, (y, p) in enumerate(grup): q[f"year{i+1}"] = y; q[f"period{i+1}"] = p
        L = json.loads(V.getir("https://www.isyatirim.com.tr/_layouts/15/IsYatirim.Website/Common/Data.aspx/MaliTablo?" + urllib.parse.urlencode(q), {**V.UA, "X-Requested-With": "XMLHttpRequest"}))["value"]
        g = {x["itemCode"]: x for x in L}; f = lambda c, i: float(g[c][f"value{i+1}"] or 0)
        for i, (y, p) in enumerate(grup): b, n = f("2OCF", i), f("3Z", i); R.append(f"{k} {y}-{p:02d} satış {f('3C',i)/1e6:.0f} net gelir tablosu {n/1e6:.1f} bilançodaki net {b/1e6:.1f} oran {n/b if b else 0:.4f} varlık {f('1BL',i)/1e6:.0f}")
open("dene_enf.md", "w").write("\n".join(R))
