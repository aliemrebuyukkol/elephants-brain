# Referans 01: Problem keşfi (Faz 1) ve mobil uygulama ekonomisi (Faz 2)

> **Anlık görüntü: 2026-12-03.** ✔ = o tarihte birincil/resmi kaynakla doğrulandı. ⚠ = kaynağı ikincil veya eski, yön gösterir ama kesin veri gibi kullanma. ⏱ = zamanla değişir; Faz 2'de çalışma anında resmi kaynaktan yeniden doğrula ve artefakta `Doğrulama tarihi:` yaz. Benchmark'lar kategori, bölge ve platforma göre çok değişir. Artefakta yazarken her rakamı `ASSUMED` (benchmark) veya `VERIFIED` (projenin kendi verisi) olarak etiketle.

## İçindekiler

1. Faz 1: Keşif çerçeveleri ve çıktılar
2. Faz 2: Pazar ve abonelik kıyaslamaları
3. Faz 2: Birim ekonomi
4. Faz 2: Mağaza ücretleri ve ödeme rotaları ⏱

## 1. Faz 1: Problem keşfi ve gereksinim mühendisliği

**Neden önce keşif:** CB Insights'ın 2014 post-mortem analizinde (101 girişim) başarısızlık nedenleri şöyleydi: %42 pazar ihtiyacı yok, %29 nakit tükendi, %23 yanlış ekip, %19 rekabette geride kalma ⚠. 2021 güncellemesinde ilk iki neden "nakit/sermaye bulunamadı" (%38) ve "pazar ihtiyacı yok" (%35) oldu ⚠. İki durumda da sonuç aynı: pazar ihtiyacı ve ekonomi doğrulanmadan kodlamaya geçmek en pahalı hatadır.

**Mobile özgü kısıtlar** (Wasserman 2010; Joorabchi, Mesbah & Kruchten 2013): sensörler, pil/bellek, kesintili ağ, küçük ekran, merkezi mağaza onayı, platform parçalanması. Joorabchi ve ark. ankette katılımcıların %76'sının parçalanmayı birincil zorluk olarak gördüğünü bildirir.

**Çerçeveler:**

- **Design Thinking:** Empati → Tanım → Fikir → Prototip → Test.
- **Lean Startup:** Yap → Ölç → Öğren. MVP bir hipotez testidir, küçük bir ürün değildir.
- **Fırsat–Çözüm Ağacı (OST, Teresa Torres):** İş hedefi → kullanıcı fırsatları (ihtiyaç, acı, istek) → çözüm adayları → varsayım deneyleri. Her çözüm adayı en az bir fırsata bağlanır.
- **The Mom Test (Rob Fitzpatrick):** Geleceğe dair varsayımsal sorular (ör. "Bunu kullanır mısın?") yasak. Geçmiş davranışı sor: "Bunu en son ne zaman yaşadın?", "Şu an nasıl çözüyorsun?", "Buna ne kadar zaman/para harcadın?", "Başka ne denedin, neden bıraktın?". İltifatları ve gelecek vaatlerini veri sayma, taahhüt (zaman, para, itibar) ara.
- **Mağaza analizi** (Martin ve ark., IEEE TSE 2017): Rakip uygulamaların 1–3 yıldızlı yorumlarını temalara ayır (eksik özellik, hata, fiyat şikâyeti, UX). Gereksinim ve farklılaşma bu temalardan çıkar.
- **4 günlük doğrulama sprinti** (Knapp'in Sprint yönteminden uyarlanmıştır): 1. gün problem ve hedef, 2. gün alternatif eskizler, 3. gün en değerli 1–2 akışa karar, 4. gün tıklanabilir prototiple 5 gerçek kullanıcı testi. Başarı ve başarısızlık eşikleri baştan yazılır.
- **MVP ilkesi:** Mobilde çok sayıda yüzeysel özellik yerine az sayıda, derin ve kusursuz çalışan çekirdek işlev. "Kesinlikle hariç" listesi, "dahil" listesi kadar önemlidir.

**Dürüstlük kuralı:** Ajan gerçek kullanıcıyla görüşemez. Faz 1 çıktısı bir görüşme ve deney **planı**dır. Kullanıcı gerçek görüşme notu verdiyse bunlar `VERIFIED` olarak işlenir. Simüle edilmiş persona yanıtları kanıt değildir.

## 2. Faz 2: Pazar ve abonelik kıyaslamaları

- **Pazar** (Sensor Tower State of Mobile 2026) ✔: 2025'te iOS ve Google Play'deki küresel uygulama içi satın alma geliri yaklaşık 167 milyar $ oldu (yıllık +%10,6). Oyun dışı uygulamalar (~85,6 milyar $) ilk kez oyunları (~81,8 milyar $) geçti.
- **Ödeme duvarı** (RevenueCat State of Subscription Apps 2026) ✔: D35 indirme→ödeme dönüşümünün medyanı sert ödeme duvarında %10,7, freemium modelde %2,1. 2025 raporunda bu değerler %12,1 ve %2,2 idi. Sert duvarda iade oranı daha yüksektir; 2025 verisinde medyan yaklaşık %5,8, freemiumda %3,4 ⚠.
- **Deneme süresi** (RevenueCat) ✔: Denemelerin ~%82'si yükleme günü (Day 0) başlar. 17–32 günlük denemelerde medyan denemeden ödemeye dönüşüm %42,5, 4 gün ve altında %25,5. Kısa denemelerde iptallerin çoğu ilk günlerde olur. Bu yüzden deneme uzunluğu ve Day 0 deneyimi birlikte tasarlanır.
- **Diğer RevenueCat bulguları** ⚠: Gelirde güç yasası geçerlidir (az sayıda uygulama gelirin çoğunu alır). Yıllık planlar aylıklardan daha uzun tutunur ama ilk yıl iptalleri yüksektir. Google Play'de faturalama hatası kaynaklı istemsiz kayıp App Store'dan yüksektir. Bu bulguları yön olarak kullan; kesin oranları güncel rapordan al.
- **Fiyat testleri:** Fiyat testlerini aynı gün dönüşümüyle değil, D30 (veya daha uzun) gelir/yükleme (RPI) ve bölgesel kohortlarla değerlendir. Sonuç kategoriye göre değişir; yerel ölçüm yapılmadan sonuca varma.

## 3. Faz 2: Birim ekonomi

Formüller ve `eb-economics` bloğu `references/05` §4'tedir. Özet:

- `CAC (CPA) = CPI / yükleme→ödeme dönüşümü`. CPI kaynaklı ve bölgeye özgü olmalıdır (kanal tahminleri ⚠, tarihli kaynak gerekir).
- Brüt fiyattan sırayla düşülür: **KDV (komisyondan önce)** → mağaza komisyonu → iadeler → değişken maliyetler (AI çıkarım/API, lisans, destek, sunucu).
- Hedef **Net LTV ≥ 3 × CAC**, kötümser senaryoda ≥ 1 × CAC. Planlama için 4–9 ay geri ödeme süresi ve 18–24 ay nakit pisti kullanılır.
- Bölgesel KDV oranları ülkeye göre değişir (ör. Türkiye'de dijital hizmetlerde genel oran ⏱). Artefakta kaynakla yaz.
- **Tutmuyorsa:** Önce gerçek kaldıraçları dene: fiyat ve dönem (yıllık ağırlık), deneme yapısı, ödeme duvarı konumu, organik kanal payı, değişken maliyet. Hâlâ tutmuyorsa `NOT_VIABLE` yaz ve kullanıcıya karar seçenekleri sun. Dönüşüm veya elde tutma varsayımını kaynaksız yükseltmek yasaktır.

## 4. Faz 2: Mağaza ücretleri ve ödeme rotaları ⏱ (2026-12-03 itibarıyla)

**Hesap ücretleri ✔:** Apple Developer Program yıllık 99 $ (uygun kâr amacı gütmeyen, eğitim ve kamu kurumları muafiyet isteyebilir). Google Play Console kaydı tek seferlik 25 $ (kimlik doğrulaması gerekebilir).

**Apple — genel (bölgesel istisnalar dışı) ✔:** Standart %30. Small Business Program'a kabul edilenler (ilişkili hesaplarla birlikte yıllık 1 milyon $'a kadar kazanç, başvuru gerekir) ve otomatik yenilenen aboneliklerin ilk ücretli yılından sonrası için %15. Yıl içinde 1 milyon $ aşılırsa sonraki satışlarda standart oran uygulanır.

**Apple — AB (1 Ekim 2026'dan itibaren, DMA koşulları) ✔:**

| Rota | Standart | İndirimli* |
| --- | --- | --- |
| App Store, Apple IAP | %26 | %15 |
| Uygulama içi alternatif ödeme | %20 | %10 |
| Web'e yönlendirme (link-out), yalnızca tıklamadan sonraki 7 gün içindeki satışlar | %15 | %10 |
| App Store dışı dağıtım (Core Technology Commission) | %5 | %5 |

\*İndirimli oran: Small Business, Mini Apps Partner, Video Partner programları ve ilk yıldan sonraki otomatik yenilenen abonelikler. Kurulum başına Core Technology Fee, Initial Acquisition Fee ve Store Services Fee kaldırıldı. Seçilen ödeme seçeneği 12 ay korunur. Kaynak: developer.apple.com/support/apps-in-the-eu

**Apple — diğer bölgeler ✔:**

- **Çin (15 Mart 2026'dan itibaren):** %25, indirimli %12.
- **Japonya (MSCA, 17 Aralık 2025, iOS 26.2+):** Komisyon %21 (indirimli %10). Apple IAP kullanılırsa +%5 ödeme işleme ücreti eklenir, toplam %26 (indirimli %15). Link-out %15/%10. Mağaza dışı dağıtımda CTC %5.
- **Brezilya (Haziran 2026, iOS 26.5+):** Japonya ile aynı yapı (%21+%5 = %26, indirimli %15; link-out %15/%10; CTC %5).
- **Tayvan (31 Ekim 2026'dan itibaren):** Standart %26 (önceden %30). %15 indirimli oranlar değişmedi ⚠.

**Google Play (yeni yapı) ✔/⚠:** Hizmet ücreti faturalama ücretinden ayrıldı. Yeni yapı 30 Haziran 2026'da ABD, AEA ve Birleşik Krallık'ta başladı. Avustralya'da 30 Eylül 2026'ya, Japonya ve Kore'de 31 Aralık 2026'ya, dünyanın geri kalanında 30 Eylül 2027'ye kadar devreye girer.

- Yıllık ilk 1 milyon $ kazanç ve tüm otomatik yenilenen aboneliklerde hizmet ücreti %10.
- Google Play Billing kullanılırsa ABD, Birleşik Krallık ve AEA'da +%5 faturalama ücreti eklenir (toplam %15). Alternatif faturalamada veya harici linkte faturalama ücreti alınmaz, ama ödeme işlemcisinin maliyeti eklenir.
- 1 milyon $ üzerindeki tek seferlik satın almalarda hizmet ücreti yeni kurulumlar için %20 ✔. Mevcut kurulumlar için %25 ⚠ (resmi tablo görsel olarak yayınlandı, metinden doğrulanamadı).
- Games Level Up / Apps Experience programlarında indirimli oranlar var (yeni kurulum %15, mevcut kurulum %20) ⚠.

**Kritik kontrol:** Düşük fiyatlı aboneliklerde harici ödeme işlemcisi (ör. %2,9 + 0,30 $), vergi tahsilatı, iade ve dolandırıcılık maliyeti mağaza faturalamasından daha pahalı olabilir. Rotaları net gelir bazında karşılaştır. Çocuklara yönelik kategoriler ve bazı bölgelerde link-out kısıtlıdır.
