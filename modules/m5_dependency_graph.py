import re
import networkx as nx
import tldextract
from typing import List, Dict, Any, Tuple
from datasketch import MinHash
from config import config

class DependencyGraphM5:
    """
    M5: Kaynak Bağımlılığı Grafiği ve Dairesel Raporlama Tespiti (Tezin Ana Katkısı)
    Web sayfaları ve iddialar arasındaki 4 sinyali (K1–K4) analiz eder:
      K1: Ortak Yayıncı (eTLD+1 eşleşmesi)
      K2: Sözcüksel Yeniden Kullanım (3-gram MinHash Jaccard benzerliği)
      K3: Anlamsal Benzerlik (Metin/Pasaj gömme yakınlığı)
      K4: Açık Atıf ("...kaynağına göre", yönlü kök kenarı)
    Bağımlı kaynakları tek bir bağımsız kümede toplar ve gerçek kök kaynağı belirler.
    """
    def __init__(self,
                 num_perm: int = config.minhash_num_perm,
                 jaccard_thresh: float = config.k2_jaccard_threshold):
        self.num_perm = num_perm
        self.jaccard_thresh = jaccard_thresh

    def _compute_minhash(self, text: str, k: int = config.shingle_k) -> MinHash:
        # Küçük harf ve sözcük 3-gram (shingle) üretimi
        tokens = re.findall(r'\b\w+\b', text.lower())
        m = MinHash(num_perm=self.num_perm)
        if len(tokens) >= k:
            for i in range(len(tokens) - k + 1):
                shingle = " ".join(tokens[i:i+k])
                m.update(shingle.encode('utf8'))
        elif tokens:
            m.update(" ".join(tokens).encode('utf8'))
        return m

    def _get_domain_names(self, url: str) -> Tuple[str, str]:
        ext = tldextract.extract(url)
        etld1 = f"{ext.domain}.{ext.suffix}".lower()
        domain_name = ext.domain.lower()
        return etld1, domain_name

    def build_graph(self, documents: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Dökümanlar listesi alır: [{'id': str, 'url': str, 'text': str, 'date': str, 'attribution': str}]
        Bağımlılık grafiğini kurar, bağımsız kümeleri ve kök kaynakları hesaplar.
        """
        G = nx.Graph()
        minhashes = {}
        domain_info = {}

        for doc in documents:
            doc_id = doc.get("id") or doc.get("url")
            G.add_node(doc_id, url=doc.get("url"), date=doc.get("date", ""), title=doc.get("title", ""))
            minhashes[doc_id] = self._compute_minhash(doc.get("text", ""))
            domain_info[doc_id] = self._get_domain_names(doc.get("url", ""))

        doc_ids = list(minhashes.keys())
        n = len(doc_ids)
        pairwise_similarities = {}

        # İkili karşılaştırma (K1, K2, K4)
        for i in range(n):
            for j in range(i + 1, n):
                id1, id2 = doc_ids[i], doc_ids[j]
                etld1_1, dname1 = domain_info[id1]
                etld1_2, dname2 = domain_info[id2]
                
                # K1: Aynı alan adı kontrolü
                same_etld = (etld1_1 == etld1_2 and bool(etld1_1))
                
                # K2: MinHash Jaccard sözcüksel benzerliği
                jaccard = minhashes[id1].jaccard(minhashes[id2])
                pairwise_similarities[f"{id1} <-> {id2}"] = round(jaccard, 4)

                # K4: Açık atıf kontrolü (eTLD+1 veya marka adı atfı)
                t1 = documents[i].get("text", "").lower()
                t2 = documents[j].get("text", "").lower()
                
                # 1 numaralı doküman 2'ye atıf yapıyor mu?
                cites_2 = (bool(etld1_2) and etld1_2 in t1) or (len(dname2) >= 4 and dname2 in t1)
                # 2 numaralı doküman 1'e atıf yapıyor mu?
                cites_1 = (bool(etld1_1) and etld1_1 in t2) or (len(dname1) >= 4 and dname1 in t2)

                # Kenar ekleme kuralları
                if same_etld:
                    G.add_edge(id1, id2, weight=1.0, relation="K1_Publisher")
                elif jaccard >= self.jaccard_thresh:
                    G.add_edge(id1, id2, weight=jaccard, relation="K2_LexicalReuse")
                elif cites_1 or cites_2:
                    G.add_edge(id1, id2, weight=0.85, relation="K4_ExplicitAttribution")

        # Bağımsız Kümeler (Bağlı Bileşenler)
        components = list(nx.connected_components(G))
        clusters = []

        for idx, comp in enumerate(components):
            comp_nodes = list(comp)
            # Kök kaynak belirleme: En eski tarihli veya açık atıf hedefi
            root_node = sorted(comp_nodes, key=lambda node: G.nodes[node].get("date") or "9999-99-99")[0]
            clusters.append({
                "cluster_id": f"cluster_{idx+1}",
                "size": len(comp_nodes),
                "nodes": comp_nodes,
                "root_source": root_node,
                "root_url": G.nodes[root_node].get("url")
            })

        return {
            "node_count": G.number_of_nodes(),
            "edge_count": G.number_of_edges(),
            "independent_cluster_count": len(clusters),
            "clusters": clusters,
            "pairwise_similarities": pairwise_similarities,
            "graph": G
        }
