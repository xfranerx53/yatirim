"""Haberler: Google Haberler (Türkçe ve İngilizce), Yahoo Finans, KAP. Yorum: yatirim-haber Worker'ı (Cloudflare yapay zekâsı).
Yapay zekâya ulaşılamazsa haber puanı üretilmez; toplam puan teknik ve temelle hesaplanır."""
import json, os, re, time, math, html, datetime, urllib.request, urllib.parse, urllib.error, email.utils
import xml.etree.ElementTree as ET
import veri as V
from veri import getir, UA
SIMDI = lambda: datetime.datetime.now(datetime.timezone.utc)
ADRES, GUN = "https://yatirim-haber.xfranerxx.workers.dev/yorumla", 14
sade = lambda s: re.sub(r"[^a-z0-9ğüşıöç ]", "", re.sub(r"\s+", " ", (s or "").replace("İ", "i").replace("I", "ı").lower())).strip()

def rss(url, yahoo=False):
    out = []
    try: kok = ET.fromstring(getir(url, UA, deneme=2, sure=30))
    except Exception as e: print("rss", url[:90], repr(e)[:80]); return out
    for it in kok.iter("item"):
        b = html.unescape((it.findtext("title") or "").strip()); k = it.find("{*}source"); k = k.text if k is not None else ("Yahoo Finans" if yahoo else "")
        if k and b.endswith(" - " + k): b = b[:-(len(k) + 3)]
        try: t = email.utils.parsedate_to_datetime(it.findtext("pubDate"))
        except Exception: continue
        ac = re.sub(r"<[^>]+>", " ", html.unescape(it.findtext("description") or "")) if yahoo else ""
        out.append({"baslik": b, "link": it.findtext("link"), "kaynak": k, "t": t.astimezone(datetime.timezone.utc), "ozet": re.sub(r"\s+", " ", ac).strip()[:320]})
    return out

_kap = None
def kap(kod):
    """KAP bildirimleri (son 30 gün, rutin devre kesici vb. hariç)."""
    global _kap
    if _kap is None:
        _kap = []; b = SIMDI().date()
        for i in range(0, 30, 6):
            g = {"fromDate": str(b - datetime.timedelta(days=i + 5)), "toDate": str(b - datetime.timedelta(days=i)), "mkkMemberOidList": [], "disclosureClass": ""}
            for c in ("ODA", "FR"):
                try: _kap += json.loads(getir("https://www.kap.org.tr/tr/api/disclosure/members/byCriteria", {**UA, "Content-Type": "application/json"}, json.dumps({**g, "disclosureClass": c}).encode(), deneme=2))
                except Exception as e: print("KAP", i, c, repr(e)[:80])
                time.sleep(0.5)
        print("KAP bildirimi", len(_kap))
    out, g = [], set()
    for x in _kap:
        if kod not in re.split(r"[,\s]+", x.get("stockCodes") or "") or x["disclosureIndex"] in g: continue
        k, s = x.get("subject") or "", x.get("summary") or ""
        if re.search(r"Sorumluluk Beyanı|Faaliyet Raporu|Devre Kesici|Şirket Genel Bilgi", k): continue
        g.add(x["disclosureIndex"]); t = datetime.datetime.strptime(x["publishDate"], "%d.%m.%Y %H:%M:%S").replace(tzinfo=datetime.timezone(datetime.timedelta(hours=3))).astimezone(datetime.timezone.utc)
        out.append({"baslik": f"{k}: {s}" if s and sade(s) != sade(k) else k, "link": f"https://www.kap.org.tr/tr/Bildirim/{x['disclosureIndex']}", "kaynak": "KAP", "t": t, "ozet": "", "kap": True})
    return out

GENEL_TR = ["https://www.bloomberght.com/rss", "https://www.dunya.com/rss", "https://www.aa.com.tr/tr/rss/default?cat=ekonomi", "https://www.trthaber.com/ekonomi_articles.rss", "https://www.haberturk.com/rss/ekonomi.xml",
            "https://www.ekonomim.com/rss", "https://www.borsagundem.com.tr/rss", "https://www.ekonomist.com.tr/rss", "https://www.cnnturk.com/feed/rss/ekonomi/news"]
KRIPTO = ["https://cointelegraph.com/rss", "https://uzmancoin.com/feed/", "https://www.btchaber.com/feed/"]
_havuz, _google = {}, [True]
def havuz(L):
    out = []
    for u in L:
        if u not in _havuz: _havuz[u] = rss(u)
        for h in _havuz[u]: h["kaynak"] = h["kaynak"] or re.sub(r"^(www|feeds?)\.", "", urllib.parse.urlparse(u).netloc)
        out += [dict(h) for h in _havuz[u]]
    return out
def google(q, dil):
    """Google sınır koyduğunda (429/503) o çalıştırmada bir daha denenmez; diğer kaynaklar yeterli."""
    if not _google[0]: return []
    u = f"https://news.google.com/rss/search?q={urllib.parse.quote(q + f' when:{GUN}d')}&" + ("hl=tr&gl=TR&ceid=TR:tr" if dil == "tr" else "hl=en-US&gl=US&ceid=US:en")
    try: urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=30).close()
    except urllib.error.HTTPError as e:
        if e.code in (429, 503): _google[0] = False; print("Google Haberler sınırladı, bu turda kullanılmıyor")
        return []
    except Exception: return []
    time.sleep(1); return rss(u)
def bing(q, dil):
    L = rss(f"https://www.bing.com/news/search?q={urllib.parse.quote(q)}&format=rss&" + ("setlang=tr&cc=tr" if dil == "tr" else "setlang=en&cc=us")); time.sleep(0.5)
    for h in L:
        g = urllib.parse.parse_qs(urllib.parse.urlparse(h["link"] or "").query).get("url")
        if g: h["link"] = g[0]
        h["kaynak"] = h["kaynak"] or re.sub(r"^www\.", "", urllib.parse.urlparse(h["link"] or "").netloc)
    return L
def topla(v, en=20):
    L = havuz(GENEL_TR + (KRIPTO if v["ad"] == "BTC" else []) + (["https://www.world-nuclear-news.org/rss"] if v["ad"] == "UUUU" else []))
    for dil in ("tr", "en"):
        for q in v.get("haber_" + dil, []): L += bing(q, dil) + google(q, dil)
    for s in v.get("haber_yahoo", []) + ([v["yahoo"]] if v.get("tip") == "ABD" else []): L += rss(f"https://feeds.finance.yahoo.com/rss/2.0/headline?s={urllib.parse.quote(s)}&region=US&lang=en-US", True)
    if v.get("tip") == "ABD": L += [dict(h, kaynak="Seeking Alpha") for h in rss(f"https://seekingalpha.com/api/sa/combined/{v['yahoo']}.xml")]
    if v.get("tip") == "BIST": L += kap(v["ad"])
    sinir = SIMDI() - datetime.timedelta(days=GUN); a = re.compile(v["anahtar"], re.I); S, kume = [], []
    for h in sorted(L, key=lambda h: h["t"], reverse=True):
        if h["t"] < sinir or not (h.get("kap") or a.search(h["baslik"])): continue
        if len(re.findall(r"\b[A-Z]{4,5}\b", h["baslik"])) >= 4: continue           # çok hisseli liste haberi
        w = set(sade(h["baslik"]).split())
        if len(w) < 3 or any(len(w & k) / max(1, min(len(w), len(k))) > 0.6 for k in kume): continue   # aynı haberin tekrarı
        kume.append(w); S.append(h)
    K = [h for h in S if h.get("kap")][:8]; D = [h for h in S if not h.get("kap")]
    # son günlerin haberi öne; aynı kaynaktan en çok 3
    say, D2 = {}, []
    for h in D:
        if say.get(h["kaynak"], 0) < 3: say[h["kaynak"]] = say.get(h["kaynak"], 0) + 1; D2.append(h)
    return sorted(K + D2[: en - len(K)], key=lambda h: h["t"], reverse=True)

_jeton = [None, 0]
def jeton():
    if time.time() - _jeton[1] > 240:
        r = json.loads(urllib.request.urlopen(urllib.request.Request(os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"] + "&audience=yatirim-haber", headers={"Authorization": "Bearer " + os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]}), timeout=30).read())
        _jeton[:] = [r["value"], time.time()]
    return _jeton[0]
def yorumla(aciklama, L, model=None):
    g = {"varlik": aciklama, "haberler": [{"baslik": h["baslik"], "ozet": h["ozet"], "kaynak": h["kaynak"], "tarih": h["t"].date().isoformat()} for h in L]}
    if model: g["model"] = model
    for i in range(3):
        try: return json.loads(urllib.request.urlopen(urllib.request.Request(ADRES, method="POST", data=json.dumps(g).encode(), headers={"User-Agent": "yatirim-analiz/1.0", "Content-Type": "application/json", "Authorization": "Bearer " + jeton()}), timeout=180).read())
        except urllib.error.HTTPError as e: print("yorum hata", e.code, e.read()[:500].decode("utf-8", "replace"))
        except Exception as e: print("yorum hata", repr(e)[:150])
        time.sleep(5)
    return None
ING = re.compile(r"\b(the|to|of|in|as|and|for|is|are|on|with|after|its|from|at|by|this|will|why|how|what|a|an|stock|stocks|shares|price|prices|gold|says|new|market)\b", re.I); TRH = re.compile(r"[ığşİĞŞ]|\b([Vv]e|[İi]le|[Bb]ir|[Bb]u|[Hh]isse|[Hh]isseleri|[Bb]orsa|[Mm]ilyar|[Mm]ilyon|[Yy]eni|[Ss]on)\b")
def ingilizce(b): return not TRH.search(b) and (len(ING.findall(b)) >= 1 or len(b.split()) >= 6)
RK = lambda s: {re.sub(r"\D", "", x) for x in re.findall(r"\d[\d.,]*", s)}
def rakam_ayni(a, b): return RK(b) <= RK(a)              # çeviride başlıkta olmayan bir sayı varsa çeviri kullanılmaz
def cevir(HB):
    """Yabancı başlıkları Türkçeye çevirir (tr alanı). Çevrilenler önbellekte tutulur, aynı başlık ikinci kez sorulmaz."""
    ob = V.oku("ceviri") or {}; H = [h for x in HB for h in x["haberler"] if ingilizce(h["baslik"])]; yeni = sorted({h["baslik"] for h in H} - set(ob))
    for i in range(0, len(yeni), 20):
        L = yeni[i:i + 20]
        try:
            r = json.loads(urllib.request.urlopen(urllib.request.Request(ADRES.replace("/yorumla", "/cevir"), method="POST", data=json.dumps({"basliklar": L}).encode(), headers={"User-Agent": "yatirim-analiz/1.0", "Content-Type": "application/json", "Authorization": "Bearer " + jeton()}), timeout=180).read())
            ob.update({a: b for a, b in zip(L, r["c"]) if b}); print("çeviri", len(L), r["model"], flush=True)
        except urllib.error.HTTPError as e: print("çeviri hata", e.code, e.read()[:300].decode("utf-8", "replace"))
        except Exception as e: print("çeviri hata", repr(e)[:150])
    for h in H:
        if ob.get(h["baslik"], "").lower() not in ("", h["baslik"].lower()) and rakam_ayni(h["baslik"], ob[h["baslik"]]): h["tr"] = ob[h["baslik"]]
    V.sakla("ceviri", dict(list(ob.items())[-3000:]))
def puan(L):
    """0-100: önem ve tazelik ağırlıklı etki. Aynı olayı anlatan haberler bir kez sayılır; haber azsa 50'ye yaklaşır."""
    O = {}
    for i, h in enumerate(L):
        if not h.get("ilgili"): continue
        w = h["onem"] * 0.5 ** ((SIMDI() - h["t"]).total_seconds() / 86400 / 5) * (1.3 if h.get("kap") else 1); k = h.get("olay") or f"t{i}"
        if k not in O or w * (1 + abs(h["etki"])) > O[k][0] * (1 + abs(O[k][1])): O[k] = (w, h["etki"])
    n = sum(w for w, _ in O.values()); return round(50 + 50 * sum(w * e / 2 for w, e in O.values()) / (n + 3)) if n else 50
def analiz(v, model=None):
    L = topla(v)
    if not L: return {"puan": None, "ozet": "Son iki haftada haber bulunamadı.", "olumlu": "", "risk": "", "haberler": []}
    y = yorumla(v["aciklama"], L, model)
    if y:
        g = {x["no"]: x for x in y["haberler"]}
        for i, h in enumerate(L, 1): h.update({k: g[i][k] for k in ("ilgili", "etki", "onem", "olay", "neden")} if i in g else {"ilgili": False, "etki": 0, "onem": 1, "olay": 0, "neden": ""})
    out = {"puan": puan(L) if y else None, "ozet": y["ozet"] if y else "", "olumlu": y["olumlu"] if y else "", "risk": y["risk"] if y else "", "model": y["model"].split("/")[-1] if y else None,
           "haberler": [{k: (h[k].strftime("%Y-%m-%dT%H:%MZ") if k == "t" else h[k]) for k in ("baslik", "link", "kaynak", "t", "ilgili", "etki", "onem", "neden", "tr") if k in h} for h in L]}
    return out
