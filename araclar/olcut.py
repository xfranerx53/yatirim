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

# Yıl sonu tabloları İş Yatırım'da bir sonraki yıl sonunun (en yenisi: son dönemin) alım gücüyle duruyor. TÜFE oranları:
TUFE = {"2022-12": 1.6477, "2023-12": 1.4438, "2024-12": 1.3089}
def endeks_katsayi(thy, donem):
    """THY tablosu tam milyon TL yayımlanır; hangi katsayıya bölününce tam milyonlar çıkıyorsa endeks odur."""
    v = sorted(abs(x) / 1e6 for k, x in thy.get(donem, {}).items() if k != "sermaye" and x)
    if not v: return None
    if sum(abs(x - round(x)) for x in v) < 1e-3 * len(v): return 1.0
    en = (9e9, None); v0 = v[0]
    for n in range(max(1, int(v0 / 2.2)), int(v0) + 2):
        f = v0 / n
        if not 1.0 < f < 2.2: continue
        for x in v[1:]:
            m = round(x / f)
            if m == 0: break
            if abs(x / f - m) > 0.35: break
            f = x / m if x > v0 else f
        else:
            h = np.mean([abs(x / f - round(x / f)) for x in v])
            if h < en[0]: en = (h, f)
    return en[1] if en[0] < 0.02 else None
# Ara dönem gelir tabloları, ertesi yılın aynı dönemi açıklanınca onun alım gücüne çevriliyor (kıyas sütunu). Bilançodaki "dönem net kârı" (dnet)
# ise ilk hâliyle kalıyor; ikisinin oranı katsayıyı verir. 2023 ara dönemleri için TÜFE yıllık artışı kullanılır.
ARA23 = {"2023-03": 1.6850, "2023-06": 1.7160, "2023-09": 1.4938}
AKIS = ("satis", "brut", "faaliyet", "net", "isletme", "yatirim", "fcf", "amort")
def ara_katsayi(B):
    """{dönem: ortak katsayı}: enflasyon muhasebesi uygulayan şirketlerin net/dnet oranlarının ortancası"""
    o = {}
    for d in B.values():
        for k, x in d.items():
            if k.startswith("_") or k.endswith("-12") or k < "2024" or not x.get("dnet") or not x.get("net"): continue
            f = x["net"] / x["dnet"]
            if 1.02 < f < 1.9: o.setdefault(k, []).append(f)
    return {k: float(np.median(v)) for k, v in o.items() if len(v) >= 5}
def ufrs_mi(ham, ort):
    """Enflasyon muhasebesi uyguluyor mu? Ara dönem katsayısı ortak değere yakınsa evet, 1 ise hayır."""
    oy = [abs(x["net"] / x["dnet"] - 1) > 0.02 for k, x in ham.items() if k in ort and x.get("net") and x.get("dnet")]
    return True if not oy else np.mean(oy) >= 0.5
def bist_duzelt(ham, thy, ort):
    """Her tutarı kendi döneminin TL'sine çevirir."""
    d = {k: dict(v) for k, v in ham.items() if not k.startswith("_")}; ufrs = ufrs_mi(ham, ort)
    def bol(k, f, L):
        for x in L:
            if d[k].get(x) is not None: d[k][x] /= f
    for k in sorted(d):
        hep = [x for x in d[k] if x not in ("sermaye", "dnet")]; iz = ham.get("_izah")
        if iz and k in ("2023-12", "2024-12"): bol(k, iz * TUFE["2024-12"] * (TUFE["2023-12"] if k == "2023-12" else 1), hep); continue
        if k.endswith("-12"):
            if k >= "2024":
                f = endeks_katsayi(thy, k) or TUFE.get(k)
                if f is None: d.pop(k); continue
                x = d[k]; ak = f * x["net"] / x["dnet"] if iz and x.get("dnet") and x.get("net") else f      # izahname: gelir tablosu bilançodan farklı tarihin alım gücünde
                bol(k, ak, [q for q in hep if q in AKIS]); bol(k, f, [q for q in hep if q not in AKIS])
            elif ufrs and k in TUFE: bol(k, TUFE[k], hep)
        elif ufrs:
            if k in ARA23: bol(k, ARA23[k], AKIS)
            elif k in ort:
                x = d[k]; f = x["net"] / x["dnet"] if x.get("dnet") and x.get("net") else None
                if f is None or not (abs(f - 1) < 0.01): bol(k, ort[k], AKIS)      # ertesi yılın raporu açıklanmamışsa oran 1'dir, dokunma
    return d, ufrs

def bist_seri(ham, usd, thy, ortk):
    """Son 12 ay, dolar bazında. Nominal tablolar yıl ortalaması kurla, enflasyon muhasebeli olanlar dönem sonu kuruyla çevrilir."""
    d, ufrs = bist_duzelt(ham, thy, ortk); P = sorted(d); out = {}
    son = lambda k: pd.Timestamp(int(k[:4]) + int(k[5:]) // 12, int(k[5:]) % 12 + 1, 1)
    kur = {k: float(usd.asof(son(k))) for k in P}; ort = {k: float(usd[(usd.index < son(k)) & (usd.index >= son(k) - pd.Timedelta(days=365))].mean()) for k in P}
    for k in P:
        y, p = int(k[:4]), int(k[5:]); o = {}; enf = ufrs and k >= "2023-12"; a, b = f"{y-1}-12", f"{y-1}-{p:02d}"
        if ufrs and "2022-12" <= k <= "2023-09": continue            # bu dönemlerin bugünkü hâli o gün bilinmiyordu (sonradan enflasyon muhasebesine çevrildi)
        for x in ("satis", "brut", "faaliyet", "net", "isletme", "yatirim", "fcf", "amort"):
            L = [(k, 1)] if p == 12 else [(k, 1), (a, 1), (b, -1)]
            if any(q not in d or d[q].get(x) is None for q, _ in L):
                if b in d or k < P[-1] or d[k].get(x) is None: continue
                L = [(k, 12 / p)]; o["yillik"] = True                 # yeni halka arz: geçen yılın aynı dönemi yok, yıla oranla
            o[x] = sum(z * d[q][x] / (kur[q] if enf else ort[k]) for q, z in L)
        if "net" not in o or "satis" not in o: continue
        for x in ("varlik", "ozkaynak", "nakit", "finyat", "kvborc", "uvborc", "donen", "kvyuk"):
            if x in d[k]: o[x] = d[k][x] / kur[k]
        o["sermaye"] = d[k].get("sermaye"); o["yayin"] = bist_yayin(k); out[k] = o
        if p != 12 and b in d and b not in out and d[b].get("satis") and d[k].get("satis"):      # bir yıl önceki son 12 ay yoksa yılbaşından bugüne kıyas
            z = lambda q, x: d[q][x] / (kur[q] if enf else ort[q]) if d[q].get(x) is not None else None
            m = lambda q: d[q]["faaliyet"] / d[q]["satis"] if d[q].get("faaliyet") is not None else None
            o["ytd"] = {"buyume": z(k, "satis") / z(b, "satis") - 1, "marjd": m(k) - m(b) if None not in (m(k), m(b)) else None, "kard_ham": z(k, "net") - z(b, "net") if None not in (z(k, "net"), z(b, "net")) else None}
    if out:                                                          # bedelsizler fiyatta düzeltildiği için bugünkü ödenmiş sermaye geçerli
        s = next((ham[k]["sermaye"] for k in sorted((x for x in ham if not x.startswith("_")), reverse=True) if ham[k].get("sermaye")), None)
        for k in out: out[k]["sermaye"] = s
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
    elif don.get("ytd"): o.update(don["ytd"])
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
    T = T.reindex(df.index.union(T.index)).ffill().reindex(df.index); T.loc[np.array(gun) > (400 if bist else 250), :] = np.nan
    pd_ = df.c * T.hisse_d.astype(float)
    if bist: pd_ = pd_ / usd.reindex(df.index, method="ffill")
    T["pd"] = pd_; o = T
    o["fk"] = o.net / pd_; o["dd"] = o.ozkaynak / pd_; o["satisf"] = o.satis / pd_; o["nakitf"] = o.fcf.astype(float) / pd_ if "fcf" in o else np.nan
    if "kard_ham" in o: o["kard"] = o.kard_ham / pd_
    return o
