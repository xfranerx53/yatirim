"""Bileşik puanların doğrulaması: 2020 öncesi / sonrası; bölgelere göre sonraki getiri; altın, Bitcoin ve endeks yönü."""
import sys; sys.path.insert(0, "araclar")
import numpy as np, pandas as pd, veri as V, olcut as O, puan as U
P = pd.read_pickle("onbellek/panel.pkl"); R = ["# Puan doğrulaması", ""]
def don(X): return (("≤2020", X[X.ay <= "2020-12"]), ("≥2021", X[X.ay >= "2021-01"]))
def ic(X, c, g):
    r = pd.Series({a: x[c].rank().corr(x[g].rank()) for a, x in X.groupby("ay") if x[[c, g]].dropna().shape[0] >= 15}, dtype=float); n = {"g21": 1, "g63": 3, "g126": 6}[g]
    return f"{r.mean()*100:+.1f} (t {r.mean()/r.std()*np.sqrt(len(r)/n):+.1f})"
R += ["| Piyasa | Puan | Dönem | 1 ay | 3 ay | 6 ay | Al bölgesi 3 ay fark | Sat bölgesi 3 ay fark |", "|---|---|---|---|---|---|---|---|"]
for pz in ("BIST", "ABD"):
    X = P[P.pz == pz].copy(); X["gun"] = X.groupby("ay").ngroup(); M = {c: X.pivot_table(index="ay", columns="kod", values=c) for c in U.YON + [k for g in U.SUTUN.values() for k in g]}
    T, F, S = U.hisse_puan(M); K = {"teknik": T, "temel": F, **{"s_" + k: v for k, v in S.items()}}
    for w in (0.4, 0.53, 0.65): K[f"toplam t{w}"] = T * w + F * (1 - w)
    for ad, d in K.items():
        u = d.stack().rename(ad); X = X.join(u, on=["ay", "kod"])
        for dn, Y in don(X):
            Y = Y.dropna(subset=[ad, "g63"]); f = Y.g63 - Y.groupby("ay").g63.transform("mean"); esik = (60, 40) if ad.startswith("toplam") else (70, 30)
            h = lambda m: f"{f[m].groupby(Y.ay[m]).mean().mean()*100:+.1f}% ({m.mean()*100:.0f}% zaman)"
            R.append(f"| {pz} | {ad} | {dn} | {ic(Y, ad, 'g21')} | {ic(Y, ad, 'g63')} | {ic(Y, ad, 'g126')} | {h(Y[ad] >= esik[0])} | {h(Y[ad] <= esik[1])} |")
F = V.fiyatlar(["GC=F", "BTC-USD", "XU100.IS", "^GSPC", "QQQ", "SMH", "SOXX", "DX-Y.NYB", "^TNX"]); m = V.btc_mvrv(); R += ["", "## Tek varlık: puan bölgesine göre sonraki 63 günün ortalama getirisi", "", "| Varlık | Puan | Dönem | ≥60 | 40-60 | ≤40 | her gün |", "|---|---|---|---|---|---|---|"]
for k in ("GC=F", "BTC-USD", "XU100.IS", "^GSPC", "QQQ", "SMH"):
    df = F[k]; y, _ = U.tek_yon(O.teknik(df)); g = df.a.shift(-63) / df.a - 1; C = {"yön": y}
    if k == "GC=F": C["makro"] = U.makro_altin(F["DX-Y.NYB"].a, F["^TNX"].a).reindex(df.index, method="ffill")
    if k == "BTC-USD": C["değer (MVRV)"] = U.deger_btc(m).reindex(df.index, method="ffill")
    if len(C) == 2: a, b = list(C.values()); C["toplam"] = a * 0.53 + b * 0.47
    for ad, s in C.items():
        for dn, i in (("≤2020", df.index < "2021"), ("≥2021", df.index >= "2021")):
            z = pd.DataFrame({"s": s, "g": g})[i].dropna(); h = lambda q: f"{z.g[q].mean()*100:+.1f}% (n{q.sum()})" if q.sum() > 20 else "–"
            R.append(f"| {k} | {ad} | {dn} | {h(z.s >= 60)} | {h((z.s < 60) & (z.s > 40))} | {h(z.s <= 40)} | {z.g.mean()*100:+.1f}% |")
# YAY fonuna en yakın karışım
import json; j = json.load(open("gecmis.json")); y = pd.Series({pd.Timestamp(a): b for a, b in j["YAY (fon)"].items()}).sort_index(); usd = pd.Series({pd.Timestamp(a): b for a, b in j["USDTRY"].items()}).sort_index()
R += ["", "## YAY fonunun benzeri", ""]
for w in (0, .3, .5, .7, 1):
    for gec in (0, 1, 2):
        b = (1 + w * F["SMH"].a.pct_change() + (1 - w) * F["QQQ"].a.pct_change()).cumprod(); b = (b * usd.reindex(b.index, method="ffill")).shift(gec).reindex(y.index, method="ffill")
        r = pd.DataFrame({"a": y.pct_change(5), "b": b.pct_change(5)}).dropna(); R.append(f"- yarı iletken {w}, gecikme {gec}: 5 günlük uyum {r.a.corr(r.b):.2f}, dönem getirisi fon {y.iloc[-1]/y.iloc[0]-1:+.1%} karışım {b.iloc[-1]/b.dropna().iloc[0]-1:+.1%}")
import pickle; pickle.dump(F, open("onbellek/ek.pkl", "wb")); m.to_pickle("onbellek/mvrv.pkl")
open("arastirma2.md", "w").write("\n".join(R) + "\n"); print("\n".join(R))
