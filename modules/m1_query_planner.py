import re
import httpx
from typing import List
from config import config


class LLMUnavailableError(RuntimeError):
    """Ollama'ya ulaşılamadığında veya geçerli yanıt gelmediğinde fırlatılır."""


class QueryPlannerM1:
    """
    M1: Alt Soru Ayrıştırma ve Çoklu Sorgu Üretimi
    Kullanıcı araştırma sorusunu atomik alt bileşenlere ve doğrulanabilir arama sorgularına dönüştürür.

    Varsayılan olarak yalnızca LLM kullanılır; Ollama yoksa hata fırlatılır.
    allow_fallback=True verilirse kural tabanlı yedek üretici devreye girer.
    Hangi yöntemin kullanıldığı her çağrıdan sonra `last_method` alanında
    ("llm" veya "rule_fallback") saklanır; deney günlüğüne yazılmalıdır.
    """
    def __init__(self,
                 ollama_url: str = config.ollama_url,
                 model: str = config.backbone_model,
                 timeout: float = config.llm_timeout_seconds,
                 allow_fallback: bool = False):
        self.ollama_url = ollama_url
        self.model = model
        self.timeout = timeout
        self.allow_fallback = allow_fallback
        self.last_method = None

    def generate_queries(self, question: str) -> List[str]:
        try:
            queries = self._llm_queries(question)
            self.last_method = "llm"
            return queries
        except LLMUnavailableError:
            if not self.allow_fallback:
                raise
            self.last_method = "rule_fallback"
            return self._rule_queries(question)

    def _llm_queries(self, question: str) -> List[str]:
        prompt = f"""You are an OSINT research query planner. Decompose the following research question into 3-4 targeted, search-engine-ready search queries. Focus on distinct angles: root facts, official sources, and potential conflicting reports.
Question: "{question}"
Return ONLY the search queries, one per line. Do not include numbering or explanations."""

        try:
            with httpx.Client(timeout=self.timeout) as client:
                res = client.post(
                    self.ollama_url,
                    json={
                        "model": self.model,
                        "prompt": prompt,
                        "stream": False,
                        # Ollama örnekleme ayarlarını yalnızca "options" içinde okur
                        "options": {"temperature": config.temperature, "seed": config.llm_seed},
                    },
                )
                res.raise_for_status()
                text = res.json().get("response", "")
        except (httpx.HTTPError, ValueError) as e:
            raise LLMUnavailableError(
                f"Ollama isteği başarısız ({self.ollama_url}, model={self.model}): {e}. "
                f"Ollama açık mı ve model indirildi mi? -> ollama pull {self.model}"
            ) from e

        lines = []
        for line in text.splitlines():
            # Yalnızca liste işaretini sil ("1.", "2)", "-", "*"); sorgunun kendisi
            # rakamla başlayabilir (ör. "2026 yaş çay fiyatı"). Eski lstrip("0123456789...")
            # Ö7 ön deneyinde yılı da siliyordu.
            q = re.sub(r'^\s*(?:\d+[.)]\s+|[-*•]\s+)', '', line).strip().strip('"')
            if q:
                lines.append(q)
        if not lines:
            raise LLMUnavailableError(f"LLM boş yanıt döndürdü (model={self.model}).")
        return lines[:4]

    @staticmethod
    def _rule_queries(question: str) -> List[str]:
        # Kural tabanlı yedek sorgu üretici (yalnızca allow_fallback=True iken)
        words = [w for w in re.sub(r'[^\w\s]', '', question).split() if len(w) > 3]
        base_kw = " ".join(words[:4])
        return [
            f"{base_kw} official announcement",
            f"{base_kw} report investigation",
            f"{base_kw} controversy verification",
            f"{base_kw} press release source",
        ]
