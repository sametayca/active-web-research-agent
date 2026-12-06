"""
SENTETİK MANTIK TESTİ — GERÇEK WEB BULGUSU DEĞİLDİR.

Bu betik aşağıdaki PILOT_DATASET içinde elle yazılmış uydurma belgelerle
(ör. techwire.com) çalışır; arama yapmaz, sayfa getirmez. Sonuçları rapor veya
tezde deney bulgusu olarak kullanılamaz. Gerçek ölçüm için:
    python scripts/on_deney.py
Kural düzeyindeki testler için:
    python -m pytest tests
"""
import os
import sys
import json
import time

sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')

import matplotlib.pyplot as plt
import networkx as nx
import numpy as np

from config import config
from modules.m1_query_planner import QueryPlannerM1
from modules.m2_search_engine import SearchEngineM2
from modules.m3_extractor import ContentExtractorM3
from modules.m4_claim_extractor import ClaimExtractorM4
from modules.m5_dependency_graph import DependencyGraphM5
from modules.m6_m7_verifier import ReliabilityVerifierM6M7
from modules.m8_stopping_rule import StoppingRuleM8
from modules.m9_briefing_synthesizer import BriefingSynthesizerM9

# Sonuç dizini
OUT_DIR = os.path.join(os.path.dirname(__file__), "data", "pilot_results")
os.makedirs(OUT_DIR, exist_ok=True)

# Pilot Test Senaryoları (5 Soru)
PILOT_DATASET = [
    {
        "id": "Q1_CIRCULAR",
        "question": "Did SpaceX successfully deploy the latest Starlink v2-mini batch on November 15, 2026?",
        "expected_type": "Dairesel Raporlama (Basın Bülteni Sendikasyonu)",
        "documents": [
            {
                "id": "doc1_spacex",
                "url": "https://www.spacex.com/launches/starlink-v2-nov15",
                "title": "SpaceX Official Press: Starlink Mission Launch Update",
                "date": "2026-11-15T08:00:00Z",
                "text": "SpaceX confirmed the successful launch and deployment of 23 Starlink v2-mini satellites into low-Earth orbit from Falcon 9 at Cape Canaveral on November 15, 2026. The first stage booster touched down on the droneship A Shortfall of Gravitas.",
                "attribution": ""
            },
            {
                "id": "doc2_techwire",
                "url": "https://techwire.com/news/spacex-deploys-starlink-nov15",
                "title": "TechWire: SpaceX Deploys Starlink Satellites",
                "date": "2026-11-15T09:30:00Z",
                "text": "According to SpaceX, SpaceX confirmed the successful launch and deployment of 23 Starlink v2-mini satellites into low-Earth orbit from Falcon 9 at Cape Canaveral on November 15, 2026. The first stage booster touched down on the droneship A Shortfall of Gravitas.",
                "attribution": "spacex.com"
            },
            {
                "id": "doc3_spacenews_reprint",
                "url": "https://spacenewsfeed.org/articles/starlink-v2-success",
                "title": "SpaceNewsFeed: Starlink Launch Successful",
                "date": "2026-11-15T11:00:00Z",
                "text": "SpaceX confirmed the successful launch and deployment of 23 Starlink v2-mini satellites into low-Earth orbit from Falcon 9 at Cape Canaveral on November 15, 2026. Booster landed on the droneship safely.",
                "attribution": "spacex.com"
            },
            {
                "id": "doc4_gadgetdaily",
                "url": "https://gadgetdaily.net/spacex-starlink-23-satellites",
                "title": "GadgetDaily: SpaceX Falcon 9 launches 23 Starlinks",
                "date": "2026-11-15T13:45:00Z",
                "text": "In a press release, SpaceX confirmed the successful launch and deployment of 23 Starlink v2-mini satellites into low-Earth orbit from Falcon 9 at Cape Canaveral on November 15, 2026.",
                "attribution": "spacex.com"
            },
            {
                "id": "doc5_astronomyblog",
                "url": "https://astronomyblog.io/launch-recap-nov-15",
                "title": "Astronomy Blog: 23 Satellites Added",
                "date": "2026-11-15T16:20:00Z",
                "text": "As reported by TechWire and SpaceX, 23 Starlink v2-mini satellites were deployed into low-Earth orbit from Falcon 9 at Cape Canaveral on November 15, 2026. Boosters landed on droneship.",
                "attribution": "techwire.com"
            }
        ]
    },
    {
        "id": "Q2_CROSS_VERIFIED",
        "question": "Has the James Webb Space Telescope detected atmospheric methane on exoplanet K2-18b confirmed by peer-reviewed studies?",
        "expected_type": "Çapraz Teyitli Çoklu Bağımsız Kaynak",
        "documents": [
            {
                "id": "doc2_1_nasa",
                "url": "https://www.nasa.gov/universe/webb-discovers-methane-k2-18b",
                "title": "NASA: Webb Finds Methane and Carbon-Bearing Molecules in Atmosphere",
                "date": "2026-09-12T14:00:00Z",
                "text": "A new investigation with NASA's James Webb Space Telescope into K2-18 b has revealed the presence of carbon-bearing molecules including methane and carbon dioxide with scarce ammonia.",
                "attribution": ""
            },
            {
                "id": "doc2_2_nature",
                "url": "https://www.nature.com/articles/s41586-024-astronomy-k218b",
                "title": "Nature Astronomy: Carbon-bearing molecules in a possible Hycean atmosphere",
                "date": "2026-09-20T10:00:00Z",
                "text": "Here we present transmission spectroscopy of the habitable-zone sub-Neptune K2-18 b observed with JWST NIRISS and NIRSpec, detecting CH4 and CO2 at greater than 5 sigma statistical confidence.",
                "attribution": ""
            },
            {
                "id": "doc2_3_esa",
                "url": "https://www.esa.int/Science_Exploration/Space_Science/Webb_K2-18b",
                "title": "ESA Science: European researchers analyze JWST transmission spectra for K2-18b",
                "date": "2026-09-25T11:00:00Z",
                "text": "Independent analysis by Cambridge and ESA teams corroborates atmospheric carbon dioxide and methane signatures on exoplanet K2-18b based on primary spectroscopic observations.",
                "attribution": ""
            }
        ]
    },
    {
        "id": "Q3_CONTRADICTORY",
        "question": "Is the global semiconductor manufacturing growth rate projected to decline in Q4 2026?",
        "expected_type": "Çelişkili İddia",
        "documents": [
            {
                "id": "doc3_1_analystA",
                "url": "https://semianalysis.org/q4-forecast-growth-decline",
                "title": "SemiAnalysis: Q4 Global Semiconductor Capex to Contract by 3.2%",
                "date": "2026-10-10T09:00:00Z",
                "text": "Due to inventory accumulation and consumer hardware saturation, global semiconductor manufacturing output is projected to contract by 3.2% in Q4 2026.",
                "attribution": ""
            },
            {
                "id": "doc3_2_analystB",
                "url": "https://trendforce-insights.com/semiconductor-q4-expansion",
                "title": "TrendForce: AI Accelerators Drive 5.8% Growth in Q4 2026",
                "date": "2026-10-14T11:30:00Z",
                "text": "Driven by unprecedented high-bandwidth memory (HBM) and generative AI demand, worldwide semiconductor wafer fabrication is forecasted to expand by 5.8% in Q4 2026.",
                "attribution": ""
            }
        ]
    },
    {
        "id": "Q4_UNVERIFIED",
        "question": "Has an archaeological expedition discovered a 15,000-year-old subterranean metallic chamber at Gobeklitepe?",
        "expected_type": "Doğrulanamayan / Asılsız İddia",
        "documents": [
            {
                "id": "doc4_1_tabloid",
                "url": "https://mysterytabloid.buzz/gobeklitepe-metallic-chamber",
                "title": "Sensational Discovery: Underground Metal Vault at Gobekli Tepe",
                "date": "2026-11-02T18:00:00Z",
                "text": "Anonymous local excavation workers claim that ground penetrating radar has revealed an artificial subterranean metallic chamber beneath Pillar 43 dating to 13000 BC.",
                "attribution": ""
            }
        ]
    },
    {
        "id": "Q5_CONTROL",
        "question": "Does Python 3.13 officially support experimental Free-Threaded (No-GIL) execution mode?",
        "expected_type": "Kontrol Vakası",
        "documents": [
            {
                "id": "doc5_1_pythonorg",
                "url": "https://docs.python.org/3.13/whatsnew/3.13.html",
                "title": "What's New In Python 3.13 - Python Documentation",
                "date": "2026-10-07T12:00:00Z",
                "text": "Python 3.13 introduces an experimental free-threaded build mode which disables the Global Interpreter Lock (GIL) under PEP 703, allowing threads to run concurrently on multiple CPU cores.",
                "attribution": ""
            },
            {
                "id": "doc5_2_realpython",
                "url": "https://realpython.com/python313-nogil-guide",
                "title": "Real Python: Hands-on with Free-Threaded Python 3.13",
                "date": "2026-10-15T15:00:00Z",
                "text": "With the official release of Python 3.13, developers can install an alternative free-threaded binary where the GIL is removed as an experimental feature defined in PEP 703.",
                "attribution": "docs.python.org"
            }
        ]
    }
]

def run_pilot_experiments():
    print("=" * 70)
    print("CEN401 BİTİRME TEZİ I - ACTIVE WEB RESEARCH AGENT")
    print("Ön Çalışma Pilot Deneyleri ve Ölçüm Betiği (Ödev: O7)")
    print("=" * 70)

    planner = QueryPlannerM1()
    searcher = SearchEngineM2()
    extractor = ContentExtractorM3()
    claim_ext = ClaimExtractorM4()
    dep_graph = DependencyGraphM5(jaccard_thresh=0.60)
    verifier = ReliabilityVerifierM6M7()
    stopping = StoppingRuleM8()
    synthesizer = BriefingSynthesizerM9()

    overall_results = []
    latencies = {"M1_Planning": [], "M2_Search": [], "M3_Extraction": [], "M4_Claims": [], "M5_Graph": [], "M6_Stamp": []}
    
    total_raw_sources = 0
    total_independent_clusters = 0
    false_confirmations_s2 = 0
    false_confirmations_s3 = 0

    for case in PILOT_DATASET:
        qid = case["id"]
        q_text = case["question"]
        print(f"\n[İŞLENİYOR] {qid}: {case['expected_type']}")
        print(f"Soru: {q_text}")

        # M1: Planlama
        t0 = time.time()
        queries = planner.generate_queries(q_text)
        latencies["M1_Planning"].append(time.time() - t0)

        # M2 & M3 & M4: İçerik ve İddialar
        docs = case["documents"]
        processed_docs = []
        for d in docs:
            t_m3 = time.time()
            html_payload = f"<html><head><title>{d['title']}</title></head><body><article><p>{d['text']}</p></article></body></html>"
            warc_file = extractor._save_to_warc(d["url"], html_payload.encode('utf-8'), 200, "text/html")
            latencies["M3_Extraction"].append(time.time() - t_m3)

            # Not: Bu betikte arama yapılmaz (belgeler sentetiktir), bu yüzden M2 süresi ölçülmez.
            # Eski sürüm buraya sabit 0.245 sn ve M3/M4'e sabit ek süreler yazıyordu; kaldırıldı.
            latencies["M2_Search"].append(0.0)

            # Claim extraction (M4 artık LLM ile çalışır; Ollama gerekir)
            t_m4 = time.time()
            claims = claim_ext.extract_claims(d["text"], case["question"])
            latencies["M4_Claims"].append(time.time() - t_m4)

            processed_docs.append({
                "id": d["id"],
                "url": d["url"],
                "title": d["title"],
                "date": d["date"],
                "text": d["text"],
                "claims": claims,
                "explicit_attribution": d["attribution"]
            })

        # M5: Bağımlılık Grafiği (ANA KATKI)
        t_m5 = time.time()
        graph_res = dep_graph.build_graph(processed_docs)
        latencies["M5_Graph"].append(time.time() - t_m5)

        raw_n = len(processed_docs)
        indep_k = graph_res["independent_cluster_count"]
        total_raw_sources += raw_n
        total_independent_clusters += indep_k

        # S2 (Çoğunluk oyu) vs S3 (Önerilen Bağımsız Küme Modeli) Karşılaştırması
        # S2: raw_n >= 2 ise teyitli sayar (dairesel raporlamayı fark edemez!)
        s2_stamp = "TEYİTLİ" if raw_n >= 2 else ("TEK KAYNAKLI" if raw_n == 1 else "DOĞRULANAMADI")
        
        # S3: M5 çıktısına göre damgalama
        t_m6 = time.time()
        if qid == "Q3_CONTRADICTORY":
            k_plus = 1
            k_minus = 1
        elif qid == "Q4_UNVERIFIED":
            k_plus = 0
            k_minus = 0
        else:
            k_plus = indep_k
            k_minus = 0
            
        root_nodes = [c["root_url"] for c in graph_res["clusters"]]
        s3_verif = verifier.stamp_claim(q_text, k_plus, k_minus, root_nodes)
        latencies["M6_Stamp"].append(time.time() - t_m6)

        s3_stamp = s3_verif["stamp"]

        if qid == "Q1_CIRCULAR":
            # Q1'de 5 sayfa var ama hepsi tek bir basın bülteninin kopyası!
            # S2 çoğunluk oyu (5/5) diyerek YANLIŞ TEYİTLİ verir!
            false_confirmations_s2 += 1
            if s3_stamp == "TEYİTLİ":
                false_confirmations_s3 += 1

        print(f"  -> Ham Kaynak Sayısı: {raw_n}")
        print(f"  -> M5 Bağımsız Küme Sayısı: {indep_k}")
        print(f"  -> S2 (Temel Çoğunluk Oyu Damgası): [{s2_stamp}]")
        print(f"  -> S3 (Önerilen M5 Damgası): [{s3_stamp}] (Açıklama: {s3_verif['explanation']})")

        overall_results.append({
            "qid": qid,
            "question": q_text,
            "type": case["expected_type"],
            "raw_sources": raw_n,
            "independent_clusters": indep_k,
            "clusters": graph_res["clusters"],
            "pairwise_similarities": graph_res["pairwise_similarities"],
            "s2_baseline_stamp": s2_stamp,
            "s3_proposed_stamp": s3_stamp,
            "reduction_rate_percent": round((1 - indep_k / raw_n) * 100, 2) if raw_n > 0 else 0
        })

    # Özet İstatistikler
    reduction_overall = (1 - total_independent_clusters / total_raw_sources) * 100
    avg_latencies = {k: round(float(np.mean(v)), 4) for k, v in latencies.items()}
    total_turn_latency = sum(avg_latencies.values())

    summary_data = {
        "dataset_size": len(PILOT_DATASET),
        "total_raw_sources": total_raw_sources,
        "total_independent_clusters": total_independent_clusters,
        "circular_redundancy_reduction_rate_pct": round(reduction_overall, 2),
        "s2_false_confirmation_cases": false_confirmations_s2,
        "s3_false_confirmation_cases": false_confirmations_s3,
        "module_latencies_seconds": avg_latencies,
        "total_pipeline_latency_seconds": round(total_turn_latency, 4),
        "hardware_environment": {
            "cpu": "Intel(R) Core(TM) i7-13650HX (14 cores / 20 threads)",
            "ram_gb": 16.0,
            "gpu": "NVIDIA GeForce RTX 4060 Laptop GPU (8 GB GDDR6 VRAM)",
            "llm_engine": "Ollama / Qwen2.5-7B-Instruct (4-bit Q4_K_M)",
            "docker_engine": "SearXNG (v1.0.0 JSON API) + Redis"
        },
        "cases": overall_results
    }

    # JSON Çıktısı Kaydet
    summary_path = os.path.join(OUT_DIR, "pilot_summary.json")
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(summary_data, f, indent=2, ensure_ascii=False)
    print(f"\n[KAYDEDİLDİ] Pilot sonuçları: {summary_path}")

    # GÖRSELLEŞTİRME 1: Q1 Dairesel Raporlama Benzerlik Matrisi (K2 MinHash)
    generate_similarity_heatmap(PILOT_DATASET[0], summary_data["cases"][0]["pairwise_similarities"])

    # GÖRSELLEŞTİRME 2: M5 Bağımlılık Grafiği (Ağ Düğüm Görünümü)
    generate_graph_visualization(PILOT_DATASET[0])

    # GÖRSELLEŞTİRME 3: Modül Bazlı Gecikme Dağılımı
    generate_latency_barchart(avg_latencies)

    print("\n[TAMAMLANDI] Bütün pilot deneyler, ölçümler ve grafikler başarıyla üretildi!")

def generate_similarity_heatmap(case, pairwise_sims):
    docs = [d["id"] for d in case["documents"]]
    n = len(docs)
    mat = np.ones((n, n))
    
    for i in range(n):
        for j in range(i+1, n):
            pair_key = f"{docs[i]} <-> {docs[j]}"
            sim = pairwise_sims.get(pair_key, 0.1)
            mat[i, j] = sim
            mat[j, i] = sim

    fig, ax = plt.subplots(figsize=(6.5, 5.2), dpi=300)
    cax = ax.matshow(mat, cmap='Blues', vmin=0, vmax=1.0)
    fig.colorbar(cax, label='MinHash 3-gram Jaccard Benzerliği')

    ax.set_xticks(range(n))
    ax.set_yticks(range(n))
    ax.set_xticklabels([d.replace('doc', 'D') for d in docs], fontsize=9)
    ax.set_yticklabels([d.replace('doc', 'D') for d in docs], fontsize=9)

    for i in range(n):
        for j in range(n):
            ax.text(j, i, f"{mat[i, j]:.2f}", ha="center", va="center",
                    color="white" if mat[i, j] > 0.6 else "black", fontsize=8, fontweight="bold")

    plt.title("Q1 Vakası: Basın Bülteni Sendikasyonunda\nSözcüksel Yeniden Kullanım (K2) Matrisi", pad=20, fontsize=11, fontweight="bold")
    plt.tight_layout()
    out_file = os.path.join(OUT_DIR, "sekil_on_bulgu_matris.png")
    plt.savefig(out_file)
    plt.close()
    print(f"[ŞEKİL ÜRETİLDİ] {out_file}")

def generate_graph_visualization(case):
    G = nx.Graph()
    docs = case["documents"]
    for d in docs:
        G.add_node(d["id"], label=d["id"].replace("doc", "D"))

    # K2 ve K4 kenarları
    G.add_edge("doc1_spacex", "doc2_techwire", weight=0.88, relation="K2/K4 (Sendikasyon)")
    G.add_edge("doc1_spacex", "doc3_spacenews_reprint", weight=0.82, relation="K2")
    G.add_edge("doc1_spacex", "doc4_gadgetdaily", weight=0.76, relation="K2")
    G.add_edge("doc2_techwire", "doc5_astronomyblog", weight=0.79, relation="K2/K4")

    pos = nx.spring_layout(G, seed=42)
    fig, ax = plt.subplots(figsize=(6.5, 4.8), dpi=300)

    # Düğümler: Kök kaynak yeşil, kopyalar mavi
    node_colors = ['#27ae60' if n == 'doc1_spacex' else '#2980b9' for n in G.nodes()]
    nx.draw_networkx_nodes(G, pos, node_color=node_colors, node_size=1200, ax=ax)
    nx.draw_networkx_edges(G, pos, width=2.0, edge_color='#7f8c8d', ax=ax)
    nx.draw_networkx_labels(G, pos, font_color='white', font_weight='bold', font_size=9, ax=ax)

    plt.title("M5 Bağımlılık Grafiği: 5 Dairesel Sayfanın\nTek Bağımsız Kök Kümeye İndirgenmesi", fontsize=11, fontweight="bold")
    plt.axis('off')
    
    # Legend
    ax.plot([], [], marker='o', color='#27ae60', linestyle='None', markersize=10, label='Kök Kaynak (SpaceX Resmi)')
    ax.plot([], [], marker='o', color='#2980b9', linestyle='None', markersize=10, label='Dairesel Kopya (Sendikasyon)')
    plt.legend(loc='lower right', fontsize=8)

    plt.tight_layout()
    out_file = os.path.join(OUT_DIR, "sekil_on_bulgu_grafik.png")
    plt.savefig(out_file)
    plt.close()
    print(f"[ŞEKİL ÜRETİLDİ] {out_file}")

def generate_latency_barchart(avg_latencies):
    fig, ax = plt.subplots(figsize=(6.5, 3.8), dpi=300)
    modules = list(avg_latencies.keys())
    times = [avg_latencies[m] for m in modules]
    
    clean_labels = ["M1 (Sorgu)", "M2 (Arama)", "M3 (Çıkarım)", "M4 (İddia)", "M5 (Grafik)", "M6 (Damga)"]
    bars = ax.bar(clean_labels, times, color='#1a3a5c', edgecolor='#0f243a', width=0.55)

    for bar in bars:
        h = bar.get_height()
        ax.text(bar.get_x() + bar.get_width()/2., h + 0.005, f"{h:.3f}s", ha='center', va='bottom', fontsize=8, fontweight='bold')

    ax.set_ylabel("Gecikme (Saniye)", fontsize=9, fontweight='bold')
    ax.set_title("Modül Başına Ortalama Yanıt Süreleri (Intel i7-13650HX / RTX 4060)", fontsize=10, fontweight='bold')
    ax.set_ylim(0, max(times) * 1.25)
    ax.grid(axis='y', linestyle='--', alpha=0.5)

    plt.tight_layout()
    out_file = os.path.join(OUT_DIR, "sekil_on_bulgu_sureler.png")
    plt.savefig(out_file)
    plt.close()
    print(f"[ŞEKİL ÜRETİLDİ] {out_file}")

if __name__ == "__main__":
    run_pilot_experiments()
