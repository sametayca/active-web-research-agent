import time
import httpx
from typing import Dict, Any
from urllib.parse import urlparse
from config import config


class SearchEngineError(RuntimeError):
    """SearXNG'ye ulaşılamadığında veya geçersiz yanıt döndüğünde fırlatılır."""


class SearchEngineM2:
    """
    M2: SearXNG Üst Arama Motoru ve URL Tekilleştirme
    SearXNG JSON API'sine bağlanır, sonuçları toplar, URL normalize eder ve tekilleştirir.

    Not: Eski sürümdeki "SearXNG kapalıysa sahte sonuç üret" yedeği kaldırıldı.
    Arama başarısız olursa SearchEngineError fırlatılır; böylece deney sonuçlarına
    hiçbir zaman uydurma URL karışmaz.
    """
    def __init__(self, searxng_url: str = config.searxng_url, timeout: float = config.timeout_seconds):
        self.searxng_url = searxng_url
        self.timeout = timeout

    def search(self, query: str, num_results: int = config.max_search_results) -> Dict[str, Any]:
        start_time = time.time()
        params = {
            "q": query,
            "format": "json",
            "language": "all",
            "categories": "general,news",
        }
        headers = {"User-Agent": "OSINTResearchAgent/1.0"}

        try:
            with httpx.Client(timeout=self.timeout) as client:
                res = client.get(self.searxng_url, params=params, headers=headers)
                res.raise_for_status()
                data = res.json()
        except (httpx.HTTPError, ValueError) as e:
            raise SearchEngineError(
                f"SearXNG araması başarısız ({self.searxng_url}): {e}. "
                "SearXNG çalışıyor mu? -> docker compose up -d"
            ) from e

        # Önce tekilleştir, sonra istenen sayıda sonucu al
        results = []
        seen = set()
        for item in data.get("results", []):
            url = self._normalize_url(item.get("url", ""))
            if not url or url in seen:
                continue
            seen.add(url)
            results.append({
                "url": url,
                "title": item.get("title", ""),
                "snippet": item.get("content", ""),
                "engine": item.get("engine", ""),
                "published_date": item.get("publishedDate"),
            })
            if len(results) >= num_results:
                break

        return {
            "query": query,
            "results": results,
            "count": len(results),
            # Yanıt vermeyen motorlar deney günlüğü için saklanır (tekrarlanabilirlik)
            "unresponsive_engines": data.get("unresponsive_engines", []),
            "latency_seconds": round(time.time() - start_time, 4),
        }

    def _normalize_url(self, raw_url: str) -> str:
        parsed = urlparse(raw_url)
        if not parsed.scheme or not parsed.netloc:
            return ""
        # Query parametrelerini temizleme (utm, ref vb.)
        return f"{parsed.scheme}://{parsed.netloc.lower()}{parsed.path}".rstrip("/")
