from typing import List, Dict, Any

class BriefingSynthesizerM9:
    """
    M9: Güvenilirlik Damgalı Brifing Üretimi
    Kullanıcıya iddiaları, kök kaynaklara atıfları ve damgaları içeren yapılandırılmış brifing sunar.
    """
    def synthesize_brief(self, question: str, stamped_claims: List[Dict[str, Any]], stats: Dict[str, Any]) -> str:
        lines = []
        lines.append(f"# OSINT ARAŞTIRMA BRİFİNGİ")
        lines.append(f"**Araştırma Sorusu:** {question}\n")
        lines.append("## Özet İstatistikler")
        lines.append(f"- Taranan Toplam Sayfa: {stats.get('total_pages', 0)}")
        lines.append(f"- Tespit Edilen Bağımsız Kaynak Kümesi: {stats.get('independent_clusters', 0)}")
        lines.append(f"- Dairesel Raporlama İndirgeme Oranı: %{stats.get('reduction_rate', 0.0):.1f}\n")
        
        lines.append("## Doğrulanmış İddialar ve Güvenilirlik Damgaları")
        for item in stamped_claims:
            stamp = item.get("stamp", "")
            icon = "✅" if stamp == "TEYİTLİ" else ("📌" if stamp == "TEK KAYNAKLI" else ("⚠️" if stamp == "ÇELİŞKİLİ" else "❓"))
            lines.append(f"### {icon} [{stamp}]")
            lines.append(f"> \"{item.get('claim', '')}\"")
            lines.append(f"- **Değerlendirme:** {item.get('explanation', '')}")
            roots = ", ".join(item.get("root_sources", []))
            lines.append(f"- **Kök Kaynak(lar):** {roots}\n")
            
        lines.append("---")
        lines.append("*Not: Bu brifing CEN401 Bitirme Tezi (Takım OEC-1060) aktif web araştırma ajanı prototipi tarafından otomatik üretilmiştir.*")
        return "\n".join(lines)
