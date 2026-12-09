"""
Tek soruluk gösterim (danışmana sunum için).

Bir soruyu canlı web üzerinde M1 -> M2 -> M3 -> M5 -> M4 hattından geçirir,
her adımı okunur biçimde ekrana yazar ve data/demo/ altına Markdown rapor kaydeder.

Kullanım:  python scripts/demo.py "Sorunuz buraya"
           python scripts/demo.py            (varsayılan örnek soru)

Sınırlar: M6-M9 (güvenilirlik ağırlığı, NLI duruşu, damga, brifing) henüz yoktur.
Bu çıktı bir doğruluk sonucu değildir; hattın ne yaptığını gösterir.
"""
import os
import sys
import time
from datetime import datetime

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from config import config
from modules.m1_query_planner import QueryPlannerM1
from modules.m2_search_engine import SearchEngineM2
from modules.m3_extractor import ContentExtractorM3
from modules.m4_claim_extractor import ClaimExtractorM4
from modules.m5_dependency_graph import DependencyGraphM5

VARSAYILAN = "Türkiye'de 2026 yılı için net asgari ücret ne kadar belirlendi?"
SAYFA = 8
MIN_CHARS = 300

satirlar = []


def yaz(s=""):
    print(s)
    satirlar.append(s)


def main():
    soru = " ".join(sys.argv[1:]).strip() or VARSAYILAN
    t0 = time.time()
    yaz(f"# Gösterim: {soru}")
    yaz(f"_Tarih: {datetime.now():%d.%m.%Y %H:%M} · Model: {config.backbone_model} · Canlı web_")
    yaz()

    # M1
    m1 = QueryPlannerM1()
    t = time.time()
    sorgular = m1.generate_queries(soru)
    yaz(f"## 1. Sorgu üretimi (M1, {time.time() - t:.1f} sn, dil: {m1.last_language})")
    for q in sorgular:
        yaz(f"- {q}")
    yaz()

    # M2
    m2 = SearchEngineM2()
    urls, gorulen, toplam = [], set(), 0
    t = time.time()
    for q in sorgular:
        r = m2.search(q)
        toplam += r["count"]
        for x in r["results"]:
            if x["url"] not in gorulen:
                gorulen.add(x["url"])
                urls.append(x["url"])
    yaz(f"## 2. Arama (M2, SearXNG, {time.time() - t:.1f} sn)")
    yaz(f"{toplam} sonuç, {len(urls)} tekil URL. İlk {SAYFA} URL getiriliyor.")
    yaz()

    # M3
    m3 = ContentExtractorM3(warc_dir=os.path.join(ROOT, config.warc_output_dir))
    yaz("## 3. Sayfa getirme ve metin çıkarımı (M3)")
    yaz("| # | Alan adı | Durum | Karakter |")
    yaz("|---|---|---|---|")
    docs = []
    t = time.time()
    for u in urls[:SAYFA]:
        p = m3.extract_from_url(u)
        alan = u.split("/")[2]
        durum = "tamam" if p["char_count"] >= MIN_CHARS else (p["error"] or "metin çok kısa")
        if p["char_count"] >= MIN_CHARS:
            docs.append({"id": f"d{len(docs) + 1}", "url": u, "text": p["text"],
                         "date": p["metadata"].get("date", ""), "title": p["metadata"].get("title", ""),
                         "outlink_domains": p["outlink_domains"]})
            no = docs[-1]["id"]
        else:
            no = "–"
        yaz(f"| {no} | {alan} | {str(durum)[:50]} | {p['char_count']} |")
    yaz(f"\n{len(docs)} sayfa kullanılabilir ({time.time() - t:.1f} sn). Ham yanıtlar WARC olarak arşivlendi.")
    yaz()
    if len(docs) < 2:
        yaz("Bağımlılık analizi için yeterli sayfa yok.")
        return kaydet(soru)

    # M5
    g = DependencyGraphM5().build_graph(docs)
    by_id = {d["id"]: d for d in docs}
    yaz("## 4. Kaynak bağımlılığı (M5): tezin ana katkısı")
    yaz(f"**{len(docs)} sayfa → {g['independent_cluster_count']} bağımsız küme.** "
        "Çoğunluk oyu sayfa sayısını sayar; önerilen yöntem bağımsız küme sayısını sayar.")
    yaz()
    if g["edges"]:
        yaz("Bulunan bağımlılıklar:")
        for e in g["edges"]:
            yaz(f"- {e['a']} ↔ {e['b']}: {', '.join(e['signals'])}. Kanıt: \"{' | '.join(e['evidence'])[:120]}\"")
        yaz()
    for c in g["clusters"]:
        uyeler = ", ".join(f"{n} ({by_id[n]['url'].split('/')[2]})" for n in sorted(c["nodes"]))
        ek = f"; dış kök: {c['external_agency_root']}" if c["external_agency_root"] else ""
        yaz(f"- **{c['cluster_id']}**: {uyeler}. Kök: {c['root_source']} ({c['root_rule']}{ek})")
    yaz()

    # M4: her kümenin kök sayfasından iddialar
    m4 = ClaimExtractorM4()
    yaz("## 5. Atomik iddialar (M4): her kümenin kök sayfasından")
    for c in g["clusters"]:
        d = by_id[c["root_source"]]
        iddialar = m4.extract_claims(d["text"], soru, max_claims=3)
        yaz(f"**{c['cluster_id']}** ({d['url'].split('/')[2]}):")
        if not iddialar:
            yaz("- (soruyla ilgili iddia bulunamadı)")
        for i in iddialar:
            atif = f" [atıf: {i['attributed_source']}]" if i["attributed_source"] else ""
            yaz(f"- {i['statement']}{atif}")
            yaz(f"  > \"{i['passage'][:160]}\"")
        if m4.last_dropped:
            yaz(f"- _{m4.last_dropped} iddia, pasajı sayfada birebir bulunamadığı için atıldı._")
    yaz()
    yaz("## Henüz olmayanlar")
    yaz("- İddia–sayfa duruşu (M7, NLI), güvenilirlik damgası (TEYİTLİ / TEK KAYNAKLI / ÇELİŞKİLİ) ve brifing (M9) Bahar döneminde.")
    yaz("- Doğruluk ölçülmedi: etiketli test kümesi henüz yok.")
    yaz(f"\n_Toplam süre: {time.time() - t0:.1f} sn_")
    kaydet(soru)


def kaydet(soru):
    out = os.path.join(ROOT, "data", "demo")
    os.makedirs(out, exist_ok=True)
    yol = os.path.join(out, f"demo_{datetime.now():%Y%m%d_%H%M%S}.md")
    with open(yol, "w", encoding="utf-8") as fh:
        fh.write("\n".join(satirlar) + "\n")
    print("\nRapor kaydedildi:", yol)


if __name__ == "__main__":
    main()
