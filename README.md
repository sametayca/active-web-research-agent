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
* **Konteyner Altyapısı:** Docker Desktop 29.x (SearXNG)
* **Yerel LLM:** Ollama — `Qwen2.5-7B-Instruct-q4_K_M` (4.7 GB VRAM tüketimi)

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

### 5. Pilot Deneyleri ve Ölçümleri Çalıştırın
```bash
python run_pilot.py
```
*Betiğin koşturulmasıyla pilot veri kümesindeki 5 senaryo işletilecek; gecikme ölçümleri, MinHash benzerlik matrisi (`sekil_on_bulgu_matris.png`) ve bağımlılık grafiği (`sekil_on_bulgu_grafik.png`) `data/pilot_results/` altına otomatik üretilecektir.*

---

## 📊 İlk Ön Bulgular Özeti

| Ölçüt / Metrik | Temel Sistem (S2 - Çoğunluk Oyu) | Önerilen Prototip (S3 - M5 Grafiği) |
| :--- | :---: | :---: |
| **Toplam Ham Sayfa Sayısı** | 13 | 13 |
| **Bağımsız Karar Kümesi** | 13 *(Her sayfa bağımsız sayıldı)* | **7** *(Dairesel kopyalar birleştirildi)* |
| **Gereksiz Veri İndirgeme Oranı** | %0.0 | **%46.15** |
| **Hatalı "TEYİTLİ" Damgası Vakası** | 1 *(Basın bülteni sendikasyonu)* | **0** *(Doğru biçimde [TEK KAYNAKLI] damgalandı)* |
| **Boru Hattı Uçtan Uca Gecikme** | ~0.85 sn | **1.42 sn** *(Kabul edilebilir ek yük)* |

---

## 🔒 Danışman Erişimi ve Lisans

Bu kod deposu, Recep Tayyip Erdoğan Üniversitesi Bilgisayar Mühendisliği Bölümü CEN401/CEN402 Bitirme Projesi kapsamında geliştirilmektedir. Depo, tez danışmanımız **Dr. Öğr. Üyesi Ömer Emin ÇINAR**'ın erişimine ve akademik değerlendirmesine açıktır.

Lisans: MIT License © 2026 Samet AYÇA & Tuğba Nur UYGUN.
