import re
from typing import List, Dict, Any, Tuple, Optional

import networkx as nx
import tldextract
from datasketch import MinHash

from config import config


# ----------------------------------------------------------------------
# K4 için kaynak adları
# ----------------------------------------------------------------------
# Haber ajansları: iki sayfanın AYNI ajansa atıf yapması ortak kök sayılır
# (K4_SharedAgency). Kurumlar (NASA, bakanlık vb.) bu listede değildir; bir
# kurum açıklamasını bağımsız olarak aktaran iki haber, metin kopyası (K2) yoksa
# bağımsız sayılır (bkz. docs/etiketleme_kilavuzu.md, Kural 4).
AJANSLAR: Dict[str, List[str]] = {
    "aa.com.tr": ["Anadolu Ajansı", "AA"],
    "dha.com.tr": ["Demirören Haber Ajansı", "DHA"],
    "iha.com.tr": ["İhlas Haber Ajansı", "İHA"],
    "anka.media": ["ANKA Haber Ajansı", "ANKA"],
    "reuters.com": ["Reuters"],
    "apnews.com": ["Associated Press", "AP"],
    "afp.com": ["Agence France-Presse", "AFP"],
}

# Alan adı kökünden türetilemeyen bilinen yayıncı adları
EK_ADLAR: Dict[str, List[str]] = {
    "nasa.gov": ["NASA"],
    "esa.int": ["ESA", "European Space Agency"],
    "nature.com": ["Nature"],
    "bbc.com": ["BBC"],
    "bbc.co.uk": ["BBC"],
    "trthaber.com": ["TRT Haber"],
    "ntv.com.tr": ["NTV"],
    "cnnturk.com": ["CNN Türk"],
}

# Kısaltma adları (AA, AP, DHA ...) yalnızca büyük harfle ve atıf kalıbı içinde eşleşir;
# uzun adlar büyük/küçük harf duyarsız eşleşir.
_ATIF_EN_ONCE = r"(?:according to|reported by|cited by|via|courtesy of|source:|sources?:|told)\s+(?:the\s+)?"
_ATIF_EN_SONRA = r"\s+(?:reported|reports|said|says|announced|stated|confirmed|told|wrote)\b"
_TR_EK = r"(?:['’]?(?:n[ıiuü]n|[ıiuü]n|y?[ae]|n[ae]))?"
_ATIF_TR_SONRA = (r"\s+(?:göre|haberine göre|aktardığına göre|bildirdiğine göre|açıklamasına göre|"
                  r"verilerine göre|muhabirinin|muhabiri|bildirdi|duyurdu|açıkladı|aktardı)\b")
_KAYNAK_TR_ONCE = r"(?:kaynak|haber kaynağı)\s*:\s*"


def _ad_deseni(ad: str) -> re.Pattern:
    """Bir kaynak adının atıf bağlamında geçişini yakalayan desen."""
    e = re.escape(ad)
    kisaltma = ad.isupper() and len(ad) <= 5
    # Kısaltmalar (AA, AP) yalnızca büyük harfle eşleşir; kalıbın geri kalanı harf duyarsız
    bas = rf"(?<!\w)(?-i:{e})" if kisaltma else rf"(?<!\w){e}"
    govde = rf"{bas}(?!\w)"
    # Türkçede ek doğrudan ada bitişebilir ("Anadolu Ajansının"), sınır ekten sonra aranır
    desen = (rf"{_ATIF_EN_ONCE}{govde}|{govde}{_ATIF_EN_SONRA}|"
             rf"{bas}{_TR_EK}(?!\w){_ATIF_TR_SONRA}|{_KAYNAK_TR_ONCE}{govde}")
    return re.compile(desen, re.IGNORECASE)


def _etld1(url: str) -> Tuple[str, str]:
    ext = tldextract.extract(url)
    return ext.top_domain_under_public_suffix.lower(), ext.domain.lower()


def kaynak_adlari(url: str) -> List[str]:
    """Bir sayfanın yayıncısını metinde temsil edebilecek adlar."""
    etld1, kok = _etld1(url)
    adlar = list(AJANSLAR.get(etld1, [])) + list(EK_ADLAR.get(etld1, []))
    if len(kok) >= 4:
        adlar.append(kok)            # ör. "haberturk", "planetary"
    return adlar


def atif_bul(text: str, ad: str) -> Optional[str]:
    """`text` içinde `ad` kaynağına açık atıf varsa eşleşen kısa parçayı döndürür."""
    m = _ad_deseni(ad).search(text)
    if not m:
        return None
    a, b = max(0, m.start() - 40), min(len(text), m.end() + 40)
    return re.sub(r"\s+", " ", text[a:b]).strip()


def atif_yapilan_ajanslar(text: str) -> Dict[str, str]:
    """Metnin atıf yaptığı haber ajansları: {ajans_alan_adı: kanıt_parçası}."""
    out = {}
    for dom, adlar in AJANSLAR.items():
        for ad in adlar:
            kanit = atif_bul(text, ad)
            if kanit:
                out[dom] = kanit
                break
    return out


class DependencyGraphM5:
    """
    M5: Kaynak bağımlılığı grafiği.

    Kenar türleri:
      K1_Publisher            iki sayfa aynı kayıtlı alan adında (eTLD+1)
      K2_LexicalReuse         sözcük 3-gram MinHash Jaccard >= eşik
      K4_ExplicitAttribution  sayfa A, kümedeki sayfa B'nin yayıncısına bağlamlı atıf yapar
                              ("X'e göre", "according to X", "X reported") veya B'nin alan
                              adına bağlantı verir. Yönlüdür (A -> B), kök seçiminde kullanılır.
      K4_SharedAgency         A ve B aynı haber ajansına atıf yapar (ajansın kendi sayfası
                              kümede olmasa bile ortak kök)
    (K3 anlamsal sinyal Bahar'da eklenecektir.)

    Ö7 ön deneyinde eski K4 kuralı, diğer sayfanın alan adı kökünün metinde herhangi
    bir yerde geçmesini atıf sayıyordu ("python", "nasa"); bu, bağımsız sayfaları tek
    kümede topluyordu. Yeni kural yalnızca atıf bağlamını kabul eder.
    """
    def __init__(self,
                 num_perm: int = config.minhash_num_perm,
                 jaccard_thresh: float = config.k2_jaccard_threshold,
                 use_links: bool = True,
                 use_shared_agency: bool = True):
        self.num_perm = num_perm
        self.jaccard_thresh = jaccard_thresh
        self.use_links = use_links
        self.use_shared_agency = use_shared_agency

    def _compute_minhash(self, text: str, k: int = config.shingle_k) -> MinHash:
        tokens = re.findall(r"\b\w+\b", text.lower())
        m = MinHash(num_perm=self.num_perm)
        if len(tokens) >= k:
            for i in range(len(tokens) - k + 1):
                m.update(" ".join(tokens[i:i + k]).encode("utf8"))
        elif tokens:
            m.update(" ".join(tokens).encode("utf8"))
        return m

    def build_graph(self, documents: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        documents: [{'id', 'url', 'text', 'date'?, 'title'?, 'outlink_domains'?}]
        Döndürür: kenarlar (sinyal ve kanıtıyla), bağımsız kümeler, kök kaynaklar.
        """
        G = nx.Graph()
        D = nx.DiGraph()   # yalnızca yönlü atıf kenarları (kök seçimi için)
        info = {}
        for doc in documents:
            did = doc.get("id") or doc.get("url")
            etld1, _ = _etld1(doc.get("url", ""))
            text = doc.get("text", "")
            info[did] = {
                "url": doc.get("url", ""), "etld1": etld1, "text": text,
                "minhash": self._compute_minhash(text),
                "names": kaynak_adlari(doc.get("url", "")),
                "outlinks": set(doc.get("outlink_domains") or []),
                "agencies": atif_yapilan_ajanslar(text) if self.use_shared_agency else {},
            }
            G.add_node(did, url=doc.get("url"), date=doc.get("date", ""), title=doc.get("title", ""))
            D.add_node(did)

        ids = list(info)
        pairwise = {}
        edges = []
        for i in range(len(ids)):
            for j in range(i + 1, len(ids)):
                a, b = ids[i], ids[j]
                A, B = info[a], info[b]
                signals = []

                if A["etld1"] and A["etld1"] == B["etld1"]:
                    signals.append(("K1_Publisher", 1.0, A["etld1"], None))

                jac = A["minhash"].jaccard(B["minhash"])
                pairwise[f"{a} <-> {b}"] = round(jac, 4)
                if jac >= self.jaccard_thresh:
                    signals.append(("K2_LexicalReuse", jac, f"Jaccard={jac:.2f}", None))

                if A["etld1"] != B["etld1"]:
                    for src, dst in ((a, b), (b, a)):
                        S, T = info[src], info[dst]
                        kanit = None
                        for ad in T["names"]:
                            kanit = atif_bul(S["text"], ad)
                            if kanit:
                                break
                        if not kanit and self.use_links and T["etld1"] in S["outlinks"]:
                            kanit = f"bağlantı -> {T['etld1']}"
                        if kanit:
                            signals.append(("K4_ExplicitAttribution", 0.85, kanit, (src, dst)))
                            D.add_edge(src, dst)

                    ortak = set(A["agencies"]) & set(B["agencies"])
                    ortak -= {A["etld1"], B["etld1"]}
                    if ortak:
                        ag = sorted(ortak)[0]
                        signals.append(("K4_SharedAgency", 0.8, f"ortak ajans: {ag}", None))

                if signals:
                    rel, w, kanit, yon = signals[0]
                    G.add_edge(a, b, weight=w, relation=rel,
                               signals=[s[0] for s in signals],
                               evidence=[s[2] for s in signals])
                    edges.append({"a": a, "b": b, "relation": rel,
                                  "signals": [s[0] for s in signals],
                                  "evidence": [s[2] for s in signals],
                                  "direction": [list(s[3]) for s in signals if s[3]]})

        clusters = []
        for idx, comp in enumerate(nx.connected_components(G)):
            nodes = list(comp)
            # Kök: kümede en çok yönlü atıf alan düğüm; yoksa en erken tarihli
            indeg = {n: D.in_degree(n) for n in nodes}
            if max(indeg.values()) > 0:
                root = max(nodes, key=lambda n: (indeg[n], -len(G.nodes[n].get("date") or "9")))
                root_rule = "atıf"
            else:
                root = sorted(nodes, key=lambda n: G.nodes[n].get("date") or "9999-99-99")[0]
                root_rule = "en erken tarih" if G.nodes[root].get("date") else "belirsiz"
            # Kümedeki sayfaların ortak atıf yaptığı ajans, kümede olmasa da kök adayıdır
            ajanslar = set.intersection(*[set(info[n]["agencies"]) for n in nodes]) if len(nodes) > 1 else set()
            clusters.append({
                "cluster_id": f"cluster_{idx + 1}",
                "size": len(nodes),
                "nodes": nodes,
                "root_source": root,
                "root_url": G.nodes[root].get("url"),
                "root_rule": root_rule,
                "external_agency_root": sorted(ajanslar)[0] if ajanslar else None,
            })

        return {
            "node_count": G.number_of_nodes(),
            "edge_count": G.number_of_edges(),
            "independent_cluster_count": len(clusters),
            "clusters": clusters,
            "edges": edges,
            "pairwise_similarities": pairwise,
            "graph": G,
        }
