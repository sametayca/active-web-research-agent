# Etiketleme Kılavuzu (v0, taslak)

**Durum:** Taslak. Kural 5'teki tanım (Bölüm 3) danışmanla kesinleştirilecek. Geliştirme bölmesindeki ilk 5 soruluk pilot etiketlemeden sonra güncellenecek.
**Kullanım:** `scripts/etiketleme_hazirla.py` her soru için `etiket/<soru_id>_ciftler.csv` dosyasını üretir. İki etiketleyici bu dosyayı **birbirinden bağımsız** doldurur, uyum `scripts/kappa.py` ile ölçülür.

---

## 1. Ne etiketleniyor?

| Birim | Soru | Etiketler |
|---|---|---|
| **Sayfa çifti** | Bu iki sayfa, sorunun konusu hakkında birbirinden bağımsız bilgi mi veriyor? | `BAGIMLI_KOPYA`, `BAGIMLI_ATIF`, `BAGIMSIZ`, `BELIRSIZ` |
| **İddia–sayfa** (2. aşama) | Bu sayfa bu iddiayı destekliyor mu? | `DESTEKLER`, `CURUTUR`, `ILGISIZ` |

Etiketlemede sistemin (M5) çıktıları **gösterilmez**. Hazırlık aracı sinyalleri ayrı bir dosyaya (`<soru_id>_sinyaller.csv`) yazar; bu dosya etiketleme bitene kadar açılmaz. Bir sorudaki **tüm** sayfa çiftleri etiketlenir (en fazla 10 sayfa, yani 45 çift); örnekleme yapılmaz, böylece sistemin kaçırdığı bağımlılıklar da ölçülebilir. Etiketleyici yalnızca sayfaların kendisine bakar. Sayfalar WARC arşivinde saklandığı için canlı sayfa değişmiş olsa bile arşivdeki hâli esas alınır.

## 2. Temel tanım

> Bir sayfa, soru hakkındaki bilgisini **başka bir belgeden alıyorsa** (başka bir haber, ajans bülteni, basın açıklaması, makale), o belgeye **bağımlıdır**. İki sayfa aynı belgeye dayanıyorsa birbirlerine de bağımlıdır.
> **Bağımsız teyit**, bir sayfanın konu hakkında **kendi bilgisini üretmesidir**: kendi muhabiri, kendi röportajı, kendi ölçümü veya verisi, kendi incelemesi.

Bu tanım, tezin ölçtüğü şeyi belirler. "Beş site aynı şeyi söylüyor" demek, beş bağımsız teyit olduğu anlamına gelmez. Beş sitenin bilgisi tek bir belgeden geliyorsa bağımsız kaynak sayısı birdir.

## 3. Kurallar (sırayla uygulanır, ilk uyan kural etiketi belirler)

**Kural 1: Aynı yayıncı → `BAGIMLI_KOPYA`**
İki sayfa aynı kayıtlı alan adındaysa (ör. `haberturk.com/a` ve `haberturk.com/b`) veya aynı medya grubunun yayınlarıysa bağımlıdır.
*Ön deneyden örnek:* S1'deki iki Habertürk sayfası.

**Kural 2: Metin kopyası veya uyarlaması → `BAGIMLI_KOPYA`**
Konuyla ilgili paragrafların çoğu aynıysa, ya da cümle sırası korunarak yalnızca kelime değişikliği yapılmışsa (parafraz) bağımlıdır. Hangisinin kopyaladığını bilmek gerekmez.

**Kural 3: Biri diğerine dayanıyor → `BAGIMLI_ATIF`**
Sayfalardan biri, konuyla ilgili bilgiyi açıkça diğerinden aldığını belirtiyorsa bağımlıdır. Bu "X'e göre", "according to X" gibi bir ifadeyle ya da ilgili cümlede diğer sayfaya verilen bir bağlantıyla olabilir.
*Dikkat:* Bir kurumun **adının geçmesi** atıf değildir. "NASA teleskobu" ifadesi NASA'ya atıf sayılmaz; "NASA'nın açıklamasına göre" ifadesi sayılır. (Ö7'de sistemin yaptığı hata buydu.)

**Kural 4: Aynı aracıya dayanıyor → `BAGIMLI_ATIF`**
İki sayfa da bilgiyi aynı haber ajansından veya aynı haber sitesinden aldığını belirtiyorsa ("AA muhabirinin aktardığına göre", "Reuters'ın haberine göre") birbirine bağımlıdır. Ajansın kendi sayfası kümede olmasa bile bu kural geçerlidir.

**Kural 5: Aynı birincil belgeye dayanıyor → `BAGIMLI_ATIF`** *(danışmanla kesinleştirilecek)*
İki sayfa, kendi metinleriyle de olsa, aynı **birincil belgeyi** aktarıyorsa bağımlıdır: aynı bakanlık açıklaması, aynı şirket duyurusu, aynı bilimsel makale ya da onun basın bültenleri.
*Ön deneyden örnek:* S4'te NASA, ESA, Planetary Society ve Imperial College sayfaları aynı Nature makalesini aktarıyor. Bu kurala göre hepsi tek bir köke (makaleye) bağlıdır.
*Gerekçe:* Aynı çalışmanın dört bülteni, çalışmanın başka bir ekip tarafından tekrarlandığı anlamına gelmez.
*Duyarlılık analizi:* `BAGIMLI_ATIF` etiketleri ayrı tutulduğu için, sonuçlar yalnızca `BAGIMLI_KOPYA` bağımlı sayılarak da hesaplanacaktır (gevşek tanım).

**Kural 6: Hiçbiri uymuyorsa → `BAGIMSIZ`**
İki sayfa konu hakkında farklı kaynaklardan, kendi çalışmasıyla bilgi veriyorsa bağımsızdır. Örnekler: farklı kurumların kendi verileri, iki ayrı muhabirin kendi haberleri, kendi ölçümünü yapan bir blog.

**`BELIRSIZ`:** Sayfalardan biri açılmıyorsa, konu dışıysa veya karar için yeterli bilgi yoksa kullanılır. Not sütununa nedeni yazılır. Belirsiz çiftler κ hesabına katılmaz, ayrıca sayılır.

## 4. Sınır durumlar

| Durum | Etiket | Not |
|---|---|---|
| Sayfa bir ajans haberini kopyalamış, sonuna kendi bir paragrafını eklemiş | `BAGIMLI_KOPYA` | Konuyla ilgili bilgi kopyadan geliyor |
| Haber, bir bakanlık açıklamasını aktarıyor ve muhalefetten kendi aldığı bir tepkiyi ekliyor | Açıklamayla ilgili iddia için `BAGIMLI_ATIF`, tepki için bağımsız | Çift etiketi **sorunun ana iddiası** için verilir; not sütununa ayrıntı yazılır |
| İki sayfa aynı resmî istatistiği (ör. TÜİK) kullanıyor | `BAGIMLI_ATIF` | Kural 5 |
| Biri resmî belge (ör. bakanlık PDF'i), diğeri onu aktaran haber | `BAGIMLI_ATIF` | Kural 3; kök: resmî belge |
| Forum veya sosyal medya sayfası | Normal kurallar | Kaynak türü M6'da ayrıca ele alınır |
| Sayfa sorunun konusuyla ilgisiz (ör. S1'deki 2005 tarihli PDF) | `BELIRSIZ` | Not: "konu dışı" |

## 5. İddia–sayfa duruşu (2. aşama)

- **`DESTEKLER`:** Sayfa iddiayı açıkça söylüyor veya doğrudan gerektiriyor (sayı, tarih ve özne aynı).
- **`CURUTUR`:** Sayfa iddiayla bağdaşmayan bir bilgi veriyor (farklı sayı veya tarih, açık yalanlama).
- **`ILGISIZ`:** Sayfa iddia hakkında bir şey söylemiyor ya da yalnızca konuya değiniyor.
- Sayı farkı yuvarlamadan kaynaklanıyorsa (32 TL / 32,00 TL) `DESTEKLER`. Brüt/net, yıl veya birim farkı varsa `CURUTUR`.

## 6. Süreç

1. **Pilot:** Geliştirme bölmesinden 5 soru seçilir, iki etiketleyici bağımsız etiketler.
2. `python scripts/kappa.py etiket/S01_ciftler_samet.csv etiket/S01_ciftler_tugba.csv` ile uyum ölçülür. Hedef: Cohen κ ≥ 0,60.
3. Uyuşmazlıklar birlikte tartışılır. Kılavuz güncellenir ve sürüm numarası artırılır (v0 → v1). Hangi kuralın değiştiği aşağıdaki değişiklik kaydına yazılır.
4. Geliştirme bölmesinin geri kalanı iki kişiyle etiketlenir. Test bölmesi tek kişiyle etiketlenir, %20'si ikinci kişiyle denetlenir.
5. **Test bölmesi etiketleri, eşik ayarı bitene kadar sisteme verilmez.**

**Soru kümesi:** `data/sorular.csv`, Tuğba'nın soru setinin v2 sürümüdür (`IP2/OEC1060_IP2_TestKumesi_Sorular_v2.xlsx`).
- 40 İngilizce soru ana kümeyi oluşturur. 10 Türkçe soru ayrı raporlanan ek alt kümedir (`alt_kume = tr_ek`).
- Bölme 15 geliştirme / 35 test sorusudur.
- Türkçe sorular da aynı kurallarla etiketlenir.

**Excel şablonuyla eşleme:** Excel'deki etiketleme sayfası iki etiket kullanır:
- `B` = `BAGIMLI_KOPYA` veya `BAGIMLI_ATIF`
- `I` = `BAGIMSIZ`

Bu, `kappa.py`'nin verdiği "bağımlı/bağımsız" κ değerine karşılık gelir. Kural 5'in duyarlılık analizi için ise depodaki dört etiketli CSV kullanılmalıdır.

## Değişiklik kaydı

| Sürüm | Tarih | Değişiklik |
|---|---|---|
| v0 | 07.12.2026 | İlk taslak; Kural 3'teki "ad geçmesi atıf değildir" notu ve Kural 5, Ö7 ön deney gözlemlerinden eklendi |
| v0.1 | 09.12.2026 | Soru kümesi v2 (ana küme + Türkçe ek alt küme) ve Excel B/I eşlemesi eklendi |
