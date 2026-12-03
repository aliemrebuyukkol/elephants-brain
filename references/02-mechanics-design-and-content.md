# Referans 02: Davranışsal mekanik (Faz 3) ve tasarım, erişilebilirlik, içerik (Faz 4)

> **Anlık görüntü: 2026-12-03.** ✔ = birincil kaynakla doğrulandı. ⚠ = ikincil kaynak veya bağlama bağlı bulgu. ⏱ = zamanla değişir.

## İçindekiler

1. Faz 3: Tutunma gerçeği ve davranış modelleri
2. Faz 3: Oyunlaştırma ve motivasyon
3. Faz 3: Etik korumalar (zorunlu)
4. Faz 4: Kullanılabilirlik ve ekran durumları
5. Faz 4: Platform tasarım dilleri ⏱
6. Faz 4: Erişilebilirlik (WCAG 2.2, EAA)
7. Faz 4: Onboarding, izinler ve UX yazımı
8. Faz 4: i18n / l10n

## 1. Faz 3: Tutunma ve davranış modelleri

- **Tutunma kıyası** ⚠: Adjust'ın yayımladığı küresel ortalama yaklaşık D1 %26, D7 %13, D30 %7. Derleme kaynaklar 2025–2026 için D1 %25–26, D7 %11–13, D30 %5–7 aralığı veriyor. AppsFlyer verileri daha düşük olabilir. Değerler kategori ve platforma göre çok değişir: hedefleri **aralık** olarak ve kategori kıyasıyla yaz.
- **Alışkanlık süresi** ✔: "21 gün" efsanedir. Lally ve ark. (2010, UCL) otomatikliğe ulaşmada ortalama 66 gün buldu. Aralık 18–254 gündü; 254 gün gözlenmedi, eğri uydurmayla öngörüldü.
- **Fogg Davranış Modeli:** B = M × A × P (motivasyon × yetenek × istem/prompt; Fogg eskiden "trigger" diyordu). Motivasyon dalgalıdır. En güvenilir kaldıraç, çabayı (sürtünmeyi) azaltmak ve istemi doğru anda vermektir.
- **Kanca (Hook) modeli (Nir Eyal):** Tetikleyici (dış → iç) → en basit eylem → değişken ödül → yatırım (kullanıcının emek koyması, ör. veri, içerik, ayar). Bu model bir analiz aracıdır. §3'teki etik korumalar olmadan uygulanmaz.
- **İlk değer anı ("aha"):** İlk oturumda, mümkünse 60 saniye içinde kullanıcıya ürünün temel değerini gösteren ölçülebilir bir eylem tanımla (ör. "ilk bütçe kategorisini oluşturdu"). Aktivasyon metriği bu eyleme bağlanır.

## 2. Faz 3: Oyunlaştırma ve motivasyon

- **Tanım** (Deterding ve ark. 2011): Oyun tasarım öğelerinin oyun dışı bağlamlarda kullanımı. Kurala dayalı oyunsuluk (ludus) ile serbest oyunculuk (paidia) ayrılır.
- **Kanıt** ✔: Hamari, Koivisto & Sarsa (2014) 24 ampirik çalışmayı inceledi. Etkiler çoğunlukla olumlu ama bağlama ve kullanıcıya güçlü biçimde bağlı. Sailer & Homner (2020) meta-analizi: bilişsel g=0,49, motivasyonel g=0,36, davranışsal g=0,25. Yazarlar etkileri "küçük ama anlamlı" diye niteler.
- **Öz Belirleme Kuramı (SDT, Deci & Ryan):** Özerklik (seçenek ve kontrol), yeterlik (anlamlı ilerleme, geri bildirim), ilişkili olma (topluluk, akran). Yalnızca dışsal ödüle dayanmak içsel motivasyonu zayıflatabilir (aşırı gerekçelendirme).
- **Seri (streak) tasarımı** ⚠ (Duolingo'nun kamuya açık deneyimleri): Ortak bir ilerleme birimi mekanikleri birbirine bağlar. Tutarlılık yoğunluktan ayrılır (seriyi uzatmak için küçük bir eylem yeterlidir) ama kalite koruma metriği şarttır. Kayıp korkusuna karşı emniyet supabı ekle (ör. seri dondurma). Rekabet yoğunluğunu kullanıcı seçebilmelidir.
- **Uygunluk:** Kurumsal araçlarda, sağlıkta ve çocuk uygulamalarında oyunlaştırma çoğu zaman uygun değildir. EB-3.6'yı gerekçeyle N/A yapmak meşrudur.

## 3. Faz 3: Etik korumalar (EB-3.7, zorunlu)

- **Yasak karanlık desenler:** Sahte aciliyet veya geri sayım, gizlenmiş iptal, utandırma metni (confirmshaming), ön işaretli ücretli seçenek, yanıltıcı deneme koşulları, zorla kayıt, abonelik iptalini zorlaştırma, şans tabanlı ücretli ödüllerin çocuklara sunulması.
- **Abonelik şeffaflığı:** Fiyat, dönem, deneme bitiş tarihi ve yenileme koşulları satın alma ekranında açıkça görünür. "Satın alımları geri yükle" erişilebilir olur. Mağaza yönergeleri ve tüketici hukuku (AB, ABD FTC, Türkiye mesafeli sözleşmeler) bunu ister ⏱.
- **Koruma (guardrail) metrikleri:** Her büyüme metriğinin yanında bir sağlık metriği izlenir (ör. seri uzunluğu ↑ iken ders kalitesi/tamamlama, gece geç saat kullanımı, iade/şikâyet oranı, bildirim kapatma oranı).
- **Hassas bağlamlar:** Çocuk kitlesinde baskı mekaniği, davranışsal hedefleme ve sosyal karşılaştırma yok. Sağlık ve wellness'ta suçluluk ya da ceza dili yok, tıbbi iddia yok.

## 4. Faz 4: Kullanılabilirlik ve ekran durumları

- **Mobilde sık görülen kullanılabilirlik hataları** ⚠ (2025 sistematik taramalar): görsel tutarsızlık, belirsiz etiket veya geri bildirim eksikliği, yavaş tepki, yetersiz yönlendirme, aşırı bilgi yoğunluğu, çökme veya yanıtsız düğmeler.
- **Her çekirdek ekran için 4 durum (EB-4.2):**
  - **Yükleniyor:** iskelet ekran veya ilerleme göstergesi; boş beyaz ekran olmaz.
  - **Boş durum:** açıklama ve bir sonraki eylem çağrısı.
  - **Hata:** ne olduğu, neden ve nasıl düzeltileceği; tekrar dene.
  - **Çevrimdışı:** önbellekteki veri ve kuyruğa alınan eylemler gösterilir.

## 5. Faz 4: Platform tasarım dilleri ⏱

- **Apple — Liquid Glass** ✔ (WWDC25'te, 9 Haziran 2025'te duyuruldu; iOS/iPadOS/macOS/watchOS/tvOS 26 ile 15 Eylül 2025'te yayımlandı): Cam malzeme gezinme ve kontrol katmanında kullanılır, içerik katmanında kullanılmaz, cam üstüne cam bindirilmez. Bulanıklık üzerindeki metinde okunabilirlik ve kontrast korunur. Test ayarları: Saydamlığı Azalt, Kontrastı Artır, Hareketi Azalt, Dynamic Type (en büyük boyutlar), Renk Olmadan Ayırt Et. Ayrıntıyı güncel Apple HIG'den doğrula.
- **Google — Material 3 Expressive** ✔ (13 Mayıs 2025'te duyuruldu; Android 16 ve Wear OS 6 için): Material 3'ün bir güncellemesidir ("Material 4" değildir). Genişletilmiş şekil seti, yay (spring) tabanlı hareket ve vurgu tipografisi getirir; Compose bileşenleri önceliklidir. Test ayarları: en büyük yazı ve ekran boyutu, yüksek kontrastlı metin, animasyonları kaldır, koyu tema, renk düzeltme.
- **Çapraz platform marka tasarımı** (Flutter vb.): Platform dilini birebir taklit etmek zorunlu değildir. Gezinme kalıpları, geri hareketi, sistem metin boyutu ve erişilebilirlik ayarlarına uyum zorunludur.

## 6. Faz 4: Erişilebilirlik (WCAG 2.2, EAA) ✔

- **Yasal çerçeve:** Avrupa Erişilebilirlik Yasası (Direktif 2019/882) 28 Haziran 2025'ten itibaren uygulanıyor. Kapsam ürün türüne değil hizmete bağlıdır: md. 2(2) listesindeki hizmetler (e-ticaret, tüketici bankacılığı, e-kitap, yolcu taşımacılığı, elektronik iletişim vb.) mobil uygulama üzerinden sunuluyorsa uygulama da kapsamdadır. Hizmet sunan mikro işletmeler (10 kişiden az çalışan ve yıllık cirosu veya yıllık bilanço toplamı ≤ 2 milyon €; tanım md. 3(23)) muaftır (md. 4(5)). Geçiş hükümleri 2030'a kadar sürer. EAA kapsam dışı olsa bile WCAG 2.2 AA bu skill'in kalite hedefidir. Diğer pazarlarda yerel yükümlülükleri kontrol et ⏱.
- **Mobilde kritik WCAG 2.2 kriterleri:**

| Kriter | Seviye | Mobil uygulama |
| --- | --- | --- |
| 2.5.8 Hedef Boyutu (Asgari) | AA | En az 24×24 CSS px. Platform hedefleri daha yüksektir: iOS 44×44 pt, Android 48×48 dp ve hedefler arasında 8 dp boşluk (dolgu hedefe dahildir). |
| 2.4.11 Odak Gizlenmez (Asgari) | AA | Odaklanan öğe yapışkan alt çubuk, FAB veya klavye tarafından tamamen örtülmez. Bu kriter kontrast oranı istemez. |
| 2.4.13 Odak Görünümü | AAA | En az 3:1 kontrast ve 2 CSS px kalınlığında çevre. İsteğe bağlı hedef. |
| 2.5.7 Sürükleme Hareketleri | AA | Her sürükleme veya kaydırma eylemi için tek dokunuşla yapılabilen alternatif. |
| 3.3.8 Erişilebilir Kimlik Doğrulama (Asgari) | AA | Bilişsel teste dayanmayan giriş: biyometri, şifre yöneticisi/otomatik doldurma, yapıştırmaya izin, SMS OTP otomatik doldurma. |
| 3.3.7 Gereksiz Giriş | A | Daha önce girilen bilgi tekrar istenmez veya otomatik doldurulur. |
| 3.2.6 Tutarlı Yardım | A | Birden fazla ekranda tekrar eden bir yardım mekanizması (iletişim, SSS, sohbet) varsa, her ekranda aynı göreli sırada sunulur. Her ekranda yardım olması zorunlu değildir. |

- Ayrıca temel kriterler: metin kontrastı 4,5:1 (büyük metin 3:1), ekran okuyucu etiketleri (VoiceOver/TalkBack), Dynamic Type ve yazı ölçeklemede kırılmama, Hareketi Azalt'a uyum.

## 7. Faz 4: Onboarding, izinler ve UX yazımı

- **Onboarding** (NN/g ilkeleri): Önce sezgisel arayüz kur; kötü tasarımı ipucu balonlarıyla örtme. Açılışta uzun tanıtım kartları gösterme. Her akışta "Atla" seçeneği olur. İpuçları bağlamında, ilgili özellik kullanılırken verilir. Kişiselleştirme verisi istenirken nedeni açıklanır.
- **İzinler:** Bağlamda iste (özelliğe ilk dokunulduğunda), öncesinde kısa bir gerekçe ekranı göster. Reddedilirse uygulama çalışmaya devam eder ve yeniden istemek için ayarlara yönlendirir. Konum ve mikrofon varsayılan kapalıdır.
- **UX yazımı:** Kısa, fiille başlayan eylem metinleri ("Dosyayı paylaş"). Hata mesajı = ne oldu + neden + ne yapmalı. Suçlayıcı veya teknik jargon yok. Tutarlı terim sözlüğü tutulur.

## 8. Faz 4: i18n / l10n

- **i18n (mühendislik):** Metinler koddan ayrılır. Unicode ve ICU MessageFormat kullanılır (çoğul ve cinsiyet). Cümleler parça birleştirilerek kurulmaz. Tarih, sayı ve para yerel biçimdedir. RTL desteğinde left/right yerine start/end kullanılır ve yönlü simgeler aynalanır.
- **l10n (ürün):** Kültürel uyarlama, mağaza anahtar kelimelerinin yerel araştırması, çeviri yönetim sistemi (TMS) ve yerelleştirilmiş ekran görüntüleri.
- **Test:** CI'da metinleri %30–40 uzatan, aksanlı ve köşeli parantezli pseudo-localization ile kırpılma ve kodda gömülü metin aranır. Türkçe için ı/İ büyük-küçük harf dönüşümü ayrıca test edilir.
