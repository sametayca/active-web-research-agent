import re
import httpx
from typing import List, Dict, Any
from config import config

class ClaimExtractorM4:
    """
    M4: Atomik İddia Ayrıştırma Hattı
    Çıkarılan metinleri pasajlara ve doğrulanabilir bağımsız iddialara (atomic claims) ayrıştırır.
    """
    def __init__(self, ollama_url: str = config.ollama_url, model: str = config.backbone_model):
        self.ollama_url = ollama_url
        self.model = model

    def extract_claims(self, text: str, max_claims: int = 5) -> List[Dict[str, Any]]:
        if not text or len(text.strip()) < 50:
            return []

        # Pasajlara bölme (ilk 3000 karakter)
        clean_text = text[:3000].replace('\n', ' ')
        sentences = [s.strip() for s in re.split(r'(?<=[.!?])\s+', clean_text) if len(s.strip()) > 30]

        claims = []
        for i, s in enumerate(sentences[:max_claims]):
            # Basit açık atıf tespiti (K4 sinyali)
            attribution_match = re.search(r'(according to|reuters reported|ap reported|aa bildirdi|iddia etti|kaynaklara göre)', s, re.IGNORECASE)
            attributed_source = attribution_match.group(0) if attribution_match else None
            
            claims.append({
                "claim_id": f"c_{i+1}",
                "statement": s,
                "explicit_attribution": attributed_source,
                "char_len": len(s)
            })
        return claims
