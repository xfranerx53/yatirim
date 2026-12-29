"""Ham veri: fiyatlar (Yahoo), BIST bilançoları (İş Yatırım), ABD bilançoları (SEC), fon içeriği (fvt), Bitcoin zincir verisi (CoinMetrics).
Hiçbiri anahtar istemez. İndirilenler onbellek/ klasöründe durur (depoya girmez, GitHub Actions önbelleğinde saklanır)."""
import json, os, re, time, gzip, datetime, threading, urllib.request, urllib.parse, urllib.error
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd

OB = "onbellek"; os.makedirs(OB, exist_ok=True)
UA, GENEL = {"User-Agent": "Mozilla/5.0"}, {"User-Agent": "yatirim-analiz/1.0"}
BUGUN = datetime.datetime.now(datetime.timezone.utc).date()

BIST = """AEFES AKSA AKSEN ALARK ARCLK ASELS ASTOR AYGAZ BIMAS BRISA BRSAN CCOLA CIMSA CLEBI DOAS DOHOL ECILC EGEEN ENJSA ENKAI EREGL FROTO GUBRF
HEKTS KARSN KCHOL KORDS KRDMD LOGO MAVI MGROS OTKAR OYAKC PETKM PGSUS SASA SELEC SISE SOKM TAVHL TCELL THYAO TKFEN TOASO TTKOM TTRAK TUPRS ULKER VESBE VESTL ZOREN ORZAX""".split()
ABD = """AAPL MSFT NVDA GOOGL AMZN META AVGO TSLA ORCL CRM ADBE AMD INTC QCOM TXN MU AMAT LRCX KLAC NOW INTU IBM CSCO ACN PANW SNPS CDNS ANET ADI MRVL ON MCHP WDC STX HPQ
LLY JNJ MRK ABBV PFE TMO ABT DHR AMGN GILD BMY ISRG VRTX REGN SYK WMT COST PG KO PEP MCD NKE SBUX HD LOW TGT DIS NFLX CMCSA XOM CVX COP SLB EOG OXY CAT DE HON GE BA LMT RTX UNP UPS FDX MMM EMR ETN
LIN SHW FCX NEM NUE VZ T TMUS NEE DUK SO UUUU UEC CDE HL AA CLF MP SNDK""".split()

# SEC şirket numaraları; her indirmede şirket kodu servisten doğrulanır
CIK = dict(zip(*[iter("""AAPL 320193 MSFT 789019 NVDA 1045810 GOOGL 1652044 AMZN 1018724 META 1326801 AVGO 1730168 TSLA 1318605 ORCL 1341439 CRM 1108524 ADBE 796343 AMD 2488 INTC 50863 QCOM 804328 TXN 97476 MU 723125 AMAT 6951 LRCX 707549 KLAC 319201 NOW 1373715 INTU 896878 IBM 51143 CSCO 858877 ACN 1467373 PANW 1327567 SNPS 883241 CDNS 813672 ANET 1596532 ADI 6281 MRVL 1835632 ON 1097864 MCHP 827054 WDC 106040 STX 1137789 HPQ 47217 LLY 59478 JNJ 200406 MRK 310158 ABBV 1551152 PFE 78003 TMO 97745 ABT 1800 DHR 313616 AMGN 318154 GILD 882095 BMY 14272 ISRG 1035267 VRTX 875320 REGN 872589 SYK 310764 WMT 104169 COST 909832 PG 80424 KO 21344 PEP 77476 MCD 63908 NKE 320187 SBUX 829224 HD 354950 LOW 60667 TGT 27419 DIS 1744489 NFLX 1065280 CMCSA 1166691 XOM 34088 CVX 93410 COP 1163165 SLB 87347 EOG 821189 OXY 797468 CAT 18230 DE 315189 HON 773840 GE 40545 BA 12927 LMT 936468 RTX 101829 UNP 100885 UPS 1090727 FDX 1048911 MMM 66740 EMR 32604 ETN 1551182 LIN 1707925 SHW 89800 FCX 831259 NEM 1164727 NUE 73309 VZ 732712 T 732717 TMUS 1283699 NEE 753308 DUK 1326160 SO 92122 UUUU 1385849 UEC 1334933 CDE 215466 HL 719413 AA 1675149 CLF 764065 MP 1801368 SNDK 2023554 PLTR 1321655 APP 1751008 CRWD 1535527 DELL 1571996 VRT 1674101 GEV 1996810 HPE 1645590 DDOG 1561550 SNOW 1640147 NET 1477333 LITE 1633978 COHR 820318 CIEN 936395 TER 97210 SMCI 1375365 AMKR 1047127 KEYS 1601046 APH 820313 GLW 24741 MPWR 1280452 FTNT 1262039 ZS 1713683 WDAY 1327811 UBER 1543151 ADSK 769397 TEAM 1650372 ENTG 1101302 MKSI 1049502 CRUS 772406 SWKS 4127 NXPI 1413447""".split())] * 2))

def getir(url, basliklar=UA, veri=None, deneme=4, sure=60):
    for i in range(deneme):
        try: return urllib.request.urlopen(urllib.request.Request(url, headers=basliklar, data=veri), timeout=sure).read()
        except urllib.error.HTTPError as e:
            if e.code == 404 or i == deneme - 1: raise
        except Exception:
            if i == deneme - 1: raise
        time.sleep(2 + 4 * i)

def sakla(ad, veri):
    with gzip.open(f"{OB}/{ad}.json.gz", "wt", encoding="utf-8") as f: json.dump(veri, f, separators=(",", ":"))
def oku(ad):
    try:
        with gzip.open(f"{OB}/{ad}.json.gz", "rt", encoding="utf-8") as f: return json.load(f)
    except Exception: return None

def son_bilinen(ad, f, bos=None):
    """Kaynağa ulaşılamazsa ya da boş dönerse son başarılı veriyi kullanır; tek kaynak bütün analizi durdurmaz."""
    try:
        x = f()
        if x: sakla(ad, x); return x
        print("kaynak boş döndü:", ad)
    except Exception as e: print("kaynağa ulaşılamadı:", ad, repr(e)[:120])
    x = oku(ad); return bos if x is None else x

# ---------- fiyat ----------
def fiyat(sem, yil=15):
    """Günlük tablo: h l c (bölünme düzeltilmiş), a (temettü dahil), v; df.attrs['bol'] = {tarih: oran}"""
    d = json.loads(getir(f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sem)}?range={yil}y&interval=1d&events=div%2Csplit"))["chart"]["result"][0]
    q = d["indicators"]["quote"][0]; adj = d["indicators"].get("adjclose", [{}])[0].get("adjclose") or q["close"]
    ofs = d["meta"].get("gmtoffset", 0)
    ix = pd.to_datetime([datetime.datetime.fromtimestamp(t + ofs, datetime.timezone.utc).date() for t in d["timestamp"]])
    df = pd.DataFrame({"h": q["high"], "l": q["low"], "c": q["close"], "a": adj, "v": q["volume"]}, index=ix, dtype=float).dropna(subset=["h", "l", "c", "a"])
    df = df[~df.index.duplicated(keep="last")].sort_index(); df = df[df.c > 0]
    if sem.endswith(".IS"):                      # BIST günlük sınırını aşan sıçrama = işlenmemiş sermaye artırımı; geriye doğru düzelt
        for k in ("c", "a"):
            r = df[k] / df[k].shift(1); kotu = r[(r < 0.7) | (r > 1.45)].index
            for t in kotu:
                o = r[t]; once = df.index < t; df.loc[once, [k] + (["h", "l"] if k == "c" else [])] *= o
    df.attrs["bol"] = {datetime.datetime.fromtimestamp(x["date"], datetime.timezone.utc).date().isoformat(): x["numerator"] / x["denominator"] for x in d.get("events", {}).get("splits", {}).values()}
    df.attrs["temettu"] = {datetime.datetime.fromtimestamp(x["date"], datetime.timezone.utc).date().isoformat(): x["amount"] for x in d.get("events", {}).get("dividends", {}).values()}
    return df

def fiyatlar(semboller, yil=15, isci=4):
    out = {}
    def f(s):
        try: out[s] = fiyat(s, yil)
        except Exception as e: print("fiyat yok", s, repr(e)[:100])
        time.sleep(0.15)
    with ThreadPoolExecutor(isci) as ex: list(ex.map(f, semboller))
    return out

# ---------- BIST bilançosu ----------
KALEM = {"1A": "donen", "1AA": "nakit", "1AB": "finyat", "1BL": "varlik", "2A": "kvyuk", "2AA": "kvborc", "2BA": "uvborc", "2O": "ozkaynak", "2OA": "sermaye", "2OCF": "dnet",
         "3C": "satis", "3D": "brut", "3DF": "faaliyet", "3Z": "net", "4B": "amort", "4C": "isletme", "4CAI": "yatirim", "4CB": "fcf", "1AF": "stok", "1AC": "alacak"}
def _isy(kod, donemler):
    q = {"companyCode": kod, "exchange": "TRY", "financialGroup": "XI_29"}
    for i in range(4): y, p = donemler[min(i, len(donemler) - 1)]; q[f"year{i+1}"] = y; q[f"period{i+1}"] = p
    m = getir("https://www.isyatirim.com.tr/_layouts/15/IsYatirim.Website/Common/Data.aspx/MaliTablo?" + urllib.parse.urlencode(q), {**UA, "X-Requested-With": "XMLHttpRequest"}, sure=90)
    L = json.loads(m).get("value") or []; out = {}
    for i, (y, p) in enumerate(donemler):
        d = {}
        for x in L:
            k = KALEM.get(x["itemCode"])
            if k is None and "serbest nakit" in (x["itemDescTr"] or "").lower(): k = "fcf"
            if k is None and "sabit sermaye yat" in (x["itemDescTr"] or "").lower(): k = "yatirim"
            if k:
                try: d[k] = float(x[f"value{i+1}"])
                except (TypeError, ValueError): pass
        if d.get("varlik") and d.get("ozkaynak") is not None and d.get("satis") is not None: out[f"{y}-{p:02d}"] = d
    return out
def son_donemler(n):
    y, p = BUGUN.year, (BUGUN.month - 1) // 3 * 3
    L = []
    while len(L) < n:
        if p == 0: y, p = y - 1, 12
        L.append((y, p)); p -= 3
    return L
# Yeni halka arzda İş Yatırım geçen yılın ara dönemini vermiyor. ORZAX 2025/9 rakamları şirketin 9 Kasım 2026 tarihli raporundaki kıyas sütunu.
# _izah: izahname tabloları (2023-2025) Mart 2026 alım gücüyle; Aralık 2025'ten Mart 2026'ya TÜFE oranı.
EK = {"ORZAX": {"_izah": 1.1004, "2025-09": {"satis": 5836417044.0, "faaliyet": 1924218421.0, "net": 801982172.0}}}
def bist_bilanco(kodlar, ilk=2015, isci=5, gun=7):
    """{kod: {"2026-09": {...}}}. Eksikler indirilir; son dört dönem ile son iki yıl sonu haftada bir tazelenir
    (İş Yatırım yıl sonu tablolarını yeni dönem geldikçe o dönemin alım gücüne çeviriyor; bkz. olcut.bist_duzelt)."""
    ob = oku("bist2") or {}; kilit = threading.Lock(); isler = []; bug = BUGUN.toordinal()
    ad = lambda x: f"{x[0]}-{x[1]:02d}"; D = son_donemler((BUGUN.year - ilk + 1) * 4); taze = set(D[:4]) | set([x for x in D if x[1] == 12][:2])
    yeni_yay = [x for x in D[:2]]                      # açıklanmış olabilecek en yeni dönemler
    if ob.get("THYAO"):                                # THY'nin yıl sonu değeri değiştiyse endeksleme değişmiştir: hepsini tazele
        y = [x for x in D if x[1] == 12][0]
        try:
            r = _isy("THYAO", [y])
            if r and ob["THYAO"].get(ad(y)) and abs(r[ad(y)]["varlik"] / ob["THYAO"][ad(y)]["varlik"] - 1) > 1e-6: gun = 0; print("yıl sonu endekslemesi değişmiş, hepsi tazeleniyor")
        except Exception as e: print("THYAO denetimi", repr(e)[:80])
    for k in kodlar:
        d = ob.setdefault(k, {}); bos = set(d.get("_yok", [])); eskidi = bug - d.get("_t", 0) >= gun
        gerek = [x for x in D if (ad(x) not in d and ad(x) not in bos and (eskidi or x not in taze)) or (eskidi and x in taze)]
        isler += [(k, gerek[i:i + 4]) for i in range(0, len(gerek), 4)]
    def f(i):
        k, g = i
        try: r = _isy(k, g)
        except Exception as e: print("bilanço yok", k, g[0], repr(e)[:80]); return
        eski = {ad((y, p)) for y, p in g if (BUGUN - datetime.date(y + p // 12, p % 12 + 1, 1)).days > 150}
        with kilit: ob[k].update(r); ob[k]["_yok"] = sorted(set(ob[k].get("_yok", [])) | (eski - set(r))); ob[k]["_t"] = bug
    t = time.time()
    with ThreadPoolExecutor(isci) as ex: list(ex.map(f, isler))
    print(f"BIST bilanço: {len(isler)} istek, {time.time()-t:.0f} sn"); sakla("bist2", ob)
    for k, e in EK.items():                            # önbelleğe yazılmaz; kaynak dönemi kendisi verirse onun rakamı geçerlidir
        if k in ob: ob[k] = {**e, **ob[k]}
    return ob

def bist_yayin(donem):
    """Bilançonun en geç bilinebileceği gün (ihtiyatlı). Enflasyon muhasebesine geçişte süreler uzatılmıştı."""
    y, p = map(int, donem.split("-")); son = datetime.date(y + p // 12, p % 12 + 1, 1)
    gun = {"2023-12": 150, "2024-03": 90, "2024-06": 90}.get(donem, 80 if p == 12 else 48)
    return (son + datetime.timedelta(days=gun)).isoformat()

# ---------- ABD bilançosu (SEC) ----------
AKIS = {"satis": ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueNet", "SalesRevenueGoodsNet"],
        "brut": ["GrossProfit"], "maliyet": ["CostOfRevenue", "CostOfGoodsAndServicesSold", "CostOfGoodsSold"], "faaliyet": ["OperatingIncomeLoss"], "net": ["NetIncomeLoss", "ProfitLoss"],
        "isletme": ["NetCashProvidedByUsedInOperatingActivities", "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"],
        "yatirim": ["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets"], "hisse": ["WeightedAverageNumberOfDilutedSharesOutstanding", "WeightedAverageNumberOfSharesOutstandingBasic", "WeightedAverageNumberOfShareOutstandingBasicAndDiluted"]}
STOK = {"varlik": ["Assets"], "ozkaynak": ["StockholdersEquity", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"], "nakit": ["CashAndCashEquivalentsAtCarryingValue", "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents"],
        "finyat": ["MarketableSecuritiesCurrent", "ShortTermInvestments", "MarketableSecurities", "AvailableForSaleSecuritiesDebtSecuritiesCurrent", "DebtSecuritiesCurrent", "DebtSecuritiesAvailableForSaleExcludingAccruedInterestCurrent", "HeldToMaturitySecuritiesCurrent", "DebtSecuritiesHeldToMaturityAmortizedCostAfterAllowanceForCreditLossCurrent"],
        "hissefin": ["EquitySecuritiesFvNi"], "rayic": ["AssetsFairValueDisclosure"], "stok": ["InventoryNet"], "alacak": ["AccountsReceivableNetCurrent", "ReceivablesNetCurrent"], "uvborc": ["LongTermDebtNoncurrent", "LongTermDebt"], "kvborc": ["LongTermDebtCurrent", "DebtCurrent", "ShortTermBorrowings"],
        "donen": ["AssetsCurrent"], "kvyuk": ["LiabilitiesCurrent"]}
gn = lambda s: datetime.date.fromisoformat(s).toordinal()
def _sec_ayikla(d):
    g = d["facts"].get("us-gaap", {}); A, S = {}, {}
    for ad, L in AKIS.items():
        b = {}
        for sira, k in enumerate(L):
            for br, rows in g.get(k, {}).get("units", {}).items():
                if br not in ("USD", "shares"): continue
                for x in rows:
                    if "start" not in x or x["form"] not in ("10-Q", "10-K", "10-Q/A", "10-K/A", "10-KT"): continue
                    a = (x["start"], x["end"]); e = b.get(a)
                    if e is None or (sira == e[2] and x["filed"] < e[1]): b[a] = [x["val"], x["filed"], sira]
                    elif sira != e[2] and ad == "satis" and x["val"] > e[0] * 1.02: b[a] = [x["val"], min(x["filed"], e[1]), sira]
        A[ad] = b
    for ad, L in STOK.items():
        b = {}
        for sira, k in enumerate(L):
            for x in g.get(k, {}).get("units", {}).get("USD", []):
                if "start" in x or x["form"] not in ("10-Q", "10-K", "10-Q/A", "10-K/A", "10-KT"): continue
                e = b.get(x["end"])
                if e is None or (sira == e[2] and x["filed"] < e[1]): b[x["end"]] = [x["val"], x["filed"], sira]
        S[ad] = b
    donem = {}
    ana = A["net"] or A["satis"]; uclar = sorted({e for (_, e) in ana})
    def ttm(ad, E):
        b = A[ad]; L = [(gn(e) - gn(s), s, e) for (s, e) in b if abs(gn(e) - gn(E)) <= 3]
        L = [x for x in L if x[0] <= 380]
        if not L: return None
        u, s, e = max(L); v, dos, _ = b[(s, e)]
        if u >= 340: return v, dos
        onc = [(abs(gn(e) - gn(e2) - 364) + abs((gn(e2) - gn(s2)) - u), (s2, e2)) for (s2, e2) in b if 350 <= gn(e) - gn(e2) <= 380 and abs((gn(e2) - gn(s2)) - u) <= 12]
        yil = [(abs(gn(s) - gn(e2) - 1), (s2, e2)) for (s2, e2) in b if gn(e2) - gn(s2) >= 340 and gn(e2) - gn(s2) <= 380 and abs(gn(s) - gn(e2) - 1) <= 10]
        if not onc or not yil: return None
        return b[min(yil)[1]][0] + v - b[min(onc)[1]][0], dos
    def ceyrek(ad, E):
        b = A[ad]; L = [(s, e) for (s, e) in b if abs(gn(e) - gn(E)) <= 3 and 75 <= gn(e) - gn(s) <= 105]
        return b[L[0]] if L else None
    for E in uclar:
        n = ttm("net", E)
        if not n: continue
        o = {"net": n[0], "yayin": n[1]}
        for ad in ("satis", "brut", "maliyet", "faaliyet", "isletme", "yatirim"):
            x = ttm(ad, E)
            if x: o[ad] = x[0]
        h = ceyrek("hisse", E) or next((A["hisse"][k] for k in sorted(A["hisse"], reverse=True) if abs(gn(k[1]) - gn(E)) <= 3), None)
        if h: o["hisse"], o["hisse_t"] = h[0], h[1]
        for ad, b in S.items():
            y = [k for k in b if abs(gn(k) - gn(E)) <= 3]
            if y: o[ad] = b[y[0]][0]; o["_" + ad] = b[y[0]][2]
        # Kısa vadeli menkul kıymetler: bazı şirketler toplamı ayrı etiketle vermiyor. Hisse kısmı eklenir ya da rayiç değer notu kullanılır;
        # ikisi de dönen varlıkların nakit, stok ve alacak dışında kalanını aşamaz.
        if o.get("donen"):
            kalan = max(0, o["donen"] - o.get("nakit", 0) - o.get("stok", 0) - o.get("alacak", 0))
            if "finyat" in o and o["_finyat"] >= 3 and "hissefin" in o: o["finyat"] = max(o["finyat"], min(kalan, o["finyat"] + o["hissefin"]))
            elif "finyat" not in o and "rayic" in o and o.get("varlik") and kalan > 0.1 * o["varlik"]: o["finyat"] = min(kalan, o["rayic"])
        o = {a: b for a, b in o.items() if a[0] != "_" and a not in ("hissefin", "rayic", "stok", "alacak")}
        if "brut" not in o and "maliyet" in o and "satis" in o: o["brut"] = o["satis"] - o["maliyet"]
        if "isletme" in o: o["fcf"] = o["isletme"] - o.get("yatirim", 0)
        if o.get("varlik") and o.get("satis") is not None and o.get("ozkaynak") is not None: donem[E] = o
    return donem
def abd_bilanco(kodlar, tazele=(), gun=7, isci=3):
    ob = oku("abd2") or {"_t": {}}; bug = BUGUN.toordinal()
    gerek = [k for k in kodlar if k in CIK and (k not in ob or k in tazele or bug - ob["_t"].get(k, 0) >= gun)]
    def f(k):
        no = int(CIK[k])
        try:
            if k not in ob:                      # ilk kez: numara gerçekten bu şirketin mi?
                t = json.loads(getir(f"https://data.sec.gov/submissions/CIK{no:010d}.json", GENEL))["tickers"]
                if k not in t: print("SEC numarası uyuşmuyor", k, t[:4]); return
            ob[k] = _sec_ayikla(json.loads(getir(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{no:010d}.json", GENEL))); ob["_t"][k] = bug
        except Exception as e: print("SEC yok", k, repr(e)[:100])
        time.sleep(0.4)
    with ThreadPoolExecutor(isci) as ex: list(ex.map(f, gerek))
    print(f"SEC: {len(gerek)} şirket"); sakla("abd2", ob); return ob

# ---------- diğer ----------
def fon_icerik(kod):
    """Fonun içindeki hisseler: [(sembol, ad, ağırlık %)]"""
    t = getir(f"https://fvt.com.tr/fonlar/yatirim-fonlari/{kod}").decode("utf-8", "replace")
    r = re.findall(r'<td[^>]*>([A-Z][A-Z0-9.\-]{0,9})</td><td[^>]*>([^<]{2,80})</td><td[^>]*>%(?:<!-- -->)?([\d.,]+)</td>', t); g = {}
    for s, a, w in r: g.setdefault(s, (s, a, float(w.replace(".", "").replace(",", ".")) if "," in w else float(w)))
    return sorted(g.values(), key=lambda x: -x[2])
def _mvrv():
    L, url = [], "https://community-api.coinmetrics.io/v4/timeseries/asset-metrics?assets=btc&metrics=CapMVRVCur&frequency=1d&page_size=10000&start_time=2011-01-01"
    while url: d = json.loads(getir(url, GENEL)); L += d["data"]; url = d.get("next_page_url")
    return {x["time"][:10]: float(x["CapMVRVCur"]) for x in L if x.get("CapMVRVCur")}
def btc_mvrv():
    d = son_bilinen("mvrv", _mvrv, {}); return pd.Series({pd.Timestamp(k): v for k, v in d.items()}, dtype=float).sort_index()
