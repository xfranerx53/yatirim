import sys, json; sys.path.insert(0, "araclar"); import haber as H
V = {x["ad"]: x for x in (lambda j: j["liste"] + j["fonlar"])(json.load(open("semboller.json")))}; R = []
for ad in ("TUPRS", "NVDAB (Nvidia)"):
    L = H.topla(V[ad]); R.append(f"# {ad}: {len(L)} haber")
    for m in ("@cf/google/gemma-4-26b-a4b-it", "@cf/nvidia/nemotron-3-120b-a12b", "@cf/openai/gpt-oss-120b", "@cf/qwen/qwen3.8-27b", "@cf/meta/llama-3.3-70b-instruct-fp8-fast"):
        y = H.yorumla(V[ad]["aciklama"], L, m)
        if not y: R.append(f"## {m}: YOK"); continue
        R.append(f"## {m} {y['ms']} ms {json.dumps(y['kullanim'])} haber {len(y['haberler'])}\nözet: {y['ozet']}\nolumlu: {y['olumlu']}\nrisk: {y['risk']}")
        g = {x["no"]: x for x in y["haberler"]}
        for i, h in enumerate(L, 1):
            x = g.get(i); R.append(f"  {i}. {h['t'].date()} {h['kaynak']}: {h['baslik'][:100]} => " + (f"{'İ' if x['ilgili'] else '-'} {x['etki']:+d} ö{x['onem']} {x['neden']}" if x else "yok"))
for ad in V: L = H.topla(V[ad]); R.append(f"{ad}: {len(L)} haber, ilk: " + " | ".join(h["baslik"][:70] for h in L[:3]))
open("dene_haber.md", "w").write("\n".join(R))
