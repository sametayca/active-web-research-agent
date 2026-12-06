"""
Ö7 ön deneyi: M1 -> M2 -> M3 -> M5 hattının canlı web üzerinde ilk koşusu.

Bu betik GERÇEK servislerle çalışır (Ollama + SearXNG + canlı web); sahte veri
yedeği yoktur. Amaç doğruluk ölçmek değil (henüz etiketli test kümesi yok),
hattın uçtan uca çalıştığını göstermek ve süre / başarı oranı / arşiv boyutu
gibi altyapı ölçümlerini almaktır.

Kullanım (depo kökünden):
    python scripts/on_deney.py
Çıktı: data/on_deney/on_deney_<zaman>.json ve aynı klasöre şekiller.
"""
import os
import sys
import json
import time
import subprocess
from datetime import datetime

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import httpx

from config import config
from modules.m1_query_planner import QueryPlannerM1
from modules.m2_search_engine import SearchEngineM2
from modules.m3_extractor import ContentExtractorM3
from modules.m5_dependency_graph import DependencyGraphM5

QUESTIONS = [
    {"id": "S1", "lang": "tr", "question": "2026 yılı yaş çay alım fiyatı ne kadar olarak açıklandı?"},
    {"id": "S2", "lang": "tr", "question": "Türkiye'de 2026 yılı için net asgari ücret ne kadar belirlendi?"},
    {"id": "S3", "lang": "en", "question": "Does Python 3.13 provide an experimental free-threaded build without the GIL?"},
    {"id": "S4", "lang": "en", "question": "Did the James Webb Space Telescope detect carbon dioxide in the atmosphere of exoplanet WASP-39b?"},
    {"id": "S5", "lang": "en", "question": "When was the Raspberry Pi 5 released and what was its launch price?"},
]

PAGES_PER_QUESTION = 8      # M3'e gönderilecek en fazla URL
MIN_CHARS_FOR_M5 = 300      # Bu uzunluğun altındaki metinler grafiğe alınmaz

OUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "on_deney")


def gpu_memory_mb():
    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=memory.used,memory.total,name", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=10)
        used, total, name = [x.strip() for x in out.stdout.strip().split(",")]
        return {"used_mb": int(used), "total_mb": int(total), "name": name}
    except Exception as e:
        return {"error": str(e)}


def measure_llm(n=3):
    """Ollama'nın döndürdüğü eval_count / eval_duration ile üretim hızını ölçer."""
    runs = []
    prompt = ("Decompose this research question into 3 search queries, one per line: "
              "Did the James Webb Space Telescope detect carbon dioxide on WASP-39b?")
    for i in range(n):
        t0 = time.time()
        r = httpx.post(config.ollama_url, timeout=config.llm_timeout_seconds, json={
            "model": config.backbone_model, "prompt": prompt, "stream": False,
            "options": {"temperature": config.temperature, "seed": config.llm_seed}})
        r.raise_for_status()
        d = r.json()
        runs.append({
            "wall_seconds": round(time.time() - t0, 3),
            "load_seconds": round(d.get("load_duration", 0) / 1e9, 3),
            "prompt_tokens": d.get("prompt_eval_count"),
            "output_tokens": d.get("eval_count"),
            "tokens_per_second": round(d["eval_count"] / (d["eval_duration"] / 1e9), 2) if d.get("eval_duration") else None,
        })
    return runs


def run_question(q, m1, m2, m3, m5):
    rec = {"id": q["id"], "lang": q["lang"], "question": q["question"]}

    t0 = time.time()
    queries = m1.generate_queries(q["question"])
    rec["m1"] = {"queries": queries, "method": m1.last_method, "seconds": round(time.time() - t0, 3)}

    searches, urls, seen = [], [], set()
    for sq in queries:
        res = m2.search(sq)
        searches.append({k: res[k] for k in ("query", "count", "unresponsive_engines", "latency_seconds")}
                        | {"urls": [r["url"] for r in res["results"]],
                           "engines": [r["engine"] for r in res["results"]]})
        for r in res["results"]:
            if r["url"] not in seen:
                seen.add(r["url"])
                urls.append(r["url"])
    total_hits = sum(s["count"] for s in searches)
    rec["m2"] = {"searches": searches, "total_hits": total_hits, "unique_urls": len(urls),
                 "seconds": round(sum(s["latency_seconds"] for s in searches), 3)}

    pages = []
    for u in urls[:PAGES_PER_QUESTION]:
        p = m3.extract_from_url(u)
        pages.append({k: p[k] for k in ("url", "status_code", "error", "char_count", "metadata",
                                        "warc_bytes", "fetch_seconds", "latency_seconds")}
                     | {"text_head": p["text"][:300]})
        p["_full_text"] = p["text"]
        pages[-1]["_text"] = p["text"]
    rec["m3"] = {
        "attempted": len(pages),
        "http_ok": sum(1 for p in pages if 200 <= p["status_code"] < 300),
        "usable_text": sum(1 for p in pages if p["char_count"] >= MIN_CHARS_FOR_M5),
        "seconds": round(sum(p["latency_seconds"] for p in pages), 3),
        "pages": pages,
    }

    docs = [{"id": f"d{i+1}", "url": p["url"], "text": p["_text"],
             "date": p["metadata"].get("date", ""), "title": p["metadata"].get("title", "")}
            for i, p in enumerate(pages) if p["char_count"] >= MIN_CHARS_FOR_M5]
    for p in pages:
        p.pop("_text", None)

    t0 = time.time()
    g = m5.build_graph(docs) if docs else None
    m5_sec = round(time.time() - t0, 4)
    if g:
        G = g["graph"]
        rel_counts = {}
        for _, _, data in G.edges(data=True):
            rel_counts[data["relation"]] = rel_counts.get(data["relation"], 0) + 1
        rec["m5"] = {
            "documents": len(docs),
            "doc_index": {d["id"]: d["url"] for d in docs},
            "edges": [{"a": a, "b": b, "relation": data["relation"], "weight": round(data["weight"], 3)}
                      for a, b, data in G.edges(data=True)],
            "edge_relations": rel_counts,
            "independent_clusters": g["independent_cluster_count"],
            "clusters": [{k: c[k] for k in ("cluster_id", "size", "nodes", "root_url")} for c in g["clusters"]],
            "pairwise_jaccard": g["pairwise_similarities"],
            "seconds": m5_sec,
        }
    else:
        rec["m5"] = {"documents": 0, "independent_clusters": 0, "seconds": m5_sec}
    return rec


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out = {
        "run_started": datetime.now().isoformat(timespec="seconds"),
        "config": {"model": config.backbone_model, "searxng_url": config.searxng_url,
                   "temperature": config.temperature, "seed": config.llm_seed,
                   "k2_jaccard_threshold": config.k2_jaccard_threshold,
                   "pages_per_question": PAGES_PER_QUESTION, "min_chars_for_m5": MIN_CHARS_FOR_M5},
        "gpu_before": gpu_memory_mb(),
    }

    print("LLM hız ölçümü...")
    out["llm_benchmark"] = measure_llm()
    out["gpu_model_loaded"] = gpu_memory_mb()
    print(json.dumps(out["llm_benchmark"], ensure_ascii=False))

    m1, m2, m3, m5 = QueryPlannerM1(), SearchEngineM2(), ContentExtractorM3(), DependencyGraphM5()
    out["questions"] = []
    for q in QUESTIONS:
        print(f"\n== {q['id']}: {q['question']}")
        t0 = time.time()
        rec = run_question(q, m1, m2, m3, m5)
        rec["total_seconds"] = round(time.time() - t0, 3)
        out["questions"].append(rec)
        print(f"   sorgu={len(rec['m1']['queries'])} tekil_url={rec['m2']['unique_urls']} "
              f"http_ok={rec['m3']['http_ok']}/{rec['m3']['attempted']} metin={rec['m3']['usable_text']} "
              f"küme={rec['m5']['independent_clusters']} süre={rec['total_seconds']}s")

    out["run_finished"] = datetime.now().isoformat(timespec="seconds")
    path = os.path.join(OUT_DIR, f"on_deney_{stamp}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print("\nKaydedildi:", path)


if __name__ == "__main__":
    main()
