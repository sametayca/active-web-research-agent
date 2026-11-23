from typing import Dict, Any, List

class ReliabilityVerifierM6M7:
    """
    M6–M7: Güvenilirlik Damgası ve Çapraz Doğrulama
    M5'ten gelen bağımsız destekleyen küme sayısı (k+) ve çelişen küme sayısına (k-) göre
    iddia düzeyinde resmi güven damgasını belirler.
    
    Damgalar:
      - [TEYİTLİ]: k+ >= 2 ve k- == 0
      - [TEK KAYNAKLI]: k+ == 1 ve k- == 0 (Kök kaynak gösterilir)
      - [ÇELİŞKİLİ]: k+ >= 1 ve k- >= 1 (Çelişki gerekçesi verilir)
      - [DOĞRULANAMADI]: k+ == 0
    """
    def stamp_claim(self, claim: str, k_plus: int, k_minus: int, root_sources: List[str]) -> Dict[str, Any]:
        if k_plus >= 2 and k_minus == 0:
            stamp = "TEYİTLİ"
            explanation = f"{k_plus} bağımsız kaynak kümesi tarafından çapraz teyit edildi."
        elif k_plus == 1 and k_minus == 0:
            stamp = "TEK KAYNAKLI"
            root_display = root_sources[0] if root_sources else "Bilinmeyen Kök"
            explanation = f"Yalnızca 1 bağımsız kök kaynağa dayanıyor ({root_display}). Diğer siteler dairesel kopyadır."
        elif k_plus >= 1 and k_minus >= 1:
            stamp = "ÇELİŞKİLİ"
            explanation = f"Kaynaklar arasında çelişki tespit edildi ({k_plus} destekleyen küme vs {k_minus} çelişen küme)."
        else:
            stamp = "DOĞRULANAMADI"
            explanation = "Yeterli bağımsız delil veya doğrulayıcı kaynak bulunamadı."

        return {
            "claim": claim,
            "stamp": stamp,
            "k_plus": k_plus,
            "k_minus": k_minus,
            "root_sources": root_sources,
            "explanation": explanation
        }
