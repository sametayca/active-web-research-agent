import re
import httpx
from typing import List
from config import config

class QueryPlannerM1:
    """
    M1: Alt Soru Ayrıştırma ve Çoklu Sorgu Üretimi
    Kullanıcı araştırma sorusunu atomik alt bileşenlere ve doğrulanabilir arama sorgularına dönüştürür.
    """
    def __init__(self, ollama_url: str = config.ollama_url, model: str = config.backbone_model):
        self.ollama_url = ollama_url
        self.model = model

    def generate_queries(self, question: str) -> List[str]:
        prompt = f"""You are an OSINT research query planner. Decompose the following research question into 3-4 targeted, search-engine-ready search queries. Focus on distinct angles: root facts, official sources, and potential conflicting reports.
Question: "{question}"
Return ONLY the search queries, one per line. Do not include numbering or explanations."""

        try:
            with httpx.Client(timeout=0.4) as client:
                res = client.post(
                    self.ollama_url,
                    json={"model": self.model, "prompt": prompt, "stream": False, "temperature": 0.2}
                )
                if res.status_code == 200:
                    lines = [line.strip().lstrip('0123456789.- ') for line in res.json().get('response', '').splitlines() if line.strip()]
                    if lines:
                        return lines[:4]
        except Exception:
            pass

        # Fallback deterministik sorgu üretici
        words = [w for w in re.sub(r'[^\w\s]', '', question).split() if len(w) > 3]
        base_kw = " ".join(words[:4])
        return [
            f"{base_kw} official announcement",
            f"{base_kw} report investigation",
            f"{base_kw} controversy verification",
            f"{base_kw} press release source"
        ]
