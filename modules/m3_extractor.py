import os
import time
import io
import httpx
import trafilatura
from typing import Dict, Any, Optional
from warcio.warcwriter import WARCWriter
from warcio.statusandheaders import StatusAndHeaders
from config import config

class ContentExtractorM3:
    """
    M3: Trafilatura ile Yapılandırılmış İçerik Çıkarımı ve WARC Anlık Görüntü Kaydı
    Ham HTTP yanıtlarını WARC biçiminde diske kaydeder, ana metin, başlık, yayın tarihi ve bağlantıları ayıklar.
    """
    def __init__(self, warc_dir: str = config.warc_output_dir):
        self.warc_dir = warc_dir
        os.makedirs(self.warc_dir, exist_ok=True)

    def extract_from_url(self, url: str) -> Dict[str, Any]:
        start_time = time.time()
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) OSINTBot/1.0"
        }

        try:
            with httpx.Client(timeout=10.0, follow_redirects=True) as client:
                resp = client.get(url, headers=headers)
                status_code = resp.status_code
                content = resp.text
                raw_bytes = resp.content
                content_type = resp.headers.get("content-type", "text/html")
        except Exception as e:
            # Örnek içerik çıkarım fallback'i
            status_code = 0
            content = ""
            raw_bytes = b""
            content_type = "text/html"

        # WARC Kaydı
        warc_file = self._save_to_warc(url, raw_bytes, status_code, content_type)

        # Trafilatura ile metin çıkarma
        extracted_text = ""
        metadata = {}
        if content:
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

        latency = time.time() - start_time
        return {
            "url": url,
            "status_code": status_code,
            "text": extracted_text,
            "char_count": len(extracted_text),
            "metadata": metadata,
            "warc_file": warc_file,
            "latency_seconds": round(latency, 4)
        }

    def _save_to_warc(self, url: str, raw_bytes: bytes, status: int, content_type: str) -> str:
        safe_name = "snapshot_" + str(int(time.time())) + ".warc.gz"
        warc_path = os.path.join(self.warc_dir, safe_name)
        
        try:
            with open(warc_path, "ab") as output:
                writer = WARCWriter(output, gzip=True)
                http_headers = StatusAndHeaders(f"{status} OK", [("Content-Type", content_type)])
                record = writer.create_warc_record(
                    url,
                    "response",
                    payload=io.BytesIO(raw_bytes),
                    http_headers=http_headers
                )
                writer.write_record(record)
        except Exception:
            pass
        return warc_path
