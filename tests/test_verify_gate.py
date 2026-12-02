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


def audit_text(target, ids, verdict="PASS"):
    rows = "\n".join(f"| {i} | {verdict} | artefakt §{i}: projeye özgü ve tutarlı |" for i in ids)
    return (f"HEDEF: {target}\nGENEL KARAR: {verdict}\nBETİK SONUCU: PASS\n\n"
            f"| Kriter | Durum | Kanıt / Eksik |\n| --- | --- | --- |\n{rows}\n")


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

    def audit(self, target, ids, verdict="PASS", age=0):
        p = self.wd / "audits" / f"{target}.md"
        p.write_text(audit_text(target, ids, verdict), encoding="utf-8")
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

    def test_stale_or_missing_date_fails(self):
        self.write(2, make_artifact(2, {"date": "2020-01-01"}))
        self.assertIn("günden eski", self.check(2)[1])
        self.write(2, make_artifact(2, dated=False))
        self.assertIn("Doğrulama tarihi", self.check(2)[1])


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

    def test_required_fields_follow_platforms(self):
        block = "```eb-aso\nLOCALE: tr-TR\nPLAY_TITLE: Birikim\nPLAY_SHORT_DESCRIPTION: Bütçe kur ve biriktir.\n```\n"
        self.assertIn("IOS_APP_NAME", self.aso(block)[1])


class TestPreauditAndEvidence(Base):
    def test_preaudit_needs_thirty_rows_and_no_fail(self):
        self.init(mode="targeted")
        self.write(6, make_artifact(6, {"EB-6.4": FILLER + "\n\n" + preaudit_rows(12)}))
        self.assertIn("en az 30", self.check(6)[1])
        self.write(6, make_artifact(6, {"EB-6.4": FILLER + "\n\n" + preaudit_rows(39, "FAIL")}))
        self.assertIn("FAIL madde", self.check(6)[1])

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
        code, out = run("--dir", str(self.wd), "mark", "--phase", "7", "--blocked",
                        "Play Console kimlik doğrulaması ve mağaza gönderimi kullanıcı tarafından yapılmalı")
        self.assertEqual(code, 2)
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
