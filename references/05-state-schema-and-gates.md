# Referans 05: Durum şeması, artefakt biçimi ve kapı rubrikleri

Bu dosya `scripts/verify_gate.py` ile birebir eşleşir. Rubrik kimlikleri değişirse ikisi birlikte değiştirilir (`tests/test_verify_gate.py` bunu denetler).

## İçindekiler

1. Çalışma dizini
2. state.json şeması
3. Artefakt yazım kuralları
4. Yapılandırılmış bloklar: eb-economics, eb-aso
5. Komut kanıtı biçimi
6. Denetim raporu biçimi
7. Faz rubrikleri (EB-1.1 … EB-8.6)
8. Gate A ve final rubrikleri
9. Çıkış kodları ve durumlar

## 1. Çalışma dizini

```text
<proje-kökü>/.elephants-brain/
├── state.json                 # yalnızca orkestratör ve verify_gate.py yazar
├── artifacts/01-discovery-mvp.md … 08-liveops-scale.md
├── audits/phase-1.md … phase-8.md, gate-a.md, final.md   # denetçi raporları (orkestratör yazar)
└── evidence/phase-5.md, phase-6.md                       # çalıştırılan komutlar ve çıkış kodları
```

## 2. state.json şeması

`verify_gate.py init` oluşturur. Elle düzenlemen gerekirse yalnızca `context` içindeki kapsam dışı alanları (`target_regions`, `children_audience`, `paywall_model`, `tech_stack`, `sdk_inventory`, `assumptions`) güncelle; `context.platforms` ve `context.code_in_scope` kapsam alanıdır ve yalnızca `rescope` ile değişir. faz durumlarını yalnızca `mark` değiştirir. `mark`, fazı kapatırken artefakt ve kanıtın sha256 parmak izini kaydeder. Gate A ve final, kapanmış her fazı (artefakt kontrolleri, o fazın kendi denetim raporu ve parmak izi) yeniden denetler; elle yazılmış bir `VERIFIED_PASS` veya `mark` sonrası değişen bir artefakt kapıdan geçmez. `--platforms` yalnızca `ios` ve/veya `android` alır. `full_v1` modunda Faz 5+ hedefleniyorsa Faz 1–4 de hedefte olmalıdır. Kapsam alanları (`mode`, `target_phases`, `context.platforms`, `context.code_in_scope`) `scope` kaydında ve onun `scope_fingerprint` özetinde saklanır; dosyadaki değerler kayıttan farklıysa her komut farkı gösterip FAIL verir. Kapsam yalnızca `rescope` ile (kullanıcı onayı ve gerekçeyle) değişir: yeni kapsam kayıtlı kapsamdan kurulur, önceki ve sonraki dört alan `scope_history`'ye yazılır, Gate A ve final `PENDING` olur. Elle değiştirilmiş kapsam `rescope` ile onaylanamaz; `rescope --restore` kayıtlı kapsama döner (atılan değerler geçmişe yazılır; `scope` kaydının kendisi değiştirilmişse kayıtlı kapsam `scope_fingerprint`'ten kurtarılır). `rescope --adopt --reason` yalnızca kapsam kaydı hiç olmayan eski dosya içindir. Platform değişince Faz 1, 2 ve 4–8'deki, kod kapsama alınınca kanıt isteyen, `full_v1`'e geçilince Faz 5+ ve engelli Faz 1–4 kapanmış fazları yeniden açılır (`reopened_at`). Değişiklikten etkilenen her faza (kapalı olsun olmasın, kapsam dışında beklese bile) `reopened_at` yazılır; o fazın denetimi bundan, Gate A ve final denetimi son kapsam değişikliğinden (`scope_changed_at`) sonra yazılmış olmalıdır. `init --force` de aynı tabanı koyar: klasördeki eski denetimler sayılmaz, önceki kapsam `scope_history`'ye `reinit` olarak yazılır. Bir faz yeniden `mark` edilince (sonuç ne olursa olsun) geçmiş kapılar `PENDING` olur; `full_v1`'de Faz 5+ ayrıca Faz 1–4'ün `VERIFIED_PASS` olmasını ister.

```json
{
  "schema_version": 2,
  "project_name": "string",
  "mode": "full_v1 | audit_existing | targeted | dual_track",
  "target_phases": [1, 2, 3, 4, 5, 6, 7, 8],
  "current_phase": 1,
  "gate_a_status": "PENDING | PASS | FAIL",
  "final_audit_status": "PENDING | PASS | PARTIAL | FAIL",
  "scope": {"mode": "…", "target_phases": [1, 2], "platforms": ["android", "ios"], "code_in_scope": false},
  "scope_fingerprint": "sha256(scope); yalnızca init/rescope yazar",
  "scope_history": [{"at": "…", "action": "change | restore | adopt", "before": {}, "after": {}, "reason": "…"}],
  "context": {
    "platforms": ["ios", "android"],
    "target_regions": ["TR", "EU"],
    "children_audience": false,
    "code_in_scope": false,
    "paywall_model": "",
    "tech_stack": "",
    "sdk_inventory": [],
    "assumptions": []
  },
  "phases": {
    "1": {
      "status": "PENDING | IN_PROGRESS | FAILED_REMEDIATING | VERIFIED_PASS | BLOCKED_EXTERNAL | BLOCKED_DECISION | BLOCKED_LOOP_LIMIT | NOT_IN_SCOPE",
      "artifact": "artifacts/01-discovery-mvp.md",
      "attempts": 0,
      "open_gaps": [],
      "history": [],
      "fingerprint": "sha256 (artefakt + kanıt), mark yazar; kapılar karşılaştırır",
      "accepted_economics": "yalnızca Faz 2: {signature, result, user_words}; --accept-not-viable yazar, eb-economics değişince geçersiz"
    }
  }
}
```

`context.assumptions` öğeleri: `{"id": "A-3", "text": "...", "status": "ASSUMED | VERIFIED | UNVERIFIED", "source": "url veya gerekçe", "phase": 2}`.

## 3. Artefakt yazım kuralları

- Her rubrik maddesi bir başlıktır ve kimliği köşeli parantez içinde taşır: `## [EB-2.3] Birim ekonomi tablosu`. Alt başlıklar (`###`) serbesttir. Bir bölüm, aynı veya daha üst düzeydeki bir sonraki başlıkta biter (kimliksiz olsa da), yani boş bir bölüm sonraki başlığın metnini sayamaz.
- Her bölümde boşluklar hariç en az 150 karakter gerçek içerik olmalı.
- Aynı paragraf (60+ karakterlik satır) birden fazla bölümde geçemez. Şablon metni her bölüme kopyalamak FAIL olur.
- N/A yalnızca rubrikte "N/A olabilir" denen maddelerde kullanılır. Bölüm `N/A: <en az 60 karakterlik gerekçe>` ile başlar. İşaretin ardından bir ayırıcı (`:`, `—`, `-`, `.`, `,`, `(`), satır sonu, kalın kapanış ya da "çünkü" gelir: `**N/A:**`, `**N/A** …`, `N/A — …`, `N/A (…)`, tek başına `N/A` satırı, `Uygulanamaz çünkü …` N/A sayılır; zorunlu bölümde N/A her biçimde FAIL'dir. "Uygulanamaz düzenlemeler tabloda…" gibi kelimeyle başlayan normal cümle N/A sayılmaz.
- Yasak: TODO, TBD, FIXME, XXX (büyük harfle; "Ver todo" gibi yerelleştirilmiş metin ve "5XX XXX XX XX" gibi giriş maskeleri serbesttir), Lorem ipsum, "sonra yapılacak", "daha sonra eklenecek", `[buraya …]`, `<placeholder>`, kısaltılmış örnek listeler, boş/`-`/`?` tablo hücreleri.
- Her artefaktın sonunda `## Kaynaklar ve varsayımlar` bölümü olur (yalnızca bu adanmış başlık bölümü bitirir; `### Gelir kaynakları` gibi alt başlıklar bölüm içeriğidir): kullanılan kaynaklar (URL + erişim tarihi) ve `ASSUMED`/`VERIFIED`/`UNVERIFIED` etiketli varsayımlar.
- Faz 2, 5, 6, 7 artefaktlarında zaman-duyarlı bilgiler için şu satır zorunludur: `Doğrulama tarihi: YYYY-MM-DD` (etiket kalın yazılabilir). Tarih 180 günden eski olamaz.
- Tablolar GFM biçimindedir; satır başındaki `|` isteğe bağlıdır, satır içi kod (`` `a || b` ``) hücre ayırıcı sayılmaz.

## 4. Yapılandırılmış bloklar

### eb-economics (Faz 2, EB-2.3 bölümünde)

Tüm oranlar 0–1 arası ondalık sayıdır. Abonelik modelinde betik LTV'yi yeniden hesaplar:

```text
net_dönem = PRICE_GROSS / (1 + VAT_RATE) × (1 − STORE_FEE_RATE) × (1 − REFUND_RATE) − VARIABLE_COST_PER_PERIOD
NET_LTV   = net_dönem × EXPECTED_PAID_PERIODS
CAC       = CPI / INSTALL_TO_PAID_CONVERSION
LTV_CAC_RATIO = NET_LTV / CAC        (±%5 tolerans)
```

KDV, mağaza komisyonundan **önce** düşülür. `EXPECTED_PAID_PERIODS` bir ödeme yapan kullanıcının beklenen ödeme dönemi sayısıdır (yıllık planda yıl, aylıkta ay).

````text
```eb-economics
MODEL_TYPE: subscription
BILLING_PERIOD: month
CURRENCY: USD
PRICE_GROSS: 9.99
VAT_RATE: 0.20
STORE_FEE_RATE: 0.15
REFUND_RATE: 0.04
VARIABLE_COST_PER_PERIOD: 0.40
EXPECTED_PAID_PERIODS: 14
CPI: 2.10
INSTALL_TO_PAID_CONVERSION: 0.06
NET_LTV: 89.50
CAC: 35.00
LTV_CAC_RATIO: 2.56
PESSIMISTIC_LTV_CAC_RATIO: 1.30
UNIT_ECONOMICS_VERDICT: NOT_VIABLE
```
````

Kurallar:

- Artefaktta **tam olarak bir** `eb-economics` bloğu olur; senaryolar EB-2.5 tablosuna yazılır. `MODEL_TYPE` zorunludur.
- Sayılar `89.50`, `89,50`, `1.357,90` veya `1,357.90` biçiminde yazılabilir; para birimi simgesi yok sayılır.
- `UNIT_ECONOMICS_VERDICT: VIABLE` yalnızca betiğin **kendi yeniden hesapladığı** LTV/CAC ≥ 3.0 ve `PESSIMISTIC_LTV_CAC_RATIO ≥ 1.0` ise kabul edilir. Beyan edilen değerler yalnızca tutarlılık için ±%5 toleransla karşılaştırılır; tolerans eşiği aşmak için kullanılamaz. Kötümser oran temel orandan yüksek olamaz.
- `NOT_VIABLE` dürüst bir sonuçtur. Betik `BLOCKED_DECISION` (çıkış kodu 2) döndürür ve kullanıcıdan karar istenir. Oranı tutturmak için varsayımları gerekçesiz iyileştirmek yasaktır. Denetçi, varsayım değişikliklerini kaynakla karşılaştırır.
- `MODEL_TYPE` abonelikse (veya blokta herhangi bir abonelik alanı varsa) altı abonelik alanının hepsi sayısal olarak zorunludur; `LTV_METHOD` bunun yerine geçmez. `VARIABLE_COST_PER_PERIOD`, `CPI` ve `CAC` negatif olamaz; `nan`/`inf` sayı sayılmaz.
- `1.200` veya `1,357` gibi tek ayırıcının ardından tam üç rakam gelen sayılar belirsizdir (1200 mü 1,2 mi?) ve reddedilir: binlik ayırıcı kullanma.
- Kullanıcı modeli değiştirirse artefakt güncellenir ve `mark --phase 2 --user-decision "<karar>"` çalıştırılır: karar geçmişe yazılır, deneme sayacı sıfırlanır, faz yine doğrulanır (hâlâ `NOT_VIABLE` ise yeniden `BLOCKED_DECISION`). Kullanıcı `NOT_VIABLE` sonucunu bu rakamlarla bilerek kabul ederse `mark --phase 2 --accept-not-viable "<kullanıcının sözleri>"`: kabul `eb-economics` bloğunun özetine bağlanır, blok değişirse geçersizleşir.
- Abonelik dışı modellerde (reklam, tek seferlik) abonelik girdileri yerine `LTV_METHOD:` satırıyla hesap yöntemini açıkla. Betik bu durumda CAC ve oran aritmetiğini denetler; LTV'nin doğruluğunu denetçi değerlendirir.
- Yalnızca organik edinim planlanıyorsa: `CPI: 0`, `CAC: 0`, `ORGANIC_ONLY_JUSTIFICATION:` ve `PESSIMISTIC_NET_LTV:` zorunludur. `VIABLE` için net LTV ve kötümser net LTV pozitif olmalıdır.

### eb-aso (Faz 7, EB-7.3 bölümünde; her yerel ayar için bir blok)

````text
```eb-aso
LOCALE: tr-TR
IOS_APP_NAME: Birikim: Bütçe ve Alışkanlık
IOS_SUBTITLE: Harcamanı izle, hedefe ulaş
IOS_KEYWORDS: bütçe,tasarruf,harcama,gider,para,finans,kumbara,hedef,fatura,maaş
IOS_PROMOTIONAL_TEXT: Yeni: ortak hedefler ile ailece birikim yapın.
PLAY_TITLE: Birikim: Bütçe ve Tasarruf
PLAY_SHORT_DESCRIPTION: Harcamalarını kategorilere ayır, aylık bütçe kur ve birikim hedefine ulaş.
```
````

Sınırlar (⏱, Faz 7'de yeniden doğrula): IOS_APP_NAME 2–30 karakter, IOS_SUBTITLE ≤30, IOS_KEYWORDS ≤100 **bayt** (UTF-8; ç ğ ı ö ş ü 2 bayt sayılır; virgülden sonra boşluk yok, tekrar yok, boş öğe yok), IOS_PROMOTIONAL_TEXT ≤170, PLAY_TITLE ≤30, PLAY_SHORT_DESCRIPTION ≤80. Zorunlu alanlar `context.platforms` değerine göre belirlenir.

## 5. Komut kanıtı biçimi (`evidence/phase-N.md`)

`context.code_in_scope = true` ise Faz 5 ve 6 için zorunludur:

````text
## 2026-12-03 — Android derleme ve testler
$ ./gradlew lint testDebugUnitTest
(çıktının son 20 satırı)
EXIT_CODE: 0

$ xcodebuild test -scheme App -destination 'platform=iOS Simulator,name=iPhone 17'
(çıktının son 20 satırı)
EXIT_CODE: 0
````

Her `$ komut` satırından sonra, bir sonraki komuttan önce, tam bir `EXIT_CODE: n` satırı gelir (betik bunları sırayla eşleştirir). Sıfırdan farklı kod varsa faz geçemez. Çıktı uydurulamaz: komut gerçekten çalıştırılmalı ve gerçek çıktısı kopyalanmalıdır.

## 6. Denetim raporu biçimi (`audits/*.md`)

Denetçi bu biçimde **döndürür**, orkestratör olduğu gibi dosyaya yazar:

```text
HEDEF: Faz 2 | Gate A | Final
GENEL KARAR: PASS | FAIL | PARTIAL
BETİK SONUCU: PASS | FAIL (verify_gate.py çıktısının özeti)

| Kriter | Durum | Kanıt / Eksik |
| --- | --- | --- |
| EB-2.1 | PASS | 02-economics-pricing.md §EB-2.1: sert ödeme duvarı, gerekçe RevenueCat 2025 kategorisi … |
| EB-2.3 | FAIL | CPI kaynağı yok; dönüşüm %6 kategori medyanının 3 katı, gerekçesiz |

ZORUNLU DÜZELTME LİSTESİ:
1. …
```

Betik şunları ister: `GENEL KARAR: PASS`; her rubrik kimliğinin **kendi satırı** (ilk hücrede yalnızca o kimlik) ve o satırda `PASS`; hiçbir satırda `FAIL` veya `PARTIAL` olmaması; raporun artefakt ve kanıt dosyalarından daha yeni olması. Kalın yazım (`**PASS**`) kabul edilir.

`PARTIAL` yalnızca `mark --phase N --blocked` için kullanılır (`full_v1`'de Faz 1–4 engelli kapatılamaz: insan adımını artefaktta UNVERIFIED/plan olarak yaz ve PASS/FAIL denetimi iste). Denetçi bu durumu `check --phase N --pending-human` ile doğrular. PARTIAL bir denetimle düz `mark` reddedilir ve deneme sayılmaz: yazılım ve belge işi eksiksiz, kalan tek şey insan adımıysa denetçi o maddeleri `PARTIAL` ve `GENEL KARAR: PARTIAL` yazar. Bu durumda betik artefaktın tüm kontrollerden (yalnızca komut kanıtı hariç) geçmesini ve raporda hiç `FAIL` olmamasını şart koşar. `BLOCKED_LOOP_LIMIT`, `BLOCKED_DECISION` ve `VERIFIED_PASS` durumları `--blocked` ile değiştirilemez.

## 7. Faz rubrikleri

"N/A olabilir" denmeyen her madde zorunludur. Denetçi her maddeyi içerik kalitesine göre de değerlendirir.

### Faz 1 — `01-discovery-mvp.md`

- **EB-1.1** Problem, hedef kullanıcı ve yapılacak iş (JTBD): segment, bağlam, mevcut çözüm ve acı noktası.
- **EB-1.2** Fırsat–Çözüm Ağacı (OST): hedef → fırsatlar → çözüm adayları → varsayım deneyleri.
- **EB-1.3** Mom Test görüşme kılavuzu: geçmiş davranışa dayalı, her biri ayrı satırda ve `?` ile biten **en az 8 farklı soru** (yalnızca numarası ya da parantez içi eki değişen sorular tek sayılır). "Kullanır mısın / öder misin / sizce faydalı olur mu / arkadaşlarına önerir misin" gibi varsayımsal sorular yasak. Kibar istekler ("bahseder misiniz?", "açar mısınız?", "gösterir misiniz?", "yardımcı olur musunuz?") serbesttir; betik yalnızca kullanım/ödeme/niyet fiillerini işaretler, gerisini denetçi değerlendirir. "olsa / varsayalım / diyelim ki" önermesiyle kurulan soru fiil ne olursa olsun varsayımsaldır ("Böyle bir uygulama olsa her gün açar mısınız?"). Görüşmeler yapılmadıysa bu bir **plan**dır, sonuç gibi sunulmaz.
- **EB-1.4** Rakip ve mağaza yorumu analizi: en az 3 rakip, 1–3 yıldızlı yorumlardan çıkan tema tablosu ve farklılaşma.
- **EB-1.5** Doğrulama deney planı: 4 günlük sprint (problem → eskiz → karar → prototip testi), başarı/başarısızlık eşikleri.
- **EB-1.6** MVP kapsamı: "Dahil" ve "Kesinlikle hariç" tablosu, her satırda gerekçe.
- **EB-1.7** Varsayımlar, riskler ve kanıt durumu (`ASSUMED` / `VERIFIED` / `UNVERIFIED`).

### Faz 2 — `02-economics-pricing.md` ⏱

- **EB-2.1** Gelir modeli ve ödeme duvarı kararı (sert / freemium / hibrit / reklam), kategori kıyaslamasıyla gerekçeli.
- **EB-2.2** Fiyatlandırma, dönemler (haftalık/aylık/yıllık) ve deneme süresi stratejisi; bölgesel fiyat.
- **EB-2.3** Birim ekonomi tablosu ve `eb-economics` bloğu.
- **EB-2.4** Mağaza komisyonu ve ödeme rotası: bölgelere göre güncel oranlar (tarihli kaynakla), küçük işletme programı, alternatif ödeme/web bağlantısı maliyet karşılaştırması.
- **EB-2.5** Duyarlılık analizi: kötümser / baz / iyimser senaryo tablosu.
- **EB-2.6** Nakit pisti (18–24 ay hedefi) ve geri ödeme süresi (payback).
- **EB-2.7** Fiyat testi planı: D30 gelir/yükleme ve kohort bazlı değerlendirme, örneklem ve durdurma kuralı.

### Faz 3 — `03-mechanics-retention.md`

- **EB-3.1** Çekirdek döngü (eylem → geri bildirim → ilerleme → tekrar).
- **EB-3.2** Alışkanlık döngüsü: tetikleyici (dış → iç) → eylem → değişken ödül → yatırım.
- **EB-3.3** Sürtünme analizi: Fogg (B = M × A × P) adım adım sürtünme ve istem (prompt) tablosu.
- **EB-3.4** İlk oturum değer anı ("aha") ve ölçülebilir aktivasyon metriği.
- **EB-3.5** Tutunma hedefleri (D1/D7/D30, kategori kıyaslamasıyla) ve ölçüm/olay planı.
- **EB-3.6** Motivasyon (SDT: özerklik, yeterlik, ilişkili olma) ve oyunlaştırma. *N/A olabilir* (ör. kurumsal araç), gerekçeyle.
- **EB-3.7** Etik korumalar: koruma (guardrail) metrikleri, kayıp emniyet supabı, karanlık desen taraması, çocuk/sağlık bağlamı kısıtları.

### Faz 4 — `04-design-a11y-content.md`

- **EB-4.1** Bilgi mimarisi, ekran haritası ve ana kullanıcı akışları.
- **EB-4.2** Ekran durumları matrisi: her çekirdek ekran için Yükleniyor, Boş, Hata, Çevrimdışı.
- **EB-4.3** Tasarım sistemi (token'lar: renk, tipografi, boşluk, köşe, hareket) ve hedef platform dilleri.
- **EB-4.4** Erişilebilirlik: WCAG 2.2 AA eşlemesi (dokunma hedefi, odak, sürükleme alternatifi, erişilebilir kimlik doğrulama, gereksiz giriş, tutarlı yardım) ve platform ayar test listesi.
- **EB-4.5** Onboarding ve izin talepleri: atlanabilirlik, bağlamsal ipucu, izin gerekçe ekranları.
- **EB-4.6** UX yazımı: ses tonu, fiille başlayan eylem metinleri, hata mesajı kalıpları.
- **EB-4.7** i18n/l10n: metin dışsallaştırma, ICU çoğul, RTL, pseudo-localization testi. *N/A olabilir*, ama tek dil olsa da dışsallaştırma kararı gerekçelendirilir.

### Gate A — kodlama öncesi (`audits/gate-a.md`)

- **GA-1** Faz 1–4 `VERIFIED_PASS` ve artefaktlar birbirini referanslıyor.
- **GA-2** Ödeme duvarı/deneme (EB-2.1, EB-2.2) ↔ ilk değer anı (EB-3.4) ↔ onboarding (EB-4.5) çelişmiyor.
- **GA-3** MVP kapsamı (EB-1.6) ↔ ekran haritası (EB-4.1) uyumlu; kapsam dışı özellik tasarlanmamış.
- **GA-4** Etik: mekanikler, ödeme duvarı ve onboarding karanlık desen içermiyor (EB-3.7).

### Faz 5 — `05-architecture-security-legal.md` ⏱

- **EB-5.1** Teknoloji yığını karar matrisi (native / Flutter / React Native / KMP): ekip, performans, ekosistem, bakım maliyeti kriterleri ve net seçim.
- **EB-5.2** İstemci mimarisi: katmanlar (UI → Domain → Data), durum yönetimi (MVVM/MVI/UDF), klasör yapısı.
- **EB-5.3** Veri ve çevrimdışı senkronizasyon: SSOT, outbox, idempotent API, sunucu imleci, istemci UUID, çakışma politikası. *N/A olabilir* (tamamen çevrimiçi veya yerel uygulama).
- **EB-5.4** Backend/API sözleşmesi ve sunucu taraflı yetkilendirme (premium/abonelik durumu sunucuda doğrulanır). *N/A olabilir* (backend yok).
- **EB-5.5** Güvenlik planı: OWASP MASVS risk profili (L1/L2/R/P) ve her kontrol grubunun kabul kriteri.
- **EB-5.6** Gizlilik ve hukuki uyum matrisi: `context.target_regions` için geçerli yasalar (TR → KVKK, EU → GDPR; DSA ve EAA kapsamdaysa, kapsam dışıysa gerekçesiyle; US → eyalet yasaları; çocuk kitlesi → COPPA vb.).
- **EB-5.7** SDK envanteri ve veri akışı: her SDK için toplanan veri, amaç, paylaşım, izin.
- **EB-5.8** CI/CD, imzalama (sırlar yalnızca CI kasasında) ve dal stratejisi.
- **EB-5.9** Uygulama kanıtı: build/lint/test sonuçları ve `evidence/phase-5.md`. *N/A olabilir* (kod kapsam dışı).

### Faz 6 — `06-qa-vitals-store-audit.md` ⏱

- **EB-6.1** Test stratejisi (birim → entegrasyon → UI/E2E → gerçek cihaz) ve somut senaryolar (ödeme, izin reddi, çevrimdışı, geri yükleme).
- **EB-6.2** Performans, kararlılık ve boyut bütçeleri (çökme/ANR, başlangıç süreleri, uygulama boyutu).
- **EB-6.3** Platform/SDK uyum matrisi: hedef API, SDK/Xcode sürümü, faturalama kütüphanesi, gizlilik manifesti; tarihli kaynakla.
- **EB-6.4** Mağaza ön denetimi: `references/04` listesindeki **en az 30 madde**, tabloda `| PASS |`, `| FAIL |`, `| PLANNED |` veya `| N/A |` durum sütunuyla (başlığında `Durum`/`Status` geçen sütun, yoksa `Sonuç`/`Result`; başlık yoksa yalnızca durum değerinden ibaret ilk hücre). Durum açıklama tablosu (lejant) madde sayılmaz; lejant biçiminden tanınır: `Anlamı`/`Açıklama` sütunu, 3–5 satır, ilk sütunda rakamsız en fazla 3 karakterlik kod (`P`, `F`, `✅`) ve her satırda yalın, birbirinden farklı bir durum değeri. Madde kimlikli (`C01`) veya açıklamalı durumlu (`FAIL (v7.1.1)`) tablo her zaman denetlenir. Yalnızca durum hücresi okunur; madde ve kanıt metnindeki "1320×2868", "eşiğin altında kaldı" veya "fail-safe" sonucu etkilemez. Tek bir `FAIL` bile fazı durdurur ve hata mesajı o maddelerin kimliklerini verir.
- **EB-6.5** Gizlilik etiketi / Data Safety eşlemesi: EB-5.7 SDK envanteriyle satır satır.
- **EB-6.6** Test sonuçları kanıtı ve `evidence/phase-6.md`. *N/A olabilir* (kod kapsam dışı).

### Faz 7 — `07-release-beta-aso.md` ⏱

- **EB-7.1** Beta planı: TestFlight dahili/harici, Google Play kapalı test koşulları ve takvim.
- **EB-7.2** Yayın stratejisi: kademeli dağıtım, durdurma eşikleri, düzeltme/geri dönüş planı.
- **EB-7.3** ASO meta verisi ve `eb-aso` blokları.
- **EB-7.4** Mağaza görselleri: ekran görüntüsü başlıkları, boyutlar, önizleme videosu, özel ürün sayfaları/mağaza deneyleri.
- **EB-7.5** Lansman takvimi (T−4 hafta → yayın sonrası 8. hafta) ve iletişim.
- **EB-7.6** Gönderim kontrol listesi ve yalnızca insanın yapabileceği adımlar (hesaplar, imzalar, gönderim düğmesi).

### Faz 8 — `08-liveops-scale.md`

- **EB-8.1** Gözlemlenebilirlik: çökme/performans izleme, alarm eşikleri, olay müdahale akışı.
- **EB-8.2** Sürüm yaşam döngüsü: eski sürümlerin uzun kuyruğu, geriye uyumlu API, istemci DB göçü, uzaktan zorunlu güncelleme.
- **EB-8.3** LiveOps takvimi: etkinlikler (In-App Events / Promotional Content), duyuru → katılım → ödül iletişimi, yorgunluk sınırları.
- **EB-8.4** Deney backlog'u: hipotez, tek değişken, metrik, örneklem, karar kuralı.
- **EB-8.5** Keşfe geri besleme: canlı veri ve yorumların Faz 1'e dönüş ritmi (çift hatlı çeviklik).
- **EB-8.6** Platform dışı iletişim kanalı (e-posta/web) ve iş sürekliliği.

### Final — çapraz denetim (`audits/final.md`)

- **FC-1** Ekonomi ↔ tasarım ↔ mağaza kuralları uyumlu (deneme/ödeme duvarı, onboarding, abonelik yönergeleri, geri yükleme).
- **FC-2** SDK envanteri (EB-5.7) ↔ hukuk matrisi (EB-5.6) ↔ App Privacy / Data Safety (EB-6.5) birebir eşleşiyor.
- **FC-3** Mekanik ve animasyonlar ↔ erişilebilirlik (Hareketi Azalt vb.) ↔ performans bütçeleri uyumlu.
- **FC-4** Kod kapsamdaysa build/lint/test kanıtları gerçek ve geçer; değilse açıkça kapsam dışı yazılmış.
- **FC-5** Zaman-duyarlı bilgiler tarihli resmi kaynaklarla doğrulanmış; kalan insan adımları net ve sıralı.

## 9. Çıkış kodları ve durumlar

| Kod | Anlam | Orkestratör ne yapar |
| --- | --- | --- |
| 0 | PASS | Sonraki adıma geçer |
| 1 | FAIL | Eksik listesini uzman ajana verir, döngüye döner |
| 2 | BLOCKED / PARTIAL | `BLOCKED_DECISION` → kullanıcıya seçenek sunar; `BLOCKED_LOOP_LIMIT` → kök neden raporu; kullanıcının kararından sonra `mark --user-decision` (model değişti) veya Faz 2'de `mark --accept-not-viable` (NOT_VIABLE bu rakamlarla kabul edildi); `BLOCKED_EXTERNAL`/PARTIAL → insan adımlarını raporlar |

Komutlar:

```bash
python3 "<SKILL_DIR>/scripts/verify_gate.py" --dir "<WORK_DIR>" init --project X --mode full_v1 --phases 1-8 --platforms ios,android --regions TR,EU [--children] [--code]
python3 "<SKILL_DIR>/scripts/verify_gate.py" --dir "<WORK_DIR>" check --phase N [--with-audit]
python3 "<SKILL_DIR>/scripts/verify_gate.py" --dir "<WORK_DIR>" check --gate a|final [--with-audit]
python3 "<SKILL_DIR>/scripts/verify_gate.py" --dir "<WORK_DIR>" mark --phase N            # VERIFIED_PASS yazabilen tek komut
python3 "<SKILL_DIR>/scripts/verify_gate.py" --dir "<WORK_DIR>" mark --phase N --blocked "insanın yapacağı adım"
python3 "<SKILL_DIR>/scripts/verify_gate.py" --dir "<WORK_DIR>" mark --phase N --user-decision "kullanıcının kararı"
python3 "<SKILL_DIR>/scripts/verify_gate.py" --dir "<WORK_DIR>" mark --phase 2 --accept-not-viable "kullanıcının kendi sözleri"
python3 "<SKILL_DIR>/scripts/verify_gate.py" --dir "<WORK_DIR>" check --phase N --pending-human [--with-audit]
python3 "<SKILL_DIR>/scripts/verify_gate.py" --dir "<WORK_DIR>" rescope [--phases 1-6] [--code|--no-code] [--platforms ios,android] [--mode targeted] --reason "kullanıcı onayı ve gerekçe"
python3 "<SKILL_DIR>/scripts/verify_gate.py" --dir "<WORK_DIR>" rescope --restore     # elle değiştirilmiş kapsamı geri al
python3 "<SKILL_DIR>/scripts/verify_gate.py" --dir "<WORK_DIR>" mark --gate a|final
python3 "<SKILL_DIR>/scripts/verify_gate.py" --dir "<WORK_DIR>" status
```
