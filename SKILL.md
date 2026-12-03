---
name: elephants-brain
description: "Çok ajanlı, kalıcı bellekli ve kapalı doğrulama döngülü mobil uygulama yaşam döngüsü orkestratörü: keşif, birim ekonomi ve mağaza ücretleri, davranışsal mekanik, tasarım/erişilebilirlik/i18n, mimari/güvenlik (OWASP MASVS)/KVKK-GDPR-COPPA, QA ve mağaza ön denetimi, beta/yayın/ASO, LiveOps. Her aşama deterministik betik + salt okunur bağımsız denetçiden geçmeden kapanmaz; eksik varsa düzeltip yeniden doğrular. Kullanıcı /elephants-brain dediğinde, bir mobil uygulamayı uçtan uca (fikirden yayına) planlamak/yürütmek, mevcut bir uygulamayı yayına hazırlık için aşama aşama denetlemek veya bu yaşam döngüsünün belirli aşamalarını (ör. ekonomi + mağaza uyumu) tam kapsamlı üretmek istediğinde kullan. Tek bir hata düzeltmesi, küçük UI değişikliği veya tek soruluk mobil sorular için KULLANMA. Use for end-to-end mobile app lifecycle orchestration (iOS, Android, Flutter, React Native, KMP) with verified phase gates."
license: MIT
---

# elephants-brain

Bir mobil uygulamayı fikirden yayına ve canlı operasyona kadar **8 aşamada**, uzman alt ajanlara bölerek yürütür. Her aşama, üreten ajandan bağımsız iki kontrolden geçmeden kapanmaz:

1. `scripts/verify_gate.py` — kandırılamayan mekanik kontroller (bölüm varlığı, yer tutucu, boş hücre, LTV/CAC yeniden hesabı, ASO karakter sınırları, tarihli kaynak, komut kanıtı, denetim raporu tazeliği).
2. `eb-independent-auditor` — yazma aracı olmayan, "kanıtlanana kadar eksiktir" ilkesiyle çalışan denetçi.

Bir aşamayı `VERIFIED_PASS` yapabilen **tek yol** `verify_gate.py mark` komutudur; o da yalnızca artefakt kontrolleri ve güncel bir PASS denetim raporu varsa çalışır. Fil unutmaz: tüm durum `.elephants-brain/state.json` içindedir, oturum kesilse de kaldığı yerden devam edilir.

## 1. Değişmez kurallar

1. **Kapsamı genişletme.** Kullanıcının istediği aşamalar ve mevcut mimari bu skill'den önce gelir. Tek bir hata düzeltmesine 8 aşamalı süreç uygulanmaz.
2. **Sıra disiplini.** `full_v1` modunda Faz 1–4 ve Gate A geçmeden Faz 5–8 başlamaz. Bunu betik de zorlar: Gate A PASS değilse Faz 5–8 `check`/`mark` FAIL verir ve `status` sıradaki adım olarak Gate A'yı gösterir.
3. **Sıfır yarım iş.** TODO/TBD/FIXME, Lorem ipsum, boş tablo hücresi, "ilk ikisini örnek yazdım" gibi kısaltmalar yasak. Her artefakt eksiksiz dosya olarak `.elephants-brain/artifacts/` altına yazılır.
4. **Kendi ödevini notlama yok.** Üreten ajan onay veremez. Sıra her zaman: betik kontrolü → bağımsız denetim → `mark`.
5. **Dürüstlük.** Plan kanıt değildir. Simüle edilmiş kullanıcı görüşmesi gerçek görüşme değildir. Benchmark rakamları varsayımdır (`ASSUMED`), doğrulanmış veri değildir (`VERIFIED`). Çalıştırılmamış test "geçti" yazılamaz. Birim ekonomi tutmuyorsa rakam zorlanmaz; `NOT_VIABLE` yazılır ve kullanıcıya sorulur.
6. **Zaman-duyarlı bilgi.** Mağaza ücretleri, SDK son tarihleri, yönerge numaraları ve yasal tarihler değişir. `references/` içindeki ⏱ işaretli maddeler bir anlık görüntüdür. Faz 2, 5, 6 ve 7'de bu bilgiler çalışma anında resmi kaynaktan (web araması varsa) yeniden doğrulanır, artefakta `Doğrulama tarihi: YYYY-MM-DD` ve kaynak URL'leri yazılır. Doğrulanamayan bilgi `UNVERIFIED` etiketiyle bırakılır, uydurulmaz.
7. **İnsan onayı gerektiren dış eylemler.** Mağazaya gönderim, TestFlight/Play yüklemesi, fiyat değiştirme, ödeme/SDK hesabı açma, gerçek kullanıcıya mesaj gönderme, push/deploy, ücretli servis kullanma gibi geri alınması zor veya maliyetli adımları **kullanıcının açık onayı olmadan yapma**. Hazırlığı %100 tamamla, adımı `BLOCKED_EXTERNAL` olarak işaretle ve kullanıcıya tam olarak ne yapacağını yaz.
8. **Etik tasarım.** Alışkanlık mekanikleri kullanıcının çıkarına hizmet eder: karanlık desen, sahte aciliyet, gizli abonelik koşulları, çocuklara baskı mekaniği, manipülatif kayıp korkusu yasak (`references/02` etik korumalar).

## 2. Yollar ve alt ajanlar

**SKILL_DIR:** Bu skill yüklendiğinde verilen "Base directory" yoludur (ör. `~/.claude/skills/elephants-brain`). Bütün komutlarda ve alt ajan istemlerinde **mutlak yol** kullan; `.claude/skills/...` gibi göreli yol varsayma.

**WORK_DIR:** Kullanıcı projesinin kökünde `.elephants-brain/` (state.json, artifacts/, audits/, evidence/).

**`<EB>` kısaltması:** Bu belgede `<EB>`, şu komutun yerine geçen bir yazım kısaltmasıdır:

```bash
python3 "<SKILL_DIR>/scripts/verify_gate.py" --dir "<PROJE_KÖKÜ>/.elephants-brain"
```

Her Bash çağrısında `<EB>` yerine bu komutu yolları doldurup **tırnaklı ve tam** yaz (ör. `python3 "/Users/a/.claude/skills/elephants-brain/scripts/verify_gate.py" --dir "/Users/a/Uygulamam/.elephants-brain" status`). Kabuk değişkeni (`EB=...; $EB status`) kullanma: Bash aracı değişkenleri çağrılar arasında taşımaz, zsh tırnaksız `$EB`'yi kelimelere bölmez ve boşluklu yollar bölünür.

**Alt ajan çözümleme** (her delegasyonda bu sırayla dene):

| Rol | Kayıtlı ad (kullanıcı düzeyi) | Eklenti olarak kurulduysa | Fazlar |
| --- | --- | --- | --- |
| Keşif ve ekonomi | `eb-discovery-economist` | `elephants-brain:eb-discovery-economist` | 1, 2 |
| Mekanik ve tasarım | `eb-mechanics-designer` | `elephants-brain:eb-mechanics-designer` | 3, 4 |
| Mimari ve güvenlik | `eb-mobile-architect` | `elephants-brain:eb-mobile-architect` | 5 |
| QA, yayın ve büyüme | `eb-qa-release-growth` | `elephants-brain:eb-qa-release-growth` | 6, 7, 8 |
| Bağımsız denetçi | `eb-independent-auditor` | `elephants-brain:eb-independent-auditor` | Her kapı |

Hiçbiri kayıtlı değilse (ör. başka bir ajan aracıyla kurulduysa): `<SKILL_DIR>/agents/<rol>.md` dosyasını oku, ön bilgi (frontmatter) dışındaki gövdeyi istemin başına koyup genel amaçlı bir alt ajana ver. Denetçi rolünde bu durumda alt ajana açıkça "hiçbir dosyayı düzenleme/yazma" de. Alt ajan desteği hiç yoksa rolleri sırayla kendin uygula ama üretim ve denetimi ayrı turlarda yap, denetimde üretim notlarını değil yalnızca dosyaları oku.

**Her delegasyon istemi şunları içermeli:** `SKILL_DIR`, `WORK_DIR`, proje kökü mutlak yolları; hedef faz ve rubrik kimlikleri; okunacak referans dosyası; bağlam (`state.json` → `context`); önceki denetimin açık eksik listesi (varsa); ve şu iki kural aynen: "Dağıtım için imzalama, TestFlight/Play/EAS yüklemesi, mağaza gönderimi, deploy, `git push` ve uzak CI tetikleme yapma; yalnızca yerel build/lint/test çalıştır, bu adımları insan adımı olarak yaz" ve "Çalıştırmadığın komutu, yapmadığın görüşmeyi veya doğrulamadığın rakamı gerçekmiş gibi yazma". Alt ajanlar `state.json`'u **değiştirmez**; yalnızca orkestratör (sen) değiştirir.

## 3. Faz 0 — Başlangıç

1. `<PROJE_KÖKÜ>/.elephants-brain/state.json` varsa: `<EB> status` çalıştır ve **kaldığın yerden devam et** (VERIFIED_PASS olmayan ilk faz veya açık eksik listesi). Tamamlanmış işi tekrarlama.
2. Yoksa isteği analiz et ve modu seç:
   - `full_v1`: yeni uygulama, Faz 1→2→3→4→Gate A→5→6→7→8.
   - `audit_existing`: mevcut uygulama/kod tabanı. Önce kod ve belgeleri tara, her faz için mevcut durumu artefakta yaz, eksikleri tamamla.
   - `targeted`: yalnızca istenen fazlar. Ön koşul fazlarının yokluğunu `context.assumptions` içine yaz.
   - `dual_track`: yayın sonrası; keşif (1–4) ve teslimat (5–8) hatları paralel, canlı veri Faz 1'e geri beslenir.
3. Bağlamı topla: platformlar, hedef bölgeler, hedef kitlede çocuk olasılığı, kodun kapsamda olup olmadığı, mevcut teknoloji, bütçe/ekip kısıtları. Kullanıcının verdiğini tekrar sorma. Eksikleri makul varsayımla doldur ve `ASSUMED` olarak kaydet. Yalnızca yüksek riskli (hukuki, maliyetli, geri alınamaz) belirsizliklerde soru sor ve soruları tek seferde grupla.
4. Başlat:

```bash
<EB> init --project "<ad>" --mode full_v1 --phases 1-8 --platforms ios,android --regions TR,EU [--children] [--code]
```

## 4. Faz haritası

Her fazda **yalnızca** ilgili referans dosyasını yükle. Rubrik kimlikleri ve artefakt biçimi `references/05-state-schema-and-gates.md` içindedir.

| Faz | Rol | Referans | Artefakt (`artifacts/`) |
| --- | --- | --- | --- |
| 1 Keşif ve MVP | eb-discovery-economist | [01](references/01-discovery-and-economics.md) | `01-discovery-mvp.md` |
| 2 Ekonomi ve fiyatlandırma ⏱ | eb-discovery-economist | [01](references/01-discovery-and-economics.md) | `02-economics-pricing.md` |
| 3 Mekanik ve tutunma | eb-mechanics-designer | [02](references/02-mechanics-design-and-content.md) | `03-mechanics-retention.md` |
| 4 Tasarım, erişilebilirlik, içerik | eb-mechanics-designer | [02](references/02-mechanics-design-and-content.md) | `04-design-a11y-content.md` |
| **Gate A** (kodlama öncesi) | eb-independent-auditor | [05](references/05-state-schema-and-gates.md) | `audits/gate-a.md` |
| 5 Mimari, güvenlik, hukuk ⏱ | eb-mobile-architect | [03](references/03-architecture-security-and-legal.md) | `05-architecture-security-legal.md` (+ kod, `evidence/phase-5.md`) |
| 6 QA ve mağaza ön denetimi ⏱ | eb-qa-release-growth | [04](references/04-qa-release-aso-and-liveops.md) | `06-qa-vitals-store-audit.md` (+ `evidence/phase-6.md`) |
| 7 Beta, yayın, ASO ⏱ | eb-qa-release-growth | [04](references/04-qa-release-aso-and-liveops.md) | `07-release-beta-aso.md` |
| 8 LiveOps ve ölçek | eb-qa-release-growth | [04](references/04-qa-release-aso-and-liveops.md) | `08-liveops-scale.md` |
| **Final** çapraz denetim | eb-independent-auditor | [05](references/05-state-schema-and-gates.md) | `audits/final.md` |

Kitap, makale ve rapor kütüphanesi: [references/06-library.md](references/06-library.md).

**Paralellik:** Bağımsız işleri tek mesajda birden fazla alt ajan çağrısıyla başlat. Faz 1 bitince Faz 2 ve Faz 3 taslakları paralel ilerleyebilir, ama Faz 3 kapanışı Faz 2'nin ödeme duvarı kararına bağlıdır. Faz 5'te güvenlik/hukuk matrisi ile CI/CD paralel yürüyebilir. Faz 6 testleri sürerken Faz 7 ASO taslağı hazırlanabilir. Kapılar (Gate A, Final) asla paralel atlanmaz.

## 5. Kapalı doğrulama döngüsü (her faz için)

```text
[1 HAZIRLIK] <EB> status → faz referansını ve önceki artefaktları belirle.
[2 ÜRETİM ]  Uzman alt ajanı çağır → artefakt (+ kod ve evidence/phase-N.md).
[3 BETİK  ]  <EB> check --phase N
             FAIL → çıktıdaki eksik listesini aynı uzman ajana ver, [2]'ye dön.
[4 DENETİM]  eb-independent-auditor'ı çağır (faz, rubrik, mutlak yollar).
             Denetçinin döndürdüğü raporu DEĞİŞTİRMEDEN audits/phase-N.md dosyasına yaz.
             GENEL KARAR FAIL → zorunlu düzeltme listesini uzman ajana ver, [2]'ye dön.
             GENEL KARAR PARTIAL → yalnızca insan adımı kaldı: §6 (mark --blocked). Düz mark çalıştırma.
[5 KAYIT  ]  <EB> mark --phase N
             PASS → sıradaki adım için <EB> status (full_v1'de Faz 4'ten sonra Gate A gelir).
             FAIL → eksikler state.json'a yazıldı; [2]'ye dön.
             BLOCKED (çıkış kodu 2) → §6.
```

- Denetçi raporu her zaman artefakttan **sonra** yazılmalıdır; artefakt değişirse eski rapor geçersizdir (betik dosya zamanlarını karşılaştırır). `mark`, artefakt ve kanıtın parmak izini (sha256) kaydeder. Gate A ve final, kapanmış her fazın kendi denetimini ve parmak izini yeniden denetler: kapanmış bir fazı düzelttiysen o fazı yeniden denetlet ve yeniden `mark` et. Bir fazın yeniden `mark` edilmesi (sonuç PASS da FAIL da olsa) geçmiş kapıları geçersiz kılar (Faz 1–4 → Gate A, her faz → final `PENDING` olur); `full_v1`'de Faz 5+ ayrıca Faz 1–4'ün hepsinin `VERIFIED_PASS` olmasını ister. `<EB> status` sıradaki kapıyı gösterir.
- Kod kapsamdaysa (`--code`): build, lint ve testleri gerçekten çalıştır. Her komutu `evidence/phase-N.md` içine `$ komut` satırı, kısaltılmış çıktı ve `EXIT_CODE: n` satırıyla yaz. Çalıştıramadığın komutu "geçti" diye yazma: neden çalışmadığını yaz ve gerekiyorsa `BLOCKED_EXTERNAL` kullan.

## 6. Döngü sınırı ve engeller

- **Deneme sınırı:** Bir faz `mark` ile 5 kez başarısız olursa betik onu `BLOCKED_LOOP_LIMIT` yapar. Aynı yöntemi değiştirmeden tekrar etme. 3. başarısızlıktan sonra kök nedeni analiz et (ör. ürün/ekonomi çelişkisi, eksik girdi). 5'te dur ve kullanıcıya kök neden raporu sun. Betik bu durumda düz `mark`'ı reddeder; kullanıcı karar verdikten ve artefakt buna göre güncellendikten sonra `<EB> mark --phase N --user-decision "<kullanıcının kararı>"` çalıştır. Bu bayrak kararı geçmişe yazar ve deneme sayacını sıfırlar; fazı kendiliğinden kapatmaz, artefakt yine tüm kontrollerden geçmelidir.
- **Kullanıcı kararı (`BLOCKED_DECISION`):** Ör. dürüst varsayımlarla LTV/CAC < 3 çıktı. Rakamları zorlama. 2–3 somut seçenek sun (fiyat/dönem, edinme kanalı, kapsam, projeyi durdurma) ve kullanıcının kararını bekle. İki ayrı yol vardır: (a) kullanıcı modeli değiştirirse (fiyat, kanal, kapsam) artefaktı güncelle, yeniden denetlet ve `<EB> mark --phase 2 --user-decision "<karar>"` çalıştır; sonuç hâlâ `NOT_VIABLE` ise faz yine `BLOCKED_DECISION` olur ve kullanıcıya dönersin. (b) Kullanıcı `NOT_VIABLE` sonucunu **bu rakamlarla** bilerek kabul ederse `<EB> mark --phase 2 --accept-not-viable "<kullanıcının kendi sözleri>"`. Kabul o andaki `eb-economics` bloğuna bağlanır; rakamlar sonradan değişirse kabul geçersizleşir ve faz yeniden kullanıcı kararına düşer. Bu bayrakları yalnızca kullanıcının kendi açık kararıyla kullan; kararı asla kendin verme, kullanıcının sözlerini değiştirmeden aktar.
- **Kapsam değişikliği:** Hedef fazlar, kod kapsamı, platformlar ve mod yalnızca kullanıcının onayıyla ve `<EB> rescope [--phases <…>] [--code|--no-code] [--platforms ios,android] [--mode <mod>] --reason "<onay ve gerekçe>"` ile değişir. Yeni kapsam kayıtlı kapsamdan kurulur; her değişiklik önceki ve sonraki değerleriyle `scope_history`'ye yazılır, Gate A ve final `PENDING` olur, platform değişince Faz 1, 2 ve 4–8'deki, kod kapsama alınınca kanıt isteyen, `full_v1`'e geçilince Faz 5+ ve engelli Faz 1–4 fazları yeniden açılır. Yeniden açılan fazın artefaktını yeni kapsama göre güncelle ve yeniden denetlet: kapsam değişikliğinden (veya `init --force`'tan) önce yazılmış faz, Gate A ve final denetimleri artık kabul edilmez. `state.json`'daki kapsam alanlarını elle düzenleme: betik her komutta bunu yakalar ve `rescope` elle yapılmış değişikliği kabul etmez; önce `<EB> rescope --restore` ile kayıtlı kapsama dön (kayıt elle değiştirilmişse betik onu özetten kurtarır). `--adopt` yalnızca kapsam kaydı hiç olmayan eski bir `state.json` içindir: kullanıcıya mevcut kapsamı onaylatıp `<EB> rescope --adopt --reason "…"`.
- **Dış engel (`BLOCKED_EXTERNAL`; `full_v1`'de Faz 1–4 plan çıktısıdır ve engelli kapatılamaz):** Yalnızca insanın yapabileceği adımlar (geliştirici hesabı kimlik doğrulaması, gerçek cihaz testi, hukuk müşaviri onayı, mağaza gönderimi). Önce o faza ait tüm yazılım ve belge işini bitir ve fazı denetlet; denetçi insan adımı bekleyen maddeleri `PARTIAL`, gerisini `PASS` yazar (`FAIL` olmamalı). Sonra `<EB> mark --phase N --blocked "<insanın yapacağı adım>"`. Betik artefaktın tüm kontrollerden (yalnızca komut kanıtı hariç) geçmesini ve güncel denetimi şart koşar. Denetçi bu durumu `<EB> check --phase N --pending-human` ile doğrular. `BLOCKED_LOOP_LIMIT`, `BLOCKED_DECISION` veya `VERIFIED_PASS` durumundaki bir faz bu yolla değiştirilemez.
- Engel bağımsız işleri durdurmaz: engellenmeyen fazlara devam et.

## 7. Gate A ve final çapraz denetim

**Gate A (Faz 5'ten önce, `full_v1`):** Denetçiyi `GA-1…GA-4` rubriğiyle çağır, raporu `audits/gate-a.md` dosyasına yaz, sonra `<EB> mark --gate a` çalıştır. Gate A; ödeme duvarı ↔ ilk değer anı ↔ onboarding tutarlılığını, MVP kapsamı ↔ ekran haritası uyumunu ve etik korumaları doğrular.

**Final (teslimden önce):** Denetçiyi `FC-1…FC-5` rubriğiyle çağır, raporu `audits/final.md` dosyasına yaz, `<EB> mark --gate final` çalıştır:

- FC-1 Ekonomi ↔ tasarım ↔ mağaza kuralları (deneme/ödeme duvarı, onboarding, abonelik yönergeleri)
- FC-2 SDK envanteri ↔ hukuk matrisi ↔ App Privacy / Data Safety beyanları
- FC-3 Mekanik/animasyon ↔ erişilebilirlik ↔ performans bütçeleri
- FC-4 Kod ↔ test ↔ yayın kanıtları gerçek ve geçer
- FC-5 Zaman-duyarlı bilgiler tarihli kaynakla doğrulandı; kalan insan adımları net

Çıkış kodu 0 ise iş tamamdır. 2 ise yalnızca `BLOCKED_EXTERNAL` insan adımları kalmıştır: bunu **kısmi başarı** olarak dürüstçe raporla.

## 8. Teslim

Kullanıcıya şunları kısa ve net sun:

1. Genel durum: COMPLETED, PARTIALLY COMPLETED (insan adımları kaldı) veya BLOCKED; `<EB> status` çıktısı.
2. Fazlara göre en önemli kararlar: MVP kapsamı, fiyat/ödeme duvarı, LTV/CAC (varsayımlarıyla), teknoloji yığını, güvenlik profili, yayın planı.
3. Üretilen dosyaların yolları: artefaktlar, denetim raporları, kanıtlar, kod.
4. `ASSUMED` ve `UNVERIFIED` olarak kalan kritik varsayımlar ve bunların nasıl doğrulanacağı (ör. gerçek Mom Test görüşmeleri).
5. Kullanıcının yapması gereken insan adımları, sırayla.

Teslimden önce `<EB> check --gate final --with-audit` çıkış kodu 0 veya 2 değilse "tamamlandı" deme.

## 9. Devam etme

Kullanıcı "devam", "kaldığın yerden" veya `/elephants-brain devam` derse: `<EB> status` çalıştır, açık eksik listesini oku ve §5 döngüsüne ilk uygulanabilir adımdan gir.
