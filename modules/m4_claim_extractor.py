import re
import json
from typing import List, Dict, Any, Optional

import httpx
from pydantic import BaseModel, Field, ValidationError

from config import config


class Claim(BaseModel):
    """Tek bir atomik iddia ve onu taşıyan, sayfadan birebir alınmış pasaj."""
    statement: str = Field(min_length=10, max_length=400)
    passage: str = Field(min_length=10, max_length=600)
    attributed_source: Optional[str] = Field(default=None, max_length=120)


class ClaimList(BaseModel):
    claims: List[Claim] = Field(default_factory=list, max_length=8)


ISTEM = """You extract atomic factual claims from a web page for a fact-checking pipeline.
Research question: "{question}"

Page excerpt:
\"\"\"
{excerpt}
\"\"\"

Rules:
- Return at most {k} claims that help answer the research question. If none, return an empty list.
- Each "statement" is ONE short, self-contained factual claim (who/what/when/how much), written in the same language as the page.
- "passage" must be copied VERBATIM from the excerpt (one sentence) and must support the statement.
- "attributed_source": if the passage names who said/reported it (e.g. "according to X", "X'e göre", "X açıkladı"), give X; otherwise null.
Return only JSON: {{"claims": [{{"statement": "...", "passage": "...", "attributed_source": null}}]}}"""


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()


def _sentences(text: str) -> List[str]:
    parts = re.split(r"(?<=[.!?])\s+|\n+", text)
    return [p.strip() for p in parts if 30 <= len(p.strip()) <= 600]


def _keywords(question: str) -> set:
    return {w for w in re.findall(r"\w+", question.lower()) if len(w) > 2 or w.isdigit()}


class ClaimExtractorM4:
    """
    M4: Atomik iddia ayrıştırma.

    1. Sayfa metni cümlelere bölünür; soruyla sözcük örtüşmesi en yüksek cümleler
       (en fazla `max_chars` karakter, metindeki sırasıyla) LLM'e verilir.
    2. LLM çıktısı Ollama JSON şeması modu ile istenir, Pydantic (ClaimList) ile doğrulanır;
       geçersizse yeniden denenir.
    3. "passage" alanı sayfa metninde birebir geçmeyen iddialar atılır (uydurma pasaj koruması).
       Atılan iddia sayısı `last_dropped` alanında tutulur.
    """
    def __init__(self, ollama_url: str = config.ollama_url, model: str = config.backbone_model,
                 timeout: float = config.llm_timeout_seconds, max_chars: int = 2500, max_retries: int = 2):
        self.ollama_url = ollama_url
        self.model = model
        self.timeout = timeout
        self.max_chars = max_chars
        self.max_retries = max_retries
        self.last_dropped = 0
        self.last_attempts = 0

    def select_excerpt(self, text: str, question: str) -> str:
        sents = _sentences(text)
        kw = _keywords(question)
        scored = sorted(range(len(sents)),
                        key=lambda i: -len(kw & set(re.findall(r"\w+", sents[i].lower()))))
        chosen, total = [], 0
        for i in scored:
            if total + len(sents[i]) > self.max_chars:
                continue
            chosen.append(i)
            total += len(sents[i])
        return "\n".join(sents[i] for i in sorted(chosen))

    def _call(self, prompt: str, seed: int) -> str:
        with httpx.Client(timeout=self.timeout) as client:
            res = client.post(self.ollama_url, json={
                "model": self.model, "prompt": prompt, "stream": False,
                "format": ClaimList.model_json_schema(),
                "options": {"temperature": config.temperature, "seed": seed},
            })
            res.raise_for_status()
            return res.json().get("response", "")

    def extract_claims(self, text: str, question: str, max_claims: int = 5) -> List[Dict[str, Any]]:
        self.last_dropped = 0
        if not text or len(text.strip()) < 50:
            return []
        excerpt = self.select_excerpt(text, question)
        if not excerpt:
            return []
        prompt = ISTEM.format(question=question.replace('"', "'"), excerpt=excerpt, k=max_claims)

        parsed: Optional[ClaimList] = None
        for attempt in range(self.max_retries + 1):
            self.last_attempts = attempt + 1
            try:
                parsed = ClaimList.model_validate(json.loads(self._call(prompt, config.llm_seed + attempt)))
                break
            except (json.JSONDecodeError, ValidationError):
                continue
        if parsed is None:
            return []

        page = _norm(text)
        out = []
        for c in parsed.claims[:max_claims]:
            if _norm(c.passage) not in page:
                self.last_dropped += 1
                continue
            src = c.attributed_source
            if src and _norm(src) not in _norm(c.passage):
                src = None   # pasajda geçmeyen kaynak adı kabul edilmez
            out.append({"claim_id": f"c_{len(out) + 1}", "statement": c.statement.strip(),
                        "passage": c.passage.strip(), "attributed_source": src})
        return out
