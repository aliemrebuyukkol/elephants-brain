#!/usr/bin/env python3
"""elephants-brain deterministic gate verifier.

Mechanical checks that an agent cannot talk its way past. It does NOT judge
quality; that is the independent auditor's job. It checks that:

* every rubric section ([EB-x.y] heading) of a phase artifact exists, has real
  content, or carries an allowed, justified N/A;
* there are no placeholders (TODO, TBD, Lorem ipsum, ...) and no empty table cells;
* special structures are valid: Mom Test question count, the eb-economics block
  (recomputed LTV/CAC), the store pre-audit checklist, eb-aso character limits,
  dated source verification, command evidence with exit codes;
* the latest independent audit says PASS for every rubric id and is newer than
  the artifact (with --with-audit / mark);
* gates (A, final) only pass when state.json shows the required phases verified.

Only `mark` writes VERIFIED_PASS into state.json, so a phase cannot be marked
done without passing these checks and an audit.

Exit codes: 0 = PASS, 1 = FAIL (fix and re-run), 2 = BLOCKED (needs a human:
external blocker, user decision, or loop limit reached).

Standard library only; Python 3.9+.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

SCHEMA_VERSION = 2
MAX_ATTEMPTS = 5
MIN_SECTION_CHARS = 150
DUP_MIN_CHARS = 60  # a line this long repeated across sections counts as filler
MIN_NA_JUSTIFICATION_CHARS = 60
FRESHNESS_DAYS = 180
LTV_CAC_MIN = 3.0
PESSIMISTIC_LTV_CAC_MIN = 1.0
TOLERANCE = 0.05

EXIT_PASS, EXIT_FAIL, EXIT_BLOCKED = 0, 1, 2

# --------------------------------------------------------------------------
# Rubric: must stay in sync with references/05-state-schema-and-gates.md
# (tests/test_verify_gate.py enforces this).
# Each entry: id -> (title, na_allowed)
# --------------------------------------------------------------------------
PHASES: Dict[int, dict] = {
    1: {
        "file": "01-discovery-mvp.md",
        "title": "Keşif ve MVP",
        "sections": {
            "EB-1.1": ("Problem, hedef kullanıcı ve yapılacak iş (JTBD)", False),
            "EB-1.2": ("Fırsat–Çözüm Ağacı (OST)", False),
            "EB-1.3": ("Mom Test görüşme kılavuzu", False),
            "EB-1.4": ("Rakip ve mağaza yorumu analizi", False),
            "EB-1.5": ("Doğrulama deney planı ve başarı ölçütleri", False),
            "EB-1.6": ("MVP kapsamı (Dahil / Kesinlikle Hariç)", False),
            "EB-1.7": ("Varsayımlar, riskler ve kanıt durumu", False),
        },
        "dated": False,
    },
    2: {
        "file": "02-economics-pricing.md",
        "title": "Ekonomi ve fiyatlandırma",
        "sections": {
            "EB-2.1": ("Gelir modeli ve ödeme duvarı kararı", False),
            "EB-2.2": ("Fiyatlandırma, dönemler ve deneme süresi", False),
            "EB-2.3": ("Birim ekonomi tablosu", False),
            "EB-2.4": ("Mağaza komisyonu ve ödeme rotası", False),
            "EB-2.5": ("Duyarlılık analizi", False),
            "EB-2.6": ("Nakit pisti ve geri ödeme süresi", False),
            "EB-2.7": ("Fiyat testi planı", False),
        },
        "dated": True,
    },
    3: {
        "file": "03-mechanics-retention.md",
        "title": "Davranışsal mekanik ve tutunma",
        "sections": {
            "EB-3.1": ("Çekirdek döngü", False),
            "EB-3.2": ("Alışkanlık döngüsü (tetikleyici → eylem → ödül → yatırım)", False),
            "EB-3.3": ("Sürtünme analizi (Fogg B = M × A × P)", False),
            "EB-3.4": ("İlk oturum değer anı ve aktivasyon metriği", False),
            "EB-3.5": ("Tutunma hedefleri ve ölçüm planı", False),
            "EB-3.6": ("Motivasyon (SDT) ve oyunlaştırma", True),
            "EB-3.7": ("Etik korumalar ve koruma metrikleri", False),
        },
        "dated": False,
    },
    4: {
        "file": "04-design-a11y-content.md",
        "title": "Tasarım, erişilebilirlik ve içerik",
        "sections": {
            "EB-4.1": ("Bilgi mimarisi, ekran haritası ve akışlar", False),
            "EB-4.2": ("Ekran durumları matrisi", False),
            "EB-4.3": ("Tasarım sistemi ve platform dilleri", False),
            "EB-4.4": ("Erişilebilirlik (WCAG 2.2 AA) eşlemesi", False),
            "EB-4.5": ("Onboarding ve izin talepleri", False),
            "EB-4.6": ("UX yazımı ve mikro metin", False),
            "EB-4.7": ("Uluslararasılaştırma ve yerelleştirme", True),
        },
        "dated": False,
    },
    5: {
        "file": "05-architecture-security-legal.md",
        "title": "Mimari, güvenlik ve hukuk",
        "sections": {
            "EB-5.1": ("Teknoloji yığını karar matrisi", False),
            "EB-5.2": ("İstemci mimarisi ve klasör yapısı", False),
            "EB-5.3": ("Veri ve çevrimdışı senkronizasyon", True),
            "EB-5.4": ("Backend/API sözleşmesi ve sunucu taraflı yetkilendirme", True),
            "EB-5.5": ("Güvenlik planı (OWASP MASVS)", False),
            "EB-5.6": ("Gizlilik ve hukuki uyum matrisi", False),
            "EB-5.7": ("SDK envanteri ve veri akışı", False),
            "EB-5.8": ("CI/CD, imzalama ve dal stratejisi", False),
            "EB-5.9": ("Uygulama kanıtı (build/lint/test)", True),
        },
        "dated": True,
        "evidence": True,
    },
    6: {
        "file": "06-qa-vitals-store-audit.md",
        "title": "QA, performans ve mağaza ön denetimi",
        "sections": {
            "EB-6.1": ("Test stratejisi ve senaryolar", False),
            "EB-6.2": ("Performans, kararlılık ve boyut bütçeleri", False),
            "EB-6.3": ("Platform/SDK uyum matrisi", False),
            "EB-6.4": ("Mağaza ön denetim kontrol listesi", False),
            "EB-6.5": ("Gizlilik etiketi / Data Safety eşlemesi", False),
            "EB-6.6": ("Test sonuçları kanıtı", True),
        },
        "dated": True,
        "evidence": True,
    },
    7: {
        "file": "07-release-beta-aso.md",
        "title": "Beta, yayın ve ASO",
        "sections": {
            "EB-7.1": ("Beta planı", False),
            "EB-7.2": ("Yayın ve kademeli dağıtım stratejisi", False),
            "EB-7.3": ("ASO meta verisi", False),
            "EB-7.4": ("Mağaza görselleri planı", False),
            "EB-7.5": ("Lansman takvimi ve iletişim", False),
            "EB-7.6": ("Gönderim listesi ve insan onayı gereken adımlar", False),
        },
        "dated": True,
    },
    8: {
        "file": "08-liveops-scale.md",
        "title": "LiveOps ve ölçekleme",
        "sections": {
            "EB-8.1": ("Gözlemlenebilirlik ve olay müdahalesi", False),
            "EB-8.2": ("Sürüm yaşam döngüsü ve zorunlu güncelleme", False),
            "EB-8.3": ("LiveOps takvimi", False),
            "EB-8.4": ("Deney backlog'u", False),
            "EB-8.5": ("Keşfe geri besleme (çift hatlı çeviklik)", False),
            "EB-8.6": ("Platform dışı iletişim ve iş sürekliliği", False),
        },
        "dated": False,
    },
}

GATE_A_PHASES = (1, 2, 3, 4)
# Cross-phase rubric ids the auditor must mark PASS (see references/05).
GATE_RUBRIC = {
    "a": ["GA-1", "GA-2", "GA-3", "GA-4"],
    "final": ["FC-1", "FC-2", "FC-3", "FC-4", "FC-5"],
}
MODES = ("full_v1", "audit_existing", "targeted", "dual_track")
PHASE_STATUSES = (
    "PENDING",
    "IN_PROGRESS",
    "FAILED_REMEDIATING",
    "VERIFIED_PASS",
    "BLOCKED_EXTERNAL",
    "BLOCKED_DECISION",
    "BLOCKED_LOOP_LIMIT",
    "NOT_IN_SCOPE",
)

PLACEHOLDER_PATTERNS = [
    (r"\bTODO\b", "TODO"),
    (r"\bTBD\b", "TBD"),
    (r"\bFIXME\b", "FIXME"),
    (r"\bXXX\b", "XXX"),
    (r"lorem ipsum", "Lorem ipsum"),
    (r"sonra\s+yap[ıi]lacak", "sonra yapılacak"),
    (r"daha\s+sonra\s+(?:eklenecek|doldurulacak|yaz[ıi]lacak)", "daha sonra eklenecek/doldurulacak"),
    (r"buraya\s+(?:eklenecek|yaz[ıi]lacak|gelecek)", "buraya ... gelecek"),
    (r"\[\s*(?:buraya|placeholder|yer tutucu|insert|tbd)[^\]]*\]", "[yer tutucu]"),
    (r"<\s*(?:placeholder|insert|buraya)[^>]*>", "<yer tutucu>"),
    (r"(?:örnek olarak|for example,?) ilk (?:iki|üç|2|3)\b[^.\n]*(?:yazıldı|verildi|listed)", "kısaltılmış örnek"),
]

HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")
TAG_RE = re.compile(r"\[(EB-\d+\.\d+)\]")
NA_RE = re.compile(r"^\s*(?:N/A|UYGULANAMAZ)\s*:\s*(.+)", re.IGNORECASE | re.DOTALL)
DATE_RE = re.compile(r"(?:Doğrulama tarihi|Dogrulama tarihi|Verified on)\s*:\s*(\d{4}-\d{2}-\d{2})", re.IGNORECASE)
SOURCES_HEADING_RE = re.compile(r"^#{1,6}\s+.*(?:Kaynaklar|Sources)", re.IGNORECASE | re.MULTILINE)
FENCE_BLOCK_RE = r"```{name}[^\n]*\n(.*?)```"


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
def _today() -> _dt.date:
    return _dt.date.today()


def _now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat()


def load_state(base: Path) -> Tuple[Optional[dict], List[str]]:
    path = base / "state.json"
    if not path.exists():
        return None, [f"state.json yok: {path} (önce `init` çalıştır)"]
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return None, [f"state.json geçersiz JSON: {exc}"]
    errors = []
    for key in ("project_name", "mode", "target_phases", "phases", "context"):
        if key not in data:
            errors.append(f"state.json alan eksik: {key}")
    if data.get("mode") not in MODES:
        errors.append(f"state.json mode geçersiz: {data.get('mode')!r}")
    for num, ph in (data.get("phases") or {}).items():
        if ph.get("status") not in PHASE_STATUSES:
            errors.append(f"state.json faz {num} status geçersiz: {ph.get('status')!r}")
    return data, errors


def save_state(base: Path, state: dict) -> None:
    state["updated_at"] = _now_iso()
    path = base / "state.json"
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def split_sections(text: str) -> Dict[str, str]:
    """Map each [EB-x.y] tag to the text under its heading, up to the next tagged heading."""
    sections: Dict[str, List[str]] = {}
    current: Optional[str] = None
    in_fence = False
    for line in text.splitlines():
        if line.strip().startswith("```"):
            in_fence = not in_fence
        m = None if in_fence else HEADING_RE.match(line)
        if m:
            tag = TAG_RE.search(m.group(2))
            if tag:
                current = tag.group(1)
                sections.setdefault(current, [])
                continue
        if current is not None:
            sections[current].append(line)
    return {k: "\n".join(v).strip() for k, v in sections.items()}


def _visible_len(text: str) -> int:
    return len(re.sub(r"\s+", "", text))


def _normalize_line(line: str) -> str:
    """Lower-case, drop list markers, numbers and parenthesised suffixes so near-copies compare equal."""
    s = line.strip().lower()
    s = re.sub(r"\([^)]*\)", " ", s)
    s = re.sub(r"[\d#*_>|`.:;,!?\-–—]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def find_cross_section_copies(sections: Dict[str, str]) -> List[str]:
    """Lines (>= DUP_MIN_CHARS) that appear in more than one rubric section: copy-paste filler."""
    seen: Dict[str, str] = {}
    dups: List[str] = []
    for sid, body in sections.items():
        local = set()
        for line in body.splitlines():
            if line.strip().startswith("|"):
                continue  # table rows may legitimately repeat labels
            norm = _normalize_line(line)
            if len(norm.replace(" ", "")) < DUP_MIN_CHARS or norm in local:
                continue
            local.add(norm)
            if norm in seen and seen[norm] != sid:
                dups.append(f"[{sid}] [{seen[norm]}] ile aynı metin: '{line.strip()[:60]}…'")
            else:
                seen.setdefault(norm, sid)
    return dups


def find_placeholders(text: str) -> List[str]:
    found = []
    for pattern, label in PLACEHOLDER_PATTERNS:
        if re.search(pattern, text, flags=re.IGNORECASE):
            found.append(label)
    return found


def find_empty_table_cells(text: str) -> List[int]:
    bad = []
    in_fence = False
    for no, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if s.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence or not s.startswith("|") or s.count("|") < 3:
            continue
        if set(s) <= set("|-: "):
            continue  # separator row
        cells = s.strip("|").split("|")
        if any(c.strip() in ("", "-", "—", "?", "...", "…") for c in cells):
            bad.append(no)
    return bad


def parse_kv_blocks(text: str, name: str) -> List[Dict[str, str]]:
    blocks = []
    for body in re.findall(FENCE_BLOCK_RE.format(name=re.escape(name)), text, flags=re.DOTALL):
        kv: Dict[str, str] = {}
        for line in body.splitlines():
            if ":" in line and not line.strip().startswith("#"):
                k, v = line.split(":", 1)
                kv[k.strip().upper()] = v.strip()
        blocks.append(kv)
    return blocks


def _num(kv: Dict[str, str], key: str) -> Optional[float]:
    raw = kv.get(key)
    if raw is None:
        return None
    raw = raw.replace("%", "").replace(" ", "")
    if raw.count(",") == 1 and "." not in raw:
        raw = raw.replace(",", ".")
    raw = raw.replace(",", "")
    try:
        return float(raw)
    except ValueError:
        return None


def _close(a: float, b: float) -> bool:
    if b == 0:
        return abs(a) < 1e-9
    return abs(a - b) / abs(b) <= TOLERANCE


# --------------------------------------------------------------------------
# Special checks
# --------------------------------------------------------------------------
def check_mom_test(section: str) -> List[str]:
    questions = [ln for ln in section.splitlines() if ln.strip().rstrip("| ").endswith("?")]
    if len(questions) < 8:
        return [f"[EB-1.3] En az 8 görüşme sorusu gerekli, bulunan: {len(questions)}"]
    unique = {_normalize_line(q) for q in questions}
    if len(unique) < 8:
        return [f"[EB-1.3] En az 8 farklı soru gerekli; numara/ek dışında aynı olanlar tek sayılır (farklı: {len(unique)})"]
    hypothetical = [q for q in questions if re.search(r"\b(kullanır m[ıi]s[ıi]n|öder misin|would you|will you)\b", q, re.IGNORECASE)]
    if hypothetical:
        return [f"[EB-1.3] Varsayımsal gelecek sorusu yasak (Mom Test): {hypothetical[0].strip()[:80]}"]
    return []


def check_economics(text: str) -> Tuple[List[str], bool]:
    """Returns (errors, needs_user_decision)."""
    blocks = parse_kv_blocks(text, "eb-economics")
    if not blocks:
        return ["[EB-2.3] ```eb-economics bloğu yok (bkz. references/05)"], False
    kv = blocks[0]
    errors: List[str] = []
    verdict = (kv.get("UNIT_ECONOMICS_VERDICT") or "").upper()
    if verdict not in ("VIABLE", "NOT_VIABLE"):
        errors.append("[EB-2.3] UNIT_ECONOMICS_VERDICT VIABLE veya NOT_VIABLE olmalı")
    cpi, conv = _num(kv, "CPI"), _num(kv, "INSTALL_TO_PAID_CONVERSION")
    cac_decl, ltv_decl = _num(kv, "CAC"), _num(kv, "NET_LTV")
    ratio_decl, pess = _num(kv, "LTV_CAC_RATIO"), _num(kv, "PESSIMISTIC_LTV_CAC_RATIO")
    for key, val in (("CPI", cpi), ("INSTALL_TO_PAID_CONVERSION", conv), ("CAC", cac_decl), ("NET_LTV", ltv_decl)):
        if val is None:
            errors.append(f"[EB-2.3] eb-economics alanı eksik/sayısal değil: {key}")
    if errors:
        return errors, False
    if conv is not None and not (0 < conv <= 1):
        errors.append("[EB-2.3] INSTALL_TO_PAID_CONVERSION 0-1 arası oran olmalı (ör. 0.05)")
        return errors, False

    # Recompute LTV when subscription inputs are present.
    sub_keys = ("PRICE_GROSS", "VAT_RATE", "STORE_FEE_RATE", "REFUND_RATE", "VARIABLE_COST_PER_PERIOD", "EXPECTED_PAID_PERIODS")
    if all(_num(kv, k) is not None for k in sub_keys):
        price, vat, fee, refund, var, periods = (_num(kv, k) for k in sub_keys)
        for key, val in (("VAT_RATE", vat), ("STORE_FEE_RATE", fee), ("REFUND_RATE", refund)):
            if not (0 <= val < 1):
                errors.append(f"[EB-2.3] {key} 0-1 arası oran olmalı")
        if not errors:
            net = price / (1 + vat) * (1 - fee) * (1 - refund) - var
            ltv_calc = net * periods
            if not _close(ltv_decl, ltv_calc):
                errors.append(f"[EB-2.3] NET_LTV tutarsız: beyan {ltv_decl:.2f}, hesaplanan {ltv_calc:.2f} "
                              "(KDV komisyondan önce düşülür; formül references/05)")
    elif not kv.get("LTV_METHOD"):
        errors.append("[EB-2.3] Abonelik girdileri yoksa LTV_METHOD ile hesap yöntemi açıklanmalı")

    if cpi == 0:
        if not kv.get("ORGANIC_ONLY_JUSTIFICATION"):
            errors.append("[EB-2.3] CPI 0 ise ORGANIC_ONLY_JUSTIFICATION zorunlu")
        return errors, verdict == "NOT_VIABLE"
    cac_calc = cpi / conv
    if not _close(cac_decl, cac_calc):
        errors.append(f"[EB-2.3] CAC tutarsız: beyan {cac_decl:.2f}, CPI/dönüşüm = {cac_calc:.2f}")
    ratio_calc = ltv_decl / cac_decl if cac_decl else 0.0
    if ratio_decl is None or not _close(ratio_decl, ratio_calc):
        errors.append(f"[EB-2.3] LTV_CAC_RATIO tutarsız/eksik: hesaplanan {ratio_calc:.2f}")
    if pess is None:
        errors.append("[EB-2.3] PESSIMISTIC_LTV_CAC_RATIO zorunlu (EB-2.5 kötümser senaryo)")
    if errors:
        return errors, False
    if verdict == "VIABLE":
        if ratio_calc < LTV_CAC_MIN:
            errors.append(f"[EB-2.3] VIABLE denmiş ama LTV/CAC {ratio_calc:.2f} < {LTV_CAC_MIN}. "
                          "Rakamları zorlamak yasak: modeli gerçekten değiştir ya da NOT_VIABLE yaz.")
        if pess < PESSIMISTIC_LTV_CAC_MIN:
            errors.append(f"[EB-2.3] Kötümser senaryo LTV/CAC {pess:.2f} < {PESSIMISTIC_LTV_CAC_MIN}: risk VIABLE ile uyumsuz.")
        return errors, False
    # NOT_VIABLE is an honest outcome that needs the user's decision.
    return [f"[EB-2.3] UNIT_ECONOMICS_VERDICT: NOT_VIABLE (LTV/CAC {ratio_calc:.2f}). Kullanıcı kararı gerekli."], True


def check_store_preaudit(section: str) -> List[str]:
    rows = [ln for ln in section.splitlines() if ln.strip().startswith("|")]
    status_rows = [ln for ln in rows if re.search(r"\|\s*(PASS|FAIL|PLANNED|N/A)\s*\|", ln)]
    errors = []
    if len(status_rows) < 30:
        errors.append(f"[EB-6.4] Ön denetimde durum sütunlu en az 30 madde gerekli, bulunan: {len(status_rows)}")
    fails = [ln for ln in status_rows if re.search(r"\|\s*FAIL\s*\|", ln)]
    if fails:
        errors.append(f"[EB-6.4] Ön denetimde {len(fails)} FAIL madde var; düzeltilmeden geçilemez.")
    return errors


ASO_LIMITS = {
    "IOS_APP_NAME": 30,
    "IOS_SUBTITLE": 30,
    "IOS_KEYWORDS": 100,
    "IOS_PROMOTIONAL_TEXT": 170,
    "PLAY_TITLE": 30,
    "PLAY_SHORT_DESCRIPTION": 80,
}
ASO_BYTE_LIMITED = {"IOS_KEYWORDS"}
ASO_REQUIRED = {
    "ios": ("IOS_APP_NAME", "IOS_SUBTITLE", "IOS_KEYWORDS"),
    "android": ("PLAY_TITLE", "PLAY_SHORT_DESCRIPTION"),
}


def check_aso(text: str, platforms: List[str]) -> List[str]:
    blocks = parse_kv_blocks(text, "eb-aso")
    if not blocks:
        return ["[EB-7.3] ```eb-aso bloğu yok (bkz. references/05)"]
    errors = []
    for i, kv in enumerate(blocks, 1):
        loc = kv.get("LOCALE") or f"blok {i}"
        if not kv.get("LOCALE"):
            errors.append(f"[EB-7.3] eb-aso {loc}: LOCALE eksik")
        for plat in platforms:
            for key in ASO_REQUIRED.get(plat, ()):
                if not kv.get(key):
                    errors.append(f"[EB-7.3] eb-aso {loc}: {key} eksik")
        for key, limit in ASO_LIMITS.items():
            val = kv.get(key)
            if not val:
                continue
            if key in ASO_BYTE_LIMITED:
                size = len(val.encode("utf-8"))
                if size > limit:
                    errors.append(f"[EB-7.3] eb-aso {loc}: {key} {size} bayt > {limit} (Apple bu alanı bayt ile sayar; ç/ğ/ı/ö/ş/ü 2 bayttır)")
            elif len(val) > limit:
                errors.append(f"[EB-7.3] eb-aso {loc}: {key} {len(val)} karakter > {limit}")
        name = kv.get("IOS_APP_NAME")
        if name is not None and len(name) < 2:
            errors.append(f"[EB-7.3] eb-aso {loc}: IOS_APP_NAME en az 2 karakter olmalı")
        kw = kv.get("IOS_KEYWORDS")
        if kw:
            if ", " in kw:
                errors.append(f"[EB-7.3] eb-aso {loc}: IOS_KEYWORDS virgülden sonra boşluk içeriyor")
            parts = [p.strip().lower() for p in kw.split(",")]
            if any(not p for p in parts):
                errors.append(f"[EB-7.3] eb-aso {loc}: IOS_KEYWORDS boş öğe içeriyor")
            if len(parts) != len(set(parts)):
                errors.append(f"[EB-7.3] eb-aso {loc}: IOS_KEYWORDS tekrar eden kelime içeriyor")
    return errors


def check_freshness(text: str) -> List[str]:
    m = DATE_RE.search(text)
    if not m:
        return ["Zaman-duyarlı bilgi içeren aşama: 'Doğrulama tarihi: YYYY-MM-DD' satırı yok"]
    try:
        d = _dt.date.fromisoformat(m.group(1))
    except ValueError:
        return [f"Doğrulama tarihi geçersiz: {m.group(1)}"]
    today = _today()
    if d > today + _dt.timedelta(days=1):
        return [f"Doğrulama tarihi gelecekte: {d}"]
    if (today - d).days > FRESHNESS_DAYS:
        return [f"Doğrulama tarihi {FRESHNESS_DAYS} günden eski: {d}; kaynakları yeniden doğrula"]
    return []


def check_evidence(base: Path, phase: int) -> List[str]:
    path = base / "evidence" / f"phase-{phase}.md"
    if not path.exists():
        return [f"Kod kapsamda (context.code_in_scope=true) ama kanıt dosyası yok: {path}"]
    text = path.read_text(encoding="utf-8")
    commands = re.findall(r"^\$\s+\S.*$", text, flags=re.MULTILINE)
    codes = re.findall(r"^EXIT_CODE:\s*(-?\d+)\s*$", text, flags=re.MULTILINE)
    errors = []
    if not commands:
        errors.append(f"{path.name}: '$ komut' satırı yok")
    if len(codes) != len(commands):
        errors.append(f"{path.name}: her komutun ardından 'EXIT_CODE: n' satırı olmalı ({len(commands)} komut, {len(codes)} kod)")
    nonzero = [c for c in codes if c != "0"]
    if nonzero:
        errors.append(f"{path.name}: başarısız komut var (EXIT_CODE {', '.join(nonzero)})")
    return errors


# --------------------------------------------------------------------------
# Phase / audit / gate checks
# --------------------------------------------------------------------------
def check_phase(base: Path, phase: int, state: Optional[dict]) -> Tuple[List[str], bool]:
    """Returns (errors, needs_user_decision)."""
    rule = PHASES.get(phase)
    if rule is None:
        return [f"Geçersiz faz: {phase}"], False
    ctx = (state or {}).get("context", {})
    path = base / "artifacts" / rule["file"]
    if not path.exists():
        return [f"Çıktı dosyası yok: {path}"], False
    text = path.read_text(encoding="utf-8")
    errors: List[str] = []
    decision = False

    if phase == 5 and state and state.get("mode") == "full_v1" and state.get("gate_a_status") != "PASS":
        errors.append("full_v1 modunda Gate A PASS olmadan Faz 5 başlatılamaz")

    for label in find_placeholders(text):
        errors.append(f"Yasaklı yer tutucu: {label}")
    empty = find_empty_table_cells(text)
    if empty:
        errors.append(f"Boş tablo hücresi (satır {', '.join(map(str, empty[:5]))})")

    sections = split_sections(text)
    for dup in find_cross_section_copies(sections)[:5]:
        errors.append(f"Bölümler arası kopya içerik {dup}")
    for sid, (title, na_allowed) in rule["sections"].items():
        body = sections.get(sid)
        if body is None:
            errors.append(f"[{sid}] Bölüm yok: '## [{sid}] {title}'")
            continue
        na = NA_RE.match(body)
        if na:
            if not na_allowed:
                errors.append(f"[{sid}] Bu bölüm N/A olamaz")
            elif _visible_len(na.group(1)) < MIN_NA_JUSTIFICATION_CHARS:
                errors.append(f"[{sid}] N/A gerekçesi çok kısa (en az {MIN_NA_JUSTIFICATION_CHARS} karakter)")
            continue
        if _visible_len(body) < MIN_SECTION_CHARS:
            errors.append(f"[{sid}] Bölüm yüzeysel ({_visible_len(body)} < {MIN_SECTION_CHARS} karakter)")
            continue
        if sid == "EB-1.3":
            errors.extend(check_mom_test(body))
        elif sid == "EB-6.4":
            errors.extend(check_store_preaudit(body))

    if not SOURCES_HEADING_RE.search(text):
        errors.append("'## Kaynaklar ve varsayımlar' bölümü yok")
    if rule.get("dated"):
        errors.extend(check_freshness(text))
    if phase == 2:
        econ_errors, decision = check_economics(text)
        errors.extend(econ_errors)
    if phase == 7:
        errors.extend(check_aso(text, ctx.get("platforms") or ["ios", "android"]))
    if rule.get("evidence") and ctx.get("code_in_scope"):
        errors.extend(check_evidence(base, phase))
    return errors, decision


def audit_path(base: Path, target: str) -> Path:
    return base / "audits" / f"{target}.md"


def check_audit(base: Path, target: str, required_ids: List[str], newer_than: List[Path]) -> List[str]:
    path = audit_path(base, target)
    if not path.exists():
        return [f"Bağımsız denetim raporu yok: {path} (orkestratör denetçi çıktısını buraya yazmalı)"]
    text = path.read_text(encoding="utf-8")
    errors = []
    if not re.search(r"GENEL KARAR\s*:\s*\**\s*PASS\b", text, re.IGNORECASE):
        errors.append(f"{path.name}: 'GENEL KARAR: PASS' yok")
    if re.search(r"\|\s*(FAIL|PARTIAL)\s*\|", text):
        errors.append(f"{path.name}: tabloda FAIL/PARTIAL kriter var")
    for rid in required_ids:
        if not re.search(re.escape(rid) + r".*\|\s*PASS\s*\|", text):
            errors.append(f"{path.name}: {rid} için PASS satırı yok")
    a_mtime = path.stat().st_mtime
    for dep in newer_than:
        if dep.exists() and dep.stat().st_mtime > a_mtime + 1:
            errors.append(f"{path.name}: denetim {dep.name} dosyasından eski; yeniden denetle")
    return errors


def phase_deps(base: Path, phase: int) -> List[Path]:
    deps = [base / "artifacts" / PHASES[phase]["file"]]
    ev = base / "evidence" / f"phase-{phase}.md"
    if ev.exists():
        deps.append(ev)
    return deps


def check_gate(base: Path, gate: str, state: dict, with_audit: bool) -> Tuple[List[str], bool]:
    """Returns (errors, partial). partial=True means only BLOCKED_EXTERNAL items remain."""
    errors: List[str] = []
    targets = [int(p) for p in state.get("target_phases", [])]
    phases = state.get("phases", {})
    partial = False
    if gate == "a":
        need = [p for p in GATE_A_PHASES if p in targets]
        if not need:
            errors.append("Gate A: hedef fazlarda 1-4 yok; bu modda Gate A uygulanmaz")
        for p in need:
            st = phases.get(str(p), {}).get("status")
            if st != "VERIFIED_PASS":
                errors.append(f"Gate A: Faz {p} durumu {st} (VERIFIED_PASS gerekli)")
            errs, _ = check_phase(base, p, state)
            errors.extend(f"[Faz {p}] {e}" for e in errs)
        if with_audit:
            deps = [base / "artifacts" / PHASES[p]["file"] for p in need]
            errors.extend(check_audit(base, "gate-a", GATE_RUBRIC["a"], deps))
    elif gate == "final":
        if state.get("mode") == "full_v1" and state.get("gate_a_status") != "PASS":
            errors.append("Final: full_v1 modunda gate_a_status PASS değil")
        for p in targets:
            st = phases.get(str(p), {}).get("status")
            if st == "BLOCKED_EXTERNAL":
                partial = True
                continue
            if st != "VERIFIED_PASS":
                errors.append(f"Final: Faz {p} durumu {st}")
                continue
            errs, _ = check_phase(base, p, state)
            errors.extend(f"[Faz {p}] {e}" for e in errs)
        if with_audit:
            deps = [base / "artifacts" / PHASES[p]["file"] for p in targets if p in PHASES]
            errors.extend(check_audit(base, "final", GATE_RUBRIC["final"], deps))
    else:
        errors.append(f"Bilinmeyen kapı: {gate}")
    return errors, partial


# --------------------------------------------------------------------------
# Commands
# --------------------------------------------------------------------------
def parse_phases(raw: str) -> List[int]:
    out: List[int] = []
    for part in raw.split(","):
        part = part.strip()
        if "-" in part:
            a, b = part.split("-", 1)
            out.extend(range(int(a), int(b) + 1))
        elif part:
            out.append(int(part))
    bad = [p for p in out if p not in PHASES]
    if bad:
        raise ValueError(f"Geçersiz faz: {bad}")
    return sorted(set(out))


def cmd_init(args) -> int:
    base = Path(args.dir)
    if (base / "state.json").exists() and not args.force:
        print(f"FAIL: {base / 'state.json'} zaten var (devam etmek için `status`, sıfırlamak için --force)")
        return EXIT_FAIL
    targets = parse_phases(args.phases)
    for sub in ("artifacts", "audits", "evidence"):
        (base / sub).mkdir(parents=True, exist_ok=True)
    state = {
        "schema_version": SCHEMA_VERSION,
        "project_name": args.project,
        "mode": args.mode,
        "target_phases": targets,
        "current_phase": targets[0],
        "gate_a_status": "PENDING",
        "final_audit_status": "PENDING",
        "created_at": _now_iso(),
        "context": {
            "platforms": [p.strip() for p in args.platforms.split(",") if p.strip()],
            "target_regions": [r.strip() for r in args.regions.split(",") if r.strip()],
            "children_audience": args.children,
            "code_in_scope": args.code,
            "paywall_model": "",
            "tech_stack": "",
            "sdk_inventory": [],
            "assumptions": [],
        },
        "phases": {
            str(p): {
                "status": "PENDING" if p in targets else "NOT_IN_SCOPE",
                "artifact": f"artifacts/{PHASES[p]['file']}",
                "attempts": 0,
                "open_gaps": [],
                "history": [],
            }
            for p in PHASES
        },
    }
    save_state(base, state)
    print(f"PASS: {base / 'state.json'} oluşturuldu (mod={args.mode}, fazlar={targets}).")
    return EXIT_PASS


def _report(ok: bool, label: str, errors: List[str], blocked: bool = False) -> int:
    if ok:
        print(f"PASS: {label}")
        return EXIT_PASS
    print(f"{'BLOCKED' if blocked else 'FAIL'}: {label}")
    for e in errors:
        print(f"  - {e}")
    return EXIT_BLOCKED if blocked else EXIT_FAIL


def cmd_check(args) -> int:
    base = Path(args.dir)
    state, s_errors = load_state(base)
    if args.gate:
        if state is None or s_errors:
            return _report(False, f"gate {args.gate}", s_errors)
        errors, partial = check_gate(base, args.gate, state, args.with_audit)
        if not errors and partial:
            print(f"PARTIAL: gate {args.gate} — yalnızca BLOCKED_EXTERNAL fazlar kaldı (insan adımı gerekli)")
            return EXIT_BLOCKED
        return _report(not errors, f"gate {args.gate}", errors)
    phase = int(args.phase)
    errors, decision = check_phase(base, phase, state)
    errors = s_errors + errors
    if args.with_audit and not errors:
        ids = list(PHASES[phase]["sections"].keys())
        errors.extend(check_audit(base, f"phase-{phase}", ids, phase_deps(base, phase)))
    return _report(not errors, f"faz {phase}", errors, blocked=decision and len(errors) == 1)


def cmd_mark(args) -> int:
    base = Path(args.dir)
    state, s_errors = load_state(base)
    if state is None or s_errors:
        return _report(False, "mark", s_errors)

    if args.gate:
        errors, partial = check_gate(base, args.gate, state, with_audit=True)
        key = "gate_a_status" if args.gate == "a" else "final_audit_status"
        if errors:
            state[key] = "FAIL"
            save_state(base, state)
            return _report(False, f"gate {args.gate} işaretlenemedi", errors)
        state[key] = "PARTIAL" if partial else "PASS"
        save_state(base, state)
        if partial:
            print(f"PARTIAL: gate {args.gate} — BLOCKED_EXTERNAL fazlar raporlanmalı")
            return EXIT_BLOCKED
        print(f"PASS: gate {args.gate} → {state[key]}")
        return EXIT_PASS

    phase = str(int(args.phase))
    ph = state["phases"].get(phase)
    if ph is None or ph["status"] == "NOT_IN_SCOPE":
        return _report(False, f"faz {phase}", ["Faz hedef kapsamda değil (state.target_phases)"])

    if args.blocked:
        if len(args.blocked.strip()) < 20:
            return _report(False, f"faz {phase}", ["--blocked gerekçesi en az 20 karakter olmalı"])
        ph["status"] = "BLOCKED_EXTERNAL"
        ph["open_gaps"] = [f"İNSAN ADIMI: {args.blocked.strip()}"]
        ph["history"].append({"at": _now_iso(), "result": "BLOCKED_EXTERNAL", "reason": args.blocked.strip()})
        save_state(base, state)
        print(f"BLOCKED: faz {phase} BLOCKED_EXTERNAL olarak işaretlendi")
        return EXIT_BLOCKED

    errors, decision = check_phase(base, int(phase), state)
    if not errors:
        ids = list(PHASES[int(phase)]["sections"].keys())
        errors.extend(check_audit(base, f"phase-{phase}", ids, phase_deps(base, int(phase))))
    ph["attempts"] += 1
    if not errors:
        ph["status"] = "VERIFIED_PASS"
        ph["open_gaps"] = []
        ph["history"].append({"at": _now_iso(), "result": "VERIFIED_PASS", "attempt": ph["attempts"]})
        nxt = [p for p in state["target_phases"] if state["phases"][str(p)]["status"] not in ("VERIFIED_PASS", "BLOCKED_EXTERNAL")]
        state["current_phase"] = nxt[0] if nxt else None
        save_state(base, state)
        print(f"PASS: faz {phase} VERIFIED_PASS (deneme {ph['attempts']})")
        return EXIT_PASS

    ph["open_gaps"] = errors
    if decision and len(errors) == 1:
        ph["status"] = "BLOCKED_DECISION"
        result = "BLOCKED_DECISION"
    elif ph["attempts"] >= MAX_ATTEMPTS:
        ph["status"] = "BLOCKED_LOOP_LIMIT"
        result = "BLOCKED_LOOP_LIMIT"
    else:
        ph["status"] = "FAILED_REMEDIATING"
        result = "FAILED_REMEDIATING"
    ph["history"].append({"at": _now_iso(), "result": result, "attempt": ph["attempts"], "gaps": len(errors)})
    save_state(base, state)
    blocked = result != "FAILED_REMEDIATING"
    if result == "BLOCKED_LOOP_LIMIT":
        errors = errors + [f"{MAX_ATTEMPTS} deneme sınırına ulaşıldı: kök neden raporu ve kullanıcı kararı gerekli"]
    return _report(False, f"faz {phase} → {result}", errors, blocked=blocked)


def cmd_status(args) -> int:
    base = Path(args.dir)
    state, s_errors = load_state(base)
    if state is None:
        return _report(False, "status", s_errors)
    print(f"Proje: {state['project_name']} | mod: {state['mode']} | Gate A: {state.get('gate_a_status')} | Final: {state.get('final_audit_status')}")
    for num in sorted(state["phases"], key=int):
        ph = state["phases"][num]
        if ph["status"] == "NOT_IN_SCOPE":
            continue
        gaps = f" | açık eksik: {len(ph['open_gaps'])}" if ph["open_gaps"] else ""
        print(f"  Faz {num} ({PHASES[int(num)]['title']}): {ph['status']} | deneme {ph['attempts']}{gaps}")
    pending = [p for p in state["target_phases"] if state["phases"][str(p)]["status"] not in ("VERIFIED_PASS", "BLOCKED_EXTERNAL")]
    if s_errors:
        for e in s_errors:
            print(f"  ! {e}")
        return EXIT_FAIL
    if pending:
        print(f"Sıradaki: Faz {pending[0]}")
    elif state.get("final_audit_status") not in ("PASS", "PARTIAL"):
        print("Sıradaki: final çapraz denetim (check --gate final --with-audit, ardından mark --gate final)")
    else:
        print("Tüm hedef fazlar kapandı.")
    return EXIT_PASS


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="elephants-brain deterministik kapı doğrulayıcı")
    p.add_argument("--dir", default=".elephants-brain", help="Çalışma dizini (varsayılan: .elephants-brain)")
    sub = p.add_subparsers(dest="cmd")

    i = sub.add_parser("init", help="state.json ve klasörleri oluştur")
    i.add_argument("--project", required=True)
    i.add_argument("--mode", choices=MODES, default="full_v1")
    i.add_argument("--phases", default="1-8", help="ör. 1-8 veya 5,6,7")
    i.add_argument("--platforms", default="ios,android")
    i.add_argument("--regions", default="", help="ör. TR,EU,US")
    i.add_argument("--children", action="store_true", help="Hedef kitlede çocuk olasılığı var")
    i.add_argument("--code", action="store_true", help="Kod üretimi/değişikliği kapsamda (kanıt dosyası zorunlu)")
    i.add_argument("--force", action="store_true")

    for name in ("check", "mark"):
        c = sub.add_parser(name, help="Fazı/kapıyı doğrula" if name == "check" else "Doğrula ve state.json'a yaz")
        g = c.add_mutually_exclusive_group(required=True)
        g.add_argument("--phase", type=int, choices=sorted(PHASES))
        g.add_argument("--gate", choices=("a", "final"))
        if name == "check":
            c.add_argument("--with-audit", action="store_true", help="Bağımsız denetim raporunu da doğrula")
        else:
            c.add_argument("--blocked", help="Fazı BLOCKED_EXTERNAL yap (yalnızca insan adımı kaldıysa)")

    sub.add_parser("status", help="Durum ve sıradaki adım")
    return p


def main(argv: Optional[List[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    commands = ("init", "check", "mark", "status")
    # Backward compatibility (v1): `[--dir D] --phase N|gate-a|all` without a subcommand.
    if "--phase" in argv and not any(a in commands for a in argv):
        k = argv.index("--phase")
        val = argv[k + 1] if len(argv) > k + 1 else ""
        rest = argv[:k] + argv[k + 2:]
        if val in ("gate-a", "a"):
            argv = rest + ["check", "--gate", "a"]
        elif val in ("all", "final"):
            argv = rest + ["check", "--gate", "final"]
        else:
            argv = rest + ["check", "--phase", val]
    # Allow --dir before or after the subcommand.
    if "--dir" in argv and argv.index("--dir") > 0 and argv[0] in commands:
        k = argv.index("--dir")
        argv = argv[k:k + 2] + argv[:k] + argv[k + 2:]
    args = build_parser().parse_args(argv)
    if args.cmd is None:
        build_parser().print_help()
        return EXIT_FAIL
    return {"init": cmd_init, "check": cmd_check, "mark": cmd_mark, "status": cmd_status}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
