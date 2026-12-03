# Referans 03: Teknik mimari, güvenlik, hukuk ve CI/CD (Faz 5)

> **Anlık görüntü: 2026-12-03.** ✔ = birincil kaynakla doğrulandı. ⚠ = ikincil kaynak veya hızla değişen ekosistem bilgisi. ⏱ = Faz 5'te yeniden doğrula. Hukuki bölüm hukuki danışmanlık değildir; yüksek riskli kararlar (sağlık, finans, çocuk verisi) için `BLOCKED_EXTERNAL` ile hukuk incelemesi iste.

## İçindekiler

1. Teknoloji yığını karar matrisi ⏱
2. İstemci mimarisi
3. Çevrimdışı öncelikli veri ve senkronizasyon
4. Backend ve sunucu taraflı yetkilendirme
5. Güvenlik: OWASP MASVS v2.1 ✔
6. Gizlilik ve hukuk ⏱
7. CI/CD, imzalama ve dal stratejisi

## 1. Teknoloji yığını karar matrisi ⏱

Seçimi şu kriterlerle puanla: ekip yetkinliği, platform API derinliği (AR, sensör, arka plan), arayüz sadakati ve animasyon, AI/LLM ekosistemi, soğuk başlangıç ve uygulama boyutu, kod paylaşımı, 18–24 ay bakım maliyeti, işe alım havuzu. Performans iddialarını genel benchmark'tan değil, hedef cihazda bir prototip ölçümüyle doğrula.

| Seçenek | Güçlü yanı | Dikkat |
| --- | --- | --- |
| **Native** (SwiftUI + Jetpack Compose) | En derin platform erişimi, platform tasarım dili, en düşük ek yük | İki kod tabanı ve iki uzmanlık |
| **Flutter** (Dart, Impeller) | Yüksek kod paylaşımı, piksel tutarlı marka arayüzü, güçlü animasyon | Motor kaynaklı boyut ve başlangıç ek yükü; platform bileşenleri yeniden çizilir |
| **React Native** (TypeScript) | Yerel bileşenler, JS/TS ekosistemi, Expo/EAS ile hızlı teslimat | ✔ 0.82'den (Ekim 2025) beri yalnızca New Architecture (JSI, Fabric, TurboModules) var. Hermes V1, 0.84'ten (11 Şubat 2026) beri varsayılan JS motoru. Eski kütüphanelerin uyumunu kontrol et. |
| **Kotlin Multiplatform** | İş mantığı paylaşımı ve yerel arayüz; mevcut native uygulamaya aşamalı geçiş | ⚠ Paylaşılan UI (Compose Multiplatform) iOS'ta daha yeni; ekip Kotlin bilmeli |

## 2. İstemci mimarisi

- **Clean Architecture + tek yönlü veri akışı (UDF):** UI → Domain (UseCase) → Data (Repository). UI ve Domain ağ katmanını doğrudan çağırmaz.
- **Hibrit MVVM / MVI:** Basit ekranlarda (ayarlar, profil) tek değişmez durum akışıyla MVVM. Karmaşık durum makinelerinde (ödeme, sohbet, düzenleyici, çevrimdışı birleştirme) saf reducer, intent, tek UiState ve ayrı tek seferlik effect akışıyla MVI.
- Modülerlik (özellik modülleri), bağımlılık enjeksiyonu, gezinme ve derin bağlantı (deep link) tasarımı klasör şemasıyla birlikte yazılır.

## 3. Çevrimdışı öncelikli veri ve senkronizasyon

1. Yerel veritabanı (SQLite/Room/SwiftData/Core Data vb.) tek doğruluk kaynağıdır (SSOT). UI yalnızca yereli gözler.
2. Yazma işlemleri dayanıklı bir yerel çıkış kuyruğuna (outbox) gider. Arka plan işleyicileri (WorkManager / BGTaskScheduler) bunları senkronize eder.
3. Sunucu API'si yeniden denemeye karşı idempotent olur (istemci tarafında üretilen kararlı UUID ve idempotency anahtarı). Değişiklik çekmede cihaz saati yerine sunucu imleci (cursor) kullanılır.
4. Çakışma çözümü (son yazan kazanır, alan bazlı birleştirme, kullanıcıya sorma) ve zaman aşımı politikası baştan belirlenir. Çok yavaş ağ pratikte çevrimdışı sayılır.

## 4. Backend ve sunucu taraflı yetkilendirme

- Premium/abonelik durumu, kullanıcı rolleri ve hesap durumu **sunucuda** doğrulanır. İstemcideki bir bayrak yetki kaynağı değildir. Mağaza makbuzları sunucuda veya mağaza sunucu API'leriyle doğrulanır; App Store Server Notifications ve Google Play RTDN ile durum güncel tutulur.
- API sözleşmesi önce yazılır (OpenAPI/GraphQL şeması), sürümlenir ve eski istemcilerle geriye uyumlu tutulur (Faz 8 ile bağlantılı).

## 5. Güvenlik: OWASP MASVS v2.1 ✔

MASVS v2.1.0 8 kontrol grubunda toplam 24 kontrol içerir. Test profilleri MASTG/MASWE'dedir: **MAS-L1** (temel), **MAS-L2** (hassas veri, derinlemesine savunma), **MAS-R** (tersine mühendislik ve kurcalama direnci), **MAS-P** (gizlilik). Fintech ve sağlık uygulamaları genelde L2 + R + P ister.

| Grup (kontrol sayısı) | Kabul kriterine dönüştürülecek konular |
| --- | --- |
| MASVS-STORAGE (2) | Hassas veri Keychain/Keystore veya şifreli depoda tutulur. Loglara, yedeklere, panoya, ekran görüntüsü önizlemesine sızmaz. Koda gömülü sır yoktur. |
| MASVS-CRYPTO (2) | Güncel, standart algoritmalar kullanılır, özel kripto yazılmaz. Anahtar yaşam döngüsü güvenlidir. |
| MASVS-AUTH (3) | Kimlik doğrulama ve yetkilendirme sunucu taraflıdır. Oturum yönetimi güvenlidir. Biyometri yerel kilit olarak doğru kullanılır. |
| MASVS-NETWORK (2) | TLS zorunludur, açık metin trafik yoktur. Sertifika doğrulanır; risk profiline göre pinning yapılır. |
| MASVS-PLATFORM (3) | IPC, WebView ve deep link güvenliği sağlanır. İzinler asgari tutulur. Hassas ekranlar korunur. |
| MASVS-CODE (4) | Güncel platform ve SDK'lar kullanılır, bağımlılık açığı taranır. Girdi doğrulanır. Güvenli güncelleme mekanizması vardır. |
| MASVS-RESILIENCE (4) | Profile göre: bütünlük ve imza kontrolü, root/jailbreak algılama, anti-debug, karartma (obfuscation). |
| MASVS-PRIVACY (4) | Veri asgari tutulur ve amaçla sınırlıdır. Kullanıcı kontrolleri ve şeffaflık sağlanır. Kimliksizleştirme ve izlemeye karşı koruma vardır. |

Uygulama sırası: STORAGE + NETWORK → AUTH → CODE + PLATFORM → PRIVACY + CRYPTO → RESILIENCE. Çapraz platform depolama kütüphanelerinin gerçekten Keychain/Keystore kullandığı ayrıca doğrulanır.

## 6. Gizlilik ve hukuk ⏱

Matris (EB-5.6) yalnızca `context.target_regions` ve kitle için geçerli yasaları içerir. Her satırda yükümlülük, uygulamadaki karşılığı (ekran, veri alanı, sunucu süreci) ve sorumlu yazılır.

**Türkiye — KVKK (6698 sayılı Kanun)** ✔:

- 5. madde işleme şartlarını, 6. madde özel nitelikli verileri düzenler. Sağlık, biyometrik ve genetik veri özel niteliklidir. 6. madde 7499 sayılı Kanunla değişti (1 Haziran 2024).
- İşleme öncesi hukuki dayanağı belirle. Başka dayanak yoksa belirli, bilgilendirilmiş ve özgür iradeyle verilen açık rıza al. Aydınlatma metni ayrı sunulur.
- Kurumun "Mobil Uygulamalarda Mahremiyetin Korunmasına Yönelik Tavsiyeler" rehberi uygulanır: uygulama izinleri ile üçüncü taraf SDK veri erişimi için ayrı izin mimarisi kurulur, mikrofon ve konum varsayılan kapalıdır, veri amaçla sınırlıdır, veri düzeltme ve silme uygulama içinden yapılabilir.
- Kurum 14 Ocak 2026'da anlık bildirimler hakkında kamuoyu duyurusu yayımladı; pazarlama bildirimleri için rıza ve tercih yönetimini kontrol et. Yurt dışına aktarım (8–9. maddeler) ve VERBİS kayıt yükümlülüğü değerlendirilir.

**AB — GDPR, DSA ve EAA:**

- GDPR: hukuki dayanak, veri işleme kayıtları, DPIA (yüksek riskte), veri sahibi hakları, AB dışına aktarım mekanizmaları.
- Çocuk rızası yaşı üye devlete göre 13–16 arasında değişir.
- DSA: reşit olmayanlara profillemeye dayalı reklam yasağı (md. 28) ve karanlık desen yasağı (md. 25) **çevrimiçi platformlara** (kullanıcı içeriğini barındırıp kamuya yayan hizmetler) uygulanır; mikro ve küçük işletmeler bu bölümün yükümlülüklerinden muaftır (md. 19). Uygulamanın platform olup olmadığını ve işletme ölçeğini gerekçeyle yaz; kapsam dışıysa matrise "uygulanmaz (gerekçe)" yaz. Karanlık desen yasağı uygulanmasa bile etik korumalar (Referans 02) yine zorunludur.
- EAA yalnızca direktifin md. 2(2) listesindeki hizmetleri kapsar (e-ticaret, tüketici bankacılığı, e-kitap, yolcu taşımacılığı, elektronik iletişim vb.); hizmet sunan mikro işletmeler (10 kişiden az çalışan ve yıllık cirosu veya yıllık bilanço toplamı ≤ 2 milyon €; tanım md. 3(23)) muaftır (md. 4(5)). Ayrıntı için bkz. Referans 02.

**ABD — COPPA (FTC, değiştirilmiş kural)** ✔: 23 Haziran 2025'te yürürlüğe girdi, tam uyum tarihi 22 Nisan 2026.

- 13 yaş altını hedefleyen veya bilerek veri toplayan hizmetlerde kişisel veri tanımı genişledi: biyometrik tanımlayıcılar ve devlet kimlik numaraları eklendi.
- Üçüncü taraflara açıklama için ayrı doğrulanabilir ebeveyn onayı gerekir. Reklam, satış ve AI eğitimi hizmetin ayrılmaz parçası sayılmaz.
- Yazılı bilgi güvenliği programı ve yayımlanmış veri saklama politikası zorunludur; süresiz saklama yasaktır.
- İhlal başına azami ceza 53.088 $ (2025 enflasyon ayarlaması; 2026'da değişmedi).
- Eyalet gizlilik yasaları (CCPA/CPRA vb.) ayrıca değerlendirilir.

**Mağaza gizlilik beyanları:** Apple Privacy Nutrition Label ve gizlilik manifesti, Google Play Data Safety. SDK envanteri (EB-5.7) bu beyanların tek kaynağıdır (bkz. Referans 04).

**AI özellikleri:** Kişisel veri üçüncü taraf bir AI servisine gönderiliyorsa bu açıklanır, rıza veya izin alınır ve sağlayıcının veri kullanım/saklama koşulları belgelenir (Apple 5.1.2(i) ve mağaza beyanlarıyla tutarlı olmalı ⏱).

## 7. CI/CD, imzalama ve dal stratejisi

- **7 aşama:** tetikleme → platform ortamı (iOS için sabit Xcode sürümlü macOS; Android için Linux + SDK) → derleme (IPA/AAB) → hızlı başarısız olan testler (lint/derleme → birim → paralel UI) → CI kasasında imzalama → dağıtım (TestFlight, Play iç test) → izleme. İmzalama ve dağıtım aşamaları kullanıcının açık onayı olmadan çalıştırılmaz (SKILL kural 7).
- **Dal stratejisi:** Trunk-based development. Ana dala sık birleştirme yapılır, kırık build en yüksek önceliktir, yarım işler yalnızca geliştirme ve dahili build'lerde derleme zamanı bayrağı arkasında tutulur. Mağaza incelemesine giden veya yayınlanan build uykuda, gizli ya da incelenmemiş özellik içermez (Apple 2.5.19, bkz. Referans 04 A05). Uzaktan bayraklar yalnızca incelenmiş ve inceleme notlarında açıklanmış işlevi kapatmak veya kademeli açmak için kullanılır.
- **Sırlar:** Sertifikalar, keystore ve API anahtarları yalnızca CI gizli kasasında tutulur, depoya girmez.
- **Hız:** Gradle/SPM/CocoaPods önbelleği, iOS ve Android paralel koşum, derleme süresi bütçesi.
- **Araç örnekleri** ⚠: Fastlane, Xcode Cloud, GitHub Actions, Bitrise, Codemagic (Flutter), EAS Build/Workflows (Expo/RN). Seçimi ekip ve bütçeye göre gerekçelendir.
- Kod kapsamdaysa üretilen yapılandırmanın **yerel build, lint ve test aşamaları** gerçekten çalıştırılır ve `evidence/phase-5.md` içine kaydedilir. İmzalama, yükleme, dağıtım ve uzak CI tetikleme insan adımıdır.
