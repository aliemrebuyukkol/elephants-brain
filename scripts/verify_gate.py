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

Only `mark` writes VERIFIED_PASS into state.json (with a sha256 fingerprint the
gates re-check), so a phase cannot be marked
done without passing these checks and an audit.

Exit codes: 0 = PASS, 1 = FAIL (fix and re-run), 2 = BLOCKED (needs a human:
external blocker, user decision, or loop limit reached).

Standard library only; Python 3.9+.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import itertools
import time
import json
import math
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
GATE_A_PRECONDITION = "full_v1 modunda Gate A PASS olmadan"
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
    # Upper-case markers are matched case-sensitively so localized words
    # (es/pt "todo") do not trip them; XXX inside input masks ("5XX XXX XX XX") is allowed.
    (r"(?-i:\bTODO\b)", "TODO"),
    (r"(?-i:\bTBD\b)", "TBD"),
    (r"(?-i:\bFIXME\b)", "FIXME"),
    (r"(?-i:(?<![\dX] )(?<![\dX])\bXXX\b(?! ?[\dX]))", "XXX"),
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
# "N/A: …", "**N/A:** …", "**N/A** …", "N/A — …", "Uygulanamaz. …", "Not applicable: …" count as N/A.
# The marker must be followed by a separator (or bold close), so a sentence that merely
# starts with the word ("Uygulanamaz düzenlemeler tabloda…") is ordinary content.
# Bare "NA" is not accepted: it is also the North America region code.
NA_RE = re.compile(r"^[\s>*_\-]*(?:N/A|UYGULANAMAZ|UYGULANMAZ|NOT APPLICABLE)(?![\w/])"
                   r"(?:[*_]*\s*[:.;,—–(-]|[*_]+(?=\s)|[ \t]*(?:\n|$)|\s+(?=(?:çünkü|zira|because|since)\b))"
                   r"[\s*_.:;,—–-]*(.*)",
                   re.IGNORECASE | re.DOTALL)
DATE_RE = re.compile(r"(?:Doğrulama tarihi|Dogrulama tarihi|Verified on)[\s*_]*:[\s*_]*(\d{4}-\d{2}-\d{2})", re.IGNORECASE)
# Only the dedicated sources heading ("## Kaynaklar ve varsayımlar", "## Sources"); a sub-heading
# such as "### Gelir kaynakları" is ordinary section content.
SOURCES_HEADING_RE = re.compile(
    r"^#{1,6}\s+[*_]*(?:\d+[.)]?\s*)?(?:Kaynaklar|Kaynakça|Sources|References)"
    r"(?:\s+(?:ve|and|&)\s+(?:varsayımlar|assumptions))?[*_]*\s*:?\s*$", re.IGNORECASE | re.MULTILINE)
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
    except ValueError as exc:  # JSONDecodeError and UnicodeDecodeError (e.g. saved as cp1254)
        return None, [f"state.json geçersiz JSON/UTF-8: {exc} (`init --force` ile yeniden kur)"]
    if not isinstance(data, dict):
        return None, ["state.json bir JSON nesnesi değil (`init --force` ile yeniden kur)"]
    if not isinstance(data.get("phases", {}), dict) or not all(
            isinstance(ph, dict) for ph in (data.get("phases") or {}).values()):
        return None, ["state.json phases alanı bozuk (`init --force` ile yeniden kur)"]
    errors = []
    for key in ("project_name", "mode", "target_phases", "phases", "context"):
        if key not in data:
            errors.append(f"state.json alan eksik: {key}")
    if data.get("mode") not in MODES:
        errors.append(f"state.json mode geçersiz: {data.get('mode')!r}")
    for num, ph in (data.get("phases") or {}).items():
        if ph.get("status") not in PHASE_STATUSES:
            errors.append(f"state.json faz {num} status geçersiz: {ph.get('status')!r}")
    if not errors:
        targets = {int(p) for p in data.get("target_phases", [])}
        for num, ph in data["phases"].items():
            if (int(num) in targets) == (ph.get("status") == "NOT_IN_SCOPE"):
                errors.append(f"state.json faz {num}: target_phases ile durum ({ph.get('status')}) çelişiyor")
        # The scope diff comes first: a status conflict is usually a symptom of a hand-edited scope.
        errors = scope_errors(data) + errors
    return data, errors


SCOPE_ERROR = "state.json kapsamı"


def live_scope(state: dict) -> dict:
    """The fields that decide what the script enforces; changed only through init/rescope."""
    ctx = state.get("context", {})
    return {
        "mode": state.get("mode"),
        "target_phases": sorted(int(p) for p in state.get("target_phases", [])),
        "platforms": sorted(ctx.get("platforms", [])),
        "code_in_scope": bool(ctx.get("code_in_scope")),
    }


def scope_fingerprint(scope: dict) -> str:
    return hashlib.sha256(json.dumps(scope, sort_keys=True).encode()).hexdigest()


def sign_scope(state: dict) -> None:
    state["scope"] = live_scope(state)
    state["scope_fingerprint"] = scope_fingerprint(state["scope"])


_SCOPE_CACHE: Dict[str, Optional[dict]] = {}


def recover_scope(fingerprint: str) -> Optional[dict]:
    """The scope space is small (4 modes × 255 phase sets × 3 platform sets × 2), so the
    recorded scope can be recovered from its fingerprint even if the `scope` dict was edited."""
    if fingerprint not in _SCOPE_CACHE:
        found = None
        phase_sets = [list(c) for n in range(1, len(PHASES) + 1) for c in itertools.combinations(sorted(PHASES), n)]
        for mode in MODES:
            for plats in (["android"], ["ios"], ["android", "ios"]):
                for code in (False, True):
                    for tp in phase_sets:
                        cand = {"mode": mode, "target_phases": tp, "platforms": plats, "code_in_scope": code}
                        if scope_fingerprint(cand) == fingerprint:
                            found = cand
                            break
                    if found:
                        break
                if found:
                    break
            if found:
                break
        _SCOPE_CACHE[fingerprint] = found
    return _SCOPE_CACHE[fingerprint]


def scope_record(state: dict) -> Tuple[str, Optional[dict]]:
    """('ok' | 'legacy' | 'edited_record' | 'fingerprint_missing' | 'broken', recorded scope)."""
    stored, fp = state.get("scope"), state.get("scope_fingerprint")
    if stored is None and fp is None:
        return "legacy", None
    if isinstance(stored, dict) and fp == scope_fingerprint(stored):
        return "ok", stored
    if isinstance(fp, str):
        rec = recover_scope(fp)
        if rec:
            return "edited_record", rec
    if isinstance(stored, dict) and fp is None:
        return "fingerprint_missing", stored
    return "broken", None


def scope_errors(state: dict) -> List[str]:
    kind, stored = scope_record(state)
    if kind == "legacy":
        return [f"{SCOPE_ERROR} kaydı yok (kapsam kaydından önceki eski şema). Mevcut kapsamı kullanıcıya gösterip "
                "onaylatın, sonra `rescope --adopt --reason \"<kullanıcının onayı>\"`."]
    if kind == "broken":
        return [f"{SCOPE_ERROR} kaydı bozuk ve kurtarılamıyor. `init --force` ile durumu yeniden oluşturun "
                "(artefaktlar klasörde kalır, fazlar yeniden doğrulanır)."]
    if kind == "edited_record":
        return [f"{SCOPE_ERROR} kaydı elle değiştirilmiş; özetten kurtarılan kayıtlı kapsam: {stored}. "
                "`rescope --restore` ile bu kapsama dönün; değişiklik gerekiyorsa ardından kullanıcı onayıyla rescope."]
    if kind == "fingerprint_missing":
        return [f"{SCOPE_ERROR} özeti (scope_fingerprint) silinmiş; dosyadaki kayıt doğrulanamıyor: {stored}. "
                "Kullanıcıya gösterin; doğruysa `rescope --restore` (doğrulanmamış diye geçmişe yazılır), "
                "değilse `init --force`."]
    live = live_scope(state)
    diff = [f"{k}: kayıtlı {stored.get(k)!r} ≠ dosyada {live[k]!r}" for k in live if stored.get(k) != live[k]]
    if diff:
        return [f"{SCOPE_ERROR} elle değiştirilmiş ({'; '.join(diff)}). Elle değişiklik kabul edilmez: "
                "`rescope --restore` ile kayıtlı kapsama dönün; değişiklik gerekiyorsa ardından kullanıcı onayıyla "
                "`rescope --phases/--code/--no-code/--platforms/--mode ... --reason \"...\"`."]
    return []


def save_state(base: Path, state: dict) -> None:
    state["updated_at"] = _now_iso()
    path = base / "state.json"
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def split_sections(text: str) -> Dict[str, str]:
    """Map each [EB-x.y] tag to the text under its heading.

    A section ends at the next heading of the same or a higher level (tagged or
    not), so an empty section cannot borrow the text of the following one.
    Deeper sub-headings stay inside the section.
    """
    sections: Dict[str, List[str]] = {}
    current: Optional[str] = None
    level = 0
    in_fence = False
    for line in text.splitlines():
        if line.strip().startswith("```"):
            in_fence = not in_fence
        m = None if in_fence else HEADING_RE.match(line)
        if m:
            tag = TAG_RE.search(m.group(2))
            if tag:
                current, level = tag.group(1), len(m.group(1))
                sections.setdefault(current, [])
                continue
            if current is not None and (len(m.group(1)) <= level or SOURCES_HEADING_RE.match(line)):
                current = None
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


SEPARATOR_RE = re.compile(r"^\s*\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)*\|?\s*$")
EMPTY_CELL_VALUES = ("", "-", "--", "---", "—", "–", "?", "...", "…")


def split_cells(line: str) -> List[str]:
    """Split a GFM table row into cells; inline code and escaped pipes are not separators."""
    s = re.sub(r"`[^`]*`", "code", line.strip())
    s = s.replace("\\|", "/")
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")]


def clean_cell(cell: str) -> str:
    """Drop markdown emphasis, emoji and punctuation around a cell value."""
    c = re.sub(r"[*_~`]", "", cell)
    c = re.sub(r"[^\w/ .:-]", " ", c)
    return re.sub(r"\s+", " ", c).strip()


def iter_table_rows(text: str, with_width: bool = False):
    """Yield (line_no, cells) for the header and body rows of every GFM table.

    With with_width=True yields (line_no, cells, header_width) instead.

    A table is recognised by its separator row (`| --- | --- |` or `--- | ---`),
    so tables without a leading pipe are covered too. Fenced code is skipped.
    """
    lines = text.splitlines()
    fenced, in_fence = [], False
    for line in lines:
        if line.strip().startswith("```"):
            in_fence = not in_fence
            fenced.append(True)
        else:
            fenced.append(in_fence)
    i = 1
    while i < len(lines):
        is_sep = not fenced[i] and "|" in lines[i] and SEPARATOR_RE.match(lines[i])
        if is_sep and "|" in lines[i - 1] and not fenced[i - 1]:
            header = split_cells(lines[i - 1])
            yield (i, header, len(header)) if with_width else (i, header)
            j = i + 1
            while j < len(lines) and not fenced[j] and "|" in lines[j] and lines[j].strip():
                cells = split_cells(lines[j])
                yield (j + 1, cells, len(header)) if with_width else (j + 1, cells)
                j += 1
            i = j
        else:
            i += 1


def _is_empty_cell(cell: str) -> bool:
    v = re.sub(r"&nbsp;|[\u200b\u200c\u200d\u2060\ufeff\u00a0*_~`]", "", cell).strip()
    return v in EMPTY_CELL_VALUES


def find_empty_table_cells(text: str) -> List[int]:
    """Rows with an empty/filler cell, or fewer cells than the header (GFM renders those as empty)."""
    return [no for no, cells, width in iter_table_rows(text, with_width=True)
            if len(cells) < width or any(_is_empty_cell(c) for c in cells)]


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
    raw = re.sub(r"[%\s\u00a0₺$€£]", "", raw)
    if "," in raw and "." in raw:
        if raw.rfind(",") > raw.rfind("."):   # 1.357,90 (TR/EU)
            raw = raw.replace(".", "").replace(",", ".")
        else:                                  # 1,357.90 (EN)
            raw = raw.replace(",", "")
    elif raw.count(",") == 1:
        raw = raw.replace(",", ".")            # 149,99
    elif raw.count(",") > 1:
        raw = raw.replace(",", "")             # 1,357,000
    elif raw.count(".") > 1:
        raw = raw.replace(".", "")             # 1.357.000
    try:
        val = float(raw)
    except ValueError:
        return None
    return val if math.isfinite(val) else None


def _ambiguous_number(raw: Optional[str]) -> bool:
    """'1.200' or '1,357': one separator followed by exactly three digits is 1200 in TR/EU and 1.2 in EN."""
    if not raw:
        return False
    r = re.sub(r"[%\s\u00a0₺$€£]", "", raw)
    return bool(re.fullmatch(r"-?[1-9]\d{0,2}[.,]\d{3}", r))


def _close(a: float, b: float) -> bool:
    if b == 0:
        return abs(a) < 1e-9
    return abs(a - b) / abs(b) <= TOLERANCE


# --------------------------------------------------------------------------
# Special checks
# --------------------------------------------------------------------------
# Mom Test: questions about hypothetical/future behaviour are banned.
# In Turkish the aorist + 2nd-person question particle ("-Ir mIsInIz") is both
# "would you …?" and the ordinary polite request ("bahseder misiniz?", "açar
# mısınız?"). Only the verb tells them apart, so the aorist branch is limited to
# intent/value verbs (use, pay, buy, want, recommend, switch …). Polite requests
# with any other verb pass; past (kullandın mı) and present (-yor) are not aorist.
_P2 = r"m[ıiuü](?:s[ıiuü]n(?:[ıiuü]z)?|y?d[ıiuü]n(?:[ıiuü]z)?|y[ıi]z)\b"
_INTENT_STEMS = (r"(?:kullan|öde|satın al|al|abone ol|üye ol|kaydol|indir|yükle|yükselt|dene|tavsiye ed|öner|tercih ed|"
                 r"para ver|harca|yara|iste|bekle|düşün|ihtiyaç duy|ilgilen|bul|geç|değiştir|bırak|vazgeç|sil|hazır ol)")
# Strong hypothetical cues: "böyle bir … olsa", "sizce", "gelecekte"; polite verbs after them stay free.
_STRONG_CUE = r"(?:sizce|böyle bir|gelecekte|ileride|olsa(?:ydı)?|varsayalım|diyelim ki)"
# Conditional premises: whatever follows them is hypothetical by construction, so the particle aorist
# ("… olsa ona güvenir misiniz?") is flagged with any verb.
_COND_CUE = r"(?:olsa(?:ydı)?|varsayalım|diyelim ki)"
_POLITE_VERB = r"(?:anlat|göster|açıkla|bahsed|paylaş|söyle|detaylandır|hatırla|tarif|örnek ver|aç)"
# 2nd-person aorist with the personal ending ("ödersiniz", "kullanırsın"); the particle form
# ("… verir misiniz") is left to the intent-verb branch, since after a cue it is often a polite request.
_AOR_2P = r"\w+?(?<!yo)rs[ıiuü]n(?:[ıiuü]z)?\b"
# Polite requests built from noun + light verb, addressed to the interviewee ("örnek verir misiniz",
# "yardımcı olur musunuz"). Third person ("… yardımcı olur mu?") and "your (payment) details"
# ("bilgilerinizi verir misiniz") are not requests and stay in.
_POLITE_PHRASE_RE = re.compile(r"\b(?:örnek|tarif|yardımcı|bilgi(?!\w*n[ıi]z)|detay|açıklama)\w*\s+(?:ver|ed|ol|yap)\w*\s+"
                               + _P2, re.IGNORECASE)
# Hypothetical cue + third-person evaluation: "Sizce böyle bir uygulama faydalı olur mu?"
_HYPO_CUE = r"(?:sizce|böyle bir|bu (?:uygulama|özellik|ürün|fiyat|hizmet|çözüm)\w*|gelecekte|ileride|olsa(?:ydı)?)"
_EVAL_VERBS = r"(?:olur|olacak|gelir|yarar|kolaylaştırır|çözer|ister|işe yarar)"
HYPOTHETICAL_PATTERNS = [
    re.compile(r"\b" + _INTENT_STEMS + r"\w*?(?<!yo)r\s+" + _P2, re.IGNORECASE),                          # kullanır mısınız, öder misiniz
    re.compile(r"\b\w+(?:acak|ecek)\s+" + _P2, re.IGNORECASE),                                       # kullanacak mısın
    re.compile(r"\b" + _INTENT_STEMS + r"\w*?(?<!l[ae])r\s+m[ıiuü]\b", re.IGNORECASE),               # işinize yarar mı
    re.compile(r"\b" + _INTENT_STEMS + r"\w*?(?<!l[ae])rd[ıiuü](?:n[ıiuü]z|n|m|k)\b", re.IGNORECASE),  # öderdiniz
    re.compile(r"\bhazır\s+m[ıi](?:s[ıi]n(?:[ıi]z)?)\b", re.IGNORECASE),                            # ödemeye hazır mısınız
    re.compile(r"\b" + _HYPO_CUE + r"\b[^?]*?\b" + _EVAL_VERBS + r"\s+m[ıiuü]\b", re.IGNORECASE),     # böyle bir … olur mu
    re.compile(r"\b(?:arkadaş|çevre|başkalar|tanıdık)\w*\b[^?]*?\b(?:paylaş|göster|öner|tavsiye ed)\w*?(?<!yo)r\s+"
               + _P2, re.IGNORECASE),                                                               # arkadaşlarınıza önerir misiniz
    re.compile(r"\b" + _STRONG_CUE + r"\b[^?]*?\b(?!" + _POLITE_VERB + r")" + _AOR_2P, re.IGNORECASE),  # böyle bir … ödersiniz
    re.compile(r"\b" + _COND_CUE + r"\b[^?]*?\b\w+?(?<!yo)r\s+" + _P2, re.IGNORECASE),             # … olsa güvenir misiniz
    re.compile(r"(?:\b(?:ödeme|para|ücret|abonelik|kart)\w*(?<![dt][ae]n)|\d+(?:[.,]\d+)?\s*(?:TL|₺|\$|€|USD|EUR|dolar|lira))"
               r"\s+(?:(?!örnek|bilgi(?!\w*n[ıi]z)|detay)\w+\s+)?(?:yap|ver|öde|al)\w*?r\s+" + _P2, re.IGNORECASE),                                       # 50 TL verir misiniz
    re.compile(r"\b(?:iste|öner|tavsiye ed)\w*?(?<!yo)rs[ıiuü]n(?:[ıiuü]z)?\b", re.IGNORECASE),       # hangi özellikleri istersiniz
    re.compile(r"\b(?:would|will) you\b|\bhow much would\b", re.IGNORECASE),
]


def is_hypothetical(question: str) -> bool:
    q = question.replace("İ", "i").replace("I", "ı")  # Turkish casing; re.IGNORECASE does not map İ→i
    q = _POLITE_PHRASE_RE.sub(" ", q)
    return any(p.search(q) for p in HYPOTHETICAL_PATTERNS)


def _is_question(text: str) -> bool:
    return text.strip().rstrip("\"'”’»)]*_ ").endswith("?")


def check_mom_test(section: str) -> List[str]:
    questions = []
    for line in section.splitlines():
        parts = split_cells(line) if "|" in line else [line]
        if any(_is_question(p) for p in parts):
            questions.append(line)
    if len(questions) < 8:
        return [f"[EB-1.3] En az 8 görüşme sorusu gerekli, bulunan: {len(questions)}"]
    unique = {_normalize_line(q) for q in questions}
    if len(unique) < 8:
        return [f"[EB-1.3] En az 8 farklı soru gerekli; numara/ek dışında aynı olanlar tek sayılır (farklı: {len(unique)})"]
    hypothetical = [q for q in questions if is_hypothetical(q)]
    if hypothetical:
        return [f"[EB-1.3] Varsayımsal/gelecek sorusu yasak (Mom Test): {hypothetical[0].strip()[:80]}"]
    return []


SUB_KEYS = ("PRICE_GROSS", "VAT_RATE", "STORE_FEE_RATE", "REFUND_RATE", "VARIABLE_COST_PER_PERIOD", "EXPECTED_PAID_PERIODS")


def check_economics(text: str) -> Tuple[List[str], bool]:
    """Returns (errors, needs_user_decision).

    Thresholds are applied to the script's own recomputed values, never to the
    declared ones, so the ±5% consistency tolerance cannot be stacked to cross 3.0.
    """
    blocks = parse_kv_blocks(text, "eb-economics")
    if not blocks:
        return ["[EB-2.3] ```eb-economics bloğu yok (bkz. references/05)"], False
    if len(blocks) > 1:
        return [f"[EB-2.3] Tam olarak bir eb-economics bloğu olmalı (bulunan: {len(blocks)}); senaryolar EB-2.5 tablosuna yazılır"], False
    kv = blocks[0]
    errors: List[str] = []
    verdict = (kv.get("UNIT_ECONOMICS_VERDICT") or "").upper()
    if verdict not in ("VIABLE", "NOT_VIABLE"):
        errors.append("[EB-2.3] UNIT_ECONOMICS_VERDICT VIABLE veya NOT_VIABLE olmalı")
    ambiguous = [k for k, v in kv.items() if _ambiguous_number(v) and k not in ("MODEL_TYPE", "CURRENCY")]
    if ambiguous:
        return [f"[EB-2.3] Belirsiz sayı ({', '.join(f'{k}: {kv[k]}' for k in ambiguous)}): '1.200' hem 1200 hem 1,2 okunabilir. "
                "Binlik ayırıcı kullanma (1200 veya 1200,00) ya da ondalığı açık yaz (1,20)."], False
    model = (kv.get("MODEL_TYPE") or "").lower()
    if not model:
        errors.append("[EB-2.3] MODEL_TYPE zorunlu (subscription, one_time, ads, hybrid)")
    cpi, conv = _num(kv, "CPI"), _num(kv, "INSTALL_TO_PAID_CONVERSION")
    cac_decl, ltv_decl = _num(kv, "CAC"), _num(kv, "NET_LTV")
    for key, val in (("CPI", cpi), ("INSTALL_TO_PAID_CONVERSION", conv), ("CAC", cac_decl), ("NET_LTV", ltv_decl)):
        if val is None:
            errors.append(f"[EB-2.3] eb-economics alanı eksik/sayısal değil: {key}")
    if errors:
        return errors, False
    if not (0 < conv <= 1):
        return ["[EB-2.3] INSTALL_TO_PAID_CONVERSION 0-1 arası oran olmalı (ör. 0.05)"], False
    if cpi < 0 or cac_decl < 0:
        return ["[EB-2.3] CPI ve CAC negatif olamaz"], False

    # LTV: recomputed for subscriptions; any subscription key makes all six mandatory.
    is_sub = "sub" in model or "abone" in model or any(k in kv for k in SUB_KEYS)
    ltv_true = ltv_decl
    net_period = None
    if is_sub:
        missing = [k for k in SUB_KEYS if _num(kv, k) is None]
        if missing:
            return [f"[EB-2.3] Abonelik modelinde şu alanlar sayısal olarak zorunlu: {', '.join(missing)} "
                    "(LTV_METHOD abonelik hesabının yerine geçmez)"], False
        price, vat, fee, refund, var, periods = (_num(kv, k) for k in SUB_KEYS)
        for key, val in (("VAT_RATE", vat), ("STORE_FEE_RATE", fee), ("REFUND_RATE", refund)):
            if not (0 <= val < 1):
                errors.append(f"[EB-2.3] {key} 0-1 arası oran olmalı")
        if price <= 0 or periods <= 0:
            errors.append("[EB-2.3] PRICE_GROSS ve EXPECTED_PAID_PERIODS pozitif olmalı")
        if var < 0:
            errors.append("[EB-2.3] VARIABLE_COST_PER_PERIOD negatif olamaz")
        if errors:
            return errors, False
        net_period = price / (1 + vat) * (1 - fee) * (1 - refund) - var
        ltv_true = net_period * periods
        if not _close(ltv_decl, ltv_true):
            errors.append(f"[EB-2.3] NET_LTV tutarsız: beyan {ltv_decl:.2f}, hesaplanan {ltv_true:.2f} "
                          "(KDV komisyondan önce düşülür; formül references/05)")
    elif not kv.get("LTV_METHOD"):
        errors.append("[EB-2.3] Abonelik dışı modelde LTV_METHOD ile hesap yöntemi açıklanmalı")

    if verdict == "VIABLE" and (ltv_true <= 0 or (net_period is not None and net_period <= 0)):
        errors.append(f"[EB-2.3] VIABLE denmiş ama net LTV pozitif değil ({ltv_true:.2f})")

    if cpi == 0:  # organic-only acquisition
        if not kv.get("ORGANIC_ONLY_JUSTIFICATION"):
            errors.append("[EB-2.3] CPI 0 ise ORGANIC_ONLY_JUSTIFICATION zorunlu")
        if cac_decl != 0:
            errors.append(f"[EB-2.3] CPI 0 ise CAC 0 olmalı (beyan {cac_decl:.2f})")
        pess_ltv = _num(kv, "PESSIMISTIC_NET_LTV")
        if pess_ltv is None:
            errors.append("[EB-2.3] Organik modelde PESSIMISTIC_NET_LTV zorunlu (EB-2.5 kötümser senaryo)")
        elif verdict == "VIABLE" and pess_ltv <= 0:
            errors.append(f"[EB-2.3] Kötümser senaryoda net LTV {pess_ltv:.2f} ≤ 0: VIABLE ile uyumsuz")
        if errors:
            return errors, False
        if verdict == "NOT_VIABLE":
            return ["[EB-2.3] UNIT_ECONOMICS_VERDICT: NOT_VIABLE (organik model). Kullanıcı kararı gerekli."], True
        return [], False

    cac_true = cpi / conv
    if not _close(cac_decl, cac_true):
        errors.append(f"[EB-2.3] CAC tutarsız: beyan {cac_decl:.2f}, CPI/dönüşüm = {cac_true:.2f}")
    ratio_true = ltv_true / cac_true
    ratio_decl, pess = _num(kv, "LTV_CAC_RATIO"), _num(kv, "PESSIMISTIC_LTV_CAC_RATIO")
    if ratio_decl is None or not _close(ratio_decl, ratio_true):
        errors.append(f"[EB-2.3] LTV_CAC_RATIO tutarsız/eksik: hesaplanan {ratio_true:.2f}")
    if pess is None:
        errors.append("[EB-2.3] PESSIMISTIC_LTV_CAC_RATIO zorunlu (EB-2.5 kötümser senaryo)")
    elif pess > ratio_true * (1 + TOLERANCE):
        errors.append(f"[EB-2.3] Kötümser oran ({pess:.2f}) temel orandan ({ratio_true:.2f}) yüksek olamaz")
    if errors:
        return errors, False
    if verdict == "VIABLE":
        if ratio_true < LTV_CAC_MIN:
            errors.append(f"[EB-2.3] VIABLE denmiş ama yeniden hesaplanan LTV/CAC {ratio_true:.2f} < {LTV_CAC_MIN}. "
                          "Rakamları zorlamak yasak: modeli gerçekten değiştir ya da NOT_VIABLE yaz.")
        if pess < PESSIMISTIC_LTV_CAC_MIN:
            errors.append(f"[EB-2.3] Kötümser senaryo LTV/CAC {pess:.2f} < {PESSIMISTIC_LTV_CAC_MIN}: risk VIABLE ile uyumsuz.")
        return errors, False
    # NOT_VIABLE is an honest outcome that needs the user's decision.
    return [f"[EB-2.3] UNIT_ECONOMICS_VERDICT: NOT_VIABLE (LTV/CAC {ratio_true:.2f}). Kullanıcı kararı gerekli."], True


# Only the status cell decides: item text and evidence may legitimately say "1320×2868",
# "eşiğin altında kaldı", "ödeme başarısız olduğunda …" or "fail-safe".
PREAUDIT_STATUS_RE = re.compile(r"^(?:(?:durum|status)\s*:\s*)?(PASS|FAIL|PLANNED|N/A)\b", re.IGNORECASE)
PREAUDIT_NEGATIVE_RE = re.compile(r"^(?:(?:durum|status)\s*:\s*)?(?:FAIL\w*|BAŞARISIZ|BASARISIZ|KALDI|NOT PASS|NO PASS|"
                                  r"GEÇMEDİ|GECMEDI)\b", re.IGNORECASE)
NEGATIVE_MARKS = ("✗", "✘", "❌", "⛔", "🔴")
# Status column: a "Durum"/"Status" header wins over "Sonuç"/"Result".
STATUS_HEADER_PRIMARY = re.compile(r"\b(?:durum\w*|status)\b", re.IGNORECASE)
LEGEND_HEADER_RE = re.compile(r"\b(?:anlam\w*|açıklama\w*|meaning|legend|lejant)\b", re.IGNORECASE)
STATUS_HEADER_SECONDARY = re.compile(r"\b(?:sonuç\w*|results?)\b", re.IGNORECASE)
# Without a status header, only a cell that is *just* a status value counts (never prose).
STATUS_TOKEN_RE = re.compile(r"^(?:(?:durum|status)\s*:\s*)?(?:PASS|FAIL\w*|PLANNED|N/A|BAŞARISIZ|BASARISIZ|NOT PASS|"
                             r"GEÇMEDİ|GECMEDI)$", re.IGNORECASE)


def _status_cell_negative(raw: str) -> bool:
    cleaned = clean_cell(raw)
    if PREAUDIT_NEGATIVE_RE.match(cleaned):
        return True
    lead = raw.strip(" *_`")
    return any(lead.startswith(m) for m in NEGATIVE_MARKS + ("×",))  # leading mark only: "PASS (önceki ❌ düzeltildi)" is PASS


def _is_status_token(raw: str) -> bool:
    cleaned = clean_cell(raw)
    return bool(STATUS_TOKEN_RE.match(cleaned)) or (not cleaned and _status_cell_negative(raw))


def _is_status_legend(heads: List[str], statuses, values: List[str]) -> bool:
    """A legend is recognised by its shape, not by header words: a 'meaning' column, 3-5 rows,
    a short code without digits in the first column (P, F, ✅ — never an item id like C01) and a
    bare, distinct status token in every row (never an annotated result like "FAIL (v7.1.1)")."""
    if not any(LEGEND_HEADER_RE.search(h) for h in heads) or not 3 <= len(statuses) <= 5:
        return False
    if len(set(values)) != len(values):
        return False
    for rid, cell in statuses:
        if len(rid) > 3 or any(ch.isdigit() for ch in rid) or not _is_status_token(cell):
            return False
    return True


def _preaudit_tables(section: str):
    """Yield (header, body_rows) per table."""
    lines = section.splitlines()
    table = None
    for no, cells in iter_table_rows(section):
        if no < len(lines) and SEPARATOR_RE.match(lines[no]):  # header row (next line is the separator)
            if table:
                yield table
            table = (cells, [])
        elif table:
            table[1].append(cells)
    if table:
        yield table


def check_store_preaudit(section: str) -> List[str]:
    ids = set()
    fails: List[str] = []
    for header, rows in _preaudit_tables(section):
        heads = [clean_cell(c) for c in header]
        col = next((i for i, h in enumerate(heads) if i and STATUS_HEADER_PRIMARY.search(h)), None)
        if col is None:
            col = next((i for i, h in enumerate(heads) if i and STATUS_HEADER_SECONDARY.search(h)), None)
        statuses = []
        for cells in rows:
            if col is not None and col < len(cells):
                cell = cells[col]
            else:
                cell = next((c for c in cells[1:] if _is_status_token(c)), "")
            statuses.append((clean_cell(cells[0]) if cells else "?", cell))
        values = [clean_cell(c).upper() or c.strip() for _, c in statuses]
        if _is_status_legend(heads, statuses, values):
            continue  # a status legend (PASS / FAIL / PLANNED / N/A explained), not checklist items
        for rid, cell in statuses:
            if _status_cell_negative(cell):
                fails.append(rid)
            elif PREAUDIT_STATUS_RE.match(clean_cell(cell)):
                ids.add(rid.lower())
    errors = []
    if len(ids) < 30:
        errors.append(f"[EB-6.4] Ön denetimde durum sütunlu (PASS/PLANNED/N/A) en az 30 farklı madde gerekli, bulunan: {len(ids)}")
    if fails:
        errors.append(f"[EB-6.4] Ön denetimde {len(fails)} FAIL/başarısız madde var ({', '.join(fails[:8])}); "
                      "düzeltilmeden geçilemez.")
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
        for plat in (p.lower() for p in platforms):
            if plat not in ASO_REQUIRED:
                errors.append(f"[EB-7.3] Bilinmeyen platform: {plat!r} (ios veya android)")
                continue
            for key in ASO_REQUIRED[plat]:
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
    errors: List[str] = []
    pending: Optional[str] = None
    commands = 0
    for no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if re.match(r"^\$\s+\S", line):
            if pending is not None:
                errors.append(f"{path.name}: '{pending[:50]}' komutunun EXIT_CODE satırı yok (satır {no} öncesi)")
            pending, commands = line, commands + 1
            continue
        m = re.match(r"^EXIT_CODE:\s*(-?\d+)\s*$", line)
        if m:
            if pending is None:
                errors.append(f"{path.name}: satır {no} EXIT_CODE bir komuta ait değil")
            elif m.group(1) != "0":
                errors.append(f"{path.name}: başarısız komut '{pending[:50]}' (EXIT_CODE {m.group(1)})")
            pending = None
    if pending is not None:
        errors.append(f"{path.name}: son komut '{pending[:50]}' için EXIT_CODE satırı yok")
    if not commands:
        errors.append(f"{path.name}: '$ komut' satırı yok")
    return errors


# --------------------------------------------------------------------------
# Phase / audit / gate checks
# --------------------------------------------------------------------------
def check_phase(base: Path, phase: int, state: Optional[dict], skip_evidence: bool = False) -> Tuple[List[str], bool]:
    """Returns (errors, needs_user_decision).

    skip_evidence is used only for BLOCKED_EXTERNAL phases, whose remaining
    step (e.g. a real-device run) is exactly what a human still has to do.
    """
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

    if phase >= 5 and state and state.get("mode") == "full_v1":
        open_a = [p for p in GATE_A_PHASES
                  if state.get("phases", {}).get(str(p), {}).get("status") != "VERIFIED_PASS"]
        if state.get("gate_a_status") != "PASS" or open_a:
            extra = f" (Faz {', '.join(map(str, open_a))} VERIFIED_PASS değil)" if open_a else ""
            errors.append(f"{GATE_A_PRECONDITION} Faz {phase} başlatılamaz{extra}")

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
    if rule.get("evidence") and ctx.get("code_in_scope") and not skip_evidence:
        errors.extend(check_evidence(base, phase))
    return errors, decision


def audit_path(base: Path, target: str) -> Path:
    return base / "audits" / f"{target}.md"


# File mtimes come from a coarse kernel clock that can trail time.time() by a few ms.
MTIME_SLACK = 0.05


def audit_floor(state: Optional[dict], target: str) -> float:
    """An audit must be newer than the phase's reopen (phase-N) or the last scope change (gates)."""
    if not state:
        return 0.0
    if target.startswith("phase-"):
        return float(state.get("phases", {}).get(target[6:], {}).get("reopened_at") or 0)
    return float(state.get("scope_changed_at") or 0)


def check_audit(base: Path, target: str, required_ids: List[str], newer_than: List[Path],
                allow_partial: bool = False, state: Optional[dict] = None) -> List[str]:
    """The audit must say PASS overall and give every rubric id its own PASS row.

    allow_partial is used only for BLOCKED_EXTERNAL phases: PARTIAL is then
    accepted for items that wait on a human step, FAIL never is.
    """
    path = audit_path(base, target)
    if not path.exists():
        return [f"Bağımsız denetim raporu yok: {path} (orkestratör denetçi çıktısını buraya yazmalı)"]
    text = path.read_text(encoding="utf-8")
    plain = re.sub(r"[*_]", "", text)
    ok_values = ("PASS", "PARTIAL") if allow_partial else ("PASS",)
    errors = []
    verdict = re.search(r"GENEL KARAR\s*:\s*([A-Z_]+)", plain, re.IGNORECASE)
    if not verdict or verdict.group(1).upper() not in ok_values:
        errors.append(f"{path.name}: 'GENEL KARAR: {' / '.join(ok_values)}' yok")
    rows = [[clean_cell(c) for c in cells] for _no, cells in iter_table_rows(text)]
    bad_values = ("FAIL",) if allow_partial else ("FAIL", "PARTIAL")
    if any(c.upper() in bad_values for r in rows for c in r[1:]):
        errors.append(f"{path.name}: tabloda {'/'.join(bad_values)} kriter var")
    for rid in required_ids:
        own = [r for r in rows if r and r[0].upper() == rid]
        if not own or not any(c.upper() in ok_values for c in own[0][1:]):
            errors.append(f"{path.name}: {rid} için kendi satırında PASS yok (her kriter ayrı satırda)")
    a_mtime = path.stat().st_mtime
    for dep in newer_than:
        if dep.exists() and dep.stat().st_mtime > a_mtime + 1:
            errors.append(f"{path.name}: denetim {dep.name} dosyasından eski; yeniden denetle")
    if a_mtime < audit_floor(state, target) - MTIME_SLACK:
        errors.append(f"{path.name}: denetim kapsam değişikliğinden / fazın yeniden açılmasından önce yazılmış; "
                      "artefaktı yeni kapsama göre güncelle ve yeniden denetle")
    return errors


def phase_fingerprint(base: Path, phase: int) -> str:
    """sha256 over the phase artifact and its evidence file, recorded by `mark`."""
    h = hashlib.sha256()
    for dep in phase_deps(base, phase):
        h.update(dep.name.encode())
        h.update(dep.read_bytes() if dep.exists() else b"<missing>")
    return h.hexdigest()


def economics_signature(base: Path) -> Optional[str]:
    """sha256 of the single eb-economics block; a user's NOT_VIABLE acceptance is bound to it."""
    path = base / "artifacts" / PHASES[2]["file"]
    if not path.exists():
        return None
    blocks = parse_kv_blocks(path.read_text(encoding="utf-8"), "eb-economics")
    if len(blocks) != 1:
        return None
    return hashlib.sha256(json.dumps(blocks[0], sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def not_viable_accepted(base: Path, ph: dict, errors: List[str], decision: bool) -> bool:
    """True only if NOT_VIABLE is the sole error and the user accepted exactly these numbers."""
    acc = ph.get("accepted_economics") or {}
    return bool(decision and len(errors) == 1 and acc.get("signature")
                and acc["signature"] == economics_signature(base))


def check_closed_phase(base: Path, p: int, state: dict) -> List[str]:
    """Re-verify a phase that state.json says is closed: content, its own audit, and fingerprint."""
    ph = state.get("phases", {}).get(str(p), {})
    st = ph.get("status")
    blocked = st == "BLOCKED_EXTERNAL"
    errs, decision = check_phase(base, p, state, skip_evidence=blocked)
    if not_viable_accepted(base, ph, errs, decision):
        errs = []  # NOT_VIABLE accepted by the user for these exact numbers (mark --accept-not-viable)
    ids = list(PHASES[p]["sections"])
    errs += check_audit(base, f"phase-{p}", ids, phase_deps(base, p), allow_partial=blocked, state=state)
    if ph.get("fingerprint") != phase_fingerprint(base, p):
        errs.append("artefakt/kanıt `mark` sonrasında değişmiş ya da durum elle yazılmış; yeniden denetle ve `mark` et")
    return [f"[Faz {p}] {e}" for e in errs]


def phase_deps(base: Path, phase: int) -> List[Path]:
    deps = [base / "artifacts" / PHASES[phase]["file"]]
    ev = base / "evidence" / f"phase-{phase}.md"
    if ev.exists():
        deps.append(ev)
    return deps


def check_gate(base: Path, gate: str, state: dict, with_audit: bool) -> Tuple[List[str], bool]:
    """Returns (errors, partial). partial=True means only BLOCKED_EXTERNAL items remain.

    Every phase the gate depends on is re-verified (artifact, its own audit and
    the fingerprint recorded by `mark`), so neither an edit after `mark` nor a
    hand-edited state.json gets through.
    """
    errors: List[str] = []
    phases = state.get("phases", {})
    targets = sorted(int(p) for p, ph in phases.items() if ph.get("status") != "NOT_IN_SCOPE")
    partial = False
    if gate == "a":
        need = [p for p in GATE_A_PHASES if p in targets]
        if not need:
            errors.append("Gate A: hedef fazlarda 1-4 yok; bu modda Gate A uygulanmaz")
        for p in need:
            st = phases.get(str(p), {}).get("status")
            if st != "VERIFIED_PASS":
                errors.append(f"Gate A: Faz {p} durumu {st} (VERIFIED_PASS gerekli)")
                continue
            errors.extend(check_closed_phase(base, p, state))
        if with_audit:
            deps = [d for p in need for d in phase_deps(base, p)]
            errors.extend(check_audit(base, "gate-a", GATE_RUBRIC["a"], deps, state=state))
    elif gate == "final":
        if state.get("mode") == "full_v1":
            if state.get("gate_a_status") != "PASS":
                errors.append("Final: full_v1 modunda gate_a_status PASS değil")
            gate_deps = [d for p in GATE_A_PHASES if p in targets for d in phase_deps(base, p)]
            errors.extend(f"[Gate A] {e}" for e in check_audit(base, "gate-a", GATE_RUBRIC["a"], gate_deps, state=state))
        for p in targets:
            st = phases.get(str(p), {}).get("status")
            if st == "BLOCKED_EXTERNAL":
                partial = True
            elif st != "VERIFIED_PASS":
                errors.append(f"Final: Faz {p} durumu {st}")
                continue
            errors.extend(check_closed_phase(base, p, state))
        if with_audit:
            deps = [d for p in targets if p in PHASES for d in phase_deps(base, p)]
            errors.extend(check_audit(base, "final", GATE_RUBRIC["final"], deps, state=state))
    else:
        errors.append(f"Bilinmeyen kapı: {gate}")
    return errors, partial


def next_step(state: dict) -> Optional[str]:
    """The next thing to do, honouring Gate A in full_v1."""
    phases = state["phases"]
    full = state.get("mode") == "full_v1"
    open_phases = [p for p in state["target_phases"]
                   if phases[str(p)]["status"] not in ("VERIFIED_PASS", "BLOCKED_EXTERNAL")
                   or (full and p in GATE_A_PHASES and phases[str(p)]["status"] != "VERIFIED_PASS")]
    need_a = [p for p in GATE_A_PHASES if p in state["target_phases"]]
    gate_a_due = (state.get("mode") == "full_v1" and state.get("gate_a_status") != "PASS" and need_a
                  and all(phases[str(p)]["status"] == "VERIFIED_PASS" for p in need_a))
    if gate_a_due and (not open_phases or open_phases[0] >= 5):
        return "Gate A (denetçi GA-1…GA-4 → audits/gate-a.md → mark --gate a)"
    if open_phases:
        p = open_phases[0]
        st = phases[str(p)]["status"]
        if st == "BLOCKED_LOOP_LIMIT":
            return f"Faz {p} {st}: kullanıcı kararı gerekli (karardan sonra mark --phase {p} --user-decision \"...\")"
        if st == "BLOCKED_DECISION":
            return (f"Faz {p} {st}: kullanıcı kararı gerekli (model değişirse --user-decision, NOT_VIABLE bilerek "
                    f"kabul edilirse --accept-not-viable)")
        if st == "BLOCKED_EXTERNAL":
            return (f"Faz {p} (full_v1'de engelli kalamaz: insan adımını UNVERIFIED/plan olarak yaz, "
                    "yeniden denetlet ve mark et)")
        return f"Faz {p}"
    blocked = [p for p in state["target_phases"] if phases[str(p)]["status"] == "BLOCKED_EXTERNAL"]
    if state.get("final_audit_status") != "PASS" and not (state.get("final_audit_status") == "PARTIAL" and blocked):
        return "final çapraz denetim (check --gate final --with-audit, ardından mark --gate final)"
    return None


def invalidate_gates(state: dict, phase: int) -> List[str]:
    """A phase that changes status after a gate passed makes that gate stale."""
    notes = []
    if phase in GATE_A_PHASES and state.get("gate_a_status") not in ("PENDING", None):
        state["gate_a_status"] = "PENDING"
        notes.append("Gate A yeniden PENDING (Faz 1-4'te değişiklik): yeniden denetle ve mark --gate a")
    if state.get("final_audit_status") not in ("PENDING", None):
        state["final_audit_status"] = "PENDING"
        notes.append("Final yeniden PENDING: teslimden önce yeniden denetle ve mark --gate final")
    return notes


def audit_verdict(base: Path, target: str) -> Optional[str]:
    path = audit_path(base, target)
    if not path.exists():
        return None
    m = re.search(r"GENEL KARAR\s*:\s*([A-Z_]+)", re.sub(r"[*_]", "", path.read_text(encoding="utf-8")), re.IGNORECASE)
    return m.group(1).upper() if m else None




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
    platforms = [p.strip().lower() for p in args.platforms.split(",") if p.strip()]
    bad = [p for p in platforms if p not in ASO_REQUIRED]
    if bad or not platforms:
        print(f"FAIL: --platforms yalnızca ios ve/veya android olabilir (verilen: {args.platforms!r})")
        return EXIT_FAIL
    if args.mode == "full_v1" and any(p >= 5 for p in targets) and not set(GATE_A_PHASES) <= set(targets):
        print("FAIL: full_v1 modunda Faz 5+ hedefleniyorsa Faz 1-4 de hedefte olmalı (Gate A için). "
              "Yalnızca belirli fazlar için --mode targeted kullan.")
        return EXIT_FAIL
    previous = None
    if (base / "state.json").exists():
        try:
            previous = json.loads((base / "state.json").read_text(encoding="utf-8"))
        except (ValueError, OSError):  # ValueError covers JSONDecodeError and UnicodeDecodeError
            previous = None
        if not isinstance(previous, dict):
            previous = {"unreadable": True}
    for sub in ("artifacts", "audits", "evidence"):
        (base / sub).mkdir(parents=True, exist_ok=True)
    now = time.time()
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
            "platforms": platforms,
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
                "reopened_at": now,  # audits already in audits/ (e.g. before init --force) do not count
            }
            for p in PHASES
        },
        "scope_changed_at": now,
    }
    sign_scope(state)
    if previous is not None:
        old_history = previous.get("scope_history") if isinstance(previous.get("scope_history"), list) else []
        entry = {"at": _now_iso(), "action": "reinit", "before": previous.get("scope"),
                 "after": state["scope"], "reason": "init --force: tüm fazlar ve kapılar yeniden doğrulanır"}
        if previous.get("unreadable"):
            entry["previous_unreadable"] = True
        state["scope_history"] = old_history + [entry]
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
    errors, decision = check_phase(base, phase, state, skip_evidence=args.pending_human)
    if state and not s_errors and not_viable_accepted(base, state["phases"].get(str(phase), {}), errors, decision):
        print("  (NOT_VIABLE sonucu kullanıcı tarafından bu rakamlarla kabul edildi)")
        errors, decision = [], False
    errors = s_errors + errors
    if args.with_audit and not errors:
        ids = list(PHASES[phase]["sections"].keys())
        errors.extend(check_audit(base, f"phase-{phase}", ids, phase_deps(base, phase), allow_partial=args.pending_human,
                                  state=state))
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
    ids = list(PHASES[int(phase)]["sections"].keys())

    if args.blocked:
        if len(args.blocked.strip()) < 20:
            return _report(False, f"faz {phase}", ["--blocked gerekçesi en az 20 karakter olmalı"])
        if ph["status"] in ("VERIFIED_PASS", "BLOCKED_LOOP_LIMIT", "BLOCKED_DECISION"):
            return _report(False, f"faz {phase}", [
                f"Durum {ph['status']}: --blocked ile değiştirilemez (döngü sınırı ve kullanıcı kararı insan adımı sayılmaz)"])
        if state.get("mode") == "full_v1" and int(phase) in GATE_A_PHASES:
            return _report(False, f"faz {phase}", [
                "full_v1 modunda Faz 1-4 BLOCKED_EXTERNAL olamaz (Gate A hepsini VERIFIED_PASS ister). Bu fazlar plan "
                "çıktısıdır: gerçek görüşme gibi insan adımlarını artefaktta UNVERIFIED/plan olarak yaz ve fazı normal kapat."])
        # Everything except the human step must already be done: full artifact
        # checks (only command evidence may wait) and a fresh audit with no FAIL.
        errors, _ = check_phase(base, int(phase), state, skip_evidence=True)
        if not errors:
            errors = check_audit(base, f"phase-{phase}", ids, phase_deps(base, int(phase)), allow_partial=True, state=state)
        if errors:
            return _report(False, f"faz {phase} BLOCKED_EXTERNAL yapılamaz: önce yazılım/belge işini bitir", errors)
        ph["fingerprint"] = phase_fingerprint(base, int(phase))
        ph["status"] = "BLOCKED_EXTERNAL"
        ph["open_gaps"] = [f"İNSAN ADIMI: {args.blocked.strip()}"]
        ph["history"].append({"at": _now_iso(), "result": "BLOCKED_EXTERNAL", "reason": args.blocked.strip()})
        notes = invalidate_gates(state, int(phase))
        save_state(base, state)
        print(f"BLOCKED: faz {phase} BLOCKED_EXTERNAL olarak işaretlendi")
        for n in notes:
            print(f"  ! {n}")
        return EXIT_BLOCKED

    if args.accept_not_viable:
        reason = args.accept_not_viable.strip()
        if phase != "2" or ph["status"] != "BLOCKED_DECISION":
            return _report(False, f"faz {phase}", ["--accept-not-viable yalnızca Faz 2 BLOCKED_DECISION durumunda kullanılır"])
        if len(reason) < 20:
            return _report(False, f"faz {phase}", ["--accept-not-viable gerekçesi en az 20 karakter olmalı (kullanıcının kendi sözleri)"])
        errors, decision = check_phase(base, 2, state)
        if not (decision and len(errors) == 1):
            return _report(False, f"faz {phase}", [
                "Artefakt şu an yalnızca NOT_VIABLE kararı beklemiyor (VIABLE oldu ya da başka eksik var); "
                "kabul edilecek bir NOT_VIABLE sonucu yok. Model değiştiyse `--user-decision` kullan."] + errors)
        ph["accepted_economics"] = {"signature": economics_signature(base), "result": errors[0],
                                    "at": _now_iso(), "user_words": reason}
        ph["history"].append({"at": _now_iso(), "result": "USER_ACCEPTED_NOT_VIABLE", "reason": reason, "economics": errors[0]})
        ph["attempts"] = 0
        ph["status"] = "FAILED_REMEDIATING"
    elif ph["status"] in ("BLOCKED_LOOP_LIMIT", "BLOCKED_DECISION"):
        if not args.user_decision or len(args.user_decision.strip()) < 20:
            hint = (" Kullanıcı NOT_VIABLE sonucunu bu rakamlarla bilerek kabul ettiyse "
                    f"`mark --phase {phase} --accept-not-viable \"<kullanıcının sözleri>\"`."
                    if ph["status"] == "BLOCKED_DECISION" else "")
            return _report(False, f"faz {phase}", [
                f"Durum {ph['status']}: kullanıcı kararı gerekli. Kullanıcıya seçenekleri sun; kararından sonra "
                f"`mark --phase {phase} --user-decision \"<kullanıcının kararı, en az 20 karakter>\"` çalıştır "
                "(kararı kaydeder, deneme sayacını sıfırlar; güncellenen artefakt yeniden doğrulanır)." + hint])
        ph["history"].append({"at": _now_iso(), "result": "USER_DECISION", "from": ph["status"],
                              "reason": args.user_decision.strip()})
        ph["attempts"] = 0
        ph["status"] = "FAILED_REMEDIATING"
    elif args.user_decision:
        return _report(False, f"faz {phase}", ["--user-decision yalnızca BLOCKED_LOOP_LIMIT veya BLOCKED_DECISION durumunda kullanılır"])

    if audit_verdict(base, f"phase-{phase}") == "PARTIAL":
        save_state(base, state)
        if state.get("mode") == "full_v1" and int(phase) in GATE_A_PHASES:
            hint = ("Denetim PARTIAL, ama full_v1 modunda Faz 1-4 BLOCKED_EXTERNAL olamaz. İnsan adımını (ör. gerçek "
                    "görüşmeler) artefaktta UNVERIFIED/plan olarak yaz, denetçiden yeniden PASS/FAIL denetimi iste. ")
        else:
            hint = ("Denetim PARTIAL: yalnızca insan adımı kaldıysa `mark --phase N --blocked \"<insan adımı>\"` kullan; "
                    "eksik yazılım/belge işi varsa denetçi FAIL yazmalı. ")
        return _report(False, f"faz {phase}", [hint + "Deneme sayılmadı."])
    errors, decision = check_phase(base, int(phase), state)
    if any(e.startswith(GATE_A_PRECONDITION) for e in errors):
        save_state(base, state)
        return _report(False, f"faz {phase}", errors + ["Deneme sayılmadı: önce Faz 1-4'ü kapat ve Gate A'yı geçir (status)."])
    # A NOT_VIABLE result the user accepted for exactly these numbers is not an error.
    decision_ok = not_viable_accepted(base, ph, errors, decision)
    if decision_ok:
        errors = []
    if not errors:
        errors = check_audit(base, f"phase-{phase}", ids, phase_deps(base, int(phase)), state=state)
    ph["attempts"] += 1
    notes = invalidate_gates(state, int(phase))
    if not errors:
        ph["status"] = "VERIFIED_PASS"
        ph["fingerprint"] = phase_fingerprint(base, int(phase))
        ph["open_gaps"] = []
        entry = {"at": _now_iso(), "result": "VERIFIED_PASS", "attempt": ph["attempts"]}
        if decision_ok:
            entry["note"] = "NOT_VIABLE sonucu kullanıcı tarafından bu rakamlarla kabul edildi"
        ph["history"].append(entry)
        nxt = [p for p in state["target_phases"] if state["phases"][str(p)]["status"] not in ("VERIFIED_PASS", "BLOCKED_EXTERNAL")]
        state["current_phase"] = nxt[0] if nxt else None
        save_state(base, state)
        print(f"PASS: faz {phase} VERIFIED_PASS (deneme {ph['attempts']})" + (" — kullanıcı kabulüyle (NOT_VIABLE)" if decision_ok else ""))
        for n in notes:
            print(f"  ! {n}")
        return EXIT_PASS

    ph["open_gaps"] = errors
    ph.pop("fingerprint", None)
    if decision and not decision_ok and len(errors) == 1:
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
    elif result == "BLOCKED_DECISION":
        errors = errors + ["Kullanıcıya sun: modeli değiştir (artefaktı güncelle, sonra --user-decision) ya da bu "
                           "rakamlarla bilerek kabul et (--accept-not-viable)."]
    code = _report(False, f"faz {phase} → {result}", errors, blocked=blocked)
    for n in notes:
        print(f"  ! {n}")
    return code


# Store reviews (EB-1.4), store fee / payment route (Faz 2) and everything from design on depend on platforms.
PLATFORM_DEPENDENT_PHASES = (1, 2, 4, 5, 6, 7, 8)
CLOSED = ("VERIFIED_PASS", "BLOCKED_EXTERNAL")


def _apply_targets(state: dict, targets: List[int]) -> None:
    state["target_phases"] = targets
    for num, ph in state["phases"].items():
        if int(num) in targets and ph["status"] == "NOT_IN_SCOPE":
            ph["status"] = "PENDING"
        elif int(num) not in targets:
            ph["status"] = "NOT_IN_SCOPE"


def _reopen(state: dict, phases, why: str) -> List[int]:
    """Every affected phase gets an audit floor, whatever its status or scope (an audit written
    before the change must not close it later); closed target phases also go back to PENDING."""
    reopened = []
    now = time.time()
    for p in phases:
        ph = state["phases"][str(p)]
        ph["reopened_at"] = now  # audit_floor: the old audit no longer counts
        if ph["status"] in CLOSED:
            ph["status"], ph["attempts"] = "PENDING", 0
            ph.pop("fingerprint", None)
            ph["history"].append({"at": _now_iso(), "result": "REOPENED", "reason": why})
            reopened.append(p)
    return reopened


def cmd_rescope(args) -> int:
    """Change the enforced scope explicitly (after the user agreed); every change is logged in scope_history.

    The new scope is built from the *recorded* scope, never from the live fields, so a hand edit
    cannot be laundered: it must first be undone with --restore.
    """
    base = Path(args.dir)
    path = base / "state.json"
    if not path.exists():
        return _report(False, "rescope", [f"state.json yok: {path}"])
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return _report(False, "rescope", [f"state.json geçersiz JSON: {exc}"])
    kind, stored = scope_record(state)
    reason = (args.reason or "").strip()
    history = state.setdefault("scope_history", [])

    if args.adopt:
        if kind != "legacy":
            return _report(False, "rescope", ["--adopt yalnızca kapsam kaydı hiç olmayan eski state.json içindir"]
                           + scope_errors(state))
        if len(reason) < 20:
            return _report(False, "rescope", ["--reason en az 20 karakter olmalı (kullanıcının onayı)"])
        sign_scope(state)
        history.append({"at": _now_iso(), "action": "adopt", "before": None, "after": state["scope"], "reason": reason})
        save_state(base, state)
        print(f"PASS: mevcut kapsam kullanıcı onayıyla kaydedildi: {state['scope']}")
        return EXIT_PASS
    if kind in ("legacy", "broken"):
        return _report(False, "rescope", scope_errors(state))

    if args.restore:
        live = live_scope(state)
        state["mode"] = stored["mode"]
        state["context"]["platforms"] = list(stored["platforms"])
        state["context"]["code_in_scope"] = stored["code_in_scope"]
        _apply_targets(state, list(stored["target_phases"]))
        discarded_record = state.get("scope")
        sign_scope(state)
        history.append({"at": _now_iso(), "action": "restore", "discarded": live, "discarded_record": discarded_record,
                        "after": state["scope"], "verified": kind != "fingerprint_missing", "reason": reason})
        save_state(base, state)
        print(f"PASS: kayıtlı kapsama dönüldü: {state['scope']}")
        return EXIT_PASS
    if kind != "ok":
        return _report(False, "rescope", scope_errors(state))

    _, s_errors = load_state(base)
    if s_errors:
        return _report(False, "rescope", s_errors + ["Önce `rescope --restore` ile kayıtlı kapsama dönün."])
    if len(reason) < 20:
        return _report(False, "rescope", ["--reason en az 20 karakter olmalı (kullanıcının onayı ve gerekçe)"])
    new = dict(stored)
    if args.phases:
        new["target_phases"] = parse_phases(args.phases)
    if args.code is not None:
        new["code_in_scope"] = args.code
    if args.platforms:
        plats = sorted({p.strip().lower() for p in args.platforms.split(",") if p.strip()})
        if not plats or any(p not in ASO_REQUIRED for p in plats):
            return _report(False, "rescope", [f"--platforms yalnızca ios ve/veya android olabilir (verilen: {args.platforms!r})"])
        new["platforms"] = plats
    if args.mode:
        new["mode"] = args.mode
    if new == stored:
        return _report(False, "rescope", ["Kapsam değişmiyor; değiştirilecek alanı ver (--phases, --code/--no-code, --platforms, --mode)"])
    if new["mode"] == "full_v1" and any(p >= 5 for p in new["target_phases"]) and not set(GATE_A_PHASES) <= set(new["target_phases"]):
        return _report(False, "rescope", ["full_v1 modunda Faz 5+ hedefleniyorsa Faz 1-4 de hedefte olmalı"])

    state["mode"] = new["mode"]
    state["context"]["platforms"] = list(new["platforms"])
    state["context"]["code_in_scope"] = new["code_in_scope"]
    _apply_targets(state, list(new["target_phases"]))
    reopened: List[int] = []
    if new["mode"] == "full_v1" and stored["mode"] != "full_v1":
        # Phases 5+ closed without Gate A ordering, and phases 1-4 that may not stay blocked in full_v1.
        reopened += _reopen(state, [p for p in PHASES
                                    if p >= 5 or state["phases"][str(p)]["status"] == "BLOCKED_EXTERNAL"],
                            "full_v1 moduna geçildi (Gate A sırası)")
    if new["platforms"] != stored["platforms"]:
        reopened += _reopen(state, list(PLATFORM_DEPENDENT_PHASES), "platform kapsamı değişti")
    if new["code_in_scope"] and not stored["code_in_scope"]:
        reopened += _reopen(state, [p for p in PHASES if PHASES[p].get("evidence")], "kod kapsama alındı")
    state["gate_a_status"] = "PENDING"
    state["final_audit_status"] = "PENDING"
    state["scope_changed_at"] = time.time()  # gate audits written before this no longer count
    sign_scope(state)
    history.append({"at": _now_iso(), "action": "change", "before": stored, "after": state["scope"],
                    "reopened": sorted(set(reopened)), "reason": reason})
    nxt = [p for p in state["target_phases"] if state["phases"][str(p)]["status"] not in CLOSED]
    state["current_phase"] = nxt[0] if nxt else None
    save_state(base, state)
    print(f"PASS: kapsam güncellendi {stored} → {state['scope']}; Gate A ve final yeniden PENDING")
    if reopened:
        print(f"  ! Yeniden açılan fazlar: {sorted(set(reopened))}")
    return EXIT_PASS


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
    if s_errors:
        for e in s_errors:
            print(f"  ! {e}")
        return EXIT_FAIL
    step = next_step(state)
    if step:
        print(f"Sıradaki: {step}")
    elif state.get("final_audit_status") == "PARTIAL":
        print("Yazılım ve belge işi kapandı; BLOCKED_EXTERNAL fazlardaki insan adımları bekliyor.")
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
            c.add_argument("--pending-human", action="store_true",
                           help="Yalnızca insan adımı kaldıysa: komut kanıtını atla, denetimde PARTIAL'a izin ver")
        else:
            c.add_argument("--blocked", help="Fazı BLOCKED_EXTERNAL yap (yalnızca insan adımı kaldıysa)")
            d = c.add_mutually_exclusive_group()
            d.add_argument("--user-decision", help="BLOCKED_LOOP_LIMIT/BLOCKED_DECISION sonrası kullanıcının kararı "
                                                   "(deneme sayacını sıfırlar; artefakt yine doğrulanır)")
            d.add_argument("--accept-not-viable", help="Faz 2: kullanıcı NOT_VIABLE sonucunu bu rakamlarla bilerek kabul etti "
                                                       "(rakamlar değişirse kabul geçersiz olur)")

    sub.add_parser("status", help="Durum ve sıradaki adım")

    r = sub.add_parser("rescope", help="Kapsamı kullanıcı onayıyla değiştir (her değişiklik scope_history'e yazılır)")
    r.add_argument("--phases", help="Yeni hedef fazlar, ör. 1-6")
    r.add_argument("--code", dest="code", action="store_true", default=None)
    r.add_argument("--no-code", dest="code", action="store_false")
    r.add_argument("--platforms", help="Yeni platformlar, ör. ios,android (Faz 4-8'deki kapanmış fazlar yeniden açılır)")
    r.add_argument("--mode", choices=MODES)
    r.add_argument("--restore", action="store_true", help="Elle değiştirilmiş kapsamı kayıtlı kapsama geri döndür")
    r.add_argument("--adopt", action="store_true", help="Kapsam kaydı olmayan eski state.json'da mevcut kapsamı kaydet")
    r.add_argument("--reason", default="", help="Kullanıcının onayı ve gerekçe (en az 20 karakter; --restore için isteğe bağlı)")
    return p


def main(argv: Optional[List[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    commands = ("init", "check", "mark", "status", "rescope")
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
    return {"init": cmd_init, "check": cmd_check, "mark": cmd_mark, "status": cmd_status,
            "rescope": cmd_rescope}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
