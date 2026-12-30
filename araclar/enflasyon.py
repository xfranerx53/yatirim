"""Son açıklanan resmî yıllık enflasyon -> enflasyon.json. TL: TCMB'nin yayımladığı TÜİK TÜFE tablosu. Dolar: ABD Çalışma Bakanlığı (BLS) CPI-U.
Kaynağa ulaşılamazsa ya da rakam mantıksızsa eski değer kalır. Uygulama bunu Ayarlar'da gösterir; kullanıcı isterse kullanır."""
import html, json, re, urllib.request
def getir(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0", "Accept-Language": "tr"}), timeout=60).read()
def tl():
    s = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(getir("https://www.tcmb.gov.tr/wps/wcm/connect/TR/TCMB+TR/Main+Menu/Istatistikler/Enflasyon+Verileri/Tuketici+Fiyatlari").decode("utf-8", "replace"))))
    L = [(f"{y}-{a}", float(o.replace(",", "."))) for a, y, o in re.findall(r"\b(0[1-9]|1[0-2])-(20\d\d) (-?\d+[.,]\d+)", s)]
    print("TCMB", L[:3] or s[:300]); return max(L)
def usd():
    d = json.loads(getir("https://api.bls.gov/publicAPI/v1/timeseries/data/CUUR0000SA0"))
    v = {f'{x["year"]}-{x["period"][1:]}': float(x["value"]) for x in d["Results"]["series"][0]["data"] if x["period"][1:] in {f"{i:02d}" for i in range(1, 13)} and re.fullmatch(r"[\d.]+", x["value"])}
    L = [(t, round((v[t] / v[f"{int(t[:4]) - 1}{t[4:]}"] - 1) * 100, 1)) for t in sorted(v) if f"{int(t[:4]) - 1}{t[4:]}" in v]
    print("BLS", L[-3:]); return L[-1]
try: E = json.load(open("enflasyon.json"))
except Exception: E = {}
for ad, f, ust in (("tl", tl, 200), ("usd", usd, 30)):
    try:
        ay, o = f()
        if -5 < o < ust and ay >= E.get(ad, {}).get("ay", ""): E[ad] = {"oran": o, "ay": ay}
        else: print("reddedildi", ad, ay, o)
    except Exception as e: print("alınamadı", ad, repr(e)[:200])
json.dump(E, open("enflasyon.json", "w"), separators=(",", ":")); print(E)
