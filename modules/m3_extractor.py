import os
import io
import time
import shutil
import hashlib
import tempfile
import subprocess
from http import HTTPStatus
from typing import Dict, Any, Optional, List
from urllib.parse import urljoin, urlparse

import httpx
import tldextract
import trafilatura
import re
from warcio.warcwriter import WARCWriter
from warcio.statusandheaders import StatusAndHeaders
from config import config


class ContentExtractorM3:
    """
    M3: Sayfa getirme, ana metin çıkarımı ve WARC anlık görüntü kaydı.

    - Her URL kendi WARC dosyasına yazılır; getirme hataları "error" alanına kaydedilir.
    - Yanıt `max_bytes` sınırını aşarsa indirme kesilir (Ö7'de altı PDF 96 MB tuttu).
    - HTML sayfalar trafilatura ile, PDF'ler (varsa) poppler `pdftotext` ile metne çevrilir.
      Diğer içerik türleri metin çıkarımına gönderilmez.
    - Sayfadaki dış bağlantıların kayıtlı alan adları (eTLD+1) "outlink_domains" alanında
      döndürülür; M5'teki K4 (açık atıf) kuralı bunu kullanır.
    """
    def __init__(self, warc_dir: str = config.warc_output_dir,
                 timeout: float = config.timeout_seconds,
                 max_bytes: int = config.max_response_bytes):
        self.warc_dir = warc_dir
        self.timeout = timeout
        self.max_bytes = max_bytes
        self.pdftotext = shutil.which("pdftotext")
        os.makedirs(self.warc_dir, exist_ok=True)

    # ------------------------------------------------------------------
    def extract_from_url(self, url: str) -> Dict[str, Any]:
        start_time = time.time()
        status_code, content_type, final_url, raw_bytes, error = self._fetch_httpx(url)
        note = None
        # Bazı sunucular (ör. aa.com.tr) hatalı HTTP başlığı döndürüyor ("multiple
        # Transfer-Encoding headers"); httpx bunu reddeder. Daha hoşgörülü standart
        # kütüphane istemcisiyle bir kez daha denenir.
        if error and error.startswith("RemoteProtocolError"):
            alt = self._fetch_urllib(url)
            if alt[4] is None:
                status_code, content_type, final_url, raw_bytes, error = alt
                note = "httpx protokol hatası verdi; urllib ile getirildi"
        fetch_latency = time.time() - start_time

        warc_file = ""
        if status_code and raw_bytes:
            warc_file = self._save_to_warc(url, raw_bytes, status_code, content_type or "application/octet-stream")

        kind = self._content_kind(content_type, url, raw_bytes)
        text, metadata, outlinks = "", {}, []
        if error is None and not (200 <= status_code < 300):
            error = f"HTTP {status_code}" if status_code else "yanıt yok"
        elif error is None and kind == "html":
            text, metadata, outlinks = self._from_html(raw_bytes, final_url)
            if not text:
                error = "ana metin çıkarılamadı (sayfa JavaScript ile yükleniyor olabilir)"
        elif error is None and kind == "pdf":
            text, err = self._from_pdf(raw_bytes)
            error = err
        elif error is None:
            error = f"desteklenmeyen içerik türü: {content_type.split(';')[0] or 'bilinmiyor'}"

        return {
            "note": note,
            "url": url,
            "final_url": final_url,
            "status_code": status_code,
            "content_kind": kind,
            "error": error,
            "text": text,
            "char_count": len(text),
            "metadata": metadata,
            "outlink_domains": outlinks,
            "warc_file": warc_file,
            "warc_bytes": os.path.getsize(warc_file) if warc_file and os.path.exists(warc_file) else 0,
            "fetch_seconds": round(fetch_latency, 4),
            "latency_seconds": round(time.time() - start_time, 4),
        }

    # ------------------------------------------------------------------
    HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) OSINTBot/1.0"}

    def _fetch_httpx(self, url: str):
        status, ctype, final, raw, error = 0, "", url, b"", None
        try:
            with httpx.Client(timeout=self.timeout, follow_redirects=True) as client:
                with client.stream("GET", url, headers=self.HEADERS) as resp:
                    status, ctype, final = resp.status_code, resp.headers.get("content-type", ""), str(resp.url)
                    declared = int(resp.headers.get("content-length") or 0)
                    if declared > self.max_bytes:
                        error = f"yanıt boyut sınırını aşıyor ({declared} bayt)"
                    else:
                        buf = bytearray()
                        for chunk in resp.iter_bytes():
                            buf.extend(chunk)
                            if len(buf) > self.max_bytes:
                                error = f"yanıt boyut sınırını aştı (>{self.max_bytes} bayt)"
                                break
                        if error is None:
                            raw = bytes(buf)
        except Exception as e:
            error = f"{type(e).__name__}: {e}"
        return status, ctype, final, raw, error

    def _fetch_urllib(self, url: str):
        import urllib.request
        import urllib.error
        try:
            req = urllib.request.Request(url, headers=self.HEADERS)
            with urllib.request.urlopen(req, timeout=self.timeout) as f:
                raw = f.read(self.max_bytes + 1)
                if len(raw) > self.max_bytes:
                    return f.status, "", f.geturl(), b"", f"yanıt boyut sınırını aştı (>{self.max_bytes} bayt)"
                return f.status, f.headers.get("content-type", ""), f.geturl(), raw, None
        except urllib.error.HTTPError as e:
            return e.code, "", url, b"", None
        except Exception as e:
            return 0, "", url, b"", f"{type(e).__name__}: {e}"

    # ------------------------------------------------------------------
    def extract_from_warc(self, warc_path: str) -> Dict[str, Any]:
        """Kaydedilmiş bir WARC yanıtını ağa çıkmadan yeniden işler (deney tekrarı için)."""
        from warcio.archiveiterator import ArchiveIterator
        with open(warc_path, "rb") as fh:
            for rec in ArchiveIterator(fh):
                if rec.rec_type != "response":
                    continue
                url = rec.rec_headers.get_header("WARC-Target-URI")
                status = int(rec.http_headers.get_statuscode() or 0)
                ctype = rec.http_headers.get_header("Content-Type") or ""
                raw = rec.content_stream().read()
                kind = self._content_kind(ctype, url, raw)
                text, metadata, outlinks, error = "", {}, [], None
                if not (200 <= status < 300):
                    error = f"HTTP {status}"
                elif kind == "html":
                    text, metadata, outlinks = self._from_html(raw, url)
                elif kind == "pdf":
                    text, error = self._from_pdf(raw)
                else:
                    error = "desteklenmeyen içerik türü"
                return {"url": url, "status_code": status, "content_kind": kind, "error": error,
                        "text": text, "char_count": len(text), "metadata": metadata,
                        "outlink_domains": outlinks, "warc_file": warc_path}
        raise ValueError(f"WARC içinde yanıt kaydı yok: {warc_path}")

    @staticmethod
    def warc_hash(url: str) -> str:
        return hashlib.sha1(url.encode("utf-8")).hexdigest()[:12]

    # ------------------------------------------------------------------
    @staticmethod
    def _content_kind(content_type: str, url: str, raw: bytes) -> str:
        ct = content_type.lower()
        if "pdf" in ct or raw[:5] == b"%PDF-" or url.lower().endswith(".pdf"):
            return "pdf"
        if "html" in ct or "xml" in ct:
            return "html"
        return "other"

    @staticmethod
    def _from_html(raw: bytes, base_url: str):
        content = raw.decode("utf-8", errors="replace")
        text = trafilatura.extract(content, include_comments=False, include_tables=True,
                                   no_fallback=False) or ""
        metadata: Dict[str, str] = {}
        doc_meta = trafilatura.extract_metadata(content)
        if doc_meta:
            metadata = {"title": doc_meta.title or "", "author": doc_meta.author or "",
                        "date": doc_meta.date or "", "sitename": doc_meta.sitename or ""}
        # Yalnızca ANA METİN içindeki bağlantılar alınır; menü, altbilgi ve paylaşım
        # düğmelerindeki bağlantılar atıf sayılmamalıdır (Ö7 yeniden oynatma gözlemi).
        xml = trafilatura.extract(content, output_format="xml", include_links=True,
                                  include_comments=False, url=base_url) or ""
        hrefs = [h.replace("&amp;", "&") for h in re.findall(r'<ref target="([^"]+)"', xml)]
        return text, metadata, ContentExtractorM3._outlink_domains(hrefs, base_url)

    @staticmethod
    def _outlink_domains(hrefs: List[str], base_url: str) -> List[str]:
        """Bağlantıların, sayfanın kendi alan adı dışındaki eTLD+1 listesi."""
        own = tldextract.extract(base_url).top_domain_under_public_suffix.lower()
        out = set()
        for href in hrefs:
            full = urljoin(base_url, href)
            if urlparse(full).scheme not in ("http", "https"):
                continue
            dom = tldextract.extract(full).top_domain_under_public_suffix.lower()
            if dom and dom != own:
                out.add(dom)
        return sorted(out)

    def _from_pdf(self, raw: bytes):
        if not self.pdftotext:
            return "", "PDF ayrıştırıcı (pdftotext) bulunamadı"
        tmp = tempfile.NamedTemporaryFile(suffix=".pdf", delete=False)
        try:
            tmp.write(raw)
            tmp.close()
            r = subprocess.run([self.pdftotext, "-q", "-enc", "UTF-8", tmp.name, "-"],
                               capture_output=True, timeout=60)
            text = r.stdout.decode("utf-8", errors="replace").strip()
            return (text, None) if text else ("", "PDF'ten metin çıkmadı (taranmış görüntü olabilir)")
        except subprocess.TimeoutExpired:
            return "", "pdftotext zaman aşımı"
        finally:
            os.unlink(tmp.name)

    def _save_to_warc(self, url: str, raw_bytes: bytes, status: int, content_type: str) -> str:
        url_hash = self.warc_hash(url)
        warc_path = os.path.join(self.warc_dir, f"snapshot_{int(time.time())}_{url_hash}.warc.gz")
        try:
            reason = HTTPStatus(status).phrase
        except ValueError:
            reason = "Unknown"
        try:
            with open(warc_path, "wb") as output:
                writer = WARCWriter(output, gzip=True)
                http_headers = StatusAndHeaders(f"{status} {reason}", [("Content-Type", content_type)],
                                                protocol="HTTP/1.1")
                record = writer.create_warc_record(url, "response", payload=io.BytesIO(raw_bytes),
                                                   http_headers=http_headers)
                writer.write_record(record)
        except OSError:
            return ""
        return warc_path
