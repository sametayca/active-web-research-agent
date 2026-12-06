import re
import json
import httpx
from typing import List
from pydantic import BaseModel, Field, ValidationError, field_validator
from config import config


class LLMUnavailableError(RuntimeError):
    """Ollama'ya ulaşılamadığında veya model geçerli yanıt vermediğinde fırlatılır."""


class QueryPlan(BaseModel):
    """M1 çıktı şeması. LLM yanıtı bu şemaya uymazsa yeniden denenir."""
    queries: List[str] = Field(min_length=2, max_length=4)

    @field_validator("queries")
    @classmethod
    def temizle(cls, v: List[str]) -> List[str]:
        out, seen = [], set()
        for q in v:
            q = re.sub(r"\s+", " ", q).strip().strip('"')
            if len(q) < 3 or q.lower() in seen:
                continue
            seen.add(q.lower())
            out.append(q)
        if len(out) < 2:
            raise ValueError("en az iki farklı sorgu gerekli")
        return out[:4]


# Ö7 ön deneyinde istemdeki İngilizce açı adları ("root facts", "conflicting
# reports") sorgulara aynen sızdı. Bu kalıplar artık istemde yer almıyor ve
# çıktıda görülürse sorgu reddedilip yeniden deneniyor.
META_IFADELER = re.compile(
    r"\b(root facts|official sources|conflicting reports|alternative reports|"
    r"kontr veri|alternatif raporlar)\b", re.IGNORECASE)

TR_KARAKTER = re.compile(r"[çğıöşüÇĞİÖŞÜ]")
TR_KELIME = re.compile(r"\b(ne|nedir|kaç|kadar|mı|mi|mu|mü|hangi|nasıl|neden|için|ve|ile|yılı)\b", re.IGNORECASE)


def soru_dili(question: str) -> str:
    """Basit dil kestirimi: Türkçe karakter veya sık Türkçe sözcük varsa 'tr'."""
    if TR_KARAKTER.search(question) or len(TR_KELIME.findall(question)) >= 2:
        return "tr"
    return "en"


ISTEM = {
    "tr": """Sen bir açık kaynak araştırma asistanısın. Aşağıdaki araştırma sorusu için arama motoruna yazılacak 3 veya 4 kısa sorgu üret.
Kurallar:
- Sorguları TÜRKÇE yaz; sorudaki özel adları, sayıları ve yılları aynen koru.
- Sorgulardan biri sorunun kendisine en yakın anahtar sözcükler olsun.
- Biri resmî kaynağı (bakanlık, kurum, şirket açıklaması) hedeflesin.
- Biri farklı veya çelişen değerleri bulmaya yönelsin (ör. "itiraz", "tepki", "farklı rakam").
- Yalnızca arama motoruna yazılacak sorguyu yaz; açıklama ekleme.
Soru: "{q}"
Yanıtı yalnızca şu JSON biçiminde ver: {{"queries": ["...", "..."]}}""",
    "en": """You are an open-source research assistant. Write 3 or 4 short search-engine queries for the research question below.
Rules:
- Write the queries in ENGLISH; keep names, numbers and years exactly as in the question.
- One query should be the closest keyword form of the question itself.
- One should target the primary/official source (agency, company, paper).
- One should look for differing or conflicting figures (e.g. "dispute", "criticism", "different figure").
- Write only the query text itself, without explanations.
Question: "{q}"
Return only this JSON: {{"queries": ["...", "..."]}}""",
}


class QueryPlannerM1:
    """
    M1: Araştırma sorusundan arama sorguları üretir (yerel LLM, Ollama).

    - Sorgular sorunun diliyle üretilir (Türkçe / İngilizce).
    - LLM çıktısı Ollama'nın JSON şeması modu ile istenir ve Pydantic (QueryPlan)
      ile doğrulanır; geçersizse en fazla `max_retries` kez yeniden denenir.
    - Varsayılan olarak yalnızca LLM kullanılır; Ollama yoksa hata fırlatılır.
      allow_fallback=True verilirse kural tabanlı yedek devreye girer.
    - `last_method` ("llm" / "rule_fallback"), `last_language` ve `last_attempts`
      deney günlüğüne yazılmak üzere saklanır.
    """
    def __init__(self,
                 ollama_url: str = config.ollama_url,
                 model: str = config.backbone_model,
                 timeout: float = config.llm_timeout_seconds,
                 allow_fallback: bool = False,
                 max_retries: int = 2):
        self.ollama_url = ollama_url
        self.model = model
        self.timeout = timeout
        self.allow_fallback = allow_fallback
        self.max_retries = max_retries
        self.last_method = None
        self.last_language = None
        self.last_attempts = 0

    def generate_queries(self, question: str) -> List[str]:
        self.last_language = soru_dili(question)
        try:
            queries = self._llm_queries(question, self.last_language)
            self.last_method = "llm"
            return queries
        except LLMUnavailableError:
            if not self.allow_fallback:
                raise
            self.last_method = "rule_fallback"
            return self._rule_queries(question, self.last_language)

    def _call(self, prompt: str, seed: int) -> str:
        try:
            with httpx.Client(timeout=self.timeout) as client:
                res = client.post(self.ollama_url, json={
                    "model": self.model,
                    "prompt": prompt,
                    "stream": False,
                    "format": QueryPlan.model_json_schema(),
                    "options": {"temperature": config.temperature, "seed": seed},
                })
                res.raise_for_status()
                return res.json().get("response", "")
        except (httpx.HTTPError, ValueError) as e:
            raise LLMUnavailableError(
                f"Ollama isteği başarısız ({self.ollama_url}, model={self.model}): {e}. "
                f"Ollama açık mı ve model indirildi mi? -> ollama pull {self.model}"
            ) from e

    def _llm_queries(self, question: str, lang: str) -> List[str]:
        prompt = ISTEM[lang].format(q=question.replace('"', "'"))
        last_err = None
        for attempt in range(self.max_retries + 1):
            self.last_attempts = attempt + 1
            text = self._call(prompt, seed=config.llm_seed + attempt)
            try:
                data = json.loads(text)
                # Sızan açıklama ifadeleri sorgudan çıkarılır, sonra şema doğrulanır
                if isinstance(data, dict) and isinstance(data.get("queries"), list):
                    data["queries"] = [META_IFADELER.sub("", str(q)) for q in data["queries"]]
                plan = QueryPlan.model_validate(data)
                return plan.queries
            except (json.JSONDecodeError, ValidationError, ValueError) as e:
                last_err = e
        raise LLMUnavailableError(f"LLM {self.max_retries + 1} denemede geçerli sorgu planı üretmedi: {last_err}")

    @staticmethod
    def _rule_queries(question: str, lang: str = "en") -> List[str]:
        # Kural tabanlı yedek (yalnızca allow_fallback=True iken)
        words = [w for w in re.sub(r"[^\w\s]", "", question).split() if len(w) > 3 or w.isdigit()]
        base = " ".join(words[:6])
        if lang == "tr":
            return [base, f"{base} resmi açıklama", f"{base} tepki itiraz"]
        return [base, f"{base} official statement", f"{base} dispute"]
