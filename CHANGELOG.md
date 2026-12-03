# Değişiklik günlüğü

## 2.0.0 (2026-12-03)

Gemini ile hazırlanan ilk taslak (v1.0.0) incelendi; bulunan eksikler bu sürümde düzeltildi.

### Çalışmayı bozan hatalar

- **Bozuk kod bloğu:** SKILL.md'deki doğrulama döngüsü bloğu satır ortasında açılmıştı. "Sonsuz döngü koruması" ve "Final çapraz kontrol" bölümleri kod bloğunun içinde kalıyor, talimat olarak okunmuyordu.
- **Sabit göreli yollar:** `.claude/skills/elephants-brain/...` yolu kullanıcı düzeyi veya eklenti kurulumunda çalışmıyordu. Artık skill'in temel dizini (SKILL_DIR) ve mutlak yollar kullanılıyor.
- **Denetçi raporunu yazamıyordu:** Salt okunur denetçinin yazma aracı yok, ama `gate-a-audit.md` ve `final-cross-phase-audit.md` dosyalarının üreticisi olarak gösteriliyordu. Artık raporu orkestratör yazıyor, betik de raporun tazeliğini ve içeriğini doğruluyor.
- **Alt ajanlar paketlenmiyordu:** Depoda skill iki kopya halindeydi (`skills/` ve `plugins/.../skills/`) ve senkron betiği gerekiyordu. Artık depo kökü hem skill kökü hem eklenti kökü (`"skills": ["./"]`). Kayıtlı alt ajan yoksa skill, `agents/*.md` dosyalarını kullanarak genel amaçlı ajana geri düşüyor.

### Doğrulayıcı (verify_gate.py)

- Anahtar kelime eşleşmesi kolayca kandırılıyordu: `30|80|100`, `18|24`, `44|48` her metinde eşleşiyor, `aha` ise "d**aha**" içinde bile bulunuyordu. Bunun yerine kimlikli rubrik bölümleri (`## [EB-2.3] …`), içerik uzunluğu ve özel yapı kontrolleri getirildi.
- LTV/CAC kontrolü işaretçi yoksa hiç çalışmıyordu. Artık `eb-economics` bloğu zorunlu ve LTV, CAC ve oran yeniden hesaplanıyor. `NOT_VIABLE` dürüst bir sonuç olarak kullanıcı kararına gidiyor.
- Açıklamada adı geçen ASO karakter sınırı kontrolü yoktu. Eklendi. iOS anahtar kelime alanı bayt olarak sayılıyor.
- Gate A, `state.json` durumunu kontrol etmiyordu. "final" kapısı da yoktu. İkisi de eklendi.
- Mağaza ön denetimi 30 madde istiyordu ama liste yoktu. 39 maddelik gerçek liste eklendi.
- Yeni komutlar: `init`, `mark` (VERIFIED_PASS yazabilen tek yol), `status`. Eski `--phase N` kullanımı da çalışıyor.
- Deneme sınırı: 5 başarısız denemeden sonra faz `BLOCKED_LOOP_LIMIT` oluyor. Önceki sürümde döngü sınırsızdı.
- Kopya içerik denetimi: aynı paragraf birden fazla rubrik bölümünde geçiyorsa ya da Mom Test soruları yalnızca numarayla farklılaşıyorsa FAIL. (Bağımsız denetçi duman testinde bulundu.)
- Yayın öncesi 3 bağımsız inceleme (doğrulayıcıyı kandırma, Claude Code entegrasyonu, dürüstlük ve içerik) 31 bulgu çıkardı; hepsi düzeltildi:
  - `mark --blocked` artık bitmiş artefakt ve FAIL içermeyen güncel denetim istiyor; döngü sınırı, kullanıcı kararı ve PASS durumları bu yolla değiştirilemiyor. Final kapısı engelli fazları da denetliyor.
  - Gate A ve final, kapanmış her fazın kendi denetimini ve `mark` sırasında kaydedilen sha256 parmak izini yeniden denetliyor.
  - Ekonomi: VIABLE eşiği yeniden hesaplanan değerlere uygulanıyor; abonelikte LTV hesabı atlanamıyor; organik modelde de pozitif LTV ve kötümser senaryo isteniyor; tek blok zorunlu; `1.357,90` gibi Türkçe sayılar doğru okunuyor.
  - Ayrıştırma: kalın `**N/A:**`, kalın `**FAIL**`/`**PASS**`, kalın tarih etiketi, satır başı çizgisiz tablolar ve satır içi koddaki `||` doğru işleniyor; bölümler aynı düzeydeki bir sonraki başlıkta bitiyor; denetimde her kriter ayrı satır olmalı; kanıt komutları ve çıkış kodları sırayla eşleşiyor; "Ver todo" ve "5XX XXX XX XX" artık yer tutucu sayılmıyor.
  - Mom Test: resmi ve koşul kipindeki varsayımsal sorular ("kullanır mısınız?", "öderdiniz") ve tablo içindeki sorular yakalanıyor.
  - `init` platformları küçük harfe çevirip doğruluyor; `full_v1` Faz 1–4 olmadan Faz 5+ ile başlatılamıyor; `full_v1`'de Gate A, Faz 5–8'in tümünden önce zorunlu ve `status` bunu gösteriyor.
  - SKILL.md'deki `$EB` kabuk değişkeni zsh'de ve boşluklu yollarda bozuluyordu; tam ve tırnaklı komut kullanılıyor.
  - Alt ajanlara dağıtım/yükleme/push yasağı eklendi; delegasyon istemi bu kuralı taşıyor.
  - İçerik: Apple 4.2 çevrimdışı şartı içermiyor; App Store büyük ekran görüntüsü setlerinden biri koşullu olarak zorunlu ve iPhone Duo notu eklendi; EAA ve DSA kapsam ve muafiyetleri eklendi; özellik bayrağı önerisi 2.5.19 ile uyumlu hale getirildi; WCAG 3.2.6 koşullu olarak düzeltildi.
- İkinci bağımsız inceleme (25 ajan, her bulgu ayrıca çürütülmeye çalışıldı) 15 yeni bulgu ve 7 kısmi düzeltme çıkardı; hepsi düzeltildi:
  - Kapsam alanları (`mode`, `target_phases`, platformlar, `code_in_scope`) parmak iziyle korunuyor; değişiklik yalnızca `rescope` komutuyla ve gerekçe kaydıyla yapılabiliyor.
  - Döngü sınırı ve kullanıcı kararı durumlarında düz `mark` reddediliyor; `--user-decision` kararı kaydedip devam ettiriyor. Kullanıcının bilerek kabul ettiği `NOT_VIABLE` sonucu bu yolla kapanıyor ve kapılardan geçiyor.
  - Bir fazın yeniden `mark` edilmesi Gate A ve final durumunu `PENDING` yapıyor; final, `full_v1`'de Gate A denetiminin güncelliğini de denetliyor.
  - `full_v1`'de Faz 1–4 engelli kapatılamıyor (Gate A'yı kilitliyordu); Gate A ön koşulu ve PARTIAL denetim deneme hakkı tüketmiyor; `check --pending-human` denetçinin insan adımı bekleyen fazı doğrulamasını sağlıyor.
  - Mom Test deseni yeniden yazıldı: çoğul isimler ("kullanıcılar mı"), -acak/-ecek isimleri ("yiyecek mi"), şimdiki zaman ve kibar istekler ("anlatır mısınız") artık yanlış alarm vermiyor; "para verir misiniz", "ihtiyaç duyar mısınız", "işinize yarar mı", "ödemeye hazır mısınız" yakalanıyor.
  - Ekonomi: `nan`/`inf` ve negatif değişken maliyet reddediliyor; `1.200` gibi belirsiz sayılar açık bir mesajla reddediliyor.
  - Ön denetimde `FAILED`, `Başarısız`, `✗`, `NOT PASS` da başarısız sayılıyor; eksik hücreli kısa satırlar ve `&nbsp;`/`--` gibi dolgu hücreler boş sayılıyor; iki nokta üst üste olmadan yazılmış N/A ("N/A —", "Uygulanamaz.") yakalanıyor, "NA" bölge kodu N/A sayılmıyor; `### Kaynaklar` başlığı boş bölümü dolduramıyor.
  - EAA mikro işletme tanımı md. 3(23)'e göre düzeltildi (ciro **veya** bilanço toplamı).
- Üçüncü bağımsız inceleme (19 ajan) 13 bulgu doğruladı; hepsi düzeltildi:
  - `--user-decision` artık `NOT_VIABLE` sonucunu kabul etmiyor; yalnızca kararı kaydedip deneme sayacını sıfırlıyor. Kabul için ayrı `--accept-not-viable` bayrağı var ve kabul o andaki `eb-economics` bloğunun özetine bağlı; rakamlar değişirse geçersizleşiyor.
  - `rescope` elle değiştirilmiş kapsamı artık onaylamıyor: yeni kapsam kayıtlı `scope` kaydından kuruluyor, dört alanın hepsi önce/sonra olarak `scope_history`'ye yazılıyor, `--restore` elle değişikliği geri alıyor, `--adopt` kaydı olmayan eski dosyayı kullanıcı onayıyla kaydediyor. `--platforms` ve `--mode` eklendi; değişiklik Gate A ve finali `PENDING` yapıyor, etkilenen kapanmış fazları yeniden açıyor.
  - Başarısız yeniden `mark` da Gate A ve finali `PENDING` yapıyor; `full_v1`'de Faz 5+ ayrıca Faz 1–4'ün `VERIFIED_PASS` olmasını istiyor.
  - Mom Test: kibar istekler ("bahseder misiniz?", "açar mısınız?", "söyleyebilir misiniz?") artık yanlış alarm vermiyor; "sizce faydalı olur mu?", "arkadaşlarınıza önerir misiniz?", "bekler misiniz?", "ister misiniz?" yakalanıyor.
  - Ön denetim yalnızca durum sütununu okuyor; kanıttaki "1320×2868", "kaldı", "başarısız olduğunda", "fail-safe" ve başlıktaki durum açıklaması artık FAIL sayılmıyor. Hata mesajı başarısız maddelerin kimliklerini veriyor.
  - Bölümü yalnızca adanmış `Kaynaklar ve varsayımlar` başlığı bitiriyor (`### Gelir kaynakları` artık bölümü kesmiyor). N/A işaretinden sonra ayırıcı zorunlu ("Uygulanamaz düzenlemeler tabloda…" normal içerik).
  - `full_v1`'de Faz 1–4 için PARTIAL denetim artık reddedilecek `--blocked` yolunu önermiyor.
- Dördüncü bağımsız inceleme (21 ajan) üçüncü turun bütün bulgularını kapalı buldu; 10 yeni bulgu doğruladı, hepsi düzeltildi:
  - Kapsam değişikliğiyle yeniden açılan faz, eski kapsama göre yazılmış denetimle yeniden kapanamıyor (`reopened_at`); Gate A ve final denetimi de son kapsam değişikliğinden yeni olmalı (`scope_changed_at`). Platform değişikliği Faz 1 ve 2'yi de (mağaza yorumları, mağaza komisyonu) yeniden açıyor.
  - `full_v1`'e geçiş, Gate A sırası dışında kapanmış Faz 5+ fazlarını ve engelli Faz 1–4'ü yeniden açıyor; `status` engelli bir Faz 1–4'ü gösteriyor; Gate A ön koşulu hiçbir zaman deneme hakkı tüketmiyor.
  - `scope` kaydı elle değiştirilmişse kayıtlı kapsam özetten kurtarılıyor ve `--restore` ona dönüyor; `--adopt` yalnızca kaydı hiç olmayan eski dosyada çalışıyor. Hedef faz eklenince hata mesajı kapsam farkını ve `--restore` yolunu gösteriyor.
  - Kabul edilmiş `NOT_VIABLE` sonrası tek bir denetim hatası artık yanlışlıkla `BLOCKED_DECISION` sayılmıyor.
  - Mom Test: "ödeme yapar mısınız", "50 TL verir misiniz", "ilgilenir misiniz", "yükseltir misiniz", "hazır olur musunuz", "böyle bir … ne kadar ödersiniz", "hangi özellikleri istersiniz", "kaç arkadaşınıza önerirsiniz" yakalanıyor.
  - N/A: tek başına `N/A` satırı, `N/A (…)` ve `Uygulanamaz çünkü …` yeniden N/A sayılıyor (zorunlu bölümde FAIL, izinli bölümde gerekçe kontrolü).
  - Ön denetim: "Kontrol durumu" gibi başlıklar tanınıyor, `Durum` sütunu `Sonuç`'tan önce geliyor, başlıksız tabloda yalnızca salt durum değeri olan hücre okunuyor, durum açıklama tablosu madde sayılmıyor, "PASS (önceki ❌ düzeltildi)" PASS.
- Beşinci bağımsız inceleme (12 ajan) dördüncü turun bütün bulgularını kapalı buldu; 6 yeni bulgu doğruladı, hepsi düzeltildi:
  - Kapsam değişikliğinin denetim tabanı yalnızca kapanmış fazlara değil, etkilenen her faza konuyor (denetlenmiş ama `mark` edilmemiş, düzeltilmekte olan veya o sırada kapsam dışında bekleyen fazlar dahil).
  - `init --force` eski denetimlerin yeniden sayılmasına izin vermiyor ve önceki kapsamı geçmişe yazıyor.
  - `check`, kullanıcının kabul ettiği `NOT_VIABLE` sonucunu `mark` ve kapılar gibi değerlendiriyor (denetçi artık yanlış BLOCKED görmüyor).
  - Dördüncü turda eklenen Mom Test dalı geçmiş zaman sorularını ("verdiniz mi?", "gördünüz?") ve isim + hafif fiil kibar istekleri ("örnek verir misiniz?", "yardımcı olur musunuz?") yanlışlıkla işaretliyordu; düzeltildi.
  - Durum açıklama tablosu atlaması, madde/kanıt sütunlu ya da madde kimlikli (C01…) gerçek kontrol tablolarını artık atlamıyor; böylece FAIL gizlenemiyor.
  - Dosya zaman damgası ile saat arasındaki milisaniyelik farka 50 ms tolerans eklendi (CI'da kararsız test riskine karşı).
- Altıncı bağımsız inceleme (10 ajan) beşinci turun bütün bulgularını kapalı buldu; 6 yeni bulgu doğruladı (beşi beşinci turun yan etkisi), hepsi düzeltildi:
  - `init --force`, UTF-8 olmayan (ör. cp1254 kaydedilmiş) veya nesne olmayan `state.json` karşısında çökmeden kurtarıyor ve geçmişe `previous_unreadable` yazıyor; `status`/`check` böyle bir dosyada iz dökmek yerine `init --force` öneriyor. `phases` alanı eksik dosyada `check` yeniden okunur hata raporu veriyor.
  - Mom Test: kibar istek ayıklaması artık yalnızca karşıdakine yönelen istekleri ("yardımcı olur musunuz?") siliyor; "Böyle bir uygulama size yardımcı olur mu?" ve "ödeme/kart bilgilerinizi verir misiniz?" yeniden yakalanıyor. "olsa / varsayalım / diyelim ki" önermesinden sonra her fiil ("güvenir misiniz?", "takip eder misiniz?", "açar mısınız?") işaretleniyor. "kahve parasını / ücretinizi / ödemenizi verir-yapar mısınız" yakalanıyor; ayrılma hâli ("ödemelerinizden") serbest.
  - Ön denetim: durum açıklama tablosu başlık kelimelerine göre değil biçimine göre tanınıyor (ilk sütunda rakamsız kısa kod, her satırda yalın ve farklı durum değeri). Açıklamalı platform gereksinimleri tablosundaki FAIL artık gizlenemiyor; "Kontrol durumu" veya "Kanıt beklentisi" sütunlu gerçek lejant yanlış FAIL vermiyor.
- 94 birim testi.

### İçerik doğruluğu (2026-12-03 tarihinde resmi kaynaklarla kontrol edildi)

- Material 3 Expressive Mayıs 2026'da değil, 13 Mayıs 2025'te duyuruldu. "iOS 26/27 Liquid Glass" ifadesi düzeltildi.
- Android sıcak başlangıç uyarı eşiği <1 sn değil, ≥1,5 sn.
- iOS anahtar kelime alanı 100 karakter değil, 100 bayt.
- Apple 4.8 artık Sign in with Apple'ı zorunlu tutmuyor; eşdeğer, gizlilik odaklı bir giriş seçeneği istiyor.
- Apple 2.5.19 gerçek bir kural (16 Ekim 2026), ama metni "feature flag" demiyor. Bu bağlantı yorum olarak işaretlendi. 5.1.1(v) için Sign in with Apple token iptali zorunluluk değil, öneri.
- Apple 2.1 için verilen %40 oranı reddedilmelere değil, çözülmemiş sorunlara ait.
- WCAG 2.4.11 kontrast oranı istemez. 3:1 odak kontrastı yalnızca 2.4.13 (AAA) için geçerli.
- Google Play yeni ücret takvimi: Japonya ve Kore'de 30 Eylül değil, 31 Aralık 2026. Mevcut kurulumlar için %25 oranı doğrulanamadı.
- Fogg modeli artık B = M × A × P (Prompt).
- CB Insights oranlarının 2014 verisi olduğu belirtildi. RevenueCat oranlarının hangi yıla ait olduğu düzeltildi.
- Kaynağı doğrulanamayan çok ayrıntılı iddialar çıkarıldı veya ⚠ ile işaretlendi.

### Davranış

- Tetikleme dar tutuldu: tek hata düzeltmesi veya küçük UI işleri için skill çalışmıyor.
- Dürüstlük kuralları eklendi: plan kanıt değildir, simüle edilmiş görüşme gerçek görüşme değildir, çalıştırılmamış test "geçti" yazılamaz.
- Mağazaya gönderim, ödeme ve hesap işlemleri gibi dış eylemler için kullanıcı onayı şart.
- Etik tasarım korumaları zorunlu (EB-3.7, GA-4).
- Hukuk matrisi yalnızca hedef bölgeler için geçerli yasaları kapsıyor.
- Zaman-duyarlı bilgiler için yeniden doğrulama ve tarih zorunlu.
- Kitap ve makale kütüphanesi `references/06-library.md` dosyasına eklendi.
