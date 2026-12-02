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
- 39 birim testi eklendi.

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
