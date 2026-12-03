# elephants-brain

Bir mobil uygulamayı fikirden yayına ve canlı operasyona kadar **8 kapılı aşamada**, uzman alt ajanlarla yürüten bir Agent Skill ve Claude Code eklentisi. "Fil unutmaz": tüm durum `.elephants-brain/state.json` içinde tutulur. Hiçbir aşama, üreten ajandan bağımsız iki kontrolden geçmeden kapanmaz. Eksik bulunursa düzeltilir ve yeniden doğrulanır.

```text
Faz 1 Keşif ve MVP → Faz 2 Ekonomi ⏱ → Faz 3 Mekanik → Faz 4 Tasarım/Erişilebilirlik
  → [Gate A] → Faz 5 Mimari/Güvenlik/Hukuk ⏱ → Faz 6 QA ve mağaza ön denetimi ⏱
  → Faz 7 Beta/Yayın/ASO ⏱ → Faz 8 LiveOps → [Final çapraz denetim]
```

Her faz için döngü: **üret → `verify_gate.py check` → bağımsız denetçi → `verify_gate.py mark`**. FAIL olursa düzeltilir ve döngü baştan çalışır. 5 başarısız denemeden sonra döngü durur ve kök neden raporu çıkar. Bir fazı `VERIFIED_PASS` yapabilen tek yol `mark` komutudur. `mark` yalnızca artefakt kontrolleri geçtiğinde ve artefakttan daha yeni bir PASS denetim raporu varsa çalışır.

## Ne işe yarar?

"Bana bir uygulama planı yaz" dendiğinde yapay zekâ genellikle düzgün görünen ama kimsenin denetlemediği bir belge üretir: tutmayan birim ekonomisi, "kullanır mıydınız?" gibi işe yaramaz görüşme soruları, mağaza kurallarına uymayan bir ödeme duvarı. elephants-brain işi aşamalara böler ve her aşamayı **işi yapan ajandan bağımsız** iki kontrolden geçirmeden kapatmaz.

```mermaid
flowchart LR
    I["İstek<br/>/elephants-brain …"] --> P["Uzman alt ajan<br/>artefaktı yazar"]
    P --> B{"verify_gate.py<br/>check"}
    B -- FAIL: eksik listesi --> P
    B -- PASS --> D{"Bağımsız denetçi<br/>salt okunur"}
    D -- FAIL: düzeltme listesi --> P
    D -- PASS --> M["mark → VERIFIED_PASS<br/>+ sha256 parmak izi"]
    M --> N["Sıradaki faz<br/>veya kapı"]
```

Gerçek bir çalıştırmadan örnekler (hayalî "Birikim" bütçe uygulaması):

```text
$ verify_gate.py check --phase 1
FAIL: faz 1
  - Yasaklı yer tutucu: TODO
  - [EB-1.3] Varsayımsal/gelecek sorusu yasak (Mom Test): 8. Böyle bir uygulama olsa her ay para verir misiniz?

$ verify_gate.py check --phase 2
FAIL: faz 2
  - [EB-2.3] VIABLE denmiş ama yeniden hesaplanan LTV/CAC 0.99 < 3.0. Rakamları zorlamak yasak: modeli gerçekten değiştir ya da NOT_VIABLE yaz.
```

| Aşama | Ne üretir | Örnek |
| --- | --- | --- |
| 1 Keşif ve MVP | Problem, Mom Test görüşme planı, rakip analizi, MVP kapsamı | "Ortak bütçe v1'de **hariç**" |
| 2 Ekonomi ⏱ | Fiyat, mağaza komisyonu, LTV/CAC, senaryolar | Betik LTV/CAC'ı kendisi yeniden hesaplar |
| 3 Mekanik | Çekirdek döngü, ilk değer anı, etik korumalar | "İlk oturumda 3 harcama gir, ay tahminini gör" |
| 4 Tasarım | Ekran haritası, WCAG 2.2 AA, izinler, i18n | Bildirim izni ilk hedef kurulunca istenir |
| 5 Mimari ⏱ | Teknoloji, OWASP MASVS, KVKK/GDPR, SDK envanteri, build/test kanıtı | Her komut gerçek `EXIT_CODE` ile |
| 6 QA ⏱ | Test planı, performans bütçesi, 30+ maddelik mağaza ön denetimi | Tek bir FAIL fazı durdurur |
| 7 Yayın ⏱ | Beta, kademeli dağıtım, ASO | Anahtar kelime alanı bayt olarak ölçülür |
| 8 LiveOps | İzleme, olay müdahalesi, deney backlog'u | Canlı veri keşfe geri döner |

Diyagramlar, faz durumları ve adım adım örnek oturum: **[docs/NASIL-CALISIR.md](docs/NASIL-CALISIR.md)**.

## Kurulum

### Claude Code eklentisi (önerilen: skill + 5 alt ajan)

```bash
claude plugin marketplace add aliemrebuyukkol/elephants-brain
claude plugin install elephants-brain@elephants-brain-marketplace
```

### Claude Code, skills klasörü

```bash
git clone https://github.com/aliemrebuyukkol/elephants-brain ~/.claude/skills/elephants-brain
```

Depo kökünde `.claude-plugin/plugin.json` olduğu için Claude Code bu klasörü bir sonraki oturumda `elephants-brain@skills-dir` eklentisi olarak yükler: skill ve alt ajanlar birlikte gelir. Hemen yüklemek için oturumda `/reload-plugins` çalıştırın.

### Diğer ajan araçları (Codex, Cursor, Gemini CLI vb.)

```bash
npx skills add aliemrebuyukkol/elephants-brain
```

Alt ajan desteği olmayan araçlarda skill, `agents/*.md` dosyalarındaki rol istemlerini genel amaçlı alt ajana verir. Alt ajan hiç yoksa rolleri sırayla kendisi uygular ve üretim ile denetimi ayrı turlarda yapar.

Gereksinim: Python 3.9+ (yalnızca standart kütüphane).

## Kullanım

```text
/elephants-brain Türkiye ve AB için yapay zekâ destekli kişisel bütçe uygulaması. iOS ve Android. Faz 1'den 8'e kadar yürüt.
/elephants-brain Mevcut Flutter projemizi Faz 5–7 için denetle, eksikleri kodda düzelt ve doğrula.
/elephants-brain devam
```

## Klasör yapısı

```text
SKILL.md                         orkestratör talimatları
agents/                          5 uzman alt ajan (denetçi salt okunur)
references/01–06                 faz bilgisi (2026-12-03 doğrulanmış anlık görüntü), rubrikler, kütüphane
scripts/verify_gate.py           deterministik kapı doğrulayıcı (init/check/mark/status/rescope)
tests/                           doğrulayıcı ve paket tutarlılığı testleri
docs/NASIL-CALISIR.md            diyagramlı ve örnek oturumlu kullanım rehberi
.claude-plugin/                  plugin.json + marketplace.json (eklenti kökü = depo kökü)
```

## Doğrulayıcının yakaladıkları

- Eksik veya yüzeysel rubrik bölümleri, izin verilmeyen `N/A`, kısa gerekçeli `N/A`.
- TODO/TBD/Lorem ipsum ve benzeri yer tutucular, boş tablo hücreleri.
- Bölümler arasında kopyalanmış paragraflar (aynı jenerik metni her bölüme yapıştırmak).
- Mom Test'te 8'den az **farklı** soru (yalnızca numarası değişen sorular tek sayılır; tablo içindeki sorular da sayılır) veya varsayımsal/gelecek sorusu ("kullanır mısınız?", "para verir misiniz?", "ne kadar öderdiniz?", "kullanacak mısın?", "ödemeye hazır mısınız?", "işinize yarar mı?", "sizce faydalı olur mu?", "arkadaşlarınıza önerir misiniz?"). Betik yalnızca kullanım/ödeme/niyet fiillerini işaretler; kibar istekler ("bahseder misiniz?", "anlatır mısınız?", "açar mısınız?") ve geçmiş zaman soruları serbesttir; "olsa / diyelim ki" önermesinden sonraki soru ise fiil ne olursa olsun varsayımsaldır. Türkçe çekim zengin olduğu için desen her biçimi yakalayamaz ve nadiren yanlış alarm verebilir; kalanı denetçi değerlendirir.
- `eb-economics` bloğu: LTV, CAC ve LTV/CAC yeniden hesaplanır ve VIABLE eşiği betiğin **kendi** hesabına uygulanır (±%5 tutarlılık toleransı eşiği aşmak için yığılamaz). Abonelik modelinde LTV hesabı atlanamaz; organik modelde de kötümser senaryo istenir. Dürüst bir `NOT_VIABLE` sonucu kullanıcı kararına (çıkış kodu 2) gider.
- `eb-aso` bloğu: karakter sınırları ve iOS anahtar kelime alanının **bayt** sınırı (Türkçe karakterler 2 bayt sayılır), boşluk ve tekrar kontrolü.
- 30'dan az farklı maddeli veya durum sütununda `FAIL` içeren mağaza ön denetimi (`**FAIL**`, `FAIL ❌`, `Başarısız`, `✗` ve kapanış çizgisiz satırlar dahil; kanıt metnindeki "1320×2868" veya "kaldı" sayılmaz; yalnızca biçimiyle tanınan kısa durum lejantı atlanır).
- Zaman-duyarlı fazlarda eksik veya 180 günden eski `Doğrulama tarihi`.
- Kod kapsamdaysa `evidence/phase-N.md` içinde her komutun kendi `EXIT_CODE` satırıyla sırayla eşleşmesi.
- Artefakttan eski, FAIL içeren, rubrik maddesini atlayan veya birden fazla maddeyi tek satıra toplayan denetim raporu.
- `full_v1` modunda Gate A'dan önce Faz 5–8'e geçiş.
- Kapılarda: `mark` sonrası değişmiş artefakt (sha256 parmak izi), eskimiş faz denetimi veya elle yazılmış `VERIFIED_PASS`.
- Yazılım ve belge işi bitmeden `--blocked` ile kapatılmaya çalışılan faz; döngü sınırına takılmış fazın "insan adımı" diye yeniden etiketlenmesi; kullanıcı kararı (`--user-decision`) olmadan döngü sınırından sonra devam.
- Kullanıcının kabul etmediği `NOT_VIABLE` sonucu: `--user-decision` fazı kapatmaz; yalnızca `--accept-not-viable` kapatır ve bu kabul o andaki `eb-economics` rakamlarına bağlıdır (rakamlar değişirse geçersiz).
- `state.json`'da elle değiştirilmiş kapsam (mod, hedef fazlar, kod kapsamı, platformlar). Kapsam yalnızca `rescope` ile değişir; yeni kapsam kayıtlı kapsamdan kurulur, önceki/sonraki değerler `scope_history`'ye yazılır ve elle yapılmış değişiklik `rescope` ile onaylanamaz (`rescope --restore`).
- Yeniden `mark` edilen (geçen ya da kalan) fazdan sonra eskimiş Gate A/final durumu; `full_v1`'de Faz 1–4 kapanmadan Faz 5+ (bu ön koşul deneme hakkı tüketmez).
- Kapsam değişikliğiyle yeniden açılan fazın veya kapının eski kapsama göre yazılmış denetimle yeniden kapatılması.

## Geliştirme

```bash
python3 -m unittest discover -s tests -v
claude plugin validate . --strict
```

## Sınırlar

- Ajan gerçek kullanıcıyla görüşemez, mağazaya gönderim yapmaz ve hukuki onay veremez. Bu adımlar `BLOCKED_EXTERNAL` olarak raporlanır.
- `references/` içindeki mağaza ücretleri, son tarihler ve yönerge numaraları 2026-12-03 tarihli bir anlık görüntüdür. Skill bunları her çalıştırmada resmi kaynaktan yeniden doğrulatır.
- Doğrulayıcı kaliteyi değil yapıyı ve tutarlılığı ölçer. Kaliteyi bağımsız denetçi değerlendirir. Duman testinde betiğin geçirdiği jenerik bir Faz 1 artefaktını denetçi 7 maddenin 7'sinden FAIL verdi; bu bulgudan sonra kopya içerik denetimi betiğe eklendi.
- `state.json` ve denetim raporları düz dosyadır. Parmak izi ve kapsam kaydı dikkatsiz elle düzenlemeyi ve sonradan değişikliği yakalar, ama dosyalara yazma yetkisi olan kötü niyetli bir ajana karşı kriptografik bir güvence değildir. `--user-decision`, `--accept-not-viable` ve `rescope --reason` metinleri kullanıcının sözlerini aktarmaya dayanır; betik bunların gerçekten kullanıcıdan geldiğini doğrulayamaz.

Lisans: MIT
