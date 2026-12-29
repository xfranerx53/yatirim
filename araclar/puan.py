"""Puan kuralları (0-100). Hisseler kendi piyasasındaki büyük şirketlerle sıralanır; altın, Bitcoin ve fon kendi geçmişine göre ölçülür.
Ağırlıklar elle, araştırmaya göre ve eşit tutulmuştur; kullanıcının varlıklarına göre ayarlanmamıştır. Bkz. arastirma.md"""
import numpy as np, pandas as pd
YON = ["mom12", "mom6", "o200", "o50_200", "egim", "zirve"]                       # uzun vadeli yön ve ivme
SUTUN = {"deger": {"fk": 1, "nakitf": 1, "dd": 1}, "karlilik": {"ozkar": 1, "marj": 1, "brutv": 1},
         "buyume": {"buyume": 1, "kard": 1, "marjd": 1}, "saglamlik": {"borc": -1, "cari": 1}}
AL, SAT = 60, 40
AGIRLIK = {"teknik": 0.50, "temel": 0.35, "haber": 0.15}

def sira(df): return df.rank(axis=1, pct=True).where(df.notna().sum(axis=1) >= 12)
def bilesik(L, en_az):
    """Sıraların ortalaması, sonra yeniden sıralama: 80 = şirketlerin %80'inden iyi."""
    n = sum(x.notna().astype(int) for x in L); o = sum(x.fillna(0) for x in L) / n.where(n >= en_az); return sira(o), o
def hisse_puan(M):
    """M: {ölçüt: gün x hisse tablosu} -> teknik, temel, sütunlar (0-100)"""
    T, _ = bilesik([sira(M[c]) for c in YON], 5); S = {}
    for ad, g in SUTUN.items():
        L = [sira(M[c] * y) for c, y in g.items() if c in M]; S[ad], _ = bilesik(L, 1 if len(L) < 3 else 2)
    F, _ = bilesik(list(S.values()), 3); return T * 100, F * 100, {k: v * 100 for k, v in S.items()}

def phi(z): return 0.5 * (1 + np.tanh(z * 0.8))
def tek_yon(tk):
    """Tek varlık için yön puanı: her ölçüt kendi oynaklığına bölünür."""
    s = tk.oynak.clip(lower=0.05); z = pd.DataFrame({"mom12": tk.mom12 / s, "mom6": tk.mom6 / (s * 0.65), "o200": tk.o200 / (s * 0.45), "o50_200": tk.o50_200 / (s * 0.35), "egim": tk.egim / (s * 0.10), "zirve": (tk.zirve - 1) / (s * 0.45) + 0.8})
    return phi(z).mean(axis=1).where(z.notna().sum(axis=1) >= 5) * 100, phi(z) * 100
def makro_altin(dolar, faiz):
    """Altın: dolar endeksi ve ABD 10 yıllık faizinin 3 aylık yönü (ikisi de ters)."""
    d = dolar.pct_change(63); f = faiz.diff(63); z = lambda x: x / x.rolling(1250, min_periods=500).std()
    return phi(-(z(d) + z(f).reindex(d.index, method="ffill")) / 1.4) * 100
def deger_btc(m):
    """Bitcoin: piyasa değeri / gerçekleşmiş değer. Geçmişine göre ne kadar düşükse o kadar ucuz."""
    return (1 - m.rolling(1460, min_periods=700).rank(pct=True)) * 100
def birlestir(p):
    """{'teknik': x, 'temel': y, 'haber': z} -> ağırlıklı toplam (olmayan parça atlanır)"""
    v = {k: x for k, x in p.items() if x is not None and np.isfinite(x)}; w = sum(AGIRLIK[k] for k in v)
    return sum(AGIRLIK[k] * v[k] for k in v) / w if w >= 0.4 else None
def topla(t, f):
    """Teknik ve temelin ağırlıklı ortalaması; o gün bilanço bilgisi yoksa yalnızca teknik."""
    w = AGIRLIK["teknik"] / (AGIRLIK["teknik"] + AGIRLIK["temel"]); return (t * w + f * (1 - w)).fillna(t)
