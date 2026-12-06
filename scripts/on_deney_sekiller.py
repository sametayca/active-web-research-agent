"""Ö7 ön deney JSON çıktısından rapor şekillerini üretir.

Kullanım: python scripts/on_deney_sekiller.py [data/on_deney/on_deney_XXXX.json]
"""
import os
import sys
import glob
import json
from urllib.parse import urlparse

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
path = sys.argv[1] if len(sys.argv) > 1 else sorted(glob.glob(os.path.join(ROOT, "data", "on_deney", "on_deney_*.json")))[-1]
d = json.load(open(path, encoding="utf-8"))
OUT = os.path.dirname(path)
qs = d["questions"]
ids = [q["id"] for q in qs]

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                     "axes.spines.top": False, "axes.spines.right": False})
C = {"M1": "#2a6f97", "M2": "#61a5c2", "M3": "#e9c46a", "M5": "#9c6644",
     "ok": "#2a9d8f", "empty": "#e9c46a", "403": "#e76f51", "net": "#6c757d"}

# --- Şekil 1: modül başına süre ---
fig, ax = plt.subplots(figsize=(7.5, 3.2))
left = [0] * len(qs)
for m in ["M1", "M2", "M3", "M5"]:
    vals = [q[m.lower()]["seconds"] for q in qs]
    ax.barh(ids, vals, left=left, color=C[m], label=m, height=0.6)
    left = [a + b for a, b in zip(left, vals)]
for i, t in enumerate(left):
    ax.text(t + 0.4, i, f"{t:.1f} sn", va="center", fontsize=9)
ax.invert_yaxis()
ax.set_xlabel("Süre (saniye)")
ax.legend(ncol=4, loc="lower center", bbox_to_anchor=(0.5, 1.0), frameon=False)
ax.set_xlim(0, max(left) * 1.15)
fig.tight_layout()
fig.savefig(os.path.join(OUT, "sekil_sureler.png"), dpi=200)

# --- Şekil 2: M3 sayfa sonuçları ---
cats = [("Metin çıkarıldı", "ok"), ("HTTP 200, PDF / metin yok", "empty"),
        ("HTTP 403", "403"), ("Bağlantı hatası", "net")]
def cat_of(p):
    if p["status_code"] == 0:
        return "net"
    if p["status_code"] == 403:
        return "403"
    # PDF'ten çıkan "metin" ikili çöptür; kullanılabilir sayılmaz
    if p["url"].lower().endswith(".pdf"):
        return "empty"
    if 200 <= p["status_code"] < 300 and p["char_count"] >= d["config"]["min_chars_for_m5"]:
        return "ok"
    return "empty"
counts = {k: [sum(1 for p in q["m3"]["pages"] if cat_of(p) == k) for q in qs] for _, k in cats}
fig, ax = plt.subplots(figsize=(7.5, 3.0))
left = [0] * len(qs)
for label, k in cats:
    ax.barh(ids, counts[k], left=left, color=C[k], label=label, height=0.6)
    left = [a + b for a, b in zip(left, counts[k])]
ax.invert_yaxis()
ax.set_xlabel("Sayfa sayısı (soru başına ilk 8 tekil URL)")
ax.legend(ncol=4, loc="lower center", bbox_to_anchor=(0.5, 1.0), frameon=False, fontsize=8.5)
fig.tight_layout()
fig.savefig(os.path.join(OUT, "sekil_m3_sonuclar.png"), dpi=200)

# --- Şekil 3: S3 ve S4 bağımlılık grafikleri ---
def host(u):
    h = urlparse(u).netloc
    return h[4:] if h.startswith("www.") else h

fig, axes = plt.subplots(1, 2, figsize=(9, 3.8))
for ax, qid in zip(axes, ["S3", "S4"]):
    q = next(x for x in qs if x["id"] == qid)
    m5 = q["m5"]
    G = nx.Graph()
    for nid, u in m5["doc_index"].items():
        G.add_node(nid, label=host(u))
    for e in m5["edges"]:
        G.add_edge(e["a"], e["b"], rel=e["relation"].split("_")[0])
    pos = nx.circular_layout(G)
    ecol = ["#e76f51" if G.edges[e]["rel"] == "K4" else "#2a6f97" for e in G.edges]
    nx.draw_networkx_edges(G, pos, ax=ax, edge_color=ecol, width=1.6)
    nx.draw_networkx_nodes(G, pos, ax=ax, node_color="#f1f3f5", edgecolors="#495057", node_size=260)
    nx.draw_networkx_labels(G, pos, ax=ax, labels={n: n for n in G.nodes}, font_size=7)
    for n, (x, y) in pos.items():
        ax.text(x, y - 0.2, G.nodes[n]["label"], ha="center", va="top", fontsize=6.5)
    ax.set_title(f"{qid}: {m5['documents']} sayfa → {m5['independent_clusters']} küme", fontsize=10)
    ax.set_xlim(-1.5, 1.5); ax.set_ylim(-1.5, 1.35); ax.axis("off")
axes[1].plot([], [], color="#e76f51", label="K4 (açık atıf)")
axes[1].plot([], [], color="#2a6f97", label="K1 (aynı yayıncı)")
axes[1].legend(loc="lower right", fontsize=8, frameon=False)
fig.tight_layout()
fig.savefig(os.path.join(OUT, "sekil_m5_grafik.png"), dpi=200)
print("Şekiller:", OUT)
