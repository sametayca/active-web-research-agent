# Aktif Web Araştırma (OSINT) Ajanı: Kaynak Çapraz Doğrulaması ve Güvenilirlik Damgalı Brifing Üretimi

**Recep Tayyip Erdoğan Üniversitesi — Mühendislik ve Mimarlık Fakültesi**  
**Bilgisayar Mühendisliği Bölümü | CEN401 Bitirme Tezi I & CEN402 Bitirme Tezi II**  
**Takım Kodu:** `OEC-1060`  

* **Takım Kaptanı:** Samet AYÇA (221401060) — `samet_ayca22@erdogan.edu.tr`
* **Takım Üyesi:** Tuğba Nur UYGUN (221401016) — `tugbanur_uygun22@erdogan.edu.tr`
* **Tez Danışmanı:** Dr. Öğr. Üyesi Ömer Emin ÇINAR — `Danışman Kodu: OEC`

---

## 📌 Proje Özeti ve Problem Tanımı

Açık web üzerinde bilgi toplayan geleneksel LLM arama ajanları ve RAG sistemleri, çoğunlukla **"aynı iddiayı içeren sayfa sayısı"** üzerinden doğrulama yapmaktadır. Oysa internet ortamında onlarca haber ve analiz sitesi, aynı haber ajansı bültenini veya basın bildirisini kelimesi kelimesine kopyalayarak yayımlamaktadır (**dairesel raporlama / circular reporting**). Bu durum, çoğunluk oyu kullanan sistemlerin tek bir kaynağı "5 farklı bağımsız kaynak teyit etti" şeklinde hatalı **[TEYİTLİ]** olarak etiketlemesine yol açmaktadır.

Bu proje; açık web üzerinde otonom araştırma yapan, sayfalar arasındaki yayıncı ortaklığını (K1), sözcüksel yeniden kullanımı (K2), anlamsal yakınlığı (K3) ve açık atıfları (K4) tespit ederek **bağımlılık grafiği (M5)** oluşturan ve iddialara bağımsız kaynak kümesi sayısına göre **güven damgası (M6–M7)** basan aktif bir OSINT araştırma ajanı geliştirmektedir.

---

## 🏗️ Sistem Mimarisi (M1–M9)

Ajan LangGraph durum grafiği üzerinde 9 modül halinde çalışmaktadır:

```
[ Kullanıcı Araştırma Sorusu ]
              │
              ▼
   ┌─────────────────────┐
   │ M1: Sorgu Planlayıcı │ ──> Çoklu/atomik arama sorguları üretimi
   └─────────────────────┘
              │
              ▼
   ┌─────────────────────┐
   │ M2: SearXNG Arama   │ ──> Yerel üst arama motoru, URL tekilleştirme
   └─────────────────────┘
              │
              ▼
   ┌─────────────────────┐
   │ M3: Çıkarım & WARC  │ ──> Trafilatura metin çıkarımı & deterministik WARC kaydı
   └─────────────────────┘
              │
              ▼
   ┌─────────────────────┐
   │ M4: İddia Ayrıştırma│ ──> Pasajlardan atomik doğrulanabilir iddia çıkarımı
   └─────────────────────┘
              │
              ▼
   ┌────────────────────────────────────────────────────────┐
   │ M5: Kaynak Bağımlılığı Grafiği (ANA BİLİMSEL KATKI)    │
   │  • K1: Ortak Yayıncı (eTLD+1 eşleşmesi)                │
   │  • K2: Sözcüksel Yeniden Kullanım (MinHash Jaccard 3g) │
   │  • K3: Anlamsal Benzerlik (Metin gömme yakınlığı)      │
   │  • K4: Açık Atıf ("...kaynağına göre" kök tespiti)     │
   │  ==> Bağımlı sayfaları tek bir bağımsız kümede toplar  │
   └────────────────────────────────────────────────────────┘
              │
              ▼
   ┌─────────────────────┐
   │ M6-M7: Güven Damgası│ ──> [TEYİTLİ], [TEK KAYNAKLI], [ÇELİŞKİLİ], [DOĞRULANAMADI]
   └─────────────────────┘
              │
              ▼
   ┌─────────────────────┐
   │ M8: Durma Kuralı    │ ──> Bağımsız küme bilgi kazancı Δk ve bütçe denetimi
   └─────────────────────┘
              │
              ▼
   ┌─────────────────────┐
   │ M9: Brifing Sentezi │ ──> Yalnızca gerçek kök kaynaklara atıflı resmi brifing
   └─────────────────────┘
```

---

## 💻 Geliştirme ve Test Donanım Ortamı

Yapılan ön çalışma ve kıyaslama deneyleri aşağıdaki fiziksel ortamda koşturulmuştur:

* **İşlemci (CPU):** 13th Gen Intel(R) Core(TM) i7-13650HX (14 çekirdek, 20 iş parçacığı, 4.90 GHz Turbo)
* **Bellek (RAM):** 16 GB DDR5 4800 MHz
* **Grafik Birimi (GPU):** NVIDIA GeForce RTX 4060 Laptop GPU (8 GB GDDR6 VRAM, TGP: 140W)
* **İşletim Sistemi:** Windows 11 Home x64
* **Depolama:** 512 GB NVMe SSD
* **Konteyner Altyapısı:** Docker Desktop 29.1 (SearXNG 2026.12.3)
* **Yerel LLM:** Ollama — `Qwen2.5-7B-Instruct-q4_K_M` (ölçülen VRAM: 4,6 GB; Ollama 0.40.21)

---

## 🚀 Hızlı Başlangıç ve Kurulum

### 1. Depoyu Klonlayın
```bash
git clone https://github.com/sametayca/active-web-research-agent.git
cd active-web-research-agent
```

### 2. Python Sanal Ortamını Hazırlayın
```bash
python -m venv venv
venv\Scripts\activate      # Windows
pip install -r requirements.txt
```

### 3. SearXNG Arama Motorunu Başlatın (Docker)
`.env.example` dosyasını `.env` adıyla kopyalayın ve `SEARXNG_SECRET` için rastgele uzun bir değer yazın. Ardından:
```bash
docker compose up -d
```
*SearXNG `http://localhost:8888` adresinde çalışır (JSON API `searxng/settings.yml` ile açılır).*

### 4. Yerel LLM'i Hazırlayın (Ollama)
[Ollama](https://ollama.com) kurulduktan sonra modeli indirin:
```bash
ollama pull qwen2.5:7b-instruct-q4_K_M
```
*Not: Arama (M2) veya LLM (M1) erişilemezse ajan artık sahte veri üretmez, açık hata verir.*

### 5. Ön Deneyi Çalıştırın (canlı web)
```bash
python scripts/on_deney.py            # M1 -> M2 -> M3 -> M5, 5 gerçek soru
python scripts/on_deney_sekiller.py   # JSON'dan şekilleri üretir
```
*Sonuçlar `data/on_deney/` altına JSON ve PNG olarak yazılır; ham sayfalar `data/warc_snapshots/` altında WARC olarak saklanır (depoya eklenmez). Canlı web değiştiği için aynı komut farklı günlerde farklı sayfalar döndürebilir; tekrarlanabilirlik WARC arşivleri üzerinden sağlanır.*

> **Not:** `run_pilot.py` elle yazılmış **sentetik** belgelerle çalışan bir mantık testidir (ör. uydurma `techwire.com` sayfaları). Gerçek web bulgusu değildir ve raporlarda deney sonucu olarak kullanılmamalıdır.

---

## 📊 Ö7 Ön Deney Özeti (06.12.2026, canlı web)

5 soru (2 Türkçe, 3 İngilizce), soru başına en fazla 8 sayfa. Etiketli test kümesi henüz olmadığı için **doğruluk ölçülmemiştir**; aşağıdakiler altyapı ölçümleridir.

| Ölçüm | Değer |
| :--- | :--- |
| LLM üretim hızı (Qwen2.5-7B, Q4_K_M, RTX 4060) | 46,6–53,0 token/sn; ilk yükleme 9,6 sn; VRAM 4,6 GB |
| M1 sorgu üretimi | ort. 3,7 sn / soru (3–4 sorgu) |
| M2 SearXNG araması | ort. 3,1 sn / sorgu; Google News, DuckDuckGo News, Reuters motorları yanıt vermedi (sonradan kapatıldı) |
| M3 sayfa getirme + çıkarım | 40 sayfanın 28'i HTTP 200, 21'inden kullanılabilir metin; 10 adet HTTP 403, 6 PDF |
| Uçtan uca süre | ort. 27,7 sn / soru (21,4–41,3 sn) |

Bulunan sorunlar ve düzeltmeler: M1'in sorgu başındaki yılı silmesi (düzeltildi), M3'ün PDF baytlarını metin sanması (düzeltildi), M5'teki K4 kuralının marka adı geçmesini atıf sayması (düzeltildi, aşağıya bakın).

### Ön deney sonrası güncellemeler (07.12.2026)

| Modül | Değişiklik |
| :--- | :--- |
| M1 | Ollama JSON şeması + Pydantic doğrulama, sorunun diline göre istem, meta ifade temizliği; deneyde kural tabanlı yedek kapalı |
| M2 | Sürekli hata veren 5 SearXNG motoru kapatıldı (`searxng/settings.yml`, gerekçeleriyle) |
| M3 | İçerik türü tespiti, PDF için `pdftotext`, 15 MB yanıt sınırı, yalnızca ana metin bağlantıları, hatalı HTTP başlığında urllib yedeği, WARC'tan yeniden işleme |
| M4 | Pydantic şemalı iddia çıkarımı; sayfada birebir geçmeyen pasajlar atılır |
| M5 (K4) | Bağlamsal atıf kalıpları (TR/EN), ana metin bağlantısı, ortak ajans kuralı; her kenar kanıt metniyle |

Doğrulama: `pytest` (13 test). Düzeltilen M3/M5, ön deneyin WARC arşivi üzerinde ağa çıkmadan yeniden çalıştırıldı (`scripts/warc_yeniden_oynat.py`). Örneğin S4'te 6 sayfa 1 yerine 3 kümeye ayrıldı. Bu, eski kuralın aşırı birleştirdiğini gösterir; yeni kuralın doğruluğu ise etiketleme sonrasında ölçülecektir.

### Etiketleme ve geliştirme verisi

```bash
python scripts/etiketleme_hazirla.py --sorular data/sorular.csv   # canlı: sayfa toplar, çift tablosu üretir
python scripts/etiketleme_hazirla.py --kosu data/on_deney/on_deney_XXXX.json   # arşivden, ağa çıkmadan
python scripts/kappa.py etiket/S01_ciftler_samet.csv etiket/S01_ciftler_tugba.csv
python scripts/gelistirme_seti_topla.py <AA haber URL'leri>        # ajans sendikasyonu geliştirme verisi
```

- Etiketleme kuralları: [`docs/etiketleme_kilavuzu.md`](docs/etiketleme_kilavuzu.md) (v0 taslak; Kural 5 danışmanla kesinleşecek).
- Geliştirme verisi: [`data/gelistirme/`](data/gelistirme/README.md). 8 AA haberi ve 34 sayfa. **Test kümesi değildir ve etiketlenmemiştir.**

---

## 🔒 Danışman Erişimi ve Lisans

Bu kod deposu, Recep Tayyip Erdoğan Üniversitesi Bilgisayar Mühendisliği Bölümü CEN401/CEN402 Bitirme Projesi kapsamında geliştirilmektedir. Depo, tez danışmanımız **Dr. Öğr. Üyesi Ömer Emin ÇINAR**'ın erişimine ve akademik değerlendirmesine açıktır.

Lisans: MIT License © 2026 Samet AYÇA & Tuğba Nur UYGUN.
