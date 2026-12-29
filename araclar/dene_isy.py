import sys; sys.path.insert(0, "araclar"); import veri as V, urllib.request
R = []
def f(k, d):
    r = V._isy(k, d); return " ".join(f"{a}:net={b.get('net',0)/1e6:.3f}M,varlik={b['varlik']/1e6:.3f}M,ser={b.get('sermaye',0)/1e6:.0f}" for a, b in r.items())
for k in ("THYAO", "BIMAS", "KCHOL"):
    R.append(f"{k} A (2026-9,2025-12,2025-9,2024-12): " + f(k, [(2026, 9), (2025, 12), (2025, 9), (2024, 12)]))
    R.append(f"{k} B (2025-12,2025-9,2025-6,2025-3): " + f(k, [(2025, 12), (2025, 9), (2025, 6), (2025, 3)]))
    R.append(f"{k} C (2025-9 tek): " + f(k, [(2025, 9)] ))
    R.append(f"{k} D (2024-12 tek): " + f(k, [(2024, 12)]))
    R.append(f"{k} E (2022-12,2022-9): " + f(k, [(2022, 12), (2022, 9), (2021, 12), (2021, 9)]))
    R.append(f"{k} F (2023-12 tek): " + f(k, [(2023, 12)]))
for s in ("YAY",):
    t = V.getir(f"https://fvt.com.tr/fonlar/yatirim-fonlari/{s}").decode("utf-8", "replace").replace('\\"', '"'); import re
    R.append(f"YAY SNDK sonrası: " + " || ".join(t[m.start():m.start() + 900] for m in list(re.finditer('Sandisk', t))[2:4])[:2500])
    for u in (f"https://fvt.com.tr/fonlar/yatirim-fonlari/{s}/portfoy-dagilimi", f"https://fvt.com.tr/fonlar/yatirim-fonlari/{s}/portfoy", f"https://fvt.com.tr/fonlar/yatirim-fonlari/{s}/hisseler"):
        try: m = V.getir(u, deneme=1).decode("utf-8", "replace"); R.append(f"{u} {len(m)} hisse satırı {len(re.findall(r'>[A-Z]{2,5}</td>', m))}")
        except Exception as e: R.append(f"{u} {e!r}")
    R.append("bağlantılar: " + " ".join(sorted(set(re.findall(r'href="(/[^"]*YAY[^"]*)"', t)))[:20]) + " | api: " + " ".join(sorted(set(re.findall(r'(/api/[a-zA-Z0-9/_\-]+)', t)))[:20]))
open("dene_isy.md", "w").write("\n".join(R))
