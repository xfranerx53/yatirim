"""Haberler: Google Haberler (Türkçe ve İngilizce), Yahoo Finans, KAP. Yorum: yatirim-haber Worker'ı (Cloudflare yapay zekâsı).
Yapay zekâya ulaşılamazsa haber puanı üretilmez; toplam puan teknik ve temelle hesaplanır."""
import json, os, re, time, math, html, datetime, urllib.request, urllib.parse, urllib.error, email.utils
import xml.etree.ElementTree as ET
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

def topla(v, en=20):
    L = []
    for q in v.get("haber_tr", []): L += rss(f"https://news.google.com/rss/search?q={urllib.parse.quote(q + f' when:{GUN}d')}&hl=tr&gl=TR&ceid=TR:tr"); time.sleep(0.4)
    for q in v.get("haber_en", []): L += rss(f"https://news.google.com/rss/search?q={urllib.parse.quote(q + f' when:{GUN}d')}&hl=en-US&gl=US&ceid=US:en"); time.sleep(0.4)
    if v.get("tip") == "ABD": L += rss(f"https://feeds.finance.yahoo.com/rss/2.0/headline?s={v['yahoo']}&region=US&lang=en-US", True)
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
def puan(L):
    """0-100: önem ve tazelik ağırlıklı etki; haber azsa 50'ye yaklaşır."""
    s = n = 0
    for h in L:
        if not h.get("ilgili"): continue
        w = h["onem"] * 0.5 ** ((SIMDI() - h["t"]).total_seconds() / 86400 / 5) * (1.3 if h.get("kap") else 1); s += w * h["etki"] / 2; n += w
    return round(50 + 50 * s / (n + 3)) if n else 50
def analiz(v, model=None):
    L = topla(v)
    if not L: return {"puan": 50, "ozet": "Son iki haftada haber bulunamadı.", "olumlu": "", "risk": "", "haberler": []}
    y = yorumla(v["aciklama"], L, model)
    if y:
        g = {x["no"]: x for x in y["haberler"]}
        for i, h in enumerate(L, 1): h.update({k: g[i][k] for k in ("ilgili", "etki", "onem", "neden")} if i in g else {"ilgili": False, "etki": 0, "onem": 1, "neden": ""})
    out = {"puan": puan(L) if y else None, "ozet": y["ozet"] if y else "", "olumlu": y["olumlu"] if y else "", "risk": y["risk"] if y else "", "model": y["model"].split("/")[-1] if y else None,
           "haberler": [{k: (h[k].strftime("%Y-%m-%dT%H:%MZ") if k == "t" else h[k]) for k in ("baslik", "link", "kaynak", "t", "ilgili", "etki", "onem", "neden") if k in h} for h in L]}
    return out
