"""
Etiketleme hazırlık aracı (bkz. docs/etiketleme_kilavuzu.md).

Her soru için sayfaları toplar, WARC'a arşivler ve iki ayrı dosya yazar:
  etiket/<soru_id>_ciftler.csv    -> etiketleyicilere verilir (SİSTEM ÇIKTISI YOKTUR)
  etiket/<soru_id>_sinyaller.csv  -> M5 sinyalleri (K1/K2/K4); etiketleme bitene kadar açılmaz
  etiket/<soru_id>_sayfalar.json  -> sayfa listesi (URL, WARC dosyası, başlık, tarih, metin uzunluğu)
  etiket/<soru_id>_iddialar.csv   -> (--iddia ile) M4 iddiaları, 2. aşama duruş etiketi için

İki kullanım biçimi:
  1) Canlı:   python scripts/etiketleme_hazirla.py --sorular data/sorular.csv
     sorular.csv sütunları: id,soru,tur,bolme   (tur: dairesel/celiskili/kontrol; bolme: gelistirme/test)
  2) Arşivden (ağa çıkmadan): python scripts/etiketleme_hazirla.py --kosu data/on_deney/on_deney_XXXX.json
     Var olan bir koşunun WARC dosyaları yeniden işlenir.

Bir soruda en fazla --sayfa (varsayılan 10) sayfa alındığı için tüm çiftler (en fazla 45) etiketlenir;
örnekleme yapılmaz, böylece K2/K4'ün kaçırdığı bağımlılıklar da (yanlış negatifler) ölçülebilir.
"""
import os
import sys
import csv
import glob
import json
import argparse
from itertools import combinations

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from config import config
from modules.m3_extractor import ContentExtractorM3
from modules.m5_dependency_graph import DependencyGraphM5

MIN_CHARS = 300
ETIKET_SUTUNLARI = ["cift_id", "sayfa_a", "sayfa_b", "url_a", "url_b", "baslik_a", "baslik_b",
                    "etiket", "not"]
SINYAL_SUTUNLARI = ["cift_id", "sayfa_a", "sayfa_b", "jaccard", "k1", "k2", "k4", "sistem_bagimli", "kanit"]


def sayfalari_canli_topla(soru: str, sayfa_siniri: int, warc_dir: str):
    from modules.m1_query_planner import QueryPlannerM1
    from modules.m2_search_engine import SearchEngineM2
    m1, m2, m3 = QueryPlannerM1(), SearchEngineM2(), ContentExtractorM3(warc_dir=warc_dir)
    urls, seen = [], set()
    for q in m1.generate_queries(soru):
        for r in m2.search(q)["results"]:
            if r["url"] not in seen:
                seen.add(r["url"])
                urls.append(r["url"])
    sayfalar = []
    for u in urls:
        if len([s for s in sayfalar if s["char_count"] >= MIN_CHARS]) >= sayfa_siniri:
            break
        sayfalar.append(m3.extract_from_url(u))
    return sayfalar


def sayfalari_arsivden_topla(kosu_sorusu: dict, warc_dir: str):
    m3 = ContentExtractorM3(warc_dir=warc_dir)
    sayfalar = []
    for p in kosu_sorusu["m3"]["pages"]:
        files = sorted(glob.glob(os.path.join(warc_dir, f"snapshot_*_{ContentExtractorM3.warc_hash(p['url'])}.warc.gz")))
        if files:
            sayfalar.append(m3.extract_from_warc(files[0]))
    return sayfalar


def soru_dosyalarini_yaz(sid: str, soru: str, sayfalar: list, out_dir: str, iddia: bool):
    docs = []
    for s in sayfalar:
        if s["char_count"] < MIN_CHARS:
            continue
        md = s.get("metadata") or {}
        docs.append({"id": f"p{len(docs) + 1:02d}", "url": s["url"], "text": s["text"],
                     "date": md.get("date", ""), "title": md.get("title", ""),
                     "outlink_domains": s.get("outlink_domains", []), "warc_file": s.get("warc_file", "")})

    with open(os.path.join(out_dir, f"{sid}_sayfalar.json"), "w", encoding="utf-8") as fh:
        json.dump({"soru_id": sid, "soru": soru,
                   "sayfalar": [{k: d[k] for k in ("id", "url", "title", "date", "warc_file")} | {"karakter": len(d["text"])}
                                for d in docs],
                   "alinmayan": [{"url": s["url"], "hata": s.get("error"), "karakter": s["char_count"]}
                                 for s in sayfalar if s["char_count"] < MIN_CHARS]},
                  fh, ensure_ascii=False, indent=2)

    g = DependencyGraphM5().build_graph(docs) if len(docs) >= 2 else {"edges": [], "pairwise_similarities": {}}
    kenar = {frozenset((e["a"], e["b"])): e for e in g["edges"]}
    by_id = {d["id"]: d for d in docs}

    with open(os.path.join(out_dir, f"{sid}_ciftler.csv"), "w", encoding="utf-8-sig", newline="") as f1, \
         open(os.path.join(out_dir, f"{sid}_sinyaller.csv"), "w", encoding="utf-8-sig", newline="") as f2:
        w1, w2 = csv.DictWriter(f1, ETIKET_SUTUNLARI), csv.DictWriter(f2, SINYAL_SUTUNLARI)
        w1.writeheader()
        w2.writeheader()
        for a, b in combinations([d["id"] for d in docs], 2):
            cid = f"{sid}_{a}_{b}"
            A, B = by_id[a], by_id[b]
            w1.writerow({"cift_id": cid, "sayfa_a": a, "sayfa_b": b, "url_a": A["url"], "url_b": B["url"],
                         "baslik_a": A["title"], "baslik_b": B["title"], "etiket": "", "not": ""})
            e = kenar.get(frozenset((a, b)))
            sig = set(e["signals"]) if e else set()
            w2.writerow({"cift_id": cid, "sayfa_a": a, "sayfa_b": b,
                         "jaccard": g["pairwise_similarities"].get(f"{a} <-> {b}",
                                                                  g["pairwise_similarities"].get(f"{b} <-> {a}", "")),
                         "k1": int(any(s.startswith("K1") for s in sig)),
                         "k2": int(any(s.startswith("K2") for s in sig)),
                         "k4": int(any(s.startswith("K4") for s in sig)),
                         "sistem_bagimli": int(bool(e)),
                         "kanit": " | ".join(e["evidence"]) if e else ""})

    n_iddia = 0
    if iddia and docs:
        from modules.m4_claim_extractor import ClaimExtractorM4
        m4 = ClaimExtractorM4()
        with open(os.path.join(out_dir, f"{sid}_iddialar.csv"), "w", encoding="utf-8-sig", newline="") as fh:
            w = csv.DictWriter(fh, ["iddia_id", "sayfa", "url", "iddia", "pasaj", "atif", "durus", "not"])
            w.writeheader()
            for d in docs:
                for c in m4.extract_claims(d["text"], soru):
                    n_iddia += 1
                    w.writerow({"iddia_id": f"{sid}_{d['id']}_{c['claim_id']}", "sayfa": d["id"], "url": d["url"],
                                "iddia": c["statement"], "pasaj": c["passage"], "atif": c["attributed_source"] or "",
                                "durus": "", "not": ""})
    n = len(docs)
    print(f"{sid}: {len(sayfalar)} sayfa denendi, {n} sayfa alındı, {n * (n - 1) // 2} çift, "
          f"sistemin bağımlı dediği {len(g['edges'])} çift" + (f", {n_iddia} iddia" if iddia else ""))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    kaynak = ap.add_mutually_exclusive_group(required=True)
    kaynak.add_argument("--sorular", help="id,soru,tur,bolme sütunlu CSV (canlı toplama)")
    kaynak.add_argument("--kosu", help="Var olan bir on_deney JSON'u (WARC'tan yeniden işleme)")
    ap.add_argument("--cikti", default=os.path.join(ROOT, "etiket"))
    ap.add_argument("--sayfa", type=int, default=10, help="Soru başına alınacak en fazla kullanılabilir sayfa")
    ap.add_argument("--iddia", action="store_true", help="M4 ile iddia dosyası da üret (Ollama gerekir)")
    ap.add_argument("--bolme", default=None, help="Yalnızca bu bölmedeki soruları işle (ör. gelistirme)")
    args = ap.parse_args()

    os.makedirs(args.cikti, exist_ok=True)
    warc_dir = os.path.join(ROOT, config.warc_output_dir)

    if args.kosu:
        kosu = json.load(open(args.kosu, encoding="utf-8"))
        for q in kosu["questions"]:
            soru_dosyalarini_yaz(q["id"], q["question"], sayfalari_arsivden_topla(q, warc_dir), args.cikti, args.iddia)
        return

    with open(args.sorular, encoding="utf-8-sig") as fh:
        sorular = list(csv.DictReader(fh))
    for s in sorular:
        if args.bolme and s.get("bolme") != args.bolme:
            continue
        if s.get("bolme") == "test":
            print(f"UYARI: {s['id']} test bölmesinde; etiketler eşik ayarı bitene kadar sisteme verilmemeli.")
        soru_dosyalarini_yaz(s["id"], s["soru"], sayfalari_canli_topla(s["soru"], args.sayfa, warc_dir),
                             args.cikti, args.iddia)


if __name__ == "__main__":
    main()
