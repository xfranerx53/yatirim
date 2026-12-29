"""Günlük analiz: her varlık için teknik + temel + haber = al-sat puanı, gerekçeler, geçmiş testi.
Çıktılar: analiz.json (ekran), puan_gecmis.json (3 yıllık günlük puan), sicil.json (her gün verilen gerçek puan; sonradan değişmez), gecmis.json (kapanışlar).
Kişisel veri içermez; adet ve maliyet bilmez."""
import sys, json, re, datetime, math, os
sys.path.insert(0, "araclar")
import numpy as np, pandas as pd
import veri as V, olcut as O, puan as U, haber as H

SEM = json.load(open("semboller.json", encoding="utf-8")); LISTE, FON = SEM["liste"], SEM["fonlar"]
YIL, MASRAF = 3, 0.002
SIMDI = datetime.datetime.now(datetime.timezone.utc)
def yukle(f, v):
    try: return json.load(open(f, encoding="utf-8"))
    except Exception: return v
def yaz(f, v): json.dump(v, open(f, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"), allow_nan=False)
def r(x, n=2): return None if x is None or not np.isfinite(x) else round(float(x), n)

# ---------- veri ----------
bist = [v["ad"] for v in LISTE if v["tip"] == "BIST"]; abd = [v["yahoo"] for v in LISTE if v["tip"] == "ABD"]
ev_b, ev_a = sorted(set(V.BIST) | set(bist)), sorted(set(V.ABD) | set(abd))
icerik = {f["kod"]: V.son_bilinen("fon_" + f["kod"], lambda k=f["kod"]: V.fon_icerik(k), []) for f in FON}
fon_h = [s for L in icerik.values() for s, _, _ in L if s in V.CIK]; ev_a = sorted(set(ev_a) | set(fon_h))
EK = ["USDTRY=X", "XU100.IS", "^GSPC", "GC=F", "DX-Y.NYB", "^TNX", "QQQ", "SMH"] + [v["yahoo"] for v in LISTE if v["tip"] == "kripto"]
F = V.fiyatlar([k + ".IS" for k in ev_b] + ev_a + EK, 8)
eksik = [v["yahoo"] for v in LISTE if v["yahoo"] not in F]
if eksik: print("eksik fiyat, yeniden:", eksik); F.update(V.fiyatlar(eksik, 8, 1))
usd = F["USDTRY=X"].a
B, A = V.bist_bilanco(ev_b), V.abd_bilanco(ev_a, tazele=set(abd) | set(fon_h)); ORT = O.ara_katsayi(B)

# ---------- piyasa içi puanlar ----------
def piyasa(kodlar, sembol, bist_mi):
    TK, TM, DN = {}, {}, {}
    for k in kodlar:
        df = F.get(sembol(k))
        if df is None or len(df) < 60: continue
        TK[k] = O.teknik(df)
        try:
            d = O.bist_seri(B.get(k, {}), usd, B["THYAO"], ORT) if bist_mi else {a: dict(b) for a, b in A.get(k, {}).items()}
            t = O.temel_tablo(d, df, usd, bist_mi) if d else None
            if t is not None: TM[k] = t; DN[k] = d
        except Exception as e: print("temel hata", k, repr(e)[:120])
    ix = F["XU100.IS" if bist_mi else "^GSPC"].index; M = {}
    for c in O.ORAN + U.YON:
        kay = TK if c in U.YON else TM; z = {k: x[c].astype(float) for k, x in kay.items() if c in x}; M[c] = pd.DataFrame(z).reindex(ix, method="ffill", limit=5) if z else pd.DataFrame(index=ix, dtype=float)
        M[c] = M[c].reindex(columns=sorted(TK))
    T, Fm, S = U.hisse_puan(M); return {"T": T, "F": Fm, "S": S, "M": M, "TK": TK, "TM": TM, "DN": DN, "R": {c: U.sira(m) for c, m in M.items()}}
PB, PA = piyasa(ev_b, lambda k: k + ".IS", True), piyasa(ev_a, lambda k: k, False)
topla = U.topla

# ---------- geçmişteki isabet (bütün şirketler, 2021'den beri ay sonları) ----------
def sinama(P, sembol):
    T = topla(P["T"], P["F"]); ay = T.index.to_series().groupby(T.index.to_period("M")).max(); G = pd.DataFrame({k: F[sembol(k)].a.shift(-63) / F[sembol(k)].a - 1 for k in T.columns}).reindex(T.index, method="ffill", limit=5)
    L = {"al": [], "bekle": [], "sat": []}
    for t in ay[(ay >= "2021-01-01")]:
        s, g = T.loc[t], G.loc[t]; v = s.notna() & g.notna()
        if v.sum() < 15: continue
        f = g[v] - g[v].mean(); s = s[v]
        for ad, m in (("al", s >= U.AL), ("bekle", (s < U.AL) & (s > U.SAT)), ("sat", s <= U.SAT)):
            if m.any(): L[ad].append((f[m].mean(), (f[m] > 0).mean(), m.sum()))
    return {k: {"fark": r(100 * np.mean([x[0] for x in v]), 1), "isabet": r(100 * np.mean([x[1] for x in v]), 0), "n": int(sum(x[2] for x in v))} for k, v in L.items() if v}
SINAMA = {"BIST": {**sinama(PB, lambda k: k + ".IS"), "sirket": int(PB["T"].shape[1])}, "ABD": {**sinama(PA, lambda k: k), "sirket": int(PA["T"].shape[1])}}

# ---------- metinler ----------
yz = lambda x, n=0: f"%{abs(x)*100:.{n}f}".replace(".", ",")
def sy(x, n=1): return f"{x:,.{n}f}".replace(",", "_").replace(".", ",").replace("_", ".")
def mr(x):
    for b, a in ((1e12, "trilyon"), (1e9, "milyar"), (1e6, "milyon")):
        if abs(x) >= b: return f"{sy(x / b)} {a} $"
    return f"{sy(x, 0)} $"
YON_AD = {"mom12": "Son 12 ay", "mom6": "Son 6 ay", "o200": "200 günlük ortalamaya göre", "o50_200": "50 günlük ort. / 200 günlük ort.", "egim": "Uzun vadeli eğim (aylık)", "zirve": "Bir yıllık zirveye uzaklık"}
def yon_cumle(c, x):
    if c == "mom12": return f"Son 12 ayda {yz(x)} {'yükseldi' if x > 0 else 'düştü'}"
    if c == "o200": return f"Fiyat 200 günlük ortalamasının {yz(x)} {'üstünde' if x > 0 else 'altında'}"
    if c == "zirve": return "Fiyat bir yıllık zirvesinde" if x > 0.995 else f"Fiyat bir yıllık zirvesinin {yz(1 - x)} altında"
    if c == "egim": return "Uzun vadeli eğim yukarı" if x > 0 else "Uzun vadeli eğim aşağı"
def yon_iyi(c, x): return x >= 0.9 if c == "zirve" else x > 0
TEMEL_AD = {"fk": "Fiyat / kazanç", "dd": "Piyasa değeri / defter değeri", "nakitf": "Serbest nakit verimi", "ozkar": "Özkaynak kârlılığı", "marj": "Faaliyet kâr marjı", "brutv": "Brüt kâr / varlık", "buyume": "Satış büyümesi ($)", "kard": "Kâr değişimi / piyasa değeri", "marjd": "Marj değişimi", "borc": "Net borç / varlık", "cari": "Cari oran"}
def temel_yazi(c, x):
    if c == "fk": return f"{sy(1 / x)}" if x > 0.002 else ("zararda" if x <= 0 else "500+")
    if c == "dd": return sy(1 / x, 2) if x > 0 else "eksi özkaynak"
    if c == "cari": return sy(x, 2)
    if c == "borc": return f"%{sy(x * 100, 0)}" if x >= 0 else f"net nakit %{sy(-x * 100, 0)}"
    if c == "marjd": return f"{'' if abs(x) < 0.0005 else '+' if x > 0 else '−'}{sy(abs(x) * 100)} puan"
    return f"{'−' if x < 0 else ('+' if c in ('buyume', 'kard') else '')}%{sy(abs(x) * 100, 0 if abs(x) > 0.1 else 1)}"
def temel_cumle(c, x):
    return {"fk": (f"Kazancına göre ucuz (F/K {sy(1/x)})" if x > 0 else "Şirket zarar ediyor", f"Kazancına göre pahalı (F/K {sy(1/x)})" if x > 0 else "Şirket son 12 ayda zarar etti"),
            "dd": (f"Defter değerine göre ucuz (PD/DD {sy(1/x, 2)})" if x > 0 else "", f"Defter değerine göre pahalı (PD/DD {sy(1/x, 2)})" if x > 0 else "Özkaynağı ekside"),
            "nakitf": ("Güçlü serbest nakit üretiyor", "Serbest nakit üretimi zayıf"), "ozkar": (f"Özkaynak kârlılığı yüksek ({yz(x)})", "Şirket özkaynağından zarar ediyor" if x < 0 else f"Özkaynak kârlılığı düşük ({yz(x)})"),
            "marj": (f"Faaliyet marjı yüksek ({yz(x)})", "Esas faaliyetinden zarar ediyor" if x < 0 else f"Faaliyet marjı düşük ({yz(x, 1)})"),
            "buyume": (f"Satışlar dolar bazında {yz(x)} {'arttı' if x > 0 else 'azaldı'}",) * 2, "kard": ("Kârını geçen yıla göre belirgin artırdı", "Kârı geçen yıla göre geriledi" if x < 0 else "Kâr artışı benzerlerinin gerisinde"),
            "marjd": ("Kâr marjı iyileşiyor", "Kâr marjı bozuluyor" if x < 0 else "Marj iyileşmesi benzerlerinin gerisinde"), "borc": ("Borcundan fazla nakdi var" if x < 0 else "Borcu düşük", f"Borçluluğu yüksek (net borç / varlık {yz(x)})" if x > 0 else "Net nakdi benzerlerinden az"),
            "cari": ("Kısa vadeli borcunu rahat ödeyebilir", "Kısa vadeli borcu dönen varlığına yakın")}.get(c)

def klasik(df):
    t = O.teknik(df).iloc[-1]; a = df.c; sma = a.rolling(20).mean().iloc[-1]; e = a.ewm(span=12).mean() - a.ewm(span=26).mean(); s = e.ewm(span=9).mean(); hh, ll = df.h[-14:].max(), df.l[-14:].min(); k = 100 * (a.iloc[-1] - ll) / (hh - ll) if hh > ll else 50
    d = lambda x, al, sat: "AL" if x < al else "SAT" if x > sat else "NÖTR"
    return [["RSI (14)", r(t.rsi, 0), d(t.rsi, 35, 65)], ["Stokastik", r(k, 0), d(k, 20, 80)], ["Bollinger konumu", r(t.boll, 2), d(t.boll, 0.2, 0.8)], ["MACD", "yukarı" if e.iloc[-1] > s.iloc[-1] else "aşağı", "AL" if e.iloc[-1] > s.iloc[-1] else "SAT"], ["20 günlük ortalama", r(sma), "AL" if a.iloc[-1] > sma else "SAT"]]

# ---------- geçmiş testi ----------
def sina(s, a, para, kapanis):
    """s: günlük puan (habersiz), a: temettü dahil fiyat. Emir ertesi kapanışta gerçekleşir, her işlemde binde 2 masraf."""
    bas = a.index[-1] - pd.DateOffset(years=YIL); s = s.reindex(a.index, method="ffill", limit=5); x = pd.DataFrame({"s": s, "a": a, "c": kapanis.reindex(a.index, method="ffill")}).dropna(); x = x[x.index >= bas]
    if len(x) < 120: return None
    son = x.a.iloc[-1]; alis = x.a.shift(-1); gun = (son / alis - 1)[:-1]; p = x.s[:-1]; o = {"bas": str(x.index[0].date()), "gun": len(x)}
    kur = usd.reindex(x.index, method="ffill") if para == "TL" else None
    for ad, m in (("al", p >= U.AL), ("bekle", (p < U.AL) & (p > U.SAT)), ("sat", p <= U.SAT), ("hep", p > -1)):
        o[ad] = {"n": int(m.sum()), "ort": r(100 * gun[m].mean(), 1) if m.sum() >= 5 else None}
        if kur is not None and m.sum() >= 5: o[ad]["ort_usd"] = r(100 * ((1 + gun) * kur.shift(-1)[:-1] / kur.iloc[-1] - 1)[m].mean(), 1)
    ic, nakit, adet, L, egri = False, 1.0, 0.0, [], []; al_f = None
    v = x.s.values; f = x.a.values; g = x.index
    for i in range(len(x)):
        if i and not ic and v[i - 1] >= U.AL: adet = nakit * (1 - MASRAF) / f[i]; nakit = 0; ic = True; al_f = (g[i], f[i])
        elif i and ic and v[i - 1] <= U.SAT: nakit = adet * f[i] * (1 - MASRAF); adet = 0; ic = False; L.append([str(al_f[0].date()), str(g[i].date()), r(100 * (f[i] / al_f[1] - 1), 1)])
        egri.append(nakit + adet * f[i])
    if ic: L.append([str(al_f[0].date()), None, r(100 * (f[-1] / al_f[1] - 1), 1)])
    e = pd.Series(egri, index=g); t = pd.Series(f / f[0], index=g); dd = lambda q: r(100 * (q / q.cummax() - 1).min(), 0)
    o["sim"] = {"getiri": r(100 * (e.iloc[-1] - 1), 1), "altut": r(100 * (t.iloc[-1] - 1), 1), "dusus": dd(e), "altut_dusus": dd(t), "islem": L[-10:], "islem_n": len(L), "icinde": bool(ic), "sure": r(100 * np.mean(np.array(egri) != np.array([egri[0]] + egri[:-1])), 0)}
    if kur is not None: k = kur.iloc[0] / kur.iloc[-1]; o["sim"]["getiri_usd"], o["sim"]["altut_usd"] = r(100 * (e.iloc[-1] * k - 1), 1), r(100 * (t.iloc[-1] * k - 1), 1)
    b = pd.Series(np.where(x.s >= U.AL, "al", np.where(x.s <= U.SAT, "sat", "bekle")), index=g); d = b[(b != b.shift(1)) & (b != "bekle")]; d = d[d != d.shift(1)]
    o["gecis"] = [[str(t_.date()), z, r(x.s[t_], 0), r(x.c[t_], 2), r(100 * (son / x.a[t_] - 1), 1)] for t_, z in d.items()][-8:]
    return o

# ---------- varlıklar ----------
VAR, SERI, HB = [], {}, {}
_e = yukle("analiz.json", {}); ESKI = {v["ad"]: v for v in _e.get("varliklar", [])}; ESKI_T = datetime.datetime.strptime(_e["guncelleme"], "%Y-%m-%dT%H:%MZ").replace(tzinfo=datetime.timezone.utc) if _e.get("guncelleme") else None
def ekle(v, para, T, Fm, a, kapanis, detay, gecmis_temel=True):
    ad = v["ad"]; tp = topla(T, Fm.reindex(T.index)) if Fm is not None and gecmis_temel and Fm.dropna().size else T; h = H.analiz(v); HB[ad] = h
    if h["puan"] is None and h["haberler"] and ESKI.get(ad, {}).get("haber_detay", {}).get("puan") is not None and ESKI_T and (SIMDI - ESKI_T).total_seconds() < 36 * 3600: h = HB[ad] = ESKI[ad]["haber_detay"]
    son = lambda s: r(s.dropna().iloc[-1], 0) if s is not None and s.dropna().size and (a.index[-1] - s.dropna().index[-1]).days < 12 else None
    p = {"teknik": son(T), "temel": son(Fm), "haber": h["puan"]}; toplam = U.birlestir(p) if p["teknik"] is not None or p["temel"] is not None else None
    o = {"ad": ad, "tip": v.get("tip", "fon"), "para": para, "fiyat": r(kapanis.iloc[-1], 4 if kapanis.iloc[-1] < 10 else 2), "gun_degisim": r(100 * (kapanis.iloc[-1] / kapanis.iloc[-2] - 1), 2), "tarih": str(kapanis.index[-1].date()), "puan": r(toplam, 0), **p,
         "bolge": None if toplam is None else "al" if round(toplam) >= U.AL else "sat" if round(toplam) <= U.SAT else "bekle", **detay, "haber_detay": h}
    if T.dropna().size > 200:
        o["test"] = sina(tp, a, para, kapanis); x = pd.DataFrame({"p": tp, "t": T, "f": Fm if Fm is not None and gecmis_temel else np.nan}).reindex(kapanis.index, method="ffill", limit=5); x = x[x.index >= x.index[-1] - pd.DateOffset(years=YIL)]; x = x[x.p.notna()]
        SERI[ad] = {"t": [str(t.date()) for t in x.index], "p": [int(round(q)) for q in x.p], "k": [int(round(q)) if np.isfinite(q) else None for q in x.t], "f": [int(round(q)) if np.isfinite(q) else None for q in x.f]}
    VAR.append(o); print(f"{ad:20} puan {o['puan']} T {p['teknik']} F {p['temel']} H {p['haber']} haber {len(h['haberler'])} | {(o.get('test') or {}).get('sim', {}).get('getiri')} / {(o.get('test') or {}).get('sim', {}).get('altut')}", flush=True)

def hisse(v):
    b = v["tip"] == "BIST"; P = PB if b else PA; k = v["ad"] if b else v["yahoo"]; df = F[v["yahoo"]]; para = v["para"]; g = []
    T = P["T"][k] if k in P["T"] else pd.Series(dtype=float); Fm = P["F"][k] if k in P["F"] else None; kisa = T.dropna().empty; d = {"piyasa": "BIST" if b else "ABD", "sirket_n": int(P["T"].shape[1])}
    if kisa:                                             # yeni halka arz: uzun vadeli ölçüt yok, eldekiyle kaba yön puanı
        a = df.a; z = pd.concat([(a / a.rolling(50, min_periods=40).mean() - 1) / 0.12, (a / a.shift(63) - 1) / 0.25, (a / a.rolling(120, min_periods=60).max() - 1) / 0.2 + 0.8], axis=1); T = (U.phi(z).mean(axis=1) * 100).where(z.notna().sum(axis=1) >= 2); d["kisa"] = len(df)
    tek = []
    for c in U.YON:
        m = P["M"][c]; x = m[k].dropna()
        if k in m and x.size: q = P["R"][c][k].dropna(); q = r(100 * q.iloc[-1], 0) if q.size else None; tek.append([YON_AD[c], r(x.iloc[-1], 4), q]); s = yon_cumle(c, x.iloc[-1]); s and q is not None and (q >= 50) == yon_iyi(c, x.iloc[-1]) and g.append((abs(q - 50) * 1.0, q >= 50, s))
    d["yon"], d["klasik"] = tek, klasik(df); d["oynaklik"] = r(100 * P["TK"][k].oynak.iloc[-1], 0); d["destek"], d["direnc"] = r(df.l[-63:].min()), r(df.h[-63:].max())
    if k in P["TM"]:
        L, tm = [], P["TM"][k].iloc[-1]
        for grup, cc in U.SUTUN.items():
            for c in cc:
                m = P["M"][c]
                if k not in m or not np.isfinite(m[k].iloc[-1]): continue
                x = m[k].iloc[-1]; q = 100 * U.sira(m * cc[c])[k].iloc[-1]; med = m.iloc[-1].median(); L.append([grup, TEMEL_AD[c], temel_yazi(c, x), temel_yazi(c, med), r(q, 0)]); cm = temel_cumle(c, x); cm and np.isfinite(q) and g.append((abs(q - 50) * 0.9, q >= 50, cm[0] if q >= 50 else cm[1]))
        D = P["DN"][k]; ks = sorted(D); s = ks[-1]; w = D[s]
        d["temel_detay"] = {"donem": s if len(s) == 10 else f"{s}-{ {'03': 31, '06': 30, '09': 30, '12': 31}[s[5:]] }", "yayin": None if b else w["yayin"], "pd": mr(tm.pd) if np.isfinite(tm.pd) else None, "satis": mr(w["satis"]), "net": mr(w["net"]), "tahmini": bool(w.get("yillik")), "sutun": {q: r(z[k].iloc[-1], 0) for q, z in P["S"].items()}, "tablo": L,
                            "seri": [[q, r(D[q]["satis"] / 1e6, 1), r(D[q]["net"] / 1e6, 1)] for q in ks[-12:]]}
    if T.dropna().size and not kisa:
        q = T.dropna().iloc[-1]; mut = np.mean([yon_iyi(c, P["M"][c][k].dropna().iloc[-1]) for c in U.YON])
        if q >= 60 and mut < 0.5: g.append((99, True, f"Fiyatı düşse de {d['piyasa']}'teki büyük şirketlerin {yz(q / 100)} kadarından iyi gidiyor" if b else f"Fiyatı düşse de ABD'li büyük şirketlerin {yz(q / 100)} kadarından iyi gidiyor"))
        if q <= 40 and mut > 0.5: g.append((99, False, f"Yükselse de {'BIST' if b else 'ABD'} şirketlerinin çoğunun gerisinde"))
    g.sort(key=lambda x: -x[0]); d["arti"], d["eksi"] = list(dict.fromkeys(x[2] for x in g if x[1] and x[0] >= 12))[:4], list(dict.fromkeys(x[2] for x in g if not x[1] and x[0] >= 12))[:4]
    ekle(v, para, T, Fm, df.a, df.c, d)

def tekli(v, para, df, isaret, Fm, detay, temel_ad):
    tk = O.teknik(isaret); T, z = U.tek_yon(tk); s = tk.iloc[-1]; g = [(abs(z[c].iloc[-1] - 50), yon_iyi(c, s[c]), yon_cumle(c, s[c])) for c in U.YON if np.isfinite(s[c]) and yon_cumle(c, s[c])]; g.sort(key=lambda x: -x[0])
    d = {"yon": [[YON_AD[c], r(s[c], 4), r(z[c].iloc[-1], 0)] for c in U.YON if np.isfinite(s[c])], "klasik": klasik(df if len(df) > 60 else isaret), "oynaklik": r(100 * s.oynak, 0), "temel_ad": temel_ad, **detay}
    if len(df) > 63: d["destek"], d["direnc"] = r(df.l[-63:].min()), r(df.h[-63:].max())
    d["arti"], d["eksi"] = detay.get("_a", []) + [x[2] for x in g if x[1]][:3], detay.get("_e", []) + [x[2] for x in g if not x[1]][:3]; d.pop("_a", 0); d.pop("_e", 0); ekle(v, para, T, Fm, df.a, df.c, d, gecmis_temel=not detay.get("benzer"))

ESKI_S = yukle("puan_gecmis.json", {})
def olmadi(v, tip, e):
    """Bir varlık hesaplanamadıysa üç güne kadar önceki puanı "eski" işaretiyle kalır; diğer varlıklar etkilenmez."""
    import traceback; traceback.print_exc(); x = ESKI.get(v["ad"], {})
    if x.get("puan") is not None and ESKI_T and (SIMDI - ESKI_T).total_seconds() < 72 * 3600: VAR.append({**x, "eski": x.get("eski") or str(ESKI_T.date())}); SERI.update({v["ad"]: ESKI_S[v["ad"]]} if v["ad"] in ESKI_S else {})
    else: VAR.append({"ad": v["ad"], "tip": tip, "para": v["para"], "hata": repr(e)[:120]})
for v in LISTE:
    try:
        if v["yahoo"] not in F: raise RuntimeError("fiyat alınamadı")
        if v["tip"] in ("BIST", "ABD"): hisse(v)
        elif v["yahoo"] == "BTC-USD":
            m = V.btc_mvrv(); f = U.deger_btc(m); df = F["BTC-USD"]; x, q = m.iloc[-1], f.dropna().iloc[-1]
            tekli(v, "USD", df, df, f.reindex(df.index, method="ffill", limit=7), {"temel_detay": {"donem": str(m.index[-1].date()), "tablo": [["zincir", "Fiyat / ortalama alım maliyeti", sy(x, 2), sy(m[-1460:].median(), 2), r(q, 0)]]}, "_a" if q >= 50 else "_e": [f"Piyasa, bitcoin sahiplerinin ortalama maliyetinin {yz(abs(x - 1), 1)} {'altında' if x < 1 else 'üstünde'}; son dört yıla göre {'ucuz' if q >= 50 else 'pahalı'}"]}, "Zincir verisi")
        else:
            gc, dx, tn = F["GC=F"], F["DX-Y.NYB"].a, F["^TNX"].a; f = U.makro_altin(dx, tn); df = F[v["yahoo"]]; d3, f3 = dx.iloc[-1] / dx.iloc[-64] - 1, tn.iloc[-1] - tn.iloc[-64]
            c1 = f"Dolar endeksi 3 ayda {yz(d3, 1)} {'yükseldi' if d3 > 0 else 'geriledi'}"; c2 = f"ABD 10 yıllık faizi 3 ayda {sy(abs(f3), 2)} puan {'arttı' if f3 > 0 else 'düştü'}"
            tekli(v, "USD", df, gc, f.reindex(gc.index, method="ffill", limit=7), {"temel_detay": {"donem": str(dx.index[-1].date()), "tablo": [["makro", "Dolar endeksi (3 ay)", f"{'+' if d3 > 0 else '−'}{yz(d3, 1)}", None, None], ["makro", "ABD 10 yıllık faizi (3 ay)", f"{'+' if f3 > 0 else '−'}{sy(abs(f3), 2)} puan", None, None]]}, "_a": [c for c, x in ((c1, d3), (c2, f3)) if x < 0], "_e": [c for c, x in ((c1, d3), (c2, f3)) if x >= 0]}, "Dolar ve faiz")
    except Exception as e: olmadi(v, v["tip"], e)

# ---------- fon ----------
def fon_fiyat(kod):
    try:
        m = V.getir(f"https://fvt.com.tr/fonlar/yatirim-fonlari/{kod}").decode("utf-8", "replace").replace('\\"', '"'); g = {}
        for f, t in re.findall(r'"kod":"' + kod + r'","fiyat":"([\d.]+)","tarih":"(\d{4}-\d\d-\d\d)"', m): g.setdefault(t, float(f))
        if g: return g
    except Exception as e: print("fvt hata", e)
    try:
        m = V.getir(f"https://ekofin.net/fonlar/detay/{kod}").decode("utf-8", "replace").replace('\\"', '"'); x = re.search(r'"son_Fiyat":([\d.]+),"gunluk_Getiri":(-?[\d.]+),"fon_Kodu":"[A-Z0-9]+","İslem_Tarihi":"(\d{4}-\d\d-\d\d)', m)
        if x: return {x.group(3): float(x.group(1))}
    except Exception as e: print("ekofin hata", e)
    return {}
eski = yukle("gecmis.json", {}); GEC = {}
for v in LISTE:
    if v["yahoo"] in F: GEC[v["ad"]] = {str(t.date()): round(float(c), 4) for t, c in F[v["yahoo"]].c[-(1110 if v["tip"] == "kripto" else 800):].items()}
GEC["USDTRY"] = {str(t.date()): round(float(c), 4) for t, c in F["USDTRY=X"].c[-800:].items()}
for f in FON: g = {**eski.get(f["ad"], {}), **{t: round(x, 4) for t, x in fon_fiyat(f["kod"]).items()}}; GEC[f["ad"]] = dict(sorted(g.items())[-800:])
for k, g in eski.items(): GEC.setdefault(k, g)
yaz("gecmis.json", GEC)
for f in FON:
    try:
        kr = sum(w * F[s].a.pct_change() for s, w in f["benzer"].items()).dropna(); b = (1 + kr).cumprod(); b = (b * usd.reindex(b.index, method="ffill")).shift(1).dropna()
        g = pd.Series({pd.Timestamp(t): x for t, x in GEC[f["ad"]].items()}).sort_index(); z = b[b.index < g.index[0]]; tam = pd.concat([z * g.iloc[0] / z.iloc[-1], g]); df = pd.DataFrame({"h": tam, "l": tam, "c": tam, "a": tam, "v": 0.0})
        L = [(s, a, w) for s, a, w in icerik[f["kod"]] if s in PA["F"] and PA["F"][s].dropna().size]; W = sum(x[2] for x in L); q = pd.DataFrame({s: PA["F"][s].ffill(limit=5) for s, _, _ in L}); w_ = pd.Series({s: w for s, _, w in L}); Fm = ((q * w_).sum(axis=1) / (q.notna() * w_).sum(axis=1)).where(q.notna().sum(axis=1) >= min(3, len(L))) if L else None
        tek = {"kod": f["kod"], "benzer": True, "gercek_bas": str(g.index[0].date()), "temel_detay": {"donem": None, "kapsam": r(W, 0), "tablo": [["icerik", a, f"%{sy(w)}", None, r(PA["F"][s].dropna().iloc[-1], 0)] for s, a, w in L]}}
        gercek = pd.DataFrame({k: g for k in ("h", "l", "c", "a")}).assign(v=0.0); tekli({**f, "tip": "fon"}, f["para"], df, df, Fm.reindex(df.index, method="ffill", limit=7) if Fm is not None else None, tek, "İçindeki hisseler")
    except Exception as e: olmadi(f, "fon", e)

# ---------- aylık alım denemesi: aynı para, dört farklı kural ----------
def aylik():
    A_, S_ = {}, {}
    for v in LISTE + FON:
        ad = v["ad"]
        if ad not in SERI: continue
        s = pd.Series(SERI[ad]["p"], index=pd.to_datetime(SERI[ad]["t"]))
        c = F[v["yahoo"]].a if v.get("yahoo") else df_fon; A_[ad] = c / (usd.reindex(c.index, method="ffill") if v["para"] == "TL" else 1); S_[ad] = s
    ix = F["^GSPC"].index; P_ = pd.DataFrame(A_).reindex(ix, method="ffill", limit=7); S2 = pd.DataFrame(S_).reindex(ix, method="ffill", limit=7); ay = P_.index.to_series().groupby(P_.index.to_period("M")).min(); ay = ay[ay >= ix[-1] - pd.DateOffset(years=YIL)]
    ay = ay[[P_.loc[t].notna().sum() >= 8 and S2.loc[t].notna().sum() >= 8 for t in ay]]; son = P_.ffill().iloc[-1]; K = {"esit": [], "kural": [], "puan": [], "karma": []}; N = {k: pd.Series(0.0, index=P_.columns) for k in K}; C = {k: pd.Series(0.0, index=P_.columns) for k in K}; kasa = dict.fromkeys(K, 0.0); yat = 0
    for t in ay:
        i = ix.get_loc(t); f = P_.iloc[min(i + 1, len(ix) - 1)]; s = S2.iloc[i]; var = f.notna() & s.notna(); yat += 1
        for k in K:
            ort = C[k] / N[k].replace(0, np.nan); du = (1 - f / ort).where(lambda q: q > 0).fillna(0) * var
            w = {"esit": var * 1.0, "kural": du if du.sum() > 0 else var * 1.0, "puan": (s >= U.AL) * var * 1.0, "karma": (du if du.sum() > 0 else var * 1.0) * (s > U.SAT)}[k]
            p = 1.0 + kasa[k]; kasa[k] = 0.0
            if w.sum() <= 0: kasa[k] = p; continue
            x = p * w / w.sum(); N[k] += (x * (1 - MASRAF) / f).fillna(0); C[k] += x.fillna(0)
    return {"ay": yat, "bas": str(ay.iloc[0].date()), "varlik": int(P_.shape[1]), **{k: r(100 * ((N[k] * son).sum() + kasa[k]) / yat - 100, 1) for k in K}}
try: df_fon = df.a; AYLIK = aylik()
except Exception as e: import traceback; traceback.print_exc(); AYLIK = _e.get("aylik")

try: H.cevir([v["haber_detay"] for v in VAR if v.get("haber_detay")])
except Exception as e: print("çeviri yapılamadı", repr(e)[:150])

# ---------- sicil: her gün gerçekten verilen puan ----------
sic = yukle("sicil.json", {"bas": str(SIMDI.date()), "gun": {}}); bugun = (SIMDI + datetime.timedelta(hours=3)).strftime("%Y-%m-%d")
sic["gun"][bugun] = {v["ad"]: [v["puan"], v["teknik"], v["temel"], v["haber"], v["fiyat"]] for v in VAR if v.get("puan") is not None and not v.get("eski")}

if len(sic["gun"][bugun]) < 6: raise SystemExit("çoğu varlık için puan üretilemedi, dosyalar değiştirilmedi")
yaz("sicil.json", sic); VAR.sort(key=lambda v: -(v.get("puan") if v.get("puan") is not None else -1))
yaz("analiz.json", {"guncelleme": SIMDI.strftime("%Y-%m-%dT%H:%MZ"), "surum": 2, "agirlik": U.AGIRLIK, "esik": [U.SAT, U.AL], "sinama": SINAMA, "aylik": AYLIK, "varliklar": VAR}); yaz("puan_gecmis.json", SERI); yaz("puan.json", {"t": SIMDI.strftime("%Y-%m-%dT%H:%MZ"), "v": {v["ad"]: [v["puan"], v["bolge"]] for v in VAR if v.get("puan") is not None}})
print(json.dumps(SINAMA, ensure_ascii=False)); print("AYLIK", AYLIK)
