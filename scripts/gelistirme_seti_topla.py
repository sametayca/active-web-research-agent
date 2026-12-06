"""
Ajans yeniden yayını (sendikasyon) geliştirme kümesi toplayıcı.

AMAÇ: K2 eşiğini ve K4 desenlerini, gerçek "ajans haberini birebir/kısmen kopyalayan
site" örnekleri üzerinde GELİŞTİRMEK. Bu küme test kümesi DEĞİLDİR; tezdeki
değerlendirme sorularıyla örtüşmemesi için yalnızca ajans haberi tohumlarından üretilir.

Yöntem:
  1. Tohum: bir ajans haberinin URL'si (ör. aa.com.tr/...). Sayfa M3 ile getirilir, başlığı alınır.
  2. Başlık SearXNG'de tırnaklı ve tırnaksız aranır; ajansın kendi alan adı dışındaki sonuçlar toplanır.
  3. Her sonuç M3 ile getirilip WARC'a arşivlenir; tohum + sonuçlar M5'e verilir.
  4. Her sayfa için tohumla Jaccard benzerliği, K4 atıf kanıtı ve M5 kenarları kaydedilir.

Kullanım: python scripts/gelistirme_seti_topla.py URL1 [URL2 ...]
Çıktı:    data/gelistirme/sendikasyon_<zaman>.json
NOT: "kopya mı?" sorusunun doğru cevabı burada ETİKETLENMEMİŞTİR; çıktı, etiketleme ve
eşik incelemesi için ham malzemedir.
"""
import os
import sys
import json
from datetime import datetime

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from datasketch import MinHash

from config import config
from modules.m2_search_engine import SearchEngineM2
from modules.m3_extractor import ContentExtractorM3
from modules.m5_dependency_graph import DependencyGraphM5, _etld1, atif_yapilan_ajanslar

MIN_CHARS = 300
SONUC_SINIRI = 8


def topla(tohum_url: str, m2, m3, m5):
    tohum = m3.extract_from_url(tohum_url)
    baslik = (tohum.get("metadata") or {}).get("title", "").strip()
    rec = {"tohum_url": tohum_url, "baslik": baslik, "tohum_karakter": tohum["char_count"],
           "tohum_hata": tohum["error"]}
    if tohum["char_count"] < MIN_CHARS or not baslik:
        rec["durum"] = "tohum okunamadı"
        return rec
    ajans_alani, _ = _etld1(tohum_url)

    adaylar, gorulen = [], {tohum_url}
    for q in (f'"{baslik}"', baslik):
        for r in m2.search(q)["results"]:
            u = r["url"]
            if u in gorulen or _etld1(u)[0] == ajans_alani:
                continue
            gorulen.add(u)
            adaylar.append(u)
    rec["aday_sayisi"] = len(adaylar)

    sayfalar = []
    for u in adaylar[:SONUC_SINIRI]:
        p = m3.extract_from_url(u)
        sayfalar.append(p)

    docs = [{"id": "tohum", "url": tohum_url, "text": tohum["text"],
             "date": tohum["metadata"].get("date", ""), "outlink_domains": tohum["outlink_domains"]}]
    for i, p in enumerate(sayfalar):
        if p["char_count"] >= MIN_CHARS:
            docs.append({"id": f"s{i + 1}", "url": p["url"], "text": p["text"],
                         "date": (p.get("metadata") or {}).get("date", ""),
                         "outlink_domains": p["outlink_domains"]})
    g = m5.build_graph(docs)
    mh_tohum = m5._compute_minhash(tohum["text"])
    by_id = {d["id"]: d for d in docs}
    tohum_kenar = {(e["b"] if e["a"] == "tohum" else e["a"]): e for e in g["edges"] if "tohum" in (e["a"], e["b"])}

    rec["sayfalar"] = []
    for i, p in enumerate(sayfalar):
        did = f"s{i + 1}"
        d = by_id.get(did)
        satir = {"id": did, "url": p["url"], "durum_kodu": p["status_code"], "hata": p["error"],
                 "karakter": p["char_count"], "warc_file": os.path.basename(p["warc_file"])}
        if d:
            e = tohum_kenar.get(did)
            satir |= {"tohumla_jaccard": round(mh_tohum.jaccard(m5._compute_minhash(d["text"])), 4),
                      "metindeki_ajans_atiflari": atif_yapilan_ajanslar(d["text"]),
                      "tohumla_kenar": e["signals"] if e else [],
                      "kanit": e["evidence"] if e else []}
        rec["sayfalar"].append(satir)
    rec["kume_sayisi"] = g["independent_cluster_count"]
    rec["kumeler"] = [{k: c[k] for k in ("nodes", "root_source", "root_rule", "external_agency_root")}
                      for c in g["clusters"]]
    return rec


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    out_dir = os.path.join(ROOT, "data", "gelistirme")
    os.makedirs(out_dir, exist_ok=True)
    m2, m3, m5 = SearchEngineM2(), ContentExtractorM3(warc_dir=os.path.join(ROOT, config.warc_output_dir)), DependencyGraphM5()
    out = {"tarih": datetime.now().isoformat(timespec="seconds"),
           "aciklama": "Ajans sendikasyonu GELİŞTİRME kümesi (test kümesi değildir; etiketlenmemiş ham malzeme).",
           "k2_esigi": config.k2_jaccard_threshold, "tohumlar": []}
    for u in sys.argv[1:]:
        print("Tohum:", u)
        rec = topla(u, m2, m3, m5)
        out["tohumlar"].append(rec)
        for s in rec.get("sayfalar", []):
            print(f"   {s.get('tohumla_jaccard', '-'):>6}  {s.get('tohumla_kenar', '')}  "
                  f"{s.get('metindeki_ajans_atiflari', {})}  {s['url'][:90]}  {s['hata'] or ''}")
    dst = os.path.join(out_dir, f"sendikasyon_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
    json.dump(out, open(dst, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("Kaydedildi:", dst)


if __name__ == "__main__":
    main()
