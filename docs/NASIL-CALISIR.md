# elephants-brain nasıl çalışır? Örnekli rehber

Bu rehber skill'in bir uygulama fikrini nasıl ele aldığını, her aşamada ne ürettiğini ve kendi işini neden "geçti" diye işaretleyemediğini örneklerle anlatır. Örnek proje: Türkiye ve AB için hayalî bir kişisel bütçe uygulaması olan **"Birikim"**.

> **Bu sayfadaki komut çıktıları gerçektir.** `scripts/verify_gate.py` 2026-12-03'te bu depodaki sürümle çalıştırıldı ve çıktılar değiştirilmeden kopyalandı. Kontrol edilen artefaktlar ise test paketindeki örnek metinlerle üretildi; gerçek bir projede bu dosyaları uzman alt ajanlar yazar. Yer kazanmak için yalnızca bazı satırlar `…` ile kısaltıldı.

## İçindekiler

1. [Tek cümlede](#tek-cümlede)
2. [Kim kullanmalı, kim kullanmamalı](#kim-kullanmalı-kim-kullanmamalı)
3. [Büyük resim: 8 faz ve 2 kapı](#büyük-resim-8-faz-ve-2-kapı)
4. [Bir fazın içi: kapalı doğrulama döngüsü](#bir-fazın-içi-kapalı-doğrulama-döngüsü)
5. [Faz durumları](#faz-durumları)
6. [Örnek oturum: "Birikim" uygulaması](#örnek-oturum-birikim-uygulaması)
7. [Her fazda ne üretilir?](#her-fazda-ne-üretilir)
8. [Çalışma modları](#çalışma-modları)
9. [Klasör yapısı](#klasör-yapısı)
10. [Sık sorulanlar](#sık-sorulanlar)

## Tek cümlede

Bir mobil uygulamayı fikirden mağazaya ve canlı operasyona kadar uzman alt ajanlarla yürütür; her aşamayı, işi üreten ajandan bağımsız bir **betik** ve salt okunur bir **denetçi** onaylamadan kapatmaz.

Sıradan bir "uygulama planı yaz" isteğinde yapay zekâ genellikle güzel görünen ama denetlenmemiş bir belge üretir: tutmayan birim ekonomisi, varsayımsal anket soruları, mağaza kurallarına uymayan ödeme duvarı… elephants-brain bu hataları **aşama kapanmadan önce** yakalamak için tasarlandı.

## Kim kullanmalı, kim kullanmamalı

| Kullan | Kullanma |
| --- | --- |
| Yeni bir iOS/Android uygulamasını fikirden yayına uçtan uca planlamak ve yürütmek | Tek bir hata düzeltmesi |
| Mevcut bir uygulamayı yayına hazırlık için aşama aşama denetlemek (`audit_existing`) | Küçük bir arayüz değişikliği |
| Belirli aşamaları tam kapsamlı üretmek, ör. "yalnızca ekonomi ve mağaza uyumu" (`targeted`) | Tek soruluk mobil sorular ("SwiftUI'de liste nasıl yapılır?") |
| Yayındaki uygulamada keşif ve teslimatı paralel yürütmek (`dual_track`) | Mobil olmayan projeler |

Flutter, React Native, KMP ve yerel (Swift/Kotlin) projelerle çalışır.

## Büyük resim: 8 faz ve 2 kapı

```mermaid
flowchart TB
    subgraph K["Kodlama öncesi"]
        direction LR
        F1["Faz 1<br/>Keşif ve MVP"] --> F2["Faz 2 ⏱<br/>Ekonomi ve fiyat"] --> F3["Faz 3<br/>Mekanik ve tutunma"] --> F4["Faz 4<br/>Tasarım, erişilebilirlik"]
    end
    GA{{"Gate A — tutarlılık kapısı"}}
    subgraph T["Teslimat"]
        direction LR
        F5["Faz 5 ⏱<br/>Mimari, güvenlik, hukuk"] --> F6["Faz 6 ⏱<br/>QA ve mağaza ön denetimi"] --> F7["Faz 7 ⏱<br/>Beta, yayın, ASO"] --> F8["Faz 8<br/>LiveOps"]
    end
    FC{{"Final — çapraz denetim"}}
    K --> GA --> T --> FC
```

- **⏱** işaretli fazlarda mağaza ücretleri, SDK son tarihleri ve yasal tarihler çalışma anında resmi kaynaktan yeniden doğrulanır. Artefakta `Doğrulama tarihi:` yazılmazsa veya tarih 180 günden eskiyse faz geçmez.
- **Gate A**, kod yazılmadan önce Faz 1–4'ün birbiriyle tutarlı olduğunu denetler. Ör. ödeme duvarı, kullanıcının ilk değeri gördüğü andan önce mi çıkıyor? MVP kapsamındaki her özelliğin bir ekranı var mı?
- **Final**, fazlar arası tutarlılığı denetler. Ör. kodda kullanılan her SDK, App Privacy / Data Safety beyanında var mı?
- Yayından sonra (Faz 8) canlı veri yeniden Faz 1 keşfine beslenir; `dual_track` modunda iki hat paralel yürür.

## Bir fazın içi: kapalı doğrulama döngüsü

Her faz aynı döngüden geçer. Önemli nokta, işi **üreten ajanın onu onaylayamamasıdır.**

```mermaid
sequenceDiagram
    autonumber
    participant O as Orkestratör (Claude)
    participant U as Uzman alt ajan
    participant B as verify_gate.py
    participant D as Bağımsız denetçi (salt okunur)
    O->>U: Faz N görevi + rubrik + referans dosyası
    U-->>O: artifacts/0N-….md (kod kapsamdaysa + evidence/phase-N.md)
    O->>B: check --phase N
    alt Betik FAIL
        B-->>O: Eksik listesi
        O->>U: Eksikleri düzelt
    else Betik PASS
        O->>D: Artefaktı rubriğe göre denetle
        D-->>O: Rapor (her madde ayrı satırda PASS/FAIL)
        O->>B: mark --phase N
        alt Denetim PASS ve rapor artefakttan yeni
            B-->>O: VERIFIED_PASS + sha256 parmak izi
        else Denetim FAIL
            B-->>O: FAILED_REMEDIATING (deneme +1)
            O->>U: Denetçinin düzeltme listesi
        end
    end
```

Betiğin ve denetçinin görevleri ayrıdır:

| | `verify_gate.py` (betik) | `eb-independent-auditor` (denetçi) |
| --- | --- | --- |
| Neye bakar | Yapı ve tutarlılık: bölümler var mı, yer tutucu var mı, LTV/CAC doğru hesaplanmış mı, ASO karakter sınırları, tarihler, komut kanıtı | Kalite: içerik projeye özgü mü, kanıtlar gerçekten iddiayı destekliyor mu, mantık tutarlı mı |
| Kandırılabilir mi | Kurallara göre çalışır; kuralların kapsamadığını görmez | Yazma aracı yoktur; dosyaları değiştiremez, yalnızca okur |
| Sonuç | Çıkış kodu: 0 PASS, 1 FAIL, 2 BLOCKED/PARTIAL | Rapor: her rubrik maddesi için ayrı PASS/FAIL satırı ve `GENEL KARAR` |

Bir fazı `VERIFIED_PASS` yapabilen **tek yol** `mark` komutudur. `mark` ancak artefakt betik kontrollerinden geçtiyse ve artefakttan **daha yeni** bir PASS denetim raporu varsa çalışır.

## Faz durumları

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> FAILED_REMEDIATING: mark FAIL
    PENDING --> VERIFIED_PASS: mark PASS
    FAILED_REMEDIATING --> VERIFIED_PASS: düzeltme + yeni PASS denetimi
    FAILED_REMEDIATING --> BLOCKED_LOOP_LIMIT: 5 başarısız deneme
    BLOCKED_LOOP_LIMIT --> VERIFIED_PASS: kullanıcı kararı + düzeltme (--user-decision)
    PENDING --> BLOCKED_DECISION: dürüst NOT_VIABLE ekonomi
    BLOCKED_DECISION --> VERIFIED_PASS: model değişti (--user-decision) veya kabul (--accept-not-viable)
    PENDING --> BLOCKED_EXTERNAL: yalnızca insan adımı kaldı (--blocked)
    VERIFIED_PASS --> PENDING: kapsam değişikliği (rescope) fazı yeniden açar
```

| Durum | Anlamı | Ne yapılır |
| --- | --- | --- |
| `PENDING` | Henüz kapanmadı | Döngüye gir |
| `FAILED_REMEDIATING` | Betik veya denetçi eksik buldu | Eksik listesi uzmana gider, düzeltilir |
| `VERIFIED_PASS` | Betik + denetçi onayladı, parmak izi kaydedildi | Sıradaki faz |
| `BLOCKED_DECISION` | Rakamlar dürüstçe tutmuyor (`NOT_VIABLE`) | Kullanıcıya 2–3 somut seçenek sunulur |
| `BLOCKED_LOOP_LIMIT` | 5 başarısız deneme | Döngü durur, kök neden raporu çıkar |
| `BLOCKED_EXTERNAL` | Yalnızca insanın yapabileceği adım kaldı (mağaza gönderimi, hukuk onayı…) | İnsan adımı açıkça listelenir |
| `NOT_IN_SCOPE` | Bu fazlar istenmedi | — |

## Örnek oturum: "Birikim" uygulaması

### 1. İstek

```text
/elephants-brain Türkiye ve AB için yapay zekâ destekli kişisel bütçe uygulaması. iOS ve Android. Faz 1'den 8'e kadar yürüt.
```

Skill bağlamı toplar: platformlar, bölgeler, çocuk kitlesi olasılığı, kodun kapsamda olup olmadığı. Kullanıcının söylemediği ama yüksek risk taşımayan noktaları `ASSUMED` olarak kaydeder; yalnızca hukuki veya maliyetli belirsizlikleri sorar. Sonra durumu başlatır:

```text
$ verify_gate.py init --project Birikim --mode full_v1 --phases 1-8 --platforms ios,android --regions TR,EU
PASS: .elephants-brain/state.json oluşturuldu (mod=full_v1, fazlar=[1, 2, 3, 4, 5, 6, 7, 8]).
[çıkış kodu 0]

$ verify_gate.py status
Proje: Birikim | mod: full_v1 | Gate A: PENDING | Final: PENDING
  Faz 1 (Keşif ve MVP): PENDING | deneme 0
  Faz 2 (Ekonomi ve fiyatlandırma): PENDING | deneme 0
  …
  Faz 8 (LiveOps ve ölçekleme): PENDING | deneme 0
Sıradaki: Faz 1
```

"Fil unutmaz": oturum kapansa bile `/elephants-brain devam` aynı `state.json`'dan kaldığı yerden sürer.

### 2. Faz 1: ilk taslak geri döner

Keşif ajanı ilk taslağı yazdı. Bu taslakta üç tipik hata var: unutulmuş bir `TODO`, boş bir tablo hücresi ve Mom Test kuralını çiğneyen bir soru. Mom Test, kullanıcıya "ileride ne yapardınız" diye değil, geçmişte gerçekten ne yaptığını sorma ilkesidir.

```text
$ verify_gate.py check --phase 1
FAIL: faz 1
  - Yasaklı yer tutucu: TODO
  - Boş tablo hücresi (satır 40)
  - [EB-1.3] Varsayımsal/gelecek sorusu yasak (Mom Test): 8. Böyle bir uygulama olsa her ay para verir misiniz?
[çıkış kodu 1]
```

"Para verir misiniz?" sorusuna insanlar nazikçe "evet" der ama sonra ödemez. Betik bu soruyu işaretler ve ajandan geçmiş davranışa dayalı bir soru ister, ör. "Geçen ay bütçe takibi için hangi araca para ödediniz?". Düzeltilmiş taslak betikten geçer:

```text
$ verify_gate.py check --phase 1
PASS: faz 1
[çıkış kodu 0]
```

### 3. Betikten geçmek yetmez: denetçi şart

Betik geçti diye faz kapanmaz. Denetim raporu olmadan `mark` reddedilir:

```text
$ verify_gate.py mark --phase 1
FAIL: faz 1 → FAILED_REMEDIATING
  - Bağımsız denetim raporu yok: .elephants-brain/audits/phase-1.md (orkestratör denetçi çıktısını buraya yazmalı)
[çıkış kodu 1]
```

Denetçi rakip analizini (EB-1.4) yüzeysel buldu ve FAIL verdi:

```text
$ verify_gate.py mark --phase 1
FAIL: faz 1 → FAILED_REMEDIATING
  - phase-1.md: 'GENEL KARAR: PASS' yok
  - phase-1.md: tabloda FAIL/PARTIAL kriter var
  - phase-1.md: EB-1.1 için kendi satırında PASS yok (her kriter ayrı satırda)
  …
  - phase-1.md: EB-1.7 için kendi satırında PASS yok (her kriter ayrı satırda)
[çıkış kodu 1]
```

Rakip analizi düzeltildi, denetçi yeniden okudu ve PASS verdi. Denetim raporu artefakttan sonra yazıldığı için faz kapandı:

```text
$ verify_gate.py mark --phase 1
PASS: faz 1 VERIFIED_PASS (deneme 3)
[çıkış kodu 0]
```

`mark` artık artefaktın sha256 parmak izini kaydetti. Faz 1 belgesi sonradan sessizce değiştirilirse Gate A bunu yakalar ve fazın yeniden denetlenmesini ister.

### 4. Faz 2: rakamlar zorlanamaz

Ekonomi ajanı `eb-economics` bloğunu doldurdu ve sonucu `VIABLE` (uygulanabilir) yazdı:

```text
MODEL_TYPE: subscription          PRICE_GROSS: 9.99 (aylık, KDV dahil)
VAT_RATE: 0.2                     STORE_FEE_RATE: 0.15 (küçük işletme programı)
REFUND_RATE: 0.04                 VARIABLE_COST_PER_PERIOD: 0.4 (yapay zekâ çağrıları)
EXPECTED_PAID_PERIODS: 14         CPI: 1.80 (kurulum başı maliyet)
INSTALL_TO_PAID_CONVERSION: 0.02  PESSIMISTIC_LTV_CAC_RATIO: 0.60
UNIT_ECONOMICS_VERDICT: VIABLE
```

Betik LTV'yi ve CAC'ı **kendisi** yeniden hesaplar:

```text
net dönem gelir = 9.99 / 1.20 × (1 − 0.15) × (1 − 0.04) − 0.40 ≈ 6.39 USD
NET_LTV         = 6.39 × 14 ≈ 89.5 USD
CAC             = 1.80 / 0.02 = 90 USD
LTV / CAC       ≈ 0.99   (VIABLE için en az 3.0 gerekir)
```

```text
$ verify_gate.py check --phase 2
FAIL: faz 2
  - [EB-2.3] VIABLE denmiş ama yeniden hesaplanan LTV/CAC 0.99 < 3.0. Rakamları zorlamak yasak: modeli gerçekten değiştir ya da NOT_VIABLE yaz.
  - [EB-2.3] Kötümser senaryo LTV/CAC 0.60 < 1.0: risk VIABLE ile uyumsuz.
[çıkış kodu 1]
```

Ajan dönüşüm oranını kaynaksız olarak %2'den %6'ya çıkarıp oranı "tutturamaz". Betik bunu yakalamasa bile varsayım değişikliklerini kaynakla karşılaştıran denetçi yakalar. Doğru davranış sonucu dürüstçe `NOT_VIABLE` yazmaktır. Bu durumda betik faz için FAIL değil, **kullanıcı kararı** ister:

```text
$ verify_gate.py check --phase 2
BLOCKED: faz 2
  - [EB-2.3] UNIT_ECONOMICS_VERDICT: NOT_VIABLE (LTV/CAC 0.99). Kullanıcı kararı gerekli.
[çıkış kodu 2]
```

Skill kullanıcıya somut seçenekler sunar, ör.:

1. Yıllık plan ve 7 günlük deneme ekle (beklenen ödeme dönemini artırır).
2. Ücretli edinme yerine organik/ortaklık kanalı (CAC'ı düşürür).
3. Yapay zekâ özelliklerini üst pakete taşı (değişken maliyeti düşürür).
4. Projeyi bu haliyle durdur.

Kullanıcı modeli değiştirirse artefakt güncellenir ve faz yeniden doğrulanır (`--user-decision`). Kullanıcı riski bu rakamlarla bilerek kabul ederse `--accept-not-viable "<kullanıcının sözleri>"` ile kapanır. Bu kabul o anki rakamlara bağlıdır: rakamlar değişirse geçersizleşir. **Skill bu kararı asla kendi vermez.**

### 5. Sıra atlanamaz, ASO sınırları ölçülür

Faz 2–4 kapanmadan Faz 7'ye geçilmeye çalışıldı. Mağaza anahtar kelimeleri de hatalı yazılmıştı:

```text
$ verify_gate.py check --phase 7
FAIL: faz 7
  - full_v1 modunda Gate A PASS olmadan Faz 7 başlatılamaz (Faz 2, 3, 4 VERIFIED_PASS değil)
  - [EB-7.3] eb-aso tr-TR: IOS_KEYWORDS virgülden sonra boşluk içeriyor
  - [EB-7.3] eb-aso tr-TR: IOS_KEYWORDS tekrar eden kelime içeriyor
[çıkış kodu 1]
```

App Store'un 100 karakterlik anahtar kelime alanı aslında **bayt** sınırıdır. Türkçe karakterler (ç ğ ı ö ş ü) 2 bayt sayılır, virgülden sonraki boşluk ve tekrar eden kelime de yer harcar. Betik bunları ölçer.

### 6. Her an nerede olduğunu görmek

```text
$ verify_gate.py status
Proje: Birikim | mod: full_v1 | Gate A: PENDING | Final: PENDING
  Faz 1 (Keşif ve MVP): VERIFIED_PASS | deneme 3
  Faz 2 (Ekonomi ve fiyatlandırma): PENDING | deneme 0
  …
Sıradaki: Faz 2
```

### 7. Teslim

Tüm fazlar ve Final kapandığında skill şunları raporlar:

- Genel durum: COMPLETED veya PARTIALLY COMPLETED (yalnızca insan adımları kaldıysa).
- Fazlara göre ana kararlar: MVP kapsamı, fiyat ve ödeme duvarı, LTV/CAC ve varsayımları, teknoloji yığını, güvenlik profili, yayın planı.
- Üretilen dosyalar: artefaktlar, denetim raporları, komut kanıtları, kod.
- `ASSUMED`/`UNVERIFIED` olarak kalan varsayımlar ve nasıl doğrulanacakları. Ör. "Mom Test görüşmeleri bir **plan**dır; gerçek 8 görüşme yapılmadan sonuç gibi okunmamalı."
- İnsanın yapması gereken adımlar. Ör. "App Store Connect'te gönder düğmesine siz basacaksınız; skill gönderim yapmaz."

## Her fazda ne üretilir?

Her artefakt, rubrik kimlikli bölümlerden oluşan bir Markdown dosyasıdır (ör. `## [EB-2.3] Birim ekonomi tablosu`). Aşağıdaki örnek içerikler "Birikim" senaryosu için **açıklayıcı** örneklerdir.

| Faz | Rubrik bölümleri | "Birikim" için örnek içerik | Betiğin özellikle baktığı |
| --- | --- | --- | --- |
| **1 Keşif ve MVP** | Problem/JTBD, Fırsat–Çözüm Ağacı, Mom Test kılavuzu, rakip ve mağaza yorumu analizi, deney planı, MVP kapsamı (Dahil / Kesinlikle Hariç), varsayımlar | "Ay sonunu getiremeyen 25–40 yaş çalışan" için JTBD; rakip uygulamaların 1–2 yıldızlı yorumlarından çıkan şikâyetler; "ortak bütçe v1'de **hariç**" | En az 8 farklı, geçmiş davranışa dayalı Mom Test sorusu; varsayımsal soru yok |
| **2 Ekonomi ⏱** | Gelir modeli, fiyat ve deneme, birim ekonomi, mağaza komisyonu ve ödeme rotası, duyarlılık, nakit pisti, fiyat testi planı | Aylık/yıllık fiyat, KDV'den sonra komisyon, AB'de alternatif ödeme rotası, iyimser/temel/kötümser senaryolar | LTV/CAC yeniden hesabı; VIABLE eşiği; kötümser senaryo; doğrulama tarihi |
| **3 Mekanik ve tutunma** | Çekirdek döngü, alışkanlık döngüsü, sürtünme analizi (Fogg), ilk değer anı, tutunma hedefleri, motivasyon, etik korumalar | "İlk oturumda 3 harcama girip bu ayın tahminini görmek" ilk değer anı; bildirim sıklığı tavanı | Bölümler dolu ve projeye özgü, kopya paragraf yok |
| **4 Tasarım ve erişilebilirlik** | Ekran haritası, durum matrisi (boş/yükleniyor/hata), tasarım sistemi, WCAG 2.2 AA eşlemesi, onboarding ve izinler, mikro metin, i18n | Bildirim izni ilk açılışta değil, ilk hedef kurulunca istenir; TR/EN para ve tarih biçimleri | Boş tablo hücresi yok, izin talepleri gerekçeli |
| **Gate A** | GA-1…GA-4 | Ödeme duvarı ilk değer anından sonra mı? Her MVP özelliğinin ekranı var mı? | Faz 1–4'ün hepsi `VERIFIED_PASS` ve parmak izleri değişmemiş |
| **5 Mimari, güvenlik, hukuk ⏱** | Teknoloji karar matrisi, istemci mimarisi, çevrimdışı senkronizasyon, API ve yetkilendirme, OWASP MASVS planı, KVKK/GDPR/COPPA matrisi, SDK envanteri, CI/CD, uygulama kanıtı | Banka verisi yok, el ile giriş; analitik SDK'larının veri akışı; KVKK açık rıza metni | Kod kapsamdaysa her `$ komut` için gerçek `EXIT_CODE` |
| **6 QA ve mağaza ön denetimi ⏱** | Test stratejisi, performans bütçeleri, platform/SDK uyumu, **en az 30 maddelik mağaza ön denetimi**, gizlilik etiketi eşlemesi, test kanıtı | "Abonelik koşulları satın alma ekranında görünür: PASS" | 30'dan az madde veya tek bir FAIL fazı durdurur |
| **7 Beta, yayın, ASO ⏱** | Beta planı, kademeli dağıtım, ASO meta verisi, görsel planı, lansman takvimi, insan adımları | `IOS_SUBTITLE: Harcamanı izle, hedefe ulaş`; %10 → %50 → %100 kademeli yayın | Karakter ve bayt sınırları, tekrar eden kelime |
| **8 LiveOps** | Gözlemlenebilirlik ve olay müdahalesi, zorunlu güncelleme, LiveOps takvimi, deney backlog'u, keşfe geri besleme, iş sürekliliği | Çökme oranı eşiği aşılırsa yayını durdurma; "ocak tasarruf meydan okuması" | Bölümler dolu, kaynaklar tarihli |
| **Final** | FC-1…FC-5 | Kodda Firebase Analytics varsa Data Safety beyanında da var mı? | Bütün kapanmış fazlar yeniden denetlenir |

## Çalışma modları

| Mod | Ne zaman | Örnek istek |
| --- | --- | --- |
| `full_v1` | Sıfırdan yeni uygulama | `/elephants-brain Türkiye ve AB için bütçe uygulaması, iOS ve Android, Faz 1–8` |
| `audit_existing` | Var olan kod tabanını yayına hazırlamak | `/elephants-brain Mevcut Flutter projemizi Faz 5–7 için denetle, eksikleri kodda düzelt ve doğrula.` |
| `targeted` | Yalnızca belirli fazlar | `/elephants-brain Yalnızca Faz 2 ve 6: fiyatlandırma ve mağaza uyumu.` |
| `dual_track` | Yayındaki uygulamada keşif ve teslimatı paralel yürütmek | `/elephants-brain Canlı uygulamamızda tutunma düştü; keşif ve teslimatı paralel yürüt.` |

Kapsam sonradan değişirse (ör. Android eklenirse) skill bunu kullanıcı onayıyla `rescope` komutuyla yapar. Etkilenen fazlar yeniden açılır ve yeniden denetlenir; değişiklik gerekçesiyle `scope_history`'ye yazılır.

## Klasör yapısı

Skill, projenizin kökünde şu klasörü oluşturur:

```text
<proje>/.elephants-brain/
├── state.json                 # durum: fazlar, denemeler, kapsam, parmak izleri
├── artifacts/                 # her fazın belgesi (01-discovery-mvp.md … 08-liveops-scale.md)
├── audits/                    # bağımsız denetçi raporları (phase-N.md, gate-a.md, final.md)
└── evidence/                  # çalıştırılan build/lint/test komutları ve çıkış kodları
```

## Sık sorulanlar

**Skill benim yerime mağazaya gönderim yapar mı?**
Hayır. Mağazaya gönderim, TestFlight/Play yüklemesi, ödeme hesabı açma, deploy ve `git push` gibi geri alınması zor adımları açık onayınız olmadan yapmaz. Hazırlığı tamamlar ve adımı `BLOCKED_EXTERNAL` olarak, ne yapmanız gerektiğiyle birlikte bırakır.

**Gerçek kullanıcılarla görüşme yapıyor mu?**
Hayır. Mom Test kılavuzu bir **görüşme planıdır**. Simüle edilmiş bir görüşme gerçek görüşme gibi raporlanmaz.

**Mağaza ücretleri ve kurallar eskiyebilir mi?**
`references/` dosyaları 2026-12-03 tarihli bir anlık görüntüdür. Skill ⏱ işaretli fazlarda bu bilgileri her çalıştırmada resmi kaynaktan yeniden doğrulatır. Doğrulanamayan bilgi `UNVERIFIED` olarak işaretlenir, uydurulmaz.

**Betik içeriğin kaliteli olduğunu garanti eder mi?**
Hayır. Betik yapıyı ve tutarlılığı ölçer; kaliteyi bağımsız denetçi değerlendirir. Mom Test soru kontrolü Türkçe çekime dayalı sezgisel bir kontroldür ve her biçimi yakalayamaz. Durum dosyaları dikkatsiz düzenlemeyi yakalar ama kriptografik bir güvence değildir. Ayrıntılar README'nin "Sınırlar" bölümündedir.

**Yarıda kalırsa ne olur?**
`/elephants-brain devam` yazın. Skill `state.json`'u okuyup ilk kapanmamış fazdan ve açık eksik listesinden devam eder; tamamlanmış işi tekrarlamaz.
