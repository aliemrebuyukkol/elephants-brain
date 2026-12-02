# Referans 04: QA, performans, mağaza ön denetimi (Faz 6), beta, yayın ve ASO (Faz 7), LiveOps (Faz 8)

> **Anlık görüntü: 2026-12-03.** ✔ = resmi kaynakla doğrulandı. ⚠ = yorum veya ikincil kaynak. ⏱ = Faz 6–7'de resmi kaynaktan yeniden doğrula. Mağaza kuralları sık değişir: App Store Review Guidelines, App Store Connect Help, Play Console Help ve Android Developers sayfaları esas alınır.

## İçindekiler

1. Faz 6: Test stratejisi
2. Faz 6: Performans, kararlılık ve boyut ✔
3. Faz 6: Platform ve SDK son tarihleri ⏱
4. Faz 6: Mağaza ön denetim listesi (39 madde)
5. Faz 6: Gizlilik etiketi ve Data Safety eşlemesi
6. Faz 7: Beta ✔
7. Faz 7: Kademeli yayın ✔
8. Faz 7: ASO ve mağaza görselleri
9. Faz 8: LiveOps ve sürüm yaşam döngüsü

## 1. Faz 6: Test stratejisi

| Katman | iOS | Android | Çapraz platform |
| --- | --- | --- | --- |
| Birim | Swift Testing / XCTest | JUnit + Kotlin test | Dart test, Jest |
| Entegrasyon | Yerel DB, ağ istemcisi (sahte sunucu), outbox senkronizasyonu, kimlik doğrulama | aynı | aynı |
| UI / E2E | XCUITest | Espresso / Compose UI Test | Maestro (YAML), Appium, Detox, integration_test |
| Gerçek cihaz | Ödeme (sandbox), push bildirimi, izin reddi, çevrimdışı ↔ çevrimiçi geçiş, düşük bellek, eski OS, küçük ve büyük ekran | aynı + katlanabilir/tablet | Cihaz çiftliği (Firebase Test Lab, AWS Device Farm, BrowserStack vb.) |

Zorunlu senaryolar: satın alma, geri yükleme, iptal ve yenileme; hesap silme; izin reddi ve sonradan verme; çevrimdışıyken yapılan değişikliklerin senkronizasyonu; uygulama güncellemesinde veritabanı göçü; Dynamic Type/yazı ölçeği en büyükte; ekran okuyucuyla ana akış.

## 2. Faz 6: Performans, kararlılık ve boyut ✔

- **Android vitals kötü davranış eşikleri:**
  - Kullanıcının fark ettiği çökme oranı: tüm cihazlarda %1,09, tek cihaz modelinde %8.
  - Kullanıcının fark ettiği ANR oranı: tüm cihazlarda %0,47, tek cihaz modelinde %8.
  - Eşikler aşılırsa uygulamanın görünürlüğü azalabilir. Cihaz eşiği aşılırsa mağaza sayfasında uyarı gösterilebilir.
- **Aşırı başlangıç süresi uyarıları (TTID):** soğuk ≥5 sn, ılık ≥2 sn, sıcak ≥1,5 sn. Bunlar hedef değil uyarı eşiğidir. Google'ın önerdiği hedefler: soğuk ≤500 ms, ılık <200 ms, sıcak <150 ms.
- **Ölçüm farkı:** Vitals oranları günlük aktif kullanıcı bazında, Crashlytics gibi araçlar genelde oturum bazında hesaplar; iki rakamı karşılaştırırken bunu not et.
- **iOS:** MetricKit, Xcode Organizer (çökmeler, takılmalar, enerji, başlangıç), hang ve watchdog sonlandırmaları izlenir.
- **Boyut:** Android'de AAB + R8 küçültme ve kaynak daraltma; iOS'ta App Thinning. Varlıklar WebP/vektör formatında olur, kullanılmayan SDK'lar kaldırılır. CI'da boyut bütçesi ve regresyon alarmı kurulur.

## 3. Faz 6: Platform ve SDK son tarihleri ⏱ (2026-12-03 itibarıyla)

| Gereksinim | Durum ✔ |
| --- | --- |
| Google Play hedef API | 31 Ağustos 2026'dan beri yeni uygulamalar ve güncellemeler Android 16 (API 36) veya üstünü hedefler (Wear OS/Automotive API 35, TV/XR API 34). Uzatma 1 Kasım 2026'da sona erdi. API 35'in altını hedefleyen mevcut uygulamalar yeni cihazlardaki yeni kullanıcılara görünmez. |
| Play Billing Library | 31 Ağustos 2026'dan beri yeni uygulamalar ve güncellemeler için v8 veya üstü gerekir. 31 Ağustos 2027'den itibaren v9 veya üstü gerekecek (uzatma 1 Kasım 2027'ye kadar). |
| 16 KB bellek sayfası | API 35+ hedefleyen ve native kod (.so, NDK, native SDK) içeren uygulamalar 16 KB'yi desteklemelidir. 1 Şubat 2027'den itibaren desteklemeyen güncellemeler yayınlanamaz. |
| Apple SDK | 28 Nisan 2026'dan beri yüklemeler Xcode 26 ve iOS/iPadOS 26 SDK veya üstüyle derlenir. Bu kural derleme SDK'sı içindir, minimum deployment target'ı belirlemez. |
| Apple gizlilik manifesti | 1 Mayıs 2024'ten beri required-reason API'ler `PrivacyInfo.xcprivacy` içinde onaylı gerekçeyle beyan edilir. Apple'ın listesindeki yaygın üçüncü taraf SDK'lar kendi manifestini ve (ikili dağıtılıyorsa) imzasını içerir. |

## 4. Faz 6: Mağaza ön denetim listesi (EB-6.4)

Artefaktta her madde bir tablo satırıdır: `| Kimlik | Madde | Durum | Kanıt / Not |`. Durum `PASS`, `FAIL`, `PLANNED` (kod henüz yoksa, sorumlu ve tarih yazılır) veya `N/A` (gerekçeyle) olur. Bir tane bile `FAIL` varsa faz geçmez.

**Apple App Store**

| Kimlik | Madde |
| --- | --- |
| A01 | 2.1 Uygulama eksiksizliği: release build gerçek cihazda test edildi, çökme yok, tüm akışlar çalışıyor. Apple'a göre çözülmemiş sorunların ortalama %40'tan fazlası 2.1 kaynaklıdır ✔. |
| A02 | 2.1 Yer tutucu içerik yok, backend canlı, inceleme için süresi dolmayan demo hesap ve adım adım notlar hazır. |
| A03 | 2.3 Meta veri doğru: ekran görüntüleri uygulamayı gerçek kullanımda gösteriyor; rakip adı veya başka platform referansı yok. |
| A04 | 2.3.1(a) İnceleme notlarında yeni özellikler somut olarak açıklandı; yanıltıcı pazarlama yok ✔. |
| A05 | 2.5.19 (16 Ekim 2026'da eklendi ✔) Gizli, uykuda veya belgelenmemiş özellik yok; kod karartmayla saklanan işlev yok. İhlal uygulamanın kaldırılmasına ve geliştirici hesabının kapatılmasına yol açabilir. Uzaktan yapılandırma/özellik bayrağıyla incelenmemiş işlev açmak bu kurala girer ⚠ (yorum; metin "feature flag" demiyor). İncelenen build'de tüm işlevler erişilebilir veya notlarda açıklanmış olmalı; yeni işlev yeni bir incelemeyle gelmeli. |
| A06 | 2.5 Yalnızca genel (public) API'ler kullanılıyor. Ağ IPv6 uyumlu. Arka plan modları gerekçeli. |
| A07 | 3.1.1 Dijital içerik/özellikler uygulama içi satın almayla satılıyor (bölgesel alternatif ödeme hakları hariç ⏱). "Satın Alımları Geri Yükle" çalışıyor. Sandbox testi yapıldı. |
| A08 | 3.1.2 Abonelik ekranında fiyat, dönem, deneme ve yenileme koşulları açık. Gizlilik politikası ve kullanım koşulları (EULA) bağlantıları uygulamada ve meta veride var. |
| A09 | 4.2 Asgari işlevsellik: yeniden paketlenmiş bir web sitesinin ötesinde, uygulamaya özgü özellik, içerik ve arayüz ile kalıcı fayda sunuyor. (Çevrimdışı davranış bir mağaza kuralı değil, ürün kalitesi konusudur: EB-4.2 ekran durumları.) |
| A10 | 4.3 Spam yok: klon veya çoklu Bundle ID yok; doygun kategoride gerçek farklılaşma var. |
| A11 | 4.8 Birincil hesap için üçüncü taraf/sosyal giriş varsa eşdeğer gizlilik odaklı giriş seçeneği de sunuluyor (ad ve e-postayla sınırlı, e-posta gizlenebilir, izinsiz reklam takibi yok). Sign in with Apple bu şartı karşılar ama zorunlu değildir ✔. |
| A12 | 5.1.1(v) Hesap oluşturma varsa uygulama içinden hesap silme var (yalnızca devre dışı bırakma yetmez). Sign in with Apple token iptali (REST `/auth/revoke`) öneriliyor ✔. |
| A13 | 5.1.1 İzin amaç metinleri (`NS…UsageDescription`) somut ve özelliğe bağlı. İzinler bağlamında isteniyor. |
| A14 | 5.1.2 Takip varsa ATT istemi var. Üçüncü taraf AI servislerine giden kişisel veri açıklanmış ve onay alınmış. |
| A15 | Gizlilik manifesti ve required-reason API beyanları tam; listedeki SDK'ların manifest ve imzaları var ✔. |
| A16 | App Privacy etiketi SDK envanteri (EB-5.7) ile satır satır eşleşiyor. |
| A17 | Yaş derecelendirmesi anketi güncel sorularla yanıtlandı ⏱. |
| A18 | İhracat uyumu (şifreleme) beyanı yapıldı. |
| A19 | Build Xcode 26 / iOS 26 SDK veya üstüyle derlendi ✔. |
| A20 | Çocuk kategorisi seçildiyse: üçüncü taraf reklam/analitik kısıtları, ebeveyn kapısı, harici bağlantı kısıtları uygulandı (değilse N/A). |

**Google Play**

| Kimlik | Madde |
| --- | --- |
| G01 | Hedef API 36 veya üstü ✔. |
| G02 | Play Billing Library v8 veya üstü ✔. |
| G03 | Native kod varsa 16 KB sayfa boyutu desteği test edildi ✔. |
| G04 | Data safety formu SDK envanteriyle eşleşiyor; gizlilik politikası URL'si canlı. |
| G05 | Hesap oluşturma varsa uygulama içi silme yolu ve Data safety formunda beyan edilen, yeniden yükleme gerektirmeyen web silme bağlantısı var ✔. |
| G06 | Fotoğraf/video: temel işlev değilse sistem seçicisi kullanılıyor, `READ_MEDIA_IMAGES/VIDEO` istenmiyor. Temel işlevse beyan formu dolduruldu ✔. |
| G07 | Hassas izin beyanları (arka plan konumu, SMS/arama kaydı, tüm dosyalara erişim, exact alarm, ön plan hizmeti türleri) gerekçeli ve beyan edildi. |
| G08 | İçerik derecelendirme anketi (IARC) dolduruldu. |
| G09 | Reklam beyanı, hedef kitle ve içerik bölümü tamam. Çocuk kitlesi varsa Aileler politikası uygulandı. |
| G10 | Uygulama erişimi (demo hesap, talimat) inceleme için sağlandı. |
| G11 | 13 Kasım 2023'ten sonra açılmış kişisel hesapsa: en az 12 testçi, son 14 gün kesintisiz kapalı test tamamlandı ✔. |
| G12 | Lansman öncesi rapor incelendi; çökme/ANR riskleri vitals eşiklerinin altında. |
| G13 | Mağaza sayfası meta veri politikası: başlık ≤30 karakter, anahtar kelime doldurma yok, sıralama/ödül iddiası yok, emoji ve büyük harf istismarı yok. |
| G14 | Büyük ekran ve katlanabilir cihaz düzeni ve yönlendirme davranışı test edildi ⏱. |
| G15 | Play App Signing etkin; yükleme anahtarı güvenli kasada. |

**Ortak**

| Kimlik | Madde |
| --- | --- |
| C01 | Destek URL'si ve gizlilik politikası URL'si canlı ve uygulamayla tutarlı. |
| C02 | Erişilebilirlik temel testi (ekran okuyucu, en büyük yazı boyutu, kontrast) yapıldı. |
| C03 | Yerelleştirilmiş meta veri, uygulamanın desteklediği dillerle eşleşiyor. |
| C04 | Release'te debug log, test uç noktası, gizli menü yok; çökme raporlama yapılandırıldı. |

## 5. Faz 6: Gizlilik etiketi ve Data Safety eşlemesi (EB-6.5)

Tablo: `| SDK / bileşen | Toplanan veri türü | Amaç | Paylaşım | Bağlantılı mı | İzleme mi | Apple etiketi | Play Data safety | Hukuki dayanak (EB-5.6) |`. Kaynak her zaman EB-5.7 envanteridir. Bir SDK eklendiğinde üç yer (envanter, etiket, hukuk matrisi) birlikte güncellenir.

## 6. Faz 7: Beta ✔

- **TestFlight:** En fazla 100 dahili test kullanıcısı (App Store Connect kullanıcıları) ve en fazla 10.000 harici test kullanıcısı. Build'ler 90 gün test edilebilir. Bir gruba eklenen ilk build harici test için Beta App Review'a gider.
- **Google Play kapalı test:** 13 Kasım 2023'ten sonra açılan kişisel hesaplarda üretim erişimine başvurmadan önce zorunludur. En az 12 testçi kayıtlı olmalı ve son 14 gün boyunca kesintisiz katılmış olmalıdır. Kuruluş hesapları muaftır. 20'den 12'ye düşüş Aralık 2024'te topluluk raporlarına yansıdı ⚠.
  - Testçi düşerse süre sıfırlanabilir; bu yüzden 15–20 gerçek testçilik tampon havuz kur. Ücretli veya sahte "test grubu" hizmetlerini kullanma.
  - Başvuru formu için test günlüğü tut: ne test edildi, hangi geri bildirim alındı, ne düzeltildi.
  - Takvim 3–4 hafta.

## 7. Faz 7: Kademeli yayın ✔

- **Apple aşamalı yayın** (yalnızca güncellemeler; ilk sürümde yok): 7 günde otomatik güncellemesi açık kullanıcılara sırasıyla %1, %2, %5, %10, %20, %50, %100. Toplam 30 güne kadar duraklatılabilir, duraklatma sayısı sınırsızdır. Kullanıcı güncellemeyi App Store'dan her zaman elle indirebilir. İlk günler kritik triyaj penceresidir.
- **Google Play kademeli dağıtım:** Yüzdeyi geliştirici belirler ve yüzde kendiliğinden artmaz. "Halt rollout" ile durdurulur; durdurulunca sürümü almış kullanıcılar o sürümde kalır. Devam ettirildiğinde aynı kullanıcı kümesiyle sürer.
- **Geri alma yoktur:** Mağazalarda gerçek bir geri alma yoktur; düzeltme yeni sürümle yapılır. Sunucu tarafı özellik bayrakları ve uzaktan kapatma anahtarları planlanır, ama Apple 2.5.19'a uygun olmalıdır (incelenmemiş işlev açılmaz).
- **Durdurma eşikleri (EB-7.2):** Çökme/ANR oranı, kritik akış hata oranı, ödeme başarısızlığı, 1 yıldızlı yorum artışı. Her eşik için eylem yazılır: durdur, hotfix veya devam.

## 8. Faz 7: ASO ve mağaza görselleri

- **App Store** ✔:
  - Uygulama adı 2–30 karakter, alt başlık 30 karakter, promosyon metni 170 karakter.
  - Anahtar kelime alanı **100 bayttır**, 100 karakter değildir: Türkçe karakterler 2 bayt tutar. Virgülle ayrılır, virgülden sonra boşluk bırakılmaz, ad ve alt başlıktaki kelimeler tekrar edilmez.
  - Özel ürün sayfaları (Custom Product Pages) uygulama başına en fazla 70 tanedir. Temmuz 2025'ten beri bunlara anahtar kelime atanıp organik aramada gösterilebilir.
  - Ekran görüntüsü ⏱ (App Store Connect Help, *Screenshot specifications*, doğrulama 2026-12-03): iPhone için "Dynamic Island (orta boy ekran)" seti zorunludur (1206×2622 veya 1179×2556). Aynı sayfa "Face ID (büyük ekran)" setini (1284×2778 veya 1242×2688), "Dynamic Island (büyük ekran)" seti (1320×2868, 1290×2796 veya 1260×2736) verilmemişse zorunlu sayar; bu yüzden iki büyük setten birini de yükle. iPad destekleniyorsa iPad 13 inç seti zorunludur. Nisan 2027'den itibaren iOS 27.1 SDK veya sonrasıyla derlenen uygulamalar için iPhone Duo ekran görüntüleri (dış 1398×2034, iç 2007×2853) zorunlu olacak.
  - İlk 3 ekran görüntüsünde kısa, okunaklı, faydaya odaklı başlıklar kullanılır.
- **Google Play** ✔: Başlık 30, kısa açıklama 80, tam açıklama 4.000 karakter. Store Listing Experiments ile A/B testi ve özel mağaza sayfaları kullanılabilir.
- **Davranışsal sinyaller** ⚠: İndirme hızı, sayfa dönüşüm oranı, puan ve yorum hızı, tutunma, kararlılık (vitals) ve güncelleme sıklığı görünürlüğü etkiler. Kesin ağırlıklar yayımlanmaz. Yerel puanlama istemini (SKStoreReviewController / In-App Review API) yalnızca olumlu bir görev tamamlandığında göster.
- **Takvim (EB-7.5):**
  - T−4 hafta: rakip ve anahtar kelime araştırması.
  - T−3 hafta: meta veri eşlemesi.
  - T−2 hafta: ekran görüntüleri, önizleme videosu ve yerelleştirme.
  - T−1 hafta: gönderim, inceleme payı ve beta geri bildirimi.
  - Yayın sonrası 8 hafta: ölçüm ve yineleme. Büyük meta veri değişikliklerini yapmadan önce yeterli veri biriktir (App Store'da 2–3 hafta, Play'de 3–4 hafta ⚠).
- **İnsan adımları (EB-7.6):** Geliştirici hesabı ve kimlik doğrulama, vergi ve banka formları, imza ve gönderim düğmesi, fiyat onayı. Ajan bunları hazırlar ama kullanıcı onayı olmadan göndermez.

## 9. Faz 8: LiveOps ve sürüm yaşam döngüsü

- **Gözlemlenebilirlik (EB-8.1):** Çökme, ANR, hang, ağ hata oranı, ödeme hatası ve sürüm bazlı panolar. Alarm eşikleri ve nöbet/olay müdahale akışı (algıla → sınırla → düzelt → bilgilendir → olay sonrası analiz).
- **Sürüm yaşam döngüsü (EB-8.2):** Eski sürümlerin uzun kuyruğu için geriye uyumlu API'ler ve sürüm bazlı kullanım/çökme alarmları. İstemci veritabanı göçleri her eski sürümden test edilir. Uzaktan tetiklenen zorunlu güncelleme kurulur (Android'de In-App Updates API immediate akışı; iOS'ta sunucudan minimum sürüm kontrolü ve App Store yönlendirmesi). Desteklenen en eski sürüm politikası yazılır.
- **LiveOps (EB-8.3):** App Store In-App Events ve Google Play Promotional Content ile süreli etkinlikler, segment bazlı teklifler. İletişim üç adımlıdır: duyuru → katılım/onay → ödül vurgusu. Bildirim ve etkinlik yorgunluğuna karşı sıklık sınırları konur.
- **Deneyler (EB-8.4):** Her deneyde hipotez, tek değişken, birincil metrik ve koruma metriği, örneklem büyüklüğü ve süre, karar kuralı yazılır. Karar verilmeden önce sonuç izlenip erken durdurulmaz.
- **Keşfe geri besleme (EB-8.5):** Haftalık kullanıcı teması, yorum ve destek talebi temaları, kohort verisi Fırsat–Çözüm Ağacı'nı (Faz 1) günceller (çift hatlı çeviklik).
- **İş sürekliliği (EB-8.6):** Mağaza politikası veya algoritma şoklarına karşı kullanıcı rızasıyla e-posta, web ve topluluk kanalları kurulur. Mağaza hesabına erişim ve imza anahtarları yedeklenir.
