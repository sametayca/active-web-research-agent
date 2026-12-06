"""
Bir ön deney koşusunun sayfalarını WARC arşivinden (ağa çıkmadan) yeniden işler
ve M5'i güncel kurallarla tekrar çalıştırır. Eski ve yeni küme sonuçlarını
yan yana yazar.

Kullanım: python scripts/warc_yeniden_oynat.py [data/on_deney/on_deney_XXXX.json]
Çıktı:    aynı klasörde <ad>_yeniden_oynatma.json
"""
import os
import sys
import glob
import json

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from config import config
from modules.m3_extractor import ContentExtractorM3
from modules.m5_dependency_graph import DependencyGraphM5

MIN_CHARS = 300


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else sorted(glob.glob(os.path.join(ROOT, "data", "on_deney", "on_deney_*.json")))[0]
    run = json.load(open(path, encoding="utf-8"))
    warc_dir = os.path.join(ROOT, config.warc_output_dir)
    m3, m5 = ContentExtractorM3(warc_dir=warc_dir), DependencyGraphM5()
    out = {"kaynak_kosu": os.path.basename(path), "sorular": []}

    for q in run["questions"]:
        docs, sayfalar = [], []
        for i, p in enumerate(q["m3"]["pages"]):
            h = ContentExtractorM3.warc_hash(p["url"])
            files = sorted(glob.glob(os.path.join(warc_dir, f"snapshot_*_{h}.warc.gz")))
            if not files:
                sayfalar.append({"url": p["url"], "durum": "WARC yok (getirilemedi)"})
                continue
            r = m3.extract_from_warc(files[0])
            sayfalar.append({"url": p["url"], "tur": r["content_kind"], "karakter": r["char_count"],
                             "hata": r["error"], "eski_karakter": p["char_count"]})
            if r["char_count"] >= MIN_CHARS:
                docs.append({"id": f"d{i + 1}", "url": p["url"], "text": r["text"],
                             "date": r["metadata"].get("date", ""), "outlink_domains": r["outlink_domains"]})
        g = m5.build_graph(docs) if docs else {"independent_cluster_count": 0, "edges": [], "clusters": []}
        eski = q["m5"]
        rec = {
            "id": q["id"],
            "eski": {"belge": eski.get("documents"), "kume": eski.get("independent_clusters"),
                     "kenar": eski.get("edge_relations")},
            "yeni": {"belge": len(docs), "kume": g["independent_cluster_count"],
                     "kenarlar": [{k: e[k] for k in ("a", "b", "relation", "signals", "evidence")} for e in g["edges"]],
                     "kumeler": [{k: c[k] for k in ("nodes", "root_url", "root_rule", "external_agency_root")}
                                 for c in g["clusters"]],
                     "belgeler": {d["id"]: d["url"] for d in docs}},
            "sayfalar": sayfalar,
        }
        out["sorular"].append(rec)
        print(f"{q['id']}: eski {rec['eski']['belge']} belge -> {rec['eski']['kume']} küme {rec['eski']['kenar']} | "
              f"yeni {rec['yeni']['belge']} belge -> {rec['yeni']['kume']} küme "
              f"{[e['relation'] for e in g['edges']]}")

    dst = path.replace(".json", "_yeniden_oynatma.json")
    json.dump(out, open(dst, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("Kaydedildi:", dst)


if __name__ == "__main__":
    main()
