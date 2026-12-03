"""Tests for scripts/verify_gate.py. Standard library only: python3 -m unittest discover -s tests"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import re
import shutil
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("verify_gate", ROOT / "scripts" / "verify_gate.py")
vg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vg)

TODAY = vg._today().isoformat()
FILLER = (
    "Bu bölüm projeye özgü kararları, gerekçeleri ve ölçütleri içerir: hedef kullanıcı segmenti "
    "küçük işletme sahipleri, birincil metrik haftalık aktif kullanım, karar kuralı ve sorumlu kişi "
    "açıkça yazılmıştır; varsayımlar ASSUMED olarak etiketlenmiş ve doğrulama yöntemi belirtilmiştir."
)
MOM_QUESTIONS = [
    "Bu sorunu en son ne zaman yaşadın ve o gün tam olarak ne yaptın?",
    "Şu an bu işi hangi araçla ya da yöntemle çözüyorsun?",
    "Geçen ay bu iş için kaç saat harcadın?",
    "Bu sorun için daha önce para ödediğin bir çözüm oldu mu?",
    "Daha önce hangi uygulamaları denedin ve neden bıraktın?",
    "Bu konuda en son kimden yardım istedin?",
    "Sorun çözülmediğinde geçen sefer ne kaybettin?",
    "Bir dahaki denemede seni arayabilmem için hangi gün uygundu?",
]


def filler(sid):
    """Section-specific filler: the verifier rejects text copied across sections."""
    title = vg.PHASES[int(sid[3])]["sections"][sid][0]
    return f"'{title}' başlığı için: " + FILLER


def economics_block(conv="0.05", cpi="1.20", verdict="VIABLE", ltv=None, pess="1.40"):
    price, vat, fee, refund, var, periods = 9.99, 0.20, 0.15, 0.04, 0.40, 14
    net = price / (1 + vat) * (1 - fee) * (1 - refund) - var
    ltv_v = net * periods if ltv is None else ltv
    cac = float(cpi) / float(conv)
    ratio = ltv_v / cac
    return (
        "```eb-economics\n"
        f"MODEL_TYPE: subscription\nBILLING_PERIOD: month\nCURRENCY: USD\nPRICE_GROSS: {price}\n"
        f"VAT_RATE: {vat}\nSTORE_FEE_RATE: {fee}\nREFUND_RATE: {refund}\nVARIABLE_COST_PER_PERIOD: {var}\n"
        f"EXPECTED_PAID_PERIODS: {periods}\nCPI: {cpi}\nINSTALL_TO_PAID_CONVERSION: {conv}\n"
        f"NET_LTV: {ltv_v:.2f}\nCAC: {cac:.2f}\nLTV_CAC_RATIO: {ratio:.2f}\n"
        f"PESSIMISTIC_LTV_CAC_RATIO: {pess}\nUNIT_ECONOMICS_VERDICT: {verdict}\n```\n"
    )


ASO_OK = (
    "```eb-aso\nLOCALE: tr-TR\nIOS_APP_NAME: Birikim: Bütçe ve Alışkanlık\n"
    "IOS_SUBTITLE: Harcamanı izle, hedefe ulaş\n"
    "IOS_KEYWORDS: bütçe,tasarruf,harcama,gider,para,finans,kumbara,hedef,fatura,maaş\n"
    "PLAY_TITLE: Birikim: Bütçe ve Tasarruf\n"
    "PLAY_SHORT_DESCRIPTION: Harcamalarını kategorilere ayır, aylık bütçe kur ve hedefe ulaş.\n```\n"
)


def preaudit_rows(n=39, status="PASS"):
    rows = ["| Kimlik | Madde | Durum | Kanıt |", "| --- | --- | --- | --- |"]
    for i in range(1, n + 1):
        rows.append(f"| X{i:02d} | Kontrol maddesi {i} | {status} | Release build {i} üzerinde doğrulandı |")
    return "\n".join(rows)


def section_body(sid, overrides):
    if sid in overrides:
        return overrides[sid]
    if sid == "EB-1.3":
        qs = [f"{i}. {q}" for i, q in enumerate(MOM_QUESTIONS, 1)]
        return filler(sid) + "\n\n" + "\n".join(qs)
    if sid == "EB-2.3":
        return filler(sid) + "\n\n" + economics_block()
    if sid == "EB-6.4":
        return filler(sid) + "\n\n" + preaudit_rows()
    if sid == "EB-7.3":
        return filler(sid) + "\n\n" + ASO_OK
    return filler(sid)


def make_artifact(phase, overrides=None, dated=True, sources=True):
    overrides = overrides or {}
    rule = vg.PHASES[phase]
    parts = [f"# Faz {phase}: {rule['title']}\n"]
    if rule.get("dated") and dated:
        parts.append(f"Doğrulama tarihi: {overrides.get('date', TODAY)}\n")
    for sid, (title, _na) in rule["sections"].items():
        if overrides.get(sid) is None and sid in overrides:
            continue  # explicit removal
        parts.append(f"## [{sid}] {title}\n\n{section_body(sid, overrides)}\n")
    if sources:
        parts.append("## Kaynaklar ve varsayımlar\n\n- https://developer.apple.com (erişim " + TODAY + ")\n")
    return "\n".join(parts)


def audit_text(target, ids, verdict="PASS", row_status=None):
    row_status = row_status or {}
    rows = "\n".join(f"| {i} | {row_status.get(i, verdict)} | artefakt §{i}: projeye özgü ve tutarlı |" for i in ids)
    return (f"HEDEF: {target}\nGENEL KARAR: {verdict}\nBETİK SONUCU: PASS\n\n"
            f"| Kriter | Durum | Kanıt / Eksik |\n| --- | --- | --- |\n{rows}\n")


def raw_economics(**kv):
    return "```eb-economics\n" + "\n".join(f"{k}: {v}" for k, v in kv.items()) + "\n```\n"


SUB_INPUTS = dict(MODEL_TYPE="subscription", PRICE_GROSS="9.99", VAT_RATE="0.20", STORE_FEE_RATE="0.15",
                  REFUND_RATE="0.04", VARIABLE_COST_PER_PERIOD="0.40", EXPECTED_PAID_PERIODS="14")


def run(*argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = vg.main(list(argv))
    return code, buf.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.wd = self.tmp / ".elephants-brain"

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def init(self, *extra, mode="full_v1", phases="1-8"):
        code, out = run("--dir", str(self.wd), "init", "--project", "Test", "--mode", mode, "--phases", phases, *extra)
        self.assertEqual(code, 0, out)

    def write(self, phase, text):
        (self.wd / "artifacts" / vg.PHASES[phase]["file"]).write_text(text, encoding="utf-8")

    def audit(self, target, ids, verdict="PASS", age=0, row_status=None):
        p = self.wd / "audits" / f"{target}.md"
        p.write_text(audit_text(target, ids, verdict, row_status), encoding="utf-8")
        if age:
            t = time.time() - age
            os.utime(p, (t, t))

    def check(self, phase, *extra):
        return run("--dir", str(self.wd), "check", "--phase", str(phase), *extra)

    def pass_phase(self, phase):
        self.write(phase, make_artifact(phase))
        self.audit(f"phase-{phase}", list(vg.PHASES[phase]["sections"]))
        code, out = run("--dir", str(self.wd), "mark", "--phase", str(phase))
        self.assertEqual(code, 0, out)

    def state(self):
        return json.loads((self.wd / "state.json").read_text(encoding="utf-8"))


class TestArtifacts(Base):
    def test_valid_artifacts_pass_every_phase(self):
        self.init(mode="targeted")
        for p in vg.PHASES:
            self.write(p, make_artifact(p))
            code, out = self.check(p)
            self.assertEqual(code, 0, f"faz {p}: {out}")

    def test_placeholder_fails(self):
        self.init()
        self.write(1, make_artifact(1, {"EB-1.2": FILLER + "\nTODO: ağaç sonra yapılacak"}))
        code, out = self.check(1)
        self.assertEqual(code, 1)
        self.assertIn("TODO", out)

    def test_missing_section_fails(self):
        self.init()
        self.write(1, make_artifact(1, {"EB-1.4": None}))
        code, out = self.check(1)
        self.assertEqual(code, 1)
        self.assertIn("[EB-1.4] Bölüm yok", out)

    def test_shallow_section_fails(self):
        self.init()
        self.write(1, make_artifact(1, {"EB-1.5": "Kısa."}))
        code, out = self.check(1)
        self.assertIn("yüzeysel", out)

    def test_empty_table_cell_fails(self):
        self.init()
        table = "| Özellik | Kapsam |\n| --- | --- |\n| Bütçe |  |\n"
        self.write(1, make_artifact(1, {"EB-1.6": FILLER + "\n\n" + table}))
        code, out = self.check(1)
        self.assertEqual(code, 1)
        self.assertIn("Boş tablo hücresi", out)

    def test_missing_sources_section_fails(self):
        self.init()
        self.write(1, make_artifact(1, sources=False))
        code, out = self.check(1)
        self.assertIn("Kaynaklar", out)

    def test_mom_test_needs_eight_questions(self):
        self.init()
        qs = "\n".join(f"Bunu en son ne zaman yaşadın ({i})?" for i in range(5))
        self.write(1, make_artifact(1, {"EB-1.3": FILLER + "\n" + qs}))
        code, out = self.check(1)
        self.assertIn("En az 8", out)

    def test_mom_test_counts_near_copies_once(self):
        self.init()
        qs = "\n".join(f"{i}. Bunu en son ne zaman yaşadın (durum {i})?" for i in range(1, 9))
        self.write(1, make_artifact(1, {"EB-1.3": FILLER + "\n" + qs}))
        code, out = self.check(1)
        self.assertEqual(code, 1)
        self.assertIn("farklı soru", out)

    def test_text_copied_across_sections_fails(self):
        self.init()
        self.write(1, make_artifact(1, {"EB-1.1": FILLER, "EB-1.5": FILLER}))
        code, out = self.check(1)
        self.assertEqual(code, 1)
        self.assertIn("kopya içerik", out)

    def test_mom_test_counts_table_questions(self):
        self.init()
        rows = "\n".join(f"| {i} | {q} | Geçmiş davranış |" for i, q in enumerate(MOM_QUESTIONS, 1))
        table = "| No | Soru | Amaç |\n| --- | --- | --- |\n" + rows
        self.write(1, make_artifact(1, {"EB-1.3": FILLER + "\n\n" + table}))
        self.assertEqual(self.check(1)[0], 0, self.check(1)[1])

    def test_mom_test_catches_formal_and_conditional_forms(self):
        for q in ("Bu uygulamayı her gün kullanır mısınız?", "Bunun için aylık 5 TL öder misiniz?",
                  "Premium sürümü satın alır mıydınız?", "Ayda ne kadar öderdiniz?", "Bunu kullanacak mısın?",
                  "Bu özellik için ayda 50 TL para verir misiniz?", "Bu özelliğe gerçekten ihtiyaç duyar mısınız?",
                  "Bu fiyatı makul bulur musunuz?", "Kullanmayı düşünür müsünüz?", "Ödemeye hazır mısınız?",
                  "Böyle bir çözüm işinize yarar mı?", "Would you pay for this?",
                  "Sizce böyle bir uygulama faydalı olur mu?", "Bu özellik hayatınızı kolaylaştırır mı?",
                  "Gelecekte böyle bir uygulamaya ihtiyacınız olacak mı?", "Uygulamayı arkadaşlarınızla paylaşır mısınız?",
                  "Bu uygulamayı arkadaşlarınıza gösterir misiniz?", "Böyle bir özelliği bekler misiniz?",
                  "Bu fiyat size makul gelir mi?", "İster misiniz?", "Rakipten bize geçer misiniz?",
                  "Bu uygulama için ödeme yapar mısınız?", "Böyle bir uygulamayla ilgilenir misiniz?",
                  "Bu hizmete ayda 50 TL verir misiniz?", "Premium sürüme yükseltir misiniz?", "Ödemeye hazır olur musunuz?",
                  "Böyle bir uygulamaya ayda ne kadar ödersiniz?", "Hangi özellikleri görmek istersiniz?",
                  "Hangi özellik olsa uygulamayı kullanırsınız?", "Kaç arkadaşınıza önerirsiniz?",
                  "Böyle bir uygulama size yardımcı olur mu?", "Bu uygulama size yardımcı olur mu?",
                  "Bu uygulamaya ödeme bilgilerinizi verir misiniz?", "Böyle bir uygulamaya kart bilgilerinizi verir misiniz?",
                  "Böyle bir uygulama olsa ona güvenir misiniz?", "Böyle bir uygulama olsa randevularınızı takip eder misiniz?",
                  "Diyelim ki uygulama çıktı, ilk hafta kaç kez girer misiniz?", "Böyle bir uygulama olsa her gün açar mısınız?",
                  "Bu uygulamaya ayda bir kahve parasını verir misiniz?", "Bu hizmetin ücretini verir misiniz?",
                  "Bu hizmet için aylık ücretinizi verir misiniz?", "Bu uygulama için ödemenizi yapar mısınız?"):
            self.assertTrue(vg.is_hypothetical(q), q)

    def test_mom_test_does_not_flag_honest_questions(self):
        for q in MOM_QUESTIONS + [
                "Bunu hiç kullandın mı?", "En son ne zaman satın aldın?", "Geçen ay ne kadar ödediniz?",
                "Geçen ay ödenecek miktarı nasıl takip ettiniz?", "Kararı kullanıcılar mı yoksa yöneticiler mi veriyor?",
                "Daha önce denediğiniz alternatifler mi pahalıydı?", "Geçen hafta alacaklar müşteriden tahsil edilirken ne yaşadınız?",
                "Şu anda bir uygulama kullanıyor musunuz?", "Yiyecek mi içecek mi aldınız?", "Ödemeler mi gecikti?",
                "Son seferi bana anlatır mısınız?", "Ekranınızı gösterir misiniz?", "Bir örnek verir misiniz?",
                "Eskiden ne yapardınız?", "Kendinizden biraz bahseder misiniz?", "Biraz daha detay verir misiniz?",
                "Ne demek istediğinizi açar mısınız?", "Kullandığınız uygulamayı söyleyebilir misiniz?",
                "Son faturanızı kontrol edebilir misiniz?", "Harcama notlarınıza birlikte bakar mısınız?",
                "O günü detaylandırır mısınız?", "Ekran görüntüsünü atar mısınız?", "Deneyiminizi paylaşır mısınız?",
                "Kullandığınız uygulamayı gösterir misiniz?", "Bu sorun ayda kaç kez olur?",
                "Böyle bir durumu en son ne zaman yaşadınız, anlatır mısınız?", "Son ödemeyi nasıl yaptığınızı gösterir misiniz?",
                "Ödeme yaparken en son ne sorun yaşadınız?", "Böyle bir hizmete daha önce para verdiniz mi?",
                "Böyle bir hatayı en son ne zaman gördünüz?", "Sizce o gün neden bu kararı verdiniz?",
                "Böyle bir hizmetten haberdar mısınız?", "Böyle bir durumda örnek verir misiniz?",
                "Sizce bu konuda yardımcı olur musunuz?", "Ödemelerinizden örnek verir misiniz?",
                "Bu konuda bilgi verir misiniz?", "Ödeme sürecinizle ilgili bilgi verir misiniz?", "Ödeme ekranını bana gösterir misiniz?",
                "Paradan tasarruf ettiğiniz son ayı anlatır mısınız?", "Kartınızdan ödeme nasıl çekiliyor, anlatır mısınız?"]:
            self.assertFalse(vg.is_hypothetical(q), q)

    def test_bold_na_in_mandatory_section_fails(self):
        self.init()
        na = "**N/A:** Rakip analizi bu proje için uygulanamaz çünkü pazar yeni ve doğrudan rakip yok; dolaylı çözümler de yok sayılabilir."
        self.write(1, make_artifact(1, {"EB-1.4": na}))
        self.assertIn("N/A olamaz", self.check(1)[1])

    def test_empty_section_cannot_borrow_next_heading(self):
        self.init()
        self.write(1, make_artifact(1, {"EB-1.7": ""}))
        self.assertIn("[EB-1.7] Bölüm yüzeysel", self.check(1)[1])
        self.assertEqual(vg.split_sections("## [EB-1.7] V\n### Kaynaklar ve varsayımlar\n- a")["EB-1.7"], "")
        self.assertIn("abonelik", vg.split_sections("## [EB-2.1] G\ngiriş\n### Gelir kaynakları\nabonelik ve reklam")["EB-2.1"])

    def test_na_without_colon_and_region_code(self):
        self.init()
        for na in ("N/A — Rakip analizi bu proje için uygulanamaz çünkü pazar yeni ve doğrudan rakip yok; dolaylı çözümler de yok.",
                   "Uygulanamaz. Rakip analizi bu proje için uygulanamaz çünkü pazar yeni ve doğrudan rakip yok; dolaylı çözümler de yok."):
            self.write(1, make_artifact(1, {"EB-1.4": na}))
            self.assertIn("N/A olamaz", self.check(1)[1], na)
        self.assertIsNone(vg.NA_RE.match("- NA: 9,99 USD/ay (Kuzey Amerika)"))
        for text in ("Uygulanamaz düzenlemeler (COPPA, HIPAA) tablonun sonunda listelenmiştir.",
                     "Uygulanamaz durumlar şunlardır: a", "N/A olarak işaretlenen satır yoktur."):
            self.assertIsNone(vg.NA_RE.match(text), text)
        self.assertTrue(vg.NA_RE.match("**N/A** Rakip yok"))
        for na in ("N/A\n\nRakip analizi bu proje için uygulanamaz çünkü pazar yeni ve doğrudan rakip yok; dolaylı çözüm de yok.",
                   "Uygulanamaz çünkü pazar yeni ve doğrudan rakip yok; dolaylı çözümler de yok sayılabilir, bu yüzden boş."):
            self.write(1, make_artifact(1, {"EB-1.4": na}))
            self.assertIn("N/A olamaz", self.check(1)[1], na)

    def test_na_on_its_own_line_in_allowed_section(self):
        self.init(mode="targeted")
        self.write(3, make_artifact(3, {"EB-3.6": "N/A\n\nÜrün kurumsal bir iç araçtır; oyunlaştırma çalışan üzerinde baskı yaratır ve iş hedefiyle çelişir."}))
        self.assertEqual(self.check(3)[0], 0, self.check(3)[1])

    def test_short_rows_and_filler_cells_are_empty(self):
        table = ("| Ekran | Yükleniyor | Boş | Hata |\n| --- | --- | --- | --- |\n| Ana | İskelet |\n"
                 "| Rapor | &nbsp; | ** | -- |\n| Ayar | a | b | c |\n")
        self.assertEqual(vg.find_empty_table_cells(table), [3, 4])

    def test_localized_text_is_not_a_placeholder(self):
        self.assertEqual(vg.find_placeholders('es-ES: "Ver todo"; pt-BR: Todo o seu dinheiro; maske 5XX XXX XX XX'), [])
        self.assertEqual(vg.find_placeholders("TODO: yaz"), ["TODO"])

    def test_table_cells_with_code_and_without_leading_pipe(self):
        self.assertEqual(vg.find_empty_table_cells("| A | B |\n| --- | --- |\n| Premium | `isPremium || inTrial` |\n"), [])
        self.assertEqual(vg.find_empty_table_cells("Ekran | Yükleniyor | Boş\n--- | --- | ---\nAna |  | x\n"), [3])

    def test_audit_parsing(self):
        self.init(mode="targeted", phases="1")
        self.write(1, make_artifact(1))
        ids = list(vg.PHASES[1]["sections"])
        p = self.wd / "audits" / "phase-1.md"
        rows = "\n".join(f"| **{i}** | **PASS** | kanıt §{i} |" for i in ids)
        p.write_text(f"**GENEL KARAR**: PASS\n\n| Kriter | Durum | Kanıt |\n| --- | --- | --- |\n{rows}\n", encoding="utf-8")
        self.assertEqual(self.check(1, "--with-audit")[0], 0, self.check(1, "--with-audit")[1])
        p.write_text("GENEL KARAR: PASS\n\n| Kriter | Durum | Kanıt |\n| --- | --- | --- |\n| "
                     + ", ".join(ids) + " | PASS | hepsi tamam |\n", encoding="utf-8")
        self.assertIn("kendi satırında", self.check(1, "--with-audit")[1])

    def test_mom_test_rejects_hypothetical_question(self):
        self.init()
        qs = MOM_QUESTIONS + ["Böyle bir uygulamayı kullanır mısın?"]
        self.write(1, make_artifact(1, {"EB-1.3": FILLER + "\n" + "\n".join(qs)}))
        code, out = self.check(1)
        self.assertIn("Varsayımsal", out)

    def test_na_only_where_allowed(self):
        self.init(mode="targeted")
        just = "N/A: Ürün kurumsal bir iç araçtır; oyunlaştırma çalışan üzerinde baskı yaratır ve iş hedefiyle çelişir, bu yüzden bilinçli olarak kapsam dışıdır."
        self.write(3, make_artifact(3, {"EB-3.6": just}))
        self.assertEqual(self.check(3)[0], 0)
        self.write(3, make_artifact(3, {"EB-3.7": just}))
        code, out = self.check(3)
        self.assertIn("N/A olamaz", out)
        self.write(3, make_artifact(3, {"EB-3.6": "N/A: gerek yok"}))
        self.assertIn("gerekçesi çok kısa", self.check(3)[1])


class TestEconomics(Base):
    def setUp(self):
        super().setUp()
        self.init(mode="targeted")

    def econ(self, block):
        self.write(2, make_artifact(2, {"EB-2.3": FILLER + "\n\n" + block}))
        return self.check(2)

    def test_viable_passes(self):
        self.assertEqual(self.econ(economics_block())[0], 0)

    def test_viable_claim_below_three_fails(self):
        code, out = self.econ(economics_block(cpi="2.10", conv="0.06"))
        self.assertEqual(code, 1)
        self.assertIn("< 3.0", out)

    def test_not_viable_is_blocked_decision(self):
        code, out = self.econ(economics_block(cpi="2.10", conv="0.06", verdict="NOT_VIABLE"))
        self.assertEqual(code, 2, out)
        self.assertIn("Kullanıcı kararı", out)

    def test_inflated_ltv_detected(self):
        code, out = self.econ(economics_block(ltv=200.0))
        self.assertEqual(code, 1)
        self.assertIn("NET_LTV tutarsız", out)

    def test_missing_block_fails(self):
        code, out = self.econ("Tablo yok.")
        self.assertIn("eb-economics", out)

    def test_pessimistic_ratio_required_and_bounded(self):
        code, out = self.econ(economics_block(pess="0.6"))
        self.assertIn("Kötümser", out)

    def test_reference_example_is_consistent(self):
        ref = (ROOT / "references" / "05-state-schema-and-gates.md").read_text(encoding="utf-8")
        block = re.search(r"```eb-economics\n.*?```", ref, re.DOTALL).group(0)
        code, out = self.econ(block)
        # The documented example is intentionally NOT_VIABLE: arithmetic must hold, outcome = user decision.
        self.assertEqual(code, 2, out)

    def test_stacked_tolerance_cannot_cross_threshold(self):
        block = raw_economics(**SUB_INPUTS, CPI="2.1", INSTALL_TO_PAID_CONVERSION="0.064522", NET_LTV="93.89",
                              CAC="30.95", LTV_CAC_RATIO="3.03", PESSIMISTIC_LTV_CAC_RATIO="1.1",
                              UNIT_ECONOMICS_VERDICT="VIABLE")
        code, out = self.econ(block)
        self.assertEqual(code, 1, out)

    def test_subscription_cannot_skip_recompute(self):
        kv = dict(SUB_INPUTS)
        del kv["VAT_RATE"]
        block = raw_economics(**kv, LTV_METHOD="aylık net gelir x dönem", CPI="2.10", INSTALL_TO_PAID_CONVERSION="0.06",
                              NET_LTV="250", CAC="35", LTV_CAC_RATIO="7.14", PESSIMISTIC_LTV_CAC_RATIO="2.0",
                              UNIT_ECONOMICS_VERDICT="VIABLE")
        code, out = self.econ(block)
        self.assertEqual(code, 1)
        self.assertIn("VAT_RATE", out)

    def test_organic_path_is_still_checked(self):
        block = raw_economics(MODEL_TYPE="one_time", LTV_METHOD="tek seferlik satış", CPI="0",
                              ORGANIC_ONLY_JUSTIFICATION="topluluk", INSTALL_TO_PAID_CONVERSION="0.05",
                              NET_LTV="-40", CAC="999", UNIT_ECONOMICS_VERDICT="VIABLE")
        code, out = self.econ(block)
        self.assertEqual(code, 1)
        self.assertIn("pozitif değil", out)
        self.assertIn("CAC 0 olmalı", out)
        self.assertIn("PESSIMISTIC_NET_LTV", out)
        ok = raw_economics(MODEL_TYPE="one_time", LTV_METHOD="tek seferlik satış, iade düşülmüş", CPI="0",
                           ORGANIC_ONLY_JUSTIFICATION="mevcut 40 bin kişilik bülten", INSTALL_TO_PAID_CONVERSION="0.05",
                           NET_LTV="4.20", CAC="0", PESSIMISTIC_NET_LTV="2.10", UNIT_ECONOMICS_VERDICT="VIABLE")
        self.assertEqual(self.econ(ok)[0], 0)

    def test_single_block_only(self):
        code, out = self.econ(economics_block() + "\n" + economics_block(verdict="NOT_VIABLE"))
        self.assertIn("Tam olarak bir", out)

    def test_non_finite_and_negative_values_rejected(self):
        block = raw_economics(**SUB_INPUTS, CPI="1.20", INSTALL_TO_PAID_CONVERSION="0.05", NET_LTV="89.50", CAC="24.00",
                              LTV_CAC_RATIO="3.73", PESSIMISTIC_LTV_CAC_RATIO="nan", UNIT_ECONOMICS_VERDICT="VIABLE")
        self.assertIn("PESSIMISTIC_LTV_CAC_RATIO zorunlu", self.econ(block)[1])
        kv = dict(SUB_INPUTS, VARIABLE_COST_PER_PERIOD="-3.00")
        block = raw_economics(**kv, CPI="2.10", INSTALL_TO_PAID_CONVERSION="0.05", NET_LTV="137.10", CAC="42.00",
                              LTV_CAC_RATIO="3.26", PESSIMISTIC_LTV_CAC_RATIO="1.2", UNIT_ECONOMICS_VERDICT="VIABLE")
        self.assertIn("negatif olamaz", self.econ(block)[1])

    def test_ambiguous_thousands_rejected_clearly(self):
        block = raw_economics(**SUB_INPUTS, CPI="60,00", INSTALL_TO_PAID_CONVERSION="0,05", NET_LTV="89,50", CAC="1.200",
                              LTV_CAC_RATIO="0,07", PESSIMISTIC_LTV_CAC_RATIO="0,05", UNIT_ECONOMICS_VERDICT="NOT_VIABLE")
        self.assertIn("Belirsiz sayı", self.econ(block)[1])

    def test_turkish_number_format(self):
        self.assertEqual(vg._num({"K": "1.357,90"}, "K"), 1357.90)
        self.assertEqual(vg._num({"K": "1,357.90"}, "K"), 1357.90)
        self.assertEqual(vg._num({"K": "149,99"}, "K"), 149.99)
        self.assertEqual(vg._num({"K": "₺ 89,50"}, "K"), 89.50)

    def test_stale_or_missing_date_fails(self):
        self.write(2, make_artifact(2, {"date": "2020-01-01"}))
        self.assertIn("günden eski", self.check(2)[1])
        self.write(2, make_artifact(2, dated=False))
        self.assertIn("Doğrulama tarihi", self.check(2)[1])
        text = make_artifact(2, dated=False).replace("# Faz 2", f"**Doğrulama tarihi:** {TODAY}\n\n# Faz 2", 1)
        self.write(2, text)
        self.assertEqual(self.check(2)[0], 0)


class TestAso(Base):
    def setUp(self):
        super().setUp()
        self.init(mode="targeted")

    def aso(self, block):
        self.write(7, make_artifact(7, {"EB-7.3": FILLER + "\n\n" + block}))
        return self.check(7)

    def test_valid_aso_passes(self):
        self.assertEqual(self.aso(ASO_OK)[0], 0)

    def test_keyword_limit_counts_bytes(self):
        kw = ",".join(["şöğüç"] * 15)  # 89 characters, 164 bytes
        self.assertLessEqual(len(kw), 100)
        code, out = self.aso(ASO_OK.replace(
            "bütçe,tasarruf,harcama,gider,para,finans,kumbara,hedef,fatura,maaş", kw))
        self.assertIn("bayt", out)

    def test_space_after_comma_and_duplicates(self):
        code, out = self.aso(ASO_OK.replace("bütçe,tasarruf", "bütçe, tasarruf,bütçe"))
        self.assertIn("boşluk", out)
        self.assertIn("tekrar", out)

    def test_title_too_long(self):
        code, out = self.aso(ASO_OK.replace("PLAY_TITLE: Birikim: Bütçe ve Tasarruf",
                                            "PLAY_TITLE: Birikim: Bütçe, Tasarruf ve Harcama Takibi"))
        self.assertIn("PLAY_TITLE", out)

    def test_platform_case_is_normalised(self):
        errs = vg.check_aso("```eb-aso\nLOCALE: tr-TR\n```\n", ["iOS", "Android"])
        self.assertTrue(any("IOS_APP_NAME" in e for e in errs))
        self.assertTrue(any("PLAY_TITLE" in e for e in errs))

    def test_required_fields_follow_platforms(self):
        block = "```eb-aso\nLOCALE: tr-TR\nPLAY_TITLE: Birikim\nPLAY_SHORT_DESCRIPTION: Bütçe kur ve biriktir.\n```\n"
        self.assertIn("IOS_APP_NAME", self.aso(block)[1])


class TestPreauditAndEvidence(Base):
    def test_preaudit_needs_thirty_rows_and_no_fail(self):
        self.init(mode="targeted")
        self.write(6, make_artifact(6, {"EB-6.4": FILLER + "\n\n" + preaudit_rows(12)}))
        self.assertIn("en az 30", self.check(6)[1])
        self.write(6, make_artifact(6, {"EB-6.4": FILLER + "\n\n" + preaudit_rows(39, "FAIL")}))
        self.assertIn("FAIL/başarısız madde", self.check(6)[1])
        for bad in ("| X40 | Gizlilik manifesti | FAIL", "| X40 | Gizlilik manifesti | **FAIL** | Manifest eksik |",
                    "| X40 | Gizlilik manifesti | FAIL ❌ | Manifest eksik |", "| X40 | Gizlilik manifesti | FAILED | x |",
                    "| X40 | Gizlilik manifesti | Durum: FAIL | x |", "| X40 | Gizlilik manifesti | Başarısız | x |",
                    "| X40 | Gizlilik manifesti | ✗ | x |", "| X40 | Gizlilik manifesti | NOT PASS | x |"):
            self.write(6, make_artifact(6, {"EB-6.4": FILLER + "\n\n" + preaudit_rows(39) + "\n" + bad}))
            self.assertIn("FAIL/başarısız madde", self.check(6)[1], bad)
        self.write(6, make_artifact(6, {"EB-6.4": FILLER + "\n\n" + preaudit_rows(35, "**PASS**")}))
        self.assertEqual(self.check(6)[0], 0)

    def test_preaudit_reads_only_the_status_cell(self):
        self.init(mode="targeted")
        rows = preaudit_rows(39).replace("Durum |", "Durum (PASS/FAIL/PLANNED/N/A) |")
        for ev in ("1320×2868 boyutunda yüklendi", "ANR oranı eşiğin altında kaldı", "Ödeme başarısız olduğunda hata gösteriliyor",
                   "fail-safe çevrimdışı mod"):
            body = rows.replace("Release build 5 üzerinde doğrulandı", ev)
            self.write(6, make_artifact(6, {"EB-6.4": FILLER + "\n\n" + body}))
            self.assertEqual(self.check(6)[0], 0, ev)
        self.write(6, make_artifact(6, {"EB-6.4": FILLER + "\n\n" + rows + "\n| X40 | Manifest | FAIL | eksik |"}))
        self.assertIn("(X40)", self.check(6)[1])

    def test_preaudit_header_variants_and_legend(self):
        body = "\n".join(f"| X{i:02d} | {'Başarısız ödeme akışı' if i == 7 else 'madde'} {i} | PASS | kanıt {i} |" for i in range(1, 36))
        for head in ("| Kimlik | Madde | Kontrol durumu | Kanıt |", "| Kimlik | Madde | Kontrol | Kanıt |"):
            self.assertEqual(vg.check_store_preaudit(f"{head}\n| --- | --- | --- | --- |\n{body}"), [], head)
        two = "\n".join(f"| X{i:02d} | m{i} | testler geçti | PASS |" for i in range(1, 36))
        self.assertEqual(vg.check_store_preaudit("| Kimlik | Madde | Sonuç | Durum |\n| --- | --- | --- | --- |\n" + two), [])
        std = "| Kimlik | Madde | Durum | Kanıt |\n| --- | --- | --- | --- |\n" + body
        legend = "| Kod | Durum | Anlamı |\n| --- | --- | --- |\n| P | PASS | geçti |\n| F | FAIL | kaldı |\n| N | N/A | yok |\n\n"
        self.assertEqual(vg.check_store_preaudit(legend + std), [])
        category = "| Kimlik | Madde | Durum | Kanıt |\n| --- | --- | --- | --- |\n| Y1 | a | PASS | k |\n| Y2 | b | FAIL | k |\n| Y3 | c | N/A | k |\n\n"
        self.assertIn("(Y2)", vg.check_store_preaudit(category + std)[0])
        grouped = "| Kimlik | Madde | Durum | Kanıt / Açıklama |\n| --- | --- | --- | --- |\n" + "\n".join(
            f"| C{i:02d} | ortak {i} | {st} | not {i} |" for i, st in enumerate(("FAIL", "PASS", "N/A", "PLANNED"), 1))
        self.assertIn("(C01)", vg.check_store_preaudit(grouped + "\n\n" + std)[0])
        for lg in ("| Kod | Kontrol durumu | Anlamı |\n| --- | --- | --- |\n| P | PASS | geçti |\n| F | FAIL | kaldı |\n| N | N/A | yok |\n\n",
                   "| Kod | Durum | Anlamı | Kanıt beklentisi |\n| --- | --- | --- | --- |\n| P | PASS | geçti | ekran |\n"
                   "| F | FAIL | kaldı | log |\n| N | N/A | yok | gerekçe |\n\n"):
            self.assertEqual(vg.check_store_preaudit(lg + std), [], lg)
        platform = ("| Gereksinim | Durum | Açıklama |\n| --- | --- | --- |\n| targetSdk | PASS (targetSdk 36) | a |\n"
                    "| Play Billing | FAIL (v7.1.1) | b |\n| 16 KB sayfa | N/A | c |\n| Xcode | PASS (Xcode 26.1) | d |\n\n")
        self.assertIn("(Play Billing)", vg.check_store_preaudit(platform + std)[0])
        fixed = std.replace("| X03 | madde 3 | PASS |", "| X03 | madde 3 | PASS (önceki ❌ düzeltildi) |")
        self.assertEqual(vg.check_store_preaudit(fixed), [])

    def test_evidence_commands_must_pair_with_exit_codes(self):
        self.init("--code", mode="targeted", phases="5")
        self.write(5, make_artifact(5))
        ev = self.wd / "evidence" / "phase-5.md"
        ev.write_text("$ ./gradlew test\nBUILD FAILED\n$ echo done\nEXIT_CODE: 0\nEXIT_CODE: 0\n", encoding="utf-8")
        code, out = self.check(5)
        self.assertEqual(code, 1)
        self.assertIn("gradlew test", out)

    def test_evidence_required_when_code_in_scope(self):
        self.init("--code", mode="targeted", phases="5,6")
        self.write(5, make_artifact(5))
        self.assertIn("kanıt dosyası yok", self.check(5)[1])
        ev = self.wd / "evidence" / "phase-5.md"
        ev.write_text("$ ./gradlew test\nBUILD FAILED\nEXIT_CODE: 1\n", encoding="utf-8")
        self.assertIn("başarısız komut", self.check(5)[1])
        ev.write_text("$ ./gradlew test\nBUILD SUCCESSFUL\nEXIT_CODE: 0\n$ ./gradlew lint\n", encoding="utf-8")
        self.assertIn("EXIT_CODE", self.check(5)[1])
        ev.write_text("$ ./gradlew test\nBUILD SUCCESSFUL\nEXIT_CODE: 0\n", encoding="utf-8")
        self.assertEqual(self.check(5)[0], 0)


class TestMarkAndGates(Base):
    def test_mark_requires_fresh_passing_audit(self):
        self.init()
        self.write(1, make_artifact(1))
        code, out = run("--dir", str(self.wd), "mark", "--phase", "1")
        self.assertEqual(code, 1)
        self.assertIn("denetim raporu yok", out)
        self.assertEqual(self.state()["phases"]["1"]["status"], "FAILED_REMEDIATING")
        ids = list(vg.PHASES[1]["sections"])
        self.audit("phase-1", ids, age=3600)  # older than artifact
        self.assertIn("eski", run("--dir", str(self.wd), "mark", "--phase", "1")[1])
        self.audit("phase-1", ids, verdict="FAIL")
        self.assertEqual(run("--dir", str(self.wd), "mark", "--phase", "1")[0], 1)
        self.audit("phase-1", ids[:-1])  # one id missing
        self.assertIn(ids[-1], run("--dir", str(self.wd), "mark", "--phase", "1")[1])
        self.audit("phase-1", ids)
        self.assertEqual(run("--dir", str(self.wd), "mark", "--phase", "1")[0], 0)
        st = self.state()
        self.assertEqual(st["phases"]["1"]["status"], "VERIFIED_PASS")
        self.assertEqual(st["current_phase"], 2)

    def test_loop_limit_blocks(self):
        self.init()
        self.write(1, make_artifact(1, {"EB-1.2": "TODO"}))
        codes = [run("--dir", str(self.wd), "mark", "--phase", "1")[0] for _ in range(vg.MAX_ATTEMPTS)]
        self.assertEqual(codes[:-1], [1] * (vg.MAX_ATTEMPTS - 1))
        self.assertEqual(codes[-1], 2)
        self.assertEqual(self.state()["phases"]["1"]["status"], "BLOCKED_LOOP_LIMIT")

    def test_phase5_blocked_before_gate_a_in_full_mode(self):
        self.init()
        self.write(5, make_artifact(5))
        self.assertIn("Gate A", self.check(5)[1])

    def test_gate_a_flow(self):
        self.init()
        code, out = run("--dir", str(self.wd), "mark", "--gate", "a")
        self.assertEqual(code, 1)
        for p in (1, 2, 3, 4):
            self.pass_phase(p)
        self.assertIn("gate-a.md", run("--dir", str(self.wd), "mark", "--gate", "a")[1])
        self.audit("gate-a", vg.GATE_RUBRIC["a"])
        self.assertEqual(run("--dir", str(self.wd), "mark", "--gate", "a")[0], 0)
        self.assertEqual(self.state()["gate_a_status"], "PASS")
        self.write(5, make_artifact(5))
        self.assertEqual(self.check(5)[0], 0)

    def test_final_partial_with_external_blocker(self):
        self.init(mode="targeted", phases="6,7")
        self.pass_phase(6)
        self.write(7, make_artifact(7))
        self.audit("phase-7", list(vg.PHASES[7]["sections"]), verdict="PARTIAL", row_status={"EB-7.6": "PARTIAL"})
        code, out = run("--dir", str(self.wd), "mark", "--phase", "7", "--blocked",
                        "Play Console kimlik doğrulaması ve mağaza gönderimi kullanıcı tarafından yapılmalı")
        self.assertEqual(code, 2, out)
        self.assertEqual(self.state()["phases"]["7"]["status"], "BLOCKED_EXTERNAL")
        self.audit("final", vg.GATE_RUBRIC["final"])
        code, out = run("--dir", str(self.wd), "mark", "--gate", "final")
        self.assertEqual(code, 2, out)
        self.assertEqual(self.state()["final_audit_status"], "PARTIAL")

    def test_final_full_pass(self):
        self.init(mode="targeted", phases="8")
        self.pass_phase(8)
        self.audit("final", vg.GATE_RUBRIC["final"])
        self.assertEqual(run("--dir", str(self.wd), "mark", "--gate", "final")[0], 0)

    def test_legacy_cli_and_status(self):
        self.init(mode="targeted", phases="1")
        self.write(1, make_artifact(1))
        self.assertEqual(run("--dir", str(self.wd), "--phase", "1")[0], 0)
        code, out = run("--dir", str(self.wd), "status")
        self.assertEqual(code, 0)
        self.assertIn("Sıradaki: Faz 1", out)

    def test_blocked_requires_finished_work(self):
        reason = "Gerçek cihaz testi insan tarafından yapılmalı"
        self.init(mode="targeted", phases="6,7")
        code, out = run("--dir", str(self.wd), "mark", "--phase", "6", "--blocked", reason)
        self.assertEqual(code, 1)
        self.assertIn("yapılamaz", out)
        self.write(6, make_artifact(6))
        code, out = run("--dir", str(self.wd), "mark", "--phase", "6", "--blocked", reason)
        self.assertIn("denetim raporu yok", out)
        self.audit("phase-6", list(vg.PHASES[6]["sections"]), verdict="FAIL")
        self.assertEqual(run("--dir", str(self.wd), "mark", "--phase", "6", "--blocked", reason)[0], 1)
        self.assertEqual(self.state()["phases"]["6"]["status"], "PENDING")

    def test_blocked_cannot_relabel_loop_limit_or_pass(self):
        reason = "Gerçek cihaz testi insan tarafından yapılmalı"
        self.init(mode="targeted", phases="7,8")
        self.write(7, make_artifact(7, {"EB-7.1": "TODO"}))
        for _ in range(vg.MAX_ATTEMPTS):
            run("--dir", str(self.wd), "mark", "--phase", "7")
        self.assertEqual(self.state()["phases"]["7"]["status"], "BLOCKED_LOOP_LIMIT")
        self.assertIn("değiştirilemez", run("--dir", str(self.wd), "mark", "--phase", "7", "--blocked", reason)[1])
        self.pass_phase(8)
        self.assertIn("değiştirilemez", run("--dir", str(self.wd), "mark", "--phase", "8", "--blocked", reason)[1])

    def test_gate_rechecks_phase_audit_after_edit(self):
        self.init()
        for p in (1, 2, 3, 4):
            self.pass_phase(p)
        art = self.wd / "artifacts" / vg.PHASES[3]["file"]
        art.write_text(art.read_text(encoding="utf-8").replace("Etik korumalar", "Etik korumalar (revize)"), encoding="utf-8")
        t = time.time() + 5
        os.utime(art, (t, t))
        p = self.wd / "audits" / "gate-a.md"
        p.write_text(audit_text("gate-a", vg.GATE_RUBRIC["a"]), encoding="utf-8")
        os.utime(p, (t + 5, t + 5))
        code, out = run("--dir", str(self.wd), "mark", "--gate", "a")
        self.assertEqual(code, 1)
        self.assertIn("[Faz 3]", out)

    def test_gate_rejects_hand_edited_state(self):
        self.init()
        st = self.state()
        for p in (1, 2, 3, 4):
            self.write(p, make_artifact(p))
            st["phases"][str(p)]["status"] = "VERIFIED_PASS"
        (self.wd / "state.json").write_text(json.dumps(st), encoding="utf-8")
        self.audit("gate-a", vg.GATE_RUBRIC["a"])
        code, out = run("--dir", str(self.wd), "mark", "--gate", "a")
        self.assertEqual(code, 1)
        self.assertIn("denetim raporu yok", out)
        self.assertIn("mark", out)

    def test_full_mode_orders_gate_a_before_later_phases(self):
        self.init("--code")
        self.write(6, make_artifact(6))
        self.assertIn("Gate A PASS olmadan Faz 6", self.check(6)[1])
        for p in (1, 2, 3, 4):
            self.pass_phase(p)
        self.assertIn("Sıradaki: Gate A", run("--dir", str(self.wd), "status")[1])

    def test_init_validates_mode_and_platforms(self):
        code, out = run("--dir", str(self.wd), "init", "--project", "X", "--mode", "full_v1", "--phases", "5-8")
        self.assertEqual(code, 1)
        self.assertIn("targeted", out)
        code, out = run("--dir", str(self.wd), "init", "--project", "X", "--platforms", "iOS,web")
        self.assertEqual(code, 1)
        code, out = run("--dir", str(self.wd), "init", "--project", "X", "--platforms", "iOS,Android")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.state()["context"]["platforms"], ["ios", "android"])

    def mark(self, *args):
        return run("--dir", str(self.wd), "mark", *args)

    def test_scope_fields_cannot_be_hand_edited(self):
        self.init("--code")
        st = self.state()
        st["target_phases"] = [1, 2, 3, 4]
        (self.wd / "state.json").write_text(json.dumps(st), encoding="utf-8")
        code, out = run("--dir", str(self.wd), "status")
        self.assertEqual(code, 1)
        self.assertIn("çelişiyor", out)
        st = json.loads(json.dumps(self.state()))
        st["target_phases"] = [1, 2, 3, 4, 5, 6, 7, 8]
        st["context"]["code_in_scope"] = False
        (self.wd / "state.json").write_text(json.dumps(st), encoding="utf-8")
        self.assertIn("rescope", run("--dir", str(self.wd), "status")[1])

    def test_rescope_is_explicit_and_logged(self):
        self.init(mode="targeted", phases="6,7", )
        code, out = run("--dir", str(self.wd), "rescope", "--phases", "6", "--code",
                        "--reason", "Kullanıcı Faz 7'yi sonraki sürüme erteledi, kod kapsama alındı")
        self.assertEqual(code, 0, out)
        st = self.state()
        self.assertEqual(st["phases"]["7"]["status"], "NOT_IN_SCOPE")
        self.assertTrue(st["context"]["code_in_scope"])
        self.assertEqual(len(st["scope_history"]), 1)
        self.assertEqual(run("--dir", str(self.wd), "status")[0], 0)

    def test_loop_limit_needs_user_decision(self):
        self.init(mode="targeted", phases="1")
        self.write(1, make_artifact(1, {"EB-1.2": "TODO"}))
        for _ in range(vg.MAX_ATTEMPTS):
            self.mark("--phase", "1")
        self.pass_ready = make_artifact(1)
        self.write(1, self.pass_ready)
        self.audit("phase-1", list(vg.PHASES[1]["sections"]))
        code, out = self.mark("--phase", "1")
        self.assertEqual(code, 1)
        self.assertIn("kullanıcı kararı gerekli", out)
        self.assertEqual(self.state()["phases"]["1"]["attempts"], vg.MAX_ATTEMPTS)
        code, out = self.mark("--phase", "1", "--user-decision", "Kullanıcı kök neden raporunu okudu, kapsamı daraltarak devam dedi")
        self.assertEqual(code, 0, out)
        hist = [h["result"] for h in self.state()["phases"]["1"]["history"]]
        self.assertIn("USER_DECISION", hist)

    def not_viable(self, cpi="2.10", pess="1.40"):
        art = make_artifact(2, {"EB-2.3": FILLER + "\n\n" + economics_block(cpi=cpi, conv="0.06", verdict="NOT_VIABLE", pess=pess)})
        self.write(2, art)
        self.audit("phase-2", list(vg.PHASES[2]["sections"]))

    def test_not_viable_accepted_by_user_passes_gates(self):
        self.init(mode="targeted", phases="2")
        self.not_viable()
        self.assertEqual(self.mark("--phase", "2")[0], 2)
        self.assertEqual(self.state()["phases"]["2"]["status"], "BLOCKED_DECISION")
        code, out = self.mark("--phase", "2", "--accept-not-viable", "Kullanıcı: 'bu rakamlarla devam, organik büyümeyi deneyeceğiz'")
        self.assertEqual(code, 0, out)
        self.audit("final", vg.GATE_RUBRIC["final"])
        self.assertEqual(self.mark("--gate", "final")[0], 0)

    def test_user_decision_is_not_acceptance(self):
        self.init(mode="targeted", phases="2")
        self.not_viable()
        self.mark("--phase", "2")
        code, out = self.mark("--phase", "2", "--user-decision", "Kullanıcı fiyatı artırıp yeniden hesaplamamızı istedi")
        self.assertEqual(code, 2, out)  # still NOT_VIABLE: back to the user, not closed on their behalf
        self.assertEqual(self.state()["phases"]["2"]["status"], "BLOCKED_DECISION")

    def test_acceptance_is_bound_to_the_numbers(self):
        self.init(mode="targeted", phases="2")
        self.not_viable()
        self.mark("--phase", "2")
        self.assertEqual(self.mark("--phase", "2", "--accept-not-viable", "Kullanıcı bu rakamlarla bilerek devam dedi")[0], 0)
        time.sleep(1.1)
        self.not_viable(cpi="9.00", pess="0.40")  # much worse numbers, re-audited
        code, out = self.mark("--phase", "2")
        self.assertEqual(code, 2, out)
        self.assertEqual(self.state()["phases"]["2"]["status"], "BLOCKED_DECISION")
        self.assertIn("Faz 2", run("--dir", str(self.wd), "check", "--gate", "final")[1])

    def test_accept_not_viable_needs_a_not_viable_result(self):
        self.init(mode="targeted", phases="2")
        self.assertIn("yalnızca Faz 2 BLOCKED_DECISION", self.mark("--phase", "2", "--accept-not-viable", "x" * 25)[1])
        self.not_viable()
        self.mark("--phase", "2")
        self.write(2, make_artifact(2))  # model changed: now VIABLE
        self.assertIn("NOT_VIABLE sonucu yok", self.mark("--phase", "2", "--accept-not-viable", "x" * 25)[1])

    def test_failed_remark_invalidates_gates(self):
        self.init()
        for p in (1, 2, 3, 4):
            self.pass_phase(p)
        self.audit("gate-a", vg.GATE_RUBRIC["a"])
        self.assertEqual(self.mark("--gate", "a")[0], 0)
        self.write(3, make_artifact(3, {"EB-3.7": "Kısa etik notu."}))
        self.audit("phase-3", list(vg.PHASES[3]["sections"]))
        self.assertEqual(self.mark("--phase", "3")[0], 1)
        self.assertEqual(self.state()["gate_a_status"], "PENDING")
        self.write(5, make_artifact(5))
        self.assertIn("Gate A PASS olmadan", self.check(5)[1])

    def test_gate_a_precondition_needs_phases_closed(self):
        self.init(mode="full_v1", phases="1-3")
        for p in (1, 2, 3):
            self.pass_phase(p)
        self.audit("gate-a", vg.GATE_RUBRIC["a"])
        self.assertEqual(self.mark("--gate", "a")[0], 0)
        code, out = run("--dir", str(self.wd), "rescope", "--phases", "1-8", "--reason", "Kullanıcı tüm yaşam döngüsünü istedi")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.state()["gate_a_status"], "PENDING")
        self.write(5, make_artifact(5))
        st = self.state()
        st["gate_a_status"] = "PASS"  # even a hand-set PASS does not skip phase 4
        (self.wd / "state.json").write_text(json.dumps(st), encoding="utf-8")
        self.assertIn("Faz 4 VERIFIED_PASS değil", self.check(5)[1])

    def test_rescope_cannot_launder_hand_edits(self):
        self.init()
        st = self.state()
        st["mode"] = "targeted"
        (self.wd / "state.json").write_text(json.dumps(st), encoding="utf-8")
        out = run("--dir", str(self.wd), "status")[1]
        self.assertIn("rescope --restore", out)
        self.assertIn("full_v1", out)
        reason = "Kapsam kullanıcıyla gözden geçirildi, değişiklik yok"
        self.assertEqual(run("--dir", str(self.wd), "rescope", "--reason", reason)[0], 1)
        self.assertEqual(run("--dir", str(self.wd), "rescope", "--phases", "1-6", "--reason", reason)[0], 1)
        self.assertEqual(run("--dir", str(self.wd), "rescope", "--restore")[0], 0)
        st = self.state()
        self.assertEqual(st["mode"], "full_v1")
        self.assertEqual(st["scope_history"][-1]["discarded"]["mode"], "targeted")
        self.write(5, make_artifact(5))
        self.assertIn("Gate A", self.check(5)[1])
        self.assertIn("değişmiyor", run("--dir", str(self.wd), "rescope", "--reason", reason)[1])

    def test_rescope_platforms_and_mode_are_logged(self):
        self.init("--platforms", "ios", mode="targeted", phases="6,7")
        self.pass_phase(6)
        code, out = run("--dir", str(self.wd), "rescope", "--platforms", "iOS,Android", "--mode", "audit_existing",
                        "--reason", "Kullanıcı Android'i kapsama ekledi")
        self.assertEqual(code, 0, out)
        st = self.state()
        self.assertEqual(st["phases"]["6"]["status"], "PENDING")
        h = st["scope_history"][-1]
        self.assertEqual((h["before"]["mode"], h["after"]["mode"]), ("targeted", "audit_existing"))
        self.assertEqual(h["after"]["platforms"], ["android", "ios"])
        self.assertEqual(run("--dir", str(self.wd), "status")[0], 0)

    def test_reopened_phase_needs_a_new_audit(self):
        self.init("--platforms", "ios", mode="targeted", phases="5,6")
        self.pass_phase(5)
        self.pass_phase(6)
        self.audit("final", vg.GATE_RUBRIC["final"])
        self.assertEqual(self.mark("--gate", "final")[0], 0)
        time.sleep(0.2)  # audits older than the reopen by more than MTIME_SLACK
        self.assertEqual(run("--dir", str(self.wd), "rescope", "--platforms", "ios,android",
                             "--reason", "Kullanıcı Android'i de kapsama ekledi")[0], 0)
        code, out = self.mark("--phase", "5")
        self.assertEqual(code, 1)
        self.assertIn("yeniden açılmasından önce", out)
        for p in (5, 6):
            self.audit(f"phase-{p}", list(vg.PHASES[p]["sections"]))
            self.assertEqual(self.mark("--phase", str(p))[0], 0)
        self.assertIn("kapsam değişikliğinden", self.mark("--gate", "final")[1])
        self.audit("final", vg.GATE_RUBRIC["final"])
        self.assertEqual(self.mark("--gate", "final")[0], 0)

    def test_scope_change_floors_unclosed_and_parked_phases(self):
        self.init("--platforms", "ios", mode="targeted", phases="4-6")
        for p in (4, 5, 6):
            self.pass_phase(p)
        reason = "Kullanıcı kapsamı bu şekilde güncelledi"
        run("--dir", str(self.wd), "rescope", "--phases", "4-5", "--reason", reason)  # phase 6 parked
        self.write(5, make_artifact(5).replace("Mimari", "Mimari (taslak)", 1))
        self.audit("phase-5", list(vg.PHASES[5]["sections"]))  # audited, not yet marked
        time.sleep(0.2)
        self.assertEqual(run("--dir", str(self.wd), "rescope", "--platforms", "ios,android", "--reason", reason)[0], 0)
        self.assertEqual(run("--dir", str(self.wd), "rescope", "--phases", "4-6", "--reason", reason)[0], 0)
        for p in (5, 6):
            self.assertIn("yeniden açılmasından önce", self.mark("--phase", str(p))[1], p)

    def test_init_force_requires_fresh_audits(self):
        self.init(mode="targeted", phases="1")
        self.pass_phase(1)
        time.sleep(0.2)
        code, out = run("--dir", str(self.wd), "init", "--project", "Test", "--mode", "targeted", "--phases", "1",
                        "--platforms", "ios", "--force")
        self.assertEqual(code, 0, out)
        self.assertIn("yeniden açılmasından önce", self.mark("--phase", "1")[1])
        self.assertEqual(self.state()["scope_history"][-1]["action"], "reinit")


    def test_broken_state_file_reports_and_init_force_recovers(self):
        self.init()
        sj = self.wd / "state.json"
        for raw in ('{"project_name": "X", "context": {"assumptions": ["Kullanıcı ağırlıklı Türkiye"]}}'.encode("cp1254"),
                    b"[]", b'"x"', b'{"project_name": "X", "phases": null}'):
            sj.write_bytes(raw)
            code, out = run("--dir", str(self.wd), "status")
            self.assertNotIn("Traceback", out, raw)
            self.assertNotEqual(code, 0, raw)
            code, out = run("--dir", str(self.wd), "init", "--project", "X", "--mode", "targeted", "--phases", "1",
                            "--platforms", "ios", "--force")
            self.assertEqual(code, 0, out)
            entry = json.loads(sj.read_text(encoding="utf-8"))["scope_history"][-1]
            self.assertEqual(entry["action"], "reinit")
            self.assertTrue(entry.get("previous_unreadable") or raw.startswith(b'{"project_name": "X", "phases"'), raw)

    def test_check_reports_missing_phases_key(self):
        self.init()
        sj = self.wd / "state.json"
        data = json.loads(sj.read_text(encoding="utf-8"))
        del data["phases"]
        sj.write_text(json.dumps(data), encoding="utf-8")
        code, out = self.check(1)
        self.assertEqual(code, 1)
        self.assertNotIn("Traceback", out)
        self.assertIn("alan eksik: phases", out)
    def test_check_honours_accepted_not_viable(self):
        self.init(mode="targeted", phases="2")
        self.not_viable()
        self.mark("--phase", "2")
        self.assertEqual(self.mark("--phase", "2", "--accept-not-viable", "Kullanıcı bu rakamlarla bilerek devam dedi")[0], 0)
        self.assertEqual(self.check(2, "--with-audit")[0], 0, self.check(2, "--with-audit")[1])

    def test_switch_to_full_mode_reopens_out_of_order_phases(self):
        self.init(mode="targeted", phases="1-5")
        self.write(1, make_artifact(1))
        self.audit("phase-1", list(vg.PHASES[1]["sections"]), verdict="PARTIAL", row_status={"EB-1.3": "PARTIAL"})
        self.assertEqual(self.mark("--phase", "1", "--blocked", "Mom Test görüşmeleri insan tarafından yapılmalı")[0], 2)
        self.pass_phase(5)
        self.assertEqual(run("--dir", str(self.wd), "rescope", "--mode", "full_v1", "--reason", "Kullanıcı tam yaşam döngüsünü istedi")[0], 0)
        st = self.state()
        self.assertEqual((st["phases"]["1"]["status"], st["phases"]["5"]["status"]), ("PENDING", "PENDING"))
        self.assertIn("Sıradaki: Faz 1", run("--dir", str(self.wd), "status")[1])
        self.write(5, make_artifact(5, {"EB-5.2": "Kısa."}))
        self.audit("phase-5", list(vg.PHASES[5]["sections"]))
        self.assertEqual(self.mark("--phase", "5")[0], 1)
        self.assertEqual(self.state()["phases"]["5"]["attempts"], 0)  # Gate A precondition never costs an attempt

    def test_accepted_not_viable_with_stale_audit_is_remediation(self):
        self.init(mode="targeted", phases="2")
        self.not_viable()
        self.mark("--phase", "2")
        art = self.wd / "artifacts" / vg.PHASES[2]["file"]
        t = time.time() + 5
        os.utime(art, (t, t))  # artifact touched after the audit (e.g. decision noted), numbers unchanged
        code, out = self.mark("--phase", "2", "--accept-not-viable", "Kullanıcı bu rakamlarla bilerek devam dedi")
        self.assertEqual(code, 1, out)
        self.assertEqual(self.state()["phases"]["2"]["status"], "FAILED_REMEDIATING")
        p = self.wd / "audits" / "phase-2.md"
        p.write_text(audit_text("phase-2", list(vg.PHASES[2]["sections"])), encoding="utf-8")
        os.utime(p, (t + 5, t + 5))
        self.assertEqual(self.mark("--phase", "2")[0], 0)

    def test_tampered_scope_record_is_recovered_not_adopted(self):
        self.init()
        raw = (self.wd / "state.json").read_text(encoding="utf-8").replace("full_v1", "targeted")
        (self.wd / "state.json").write_text(raw, encoding="utf-8")
        out = run("--dir", str(self.wd), "status")[1]
        self.assertIn("'full_v1'", out)
        self.assertIn("--restore", out)
        self.assertEqual(run("--dir", str(self.wd), "rescope", "--adopt", "--reason", "Kullanıcı mevcut kapsamı onayladı")[0], 1)
        self.assertEqual(run("--dir", str(self.wd), "rescope", "--restore")[0], 0)
        self.assertEqual(self.state()["mode"], "full_v1")
        self.assertEqual(run("--dir", str(self.wd), "status")[0], 0)
        st = self.state()
        del st["scope_fingerprint"]
        (self.wd / "state.json").write_text(json.dumps(st), encoding="utf-8")
        self.assertEqual(run("--dir", str(self.wd), "rescope", "--adopt", "--reason", "Kullanıcı mevcut kapsamı onayladı")[0], 1)
        self.assertEqual(run("--dir", str(self.wd), "rescope", "--restore")[0], 0)
        self.assertFalse(self.state()["scope_history"][-1]["verified"])

    def test_added_target_phase_shows_scope_diff(self):
        self.init(mode="targeted", phases="6")
        st = self.state()
        st["target_phases"] = [6, 7]
        (self.wd / "state.json").write_text(json.dumps(st), encoding="utf-8")
        out = run("--dir", str(self.wd), "status")[1]
        self.assertIn("rescope --restore", out)
        self.assertIn("target_phases", out)

    def test_legacy_state_without_scope_record(self):
        self.init(mode="targeted", phases="1")
        st = self.state()
        del st["scope"], st["scope_fingerprint"]
        (self.wd / "state.json").write_text(json.dumps(st), encoding="utf-8")
        self.assertIn("--adopt", run("--dir", str(self.wd), "status")[1])
        self.assertEqual(run("--dir", str(self.wd), "rescope", "--adopt", "--reason", "Kullanıcı mevcut kapsamı onayladı")[0], 0)
        self.assertEqual(run("--dir", str(self.wd), "status")[0], 0)
        self.assertEqual(run("--dir", str(self.wd), "rescope", "--adopt", "--reason", "Kullanıcı mevcut kapsamı onayladı")[0], 1)

    def test_remark_invalidates_passed_gates(self):
        self.init(mode="targeted", phases="8")
        self.pass_phase(8)
        self.audit("final", vg.GATE_RUBRIC["final"])
        self.assertEqual(self.mark("--gate", "final")[0], 0)
        art = self.wd / "artifacts" / vg.PHASES[8]["file"]
        art.write_text(art.read_text(encoding="utf-8").replace("LiveOps takvimi", "LiveOps takvimi (güncel)"), encoding="utf-8")
        t = time.time() + 5
        os.utime(art, (t, t))
        p = self.wd / "audits" / "phase-8.md"
        p.write_text(audit_text("phase-8", list(vg.PHASES[8]["sections"])), encoding="utf-8")
        os.utime(p, (t + 5, t + 5))
        code, out = self.mark("--phase", "8")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.state()["final_audit_status"], "PENDING")
        self.assertIn("final çapraz denetim", run("--dir", str(self.wd), "status")[1])

    def test_full_mode_rejects_blocked_for_phases_1_to_4(self):
        self.init()
        self.write(1, make_artifact(1))
        self.audit("phase-1", list(vg.PHASES[1]["sections"]), verdict="PARTIAL", row_status={"EB-1.3": "PARTIAL"})
        code, out = self.mark("--phase", "1", "--blocked", "Mom Test görüşmeleri insan tarafından yapılmalı")
        self.assertEqual(code, 1)
        self.assertIn("BLOCKED_EXTERNAL olamaz", out)
        code, out = self.mark("--phase", "1")
        self.assertNotIn("--blocked", out)
        self.assertIn("UNVERIFIED", out)

    def test_gate_a_precondition_does_not_consume_attempts(self):
        self.init()
        self.write(5, make_artifact(5))
        self.audit("phase-5", list(vg.PHASES[5]["sections"]))
        code, out = self.mark("--phase", "5")
        self.assertEqual(code, 1)
        self.assertEqual(self.state()["phases"]["5"]["attempts"], 0)

    def test_partial_audit_routes_to_blocked_without_attempt(self):
        self.init("--code", mode="targeted", phases="6")
        self.write(6, make_artifact(6))
        self.audit("phase-6", list(vg.PHASES[6]["sections"]), verdict="PARTIAL", row_status={"EB-6.6": "PARTIAL"})
        self.assertIn("kanıt dosyası yok", self.check(6)[1])
        self.assertEqual(self.check(6, "--pending-human", "--with-audit")[0], 0)
        code, out = self.mark("--phase", "6")
        self.assertIn("--blocked", out)
        self.assertEqual(self.state()["phases"]["6"]["attempts"], 0)
        code, out = self.mark("--phase", "6", "--blocked", "Gerçek cihaz testleri insan tarafından yapılmalı")
        self.assertEqual(code, 2, out)

    def test_status_with_partial_gate_a_targets(self):
        self.init(mode="full_v1", phases="1-3")
        for p in (1, 2, 3):
            self.pass_phase(p)
        self.assertIn("Sıradaki: Gate A", run("--dir", str(self.wd), "status")[1])

    def test_init_refuses_overwrite(self):
        self.init()
        code, _ = run("--dir", str(self.wd), "init", "--project", "Y")
        self.assertEqual(code, 1)


class TestPackageConsistency(unittest.TestCase):
    def test_reference_rubric_matches_script(self):
        ref = (ROOT / "references" / "05-state-schema-and-gates.md").read_text(encoding="utf-8")
        doc_ids = set(re.findall(r"\*\*(EB-\d+\.\d+|GA-\d+|FC-\d+)\*\*", ref))
        script_ids = {sid for ph in vg.PHASES.values() for sid in ph["sections"]}
        script_ids |= set(vg.GATE_RUBRIC["a"]) | set(vg.GATE_RUBRIC["final"])
        self.assertEqual(doc_ids, script_ids)
        for ph in vg.PHASES.values():
            for sid, (_t, na) in ph["sections"].items():
                line = next(l for l in ref.splitlines() if f"**{sid}**" in l)
                self.assertEqual("N/A olabilir" in line, na, sid)

    def test_skill_links_every_reference_and_agent(self):
        skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        for ref in sorted((ROOT / "references").glob("*.md")):
            self.assertIn(f"references/{ref.name}", skill, ref.name)
        for agent in sorted((ROOT / "agents").glob("*.md")):
            self.assertIn(agent.stem, skill, agent.name)
            text = agent.read_text(encoding="utf-8")
            self.assertTrue(text.startswith("---\n"), agent.name)
            self.assertIn(f"name: {agent.stem}\n", text)

    def test_auditor_has_no_write_tools(self):
        text = (ROOT / "agents" / "eb-independent-auditor.md").read_text(encoding="utf-8")
        tools = re.search(r"^tools:\s*(.+)$", text, re.MULTILINE).group(1)
        for forbidden in ("Write", "Edit", "NotebookEdit", "Agent"):
            self.assertNotIn(forbidden, [t.strip() for t in tools.split(",")])

    def test_skill_frontmatter(self):
        skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        fm = re.match(r"^---\n(.*?)\n---\n", skill, re.DOTALL).group(1)
        self.assertRegex(fm, r"(?m)^name: elephants-brain$")
        desc = re.search(r'(?m)^description: "(.*)"$', fm).group(1)
        self.assertLessEqual(len(desc), 1024)
        self.assertLess(len(skill.splitlines()), 500)

    def test_manifests_agree(self):
        plugin = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
        entry = market["plugins"][0]
        self.assertEqual(entry["name"], plugin["name"])
        self.assertEqual(entry["version"], plugin["version"])
        self.assertEqual(entry["source"], "./")


if __name__ == "__main__":
    unittest.main()
