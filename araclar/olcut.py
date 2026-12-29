"""Ölçütler. Her şey "o gün bilinebilenle" hesaplanır: bilanço, yayınlandığı günden önce kullanılmaz."""
import numpy as np, pandas as pd
from veri import bist_yayin

def teknik(df):
    c, a = df.c, df.a; o = pd.DataFrame(index=df.index); g = a.pct_change()
    o["mom12"] = a.shift(21) / a.shift(252) - 1; o["mom6"] = a.shift(21) / a.shift(126) - 1; o["ay1"] = a / a.shift(21) - 1
    m50, m200 = a.rolling(50).mean(), a.rolling(200).mean()
    o["o200"] = a / m200 - 1; o["o50_200"] = m50 / m200 - 1; o["zirve"] = a / a.rolling(252, min_periods=200).max()
    d = a.diff(); u = d.clip(lower=0).ewm(alpha=1/14, min_periods=14).mean(); w = (-d.clip(upper=0)).ewm(alpha=1/14, min_periods=14).mean()
    o["rsi"] = 100 - 100 / (1 + u / w.replace(0, np.nan)); o.loc[(w == 0) & (u > 0), "rsi"] = 100
    m20, s20 = a.rolling(20).mean(), a.rolling(20).std(); o["boll"] = (a - (m20 - 2 * s20)) / (4 * s20)
    e12, e26 = a.ewm(span=12, min_periods=26).mean(), a.ewm(span=26, min_periods=26).mean(); mc = e12 - e26; o["macd"] = (mc - mc.ewm(span=9, min_periods=9).mean()) / a
    o["oynak"] = g.rolling(60).std() * np.sqrt(252); tv = c * df.v; o["hacim"] = tv.rolling(20).mean() / tv.rolling(120).mean()
    o["egim"] = (m200 / m200.shift(21) - 1)
    return o

def bist_seri(d, usd):
    """Kümülatif BIST tablolarından dolar bazında son 12 ay. usd: günlük USDTRY serisi."""
    P = sorted(k for k in d if not k.startswith("_")); out = {}
    kur = lambda k: float(usd.asof(pd.Timestamp(int(k[:4]) + int(k[5:]) // 12, int(k[5:]) % 12 + 1, 1)))
    U = {k: {x: v / kur(k) for x, v in d[k].items() if x != "sermaye"} for k in P}
    for k in P:
        y, p = int(k[:4]), int(k[5:]); o = {}
        for x in ("satis", "brut", "faaliyet", "net", "isletme", "yatirim", "fcf", "amort"):
            v = U[k].get(x)
            if p != 12: a, b = U.get(f"{y-1}-12", {}).get(x), U.get(f"{y-1}-{p:02d}", {}).get(x); v = None if None in (v, a, b) else v + a - b
            if v is not None: o[x] = v
        if "net" not in o or "satis" not in o: continue
        for x in ("varlik", "ozkaynak", "nakit", "finyat", "kvborc", "uvborc", "donen", "kvyuk"):
            if x in U[k]: o[x] = U[k][x]
        o["sermaye"] = d[k].get("sermaye"); o["yayin"] = bist_yayin(k); out[k] = o
    return out

ORAN = ["fk", "dd", "satisf", "nakitf", "ozkar", "brutv", "marj", "marjd", "buyume", "kard", "borc", "varlikb", "sulanma", "cari"]
def temel(don, yil_once):
    """Bir dönemin, fiyattan bağımsız oranları. yil_once: bir yıl önceki dönem (yoksa None)."""
    o, V = {}, don["varlik"]; b = lambda x, y: x / y if x is not None and y not in (None, 0) else None
    g = don.get
    if don["ozkaynak"] > 0: o["ozkar"] = np.clip(don["net"] / don["ozkaynak"], -1, 1)
    o["brutv"] = b(g("brut"), V); o["marj"] = b(g("faaliyet"), don["satis"]) if don["satis"] > 0 else None
    o["borc"] = ((g("kvborc") or 0) + (g("uvborc") or 0) - (g("nakit") or 0) - (g("finyat") or 0)) / V; o["cari"] = b(g("donen"), g("kvyuk"))
    if yil_once:
        e = yil_once
        if e["satis"] > 0: o["buyume"] = don["satis"] / e["satis"] - 1
        m0 = b(e.get("faaliyet"), e["satis"]) if e["satis"] > 0 else None
        if m0 is not None and o.get("marj") is not None: o["marjd"] = np.clip(o["marj"] - m0, -1, 1)
        o["kard_ham"] = don["net"] - e["net"]; o["varlikb"] = V / e["varlik"] - 1
        if don.get("hisse_d") and e.get("hisse_d"): o["sulanma"] = don["hisse_d"] / e["hisse_d"] - 1
    return {k: v for k, v in o.items() if v is not None and np.isfinite(v)}

def temel_tablo(donemler, df, usd=None, bist=False):
    """Günlük temel ölçüt tablosu (yayın tarihinden sonraki günden başlar). donemler: {dönem: {...}} dolar bazında."""
    P = sorted(donemler); R = {}
    bol = df.attrs.get("bol", {}); son_ser = next((donemler[k].get("sermaye") for k in reversed(P) if donemler[k].get("sermaye")), None)
    for k in P:
        d = donemler[k]
        if bist: d["hisse_d"] = son_ser
        elif d.get("hisse"):
            c = 1.0
            for t, r in bol.items():
                if t > d.get("hisse_t", d["yayin"]): c *= r
            d["hisse_d"] = d["hisse"] * c
    def once(k):
        if bist: return donemler.get(f"{int(k[:4])-1}{k[4:]}")
        t = pd.Timestamp(k); L = [x for x in P if 350 <= (t - pd.Timestamp(x)).days <= 380]; return donemler[L[0]] if L else None
    satir, son = [], ""
    for k in P:
        d = donemler[k]; o = temel(d, once(k))
        if bist: o.pop("sulanma", None)
        o.update({x: d.get(x) for x in ("net", "ozkaynak", "satis", "fcf", "hisse_d")}); y = max(d["yayin"], son); son = y
        satir.append((pd.Timestamp(y) + pd.Timedelta(days=1), k, o))
    if not satir: return None
    T = pd.DataFrame([x[2] for x in satir], index=[x[0] for x in satir]); T["donem"] = [x[1] for x in satir]; T = T[~T.index.duplicated(keep="last")]
    gun = [(x - T.index[T.index <= x][-1]).days if (T.index <= x).any() else 9999 for x in df.index]
    T = T.reindex(df.index.union(T.index)).ffill().reindex(df.index); T.loc[np.array(gun) > 250, :] = np.nan
    pd_ = df.c * T.hisse_d.astype(float)
    if bist: pd_ = pd_ / usd.reindex(df.index, method="ffill")
    T["pd"] = pd_; o = T
    o["fk"] = o.net / pd_; o["dd"] = o.ozkaynak / pd_; o["satisf"] = o.satis / pd_; o["nakitf"] = o.fcf.astype(float) / pd_ if "fcf" in o else np.nan
    if "kard_ham" in o: o["kard"] = o.kard_ham / pd_
    return o
