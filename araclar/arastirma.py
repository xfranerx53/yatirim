"""Hangi ölçüt gerçekten işe yarıyor? Ay sonlarında, her piyasanın kendi içinde sıralama; sonraki 1/3/6 ayın göreli getirisiyle ilişki (sıra korelasyonu).
Kurallar 2020 sonuna kadarki veride seçilir, 2021 sonrası yalnızca doğrulama içindir. Rapor: arastirma.md"""
import sys, pickle, time, os
import numpy as np, pandas as pd
sys.path.insert(0, "araclar")
import veri as V, olcut as O

TEK = ["mom12", "mom6", "ay1", "o200", "o50_200", "zirve", "rsi", "boll", "macd", "oynak", "hacim", "egim"]
TEM = ["fk", "dd", "satisf", "nakitf", "ozkar", "brutv", "marj", "marjd", "buyume", "kard", "borc", "varlikb", "sulanma", "cari"]
def panel():
    t = time.time(); F = V.fiyatlar([k + ".IS" for k in V.BIST] + V.ABD + ["USDTRY=X", "XU100.IS", "^GSPC"]); print("fiyat", len(F), round(time.time() - t))
    B, A = V.bist_bilanco(V.BIST), V.abd_bilanco(V.ABD); usd = F["USDTRY=X"].a; L = []; ORT = O.ara_katsayi(B); print("ara dönem katsayıları", ORT)
    for pz, kodlar in (("BIST", V.BIST), ("ABD", V.ABD)):
        for k in kodlar:
            df = F.get(k + (".IS" if pz == "BIST" else ""))
            if df is None or len(df) < 300: continue
            tk = O.teknik(df)
            try: tm = O.temel_tablo(O.bist_seri(B.get(k, {}), usd, B["THYAO"], ORT) if pz == "BIST" else {a: dict(b) for a, b in A.get(k, {}).items()}, df, usd, pz == "BIST")
            except Exception as e: print("temel hata", k, repr(e)[:120]); tm = None
            x = tk.join(tm[[c for c in TEM + ["donem", "pd"] if c in tm]]) if tm is not None else tk
            for g in (21, 63, 126): x[f"g{g}"] = df.a.shift(-g) / df.a - 1
            x["kod"], x["pz"] = k, pz
            ay = x.groupby(x.index.to_period("M")).tail(1); L.append(ay)
    P = pd.concat(L); P["ay"] = P.index.to_period("M"); P = P[(P.ay >= "2014-01") & (P.ay < str(V.BUGUN)[:7])]
    for c in TEM:
        if c not in P: P[c] = np.nan
    return P, F
def ic(P, c, g):
    r = []
    for a, x in P.groupby("ay"):
        y = x[[c, g]].dropna()
        if len(y) >= 15: r.append((a, y[c].rank().corr(y[g].rank())))
    return pd.Series(dict(r), dtype=float)
def satir(s, g):
    if len(s) < 12: return "      –      "
    n = {"g21": 1, "g63": 3, "g126": 6}[g]; return f"{s.mean()*100:+5.1f} (t {s.mean()/s.std()*np.sqrt(len(s)/n):+4.1f})"
if __name__ == "__main__":
    print("YAY içeriği", V.fon_icerik("YAY"))
    P, F = panel(); P.to_pickle("onbellek/panel.pkl"); R = ["# Ölçüt araştırması", "", f"{V.BUGUN}, BIST {P[P.pz=='BIST'].kod.nunique()} şirket, ABD {P[P.pz=='ABD'].kod.nunique()} şirket, {len(P)} şirket-ay", ""]
    for pz in ("BIST", "ABD"):
        X = P[P.pz == pz]; R += [f"## {pz}: temel verisi olan satır {X.dd.notna().mean()*100:.0f}%", "", "| Ölçüt | dolu % | 1 ay ≤2020 | 3 ay ≤2020 | 6 ay ≤2020 | 1 ay ≥2021 | 3 ay ≥2021 | 6 ay ≥2021 |", "|---|---|---|---|---|---|---|---|"]
        for c in TEK + TEM:
            h = []
            for don in (X[X.ay <= "2020-12"], X[X.ay >= "2021-01"]): h += [satir(ic(don, c, g), g) for g in ("g21", "g63", "g126")]
            R.append(f"| {c} | {X[c].notna().mean()*100:.0f} | " + " | ".join(h) + " |")
        R.append("")
    R += ["## Son değer kontrolü", ""]
    for k in ("THYAO", "TUPRS", "FROTO", "BIMAS", "KCHOL", "NVDA", "GOOGL", "UUUU"):
        x = P[P.kod == k]
        if len(x): y = x.iloc[-1]; R.append(f"- {k} {y.ay} dönem {y.get('donem')} pd {y.get('pd'):.3g}: " + ", ".join(f"{c}={y[c]:.3g}" for c in TEM + ["mom12", "rsi"] if pd.notna(y[c])))
    open("arastirma.md", "w").write("\n".join(R) + "\n"); print("\n".join(R))
