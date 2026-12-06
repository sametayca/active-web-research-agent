# Geliştirme verisi: ajans sendikasyonu

**Bu klasör test kümesi DEĞİLDİR.** K2 eşiğini ve K4 desenlerini gerçek örnekler üzerinde incelemek için toplanmıştır. Tezdeki 50 soruluk değerlendirme kümesiyle ortak sorusu yoktur ve olmamalıdır.

## `sendikasyon_20261206_232715.json`

`scripts/gelistirme_seti_topla.py` ile 06.12.2026'da canlı web üzerinden toplandı.

- **Tohumlar:** 8 Anadolu Ajansı ekonomi haberi; SearXNG'de `site:aa.com.tr` aramasından alındı. Altısı aynı etkinliğe (2. Palandöken Ekonomi Forumu) ait.
- **Arama:** Her tohumun başlığı tırnaklı ve tırnaksız arandı, aa.com.tr dışındaki sonuçlardan ilk 8'i alındı.
- **Getirme:** 47 aday sayfa denendi, 34'ünden metin çıktı. Kalan 13 sayfanın dağılımı:
  - 9 sayfada ana metin çıkmadı (çoğu msn.com; sayfa JavaScript ile yükleniyor).
  - 2 sayfa HTTP 403, 1 sayfa HTTP 429 döndü.
  - 1 sayfada metin 300 karakterin altında kaldı.
- **WARC:** 1,3 MB. Dosyalar `data/warc_snapshots/` altında, git'e girmiyor.

**Etiketlenmedi.** Aşağıdaki sayılar, tohum ile sayfa arasındaki MinHash Jaccard değeridir. Hangi sayfanın gerçekten kopya olduğu henüz insan tarafından işaretlenmedi.

### Gözlemler (eşik veya kural değiştirilmeden önce etiketlenmeli)

1. **Jaccard değerleri iki gruba ayrılıyor.**
   - 34 sayfanın 24'ü 0,29'un altında, 10'u 0,61 ile 0,95 arasında. Arada hiç değer yok.
   - Mevcut eşik (0,60) bu boşluğa denk geliyor. Ama halktv.com.tr sayfası 0,617 ile eşiğin hemen üstünde. Bu sayfa uyarlama mı, kopya mı? Etiketleme bunu gösterecek.
2. **Kopyaların çoğu ajansı anmıyor.** Jaccard ≥ 0,60 olan 10 sayfadan yalnızca 1'inde "AA" veya "Anadolu Ajansı" atfı var. K4 tek başına dairesel raporlamayı yakalayamaz; K2 şart.
3. **K4 bir uyarlamayı yakaladı.** ilkses.com.tr sayfasının Jaccard değeri 0,25, yani K2 bunu kaçırıyor. Sayfa metni "Kaynak: AA" diyor ve K4 bu sayede bağlantı kurdu.
4. **K4'te bir yanlış pozitif var.**
   - tarikhaber.com sayfası başka bir konuda ("İstanbul'da yarın okullarda eğitim"), ama "Kaynak: Anadolu Ajansı" dediği için tohuma bağlandı.
   - Atıf **ajans düzeyinde** eşleşiyor, **haber düzeyinde** değil. Bu, Ö7'de bağlantı kuralı için not edilen eTLD+1 sınırlamasının aynısı.
   - Önerilen düzeltme: K4 kenarı için de en düşük düzeyde bir konu örtüşmesi şartı aramak. Gerçek kullanımda bu tür sayfaların çoğu konu dışı olduğu için zaten aramada elenir.
5. **Kural 5 (birincil belge) örneği.** ticaret.gov.tr'deki bakanlık haberi ile AA haberi arasında Jaccard 0,68. AA bakanlık bültenini kullanmış olabilir, ya da tersi olabilir. Yön metinden çıkarılamıyor.

Sonraki adım: bu 34 çift, `docs/etiketleme_kilavuzu.md` kurallarıyla iki kişi tarafından etiketlenir. K2 eşiği yalnızca bu etiketlere ve geliştirme bölmesine bakarak ayarlanır.
