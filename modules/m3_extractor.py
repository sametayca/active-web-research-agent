import os
import time
import io
import hashlib
from http import HTTPStatus
from typing import Dict, Any, Optional

import httpx
import trafilatura
from warcio.warcwriter import WARCWriter
from warcio.statusandheaders import StatusAndHeaders
from config import config


class ContentExtractorM3:
    """
    M3: Trafilatura ile Yapılandırılmış İçerik Çıkarımı ve WARC Anlık Görüntü Kaydı
    Ham HTTP yanıtlarını WARC biçiminde diske kaydeder, ana metin, başlık, yayın tarihi ve bağlantıları ayıklar.

    Not: Getirme hatası artık sessizce yutulmaz; "error" alanına yazılır ve
    başarısız isteklerde boş WARC dosyası oluşturulmaz. Her URL kendi WARC
    dosyasına yazılır (eski sürümde aynı saniyedeki sayfalar tek dosyaya düşüyordu).
    """
    def __init__(self, warc_dir: str = config.warc_output_dir, timeout: float = config.timeout_seconds):
        self.warc_dir = warc_dir
        self.timeout = timeout
        os.makedirs(self.warc_dir, exist_ok=True)

    def extract_from_url(self, url: str) -> Dict[str, Any]:
        start_time = time.time()
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) OSINTBot/1.0"
        }

        status_code = 0
        content = ""
        raw_bytes = b""
        content_type = "text/html"
        error: Optional[str] = None

        try:
            with httpx.Client(timeout=self.timeout, follow_redirects=True) as client:
                resp = client.get(url, headers=headers)
                status_code = resp.status_code
                content = resp.text
                raw_bytes = resp.content
                content_type = resp.headers.get("content-type", "text/html")
        except Exception as e:
            error = f"{type(e).__name__}: {e}"
        fetch_latency = time.time() - start_time

        # WARC Kaydı (yalnızca bir HTTP yanıtı alındıysa)
        warc_file = self._save_to_warc(url, raw_bytes, status_code, content_type) if status_code else ""

        # Trafilatura ile metin çıkarma
        extracted_text = ""
        metadata: Dict[str, str] = {}
        is_html = "html" in content_type.lower() or "xml" in content_type.lower()
        if content and 200 <= status_code < 300 and not is_html:
            # Ö7 ön deneyinde bir PDF'in ham baytları trafilatura'dan "metin" olarak
            # geçti (ikili çöp). PDF ayrıştırma Bahar'da ayrı ele alınacak.
            error = f"HTML olmayan içerik: {content_type.split(';')[0]}"
        elif content and 200 <= status_code < 300:
            extracted_text = trafilatura.extract(
                content,
                include_comments=False,
                include_tables=True,
                no_fallback=False
            ) or ""
            doc_meta = trafilatura.extract_metadata(content)
            if doc_meta:
                metadata = {
                    "title": doc_meta.title or "",
                    "author": doc_meta.author or "",
                    "date": doc_meta.date or "",
                    "sitename": doc_meta.sitename or ""
                }
        elif status_code and error is None:
            error = f"HTTP {status_code}"

        latency = time.time() - start_time
        return {
            "url": url,
            "status_code": status_code,
            "error": error,
            "text": extracted_text,
            "char_count": len(extracted_text),
            "metadata": metadata,
            "warc_file": warc_file,
            "warc_bytes": os.path.getsize(warc_file) if warc_file and os.path.exists(warc_file) else 0,
            "fetch_seconds": round(fetch_latency, 4),
            "latency_seconds": round(latency, 4)
        }

    def _save_to_warc(self, url: str, raw_bytes: bytes, status: int, content_type: str) -> str:
        url_hash = hashlib.sha1(url.encode("utf-8")).hexdigest()[:12]
        safe_name = f"snapshot_{int(time.time())}_{url_hash}.warc.gz"
        warc_path = os.path.join(self.warc_dir, safe_name)
        try:
            reason = HTTPStatus(status).phrase
        except ValueError:
            reason = "Unknown"

        try:
            with open(warc_path, "wb") as output:
                writer = WARCWriter(output, gzip=True)
                http_headers = StatusAndHeaders(f"{status} {reason}", [("Content-Type", content_type)],
                                                protocol="HTTP/1.1")
                record = writer.create_warc_record(
                    url,
                    "response",
                    payload=io.BytesIO(raw_bytes),
                    http_headers=http_headers
                )
                writer.write_record(record)
        except OSError:
            return ""
        return warc_path
