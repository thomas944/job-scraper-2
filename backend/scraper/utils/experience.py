from __future__ import annotations
from general import *
import re

from data_types import Experience

# Valid YOE range for sanity filtering (catches "500 years" etc.)
_MIN_VALID_YOE = 0.5
_MAX_VALID_YOE = 30.0


# ══════════════════════════════════════════════════════════════════════════════
# Section-header patterns
# These identify blocks that typically introduce experience/qualification reqs.
# ══════════════════════════════════════════════════════════════════════════════

_RAW_SECTION_HEADERS: list[str] = [
    r"preferred\s+qualifications?",
    r"required\s+qualifications?",
    r"basic\s+qualifications?",
    r"minimum\s+qualifications?",
    r"requirements?",
    r"relevant\s+work\s+experience",
    r"what\s+we(?:'re|re|\s+are)\s+looking\s+for",
    r"what\s+you(?:'ll|ll|\s+will)\s+(?:need|bring|have)",
    r"your\s+skills?\s+(?:&|and)\s+abilities",
    r"what\s+we\s+need\s+to\s+see",
    r"who\s+you\s+are",
    r"you(?:'ll|ll|\s+will)\s+(?:need\s+to\s+have|have|bring)",
    r"skills?\s+(?:required|needed)",
    r"experience\s+required",
    r"job\s+requirements?",
    r"qualifications?",
    r"education\s+(?:and\s+)?experience",
    r"minimum\s+requirements?",
    r"must\s+have",
    r"about\s+you",
    r"the\s+ideal\s+candidate",
    r"you(?:'re|re|\s+are)\s+a\s+(?:great\s+)?fit",
]

# Matches a header on its own line, optionally followed by a colon.
# Handles LF, CRLF, and start-of-string anchors.
_SECTION_RE = re.compile(
    r"(?:^|[\r\n])\s*(?:" + "|".join(_RAW_SECTION_HEADERS) + r")\s*:?\s*(?:\r?\n|$)",
    re.IGNORECASE,
)

# ══════════════════════════════════════════════════════════════════════════════
# YOE regex patterns  (ordered: most specific → least specific)
#
# Label          Example match
# -----------    -------------------------------------------------------
# word_paren     "two (2) years of experience"
# range_hyphen   "3-5 years" / "3–5 years of experience"
# range_to       "3 to 5 years of relevant experience"
# minimum        "minimum 3 years" / "at least 3+ years"
# simple_plus    "3+ years" / "five+ years of experience"
# simple_of_exp  "3 years of experience" / "three years of experience"
# ══════════════════════════════════════════════════════════════════════════════

_OPTIONAL_EXP = r"(?:\s+of\s+(?:\w+\s+)?experience)?"  # " of [relevant] experience"

_RAW_YOE_PATTERNS: list[tuple[str, str]] = [
    # 1. "two (2) years [of experience]"  – digit inside parens is unambiguous
    (
        "word_paren",
        rf"(?:{WN})\s*\(\s*(\d+)\s*\)\s*years?{_OPTIONAL_EXP}",
    ),
    # 2. Hyphen/dash range: "3-5 years" or "3–5 years [of experience]"
    (
        "range_hyphen",
        rf"(\d+)\s*[-–]\s*(\d+)\s*\+?\s*years?{_OPTIONAL_EXP}",
    ),
    # 3. Word range: "3 to 5 years [of experience]"
    (
        "range_to",
        rf"(\d+)\s+to\s+(\d+)\s*\+?\s*years?{_OPTIONAL_EXP}",
    ),
    # 4. Minimum/floor prefix: "minimum 3 years" / "at least 5+ years" etc.
    (
        "minimum",
        rf"(?:minimum|at\s+least|min\.?|no\s+less\s+than|over|more\s+than)\s+"
        rf"(\d+|{WN})\s*\+?\s*years?{_OPTIONAL_EXP}",
    ),
    # 5. "N+ years [of experience]"
    (
        "simple_plus",
        rf"(\d+|{WN})\s*\+\s*years?{_OPTIONAL_EXP}",
    ),
    # 6. "N years of [relevant] experience"
    (
        "simple_of_exp",
        rf"(\d+|{WN})\s+years?\s+of\s+(?:\w+\s+)?experience",
    ),
]

_COMPILED_YOE: list[tuple[str, re.Pattern[str]]] = [
    (label, re.compile(raw, re.IGNORECASE))
    for label, raw in _RAW_YOE_PATTERNS
]

# Least-specific "bare" pattern used ONLY in probabilistic mode.
# \b after years? ensures whole-word matching so that "year" cannot partially
# consume "years" in "5 years ago" before the lookahead kicks in.
_BARE_YOE_RE = re.compile(
    rf"(\d+|{WN})\s*\+?\s*years?\b"
    r"(?!\s+(?:ago|old|later|earlier|prior|before))",
    re.IGNORECASE,
)


# ══════════════════════════════════════════════════════════════════════════════
# Degree patterns
# ══════════════════════════════════════════════════════════════════════════════

_RAW_DEGREE_PATTERNS: dict[str, str] = {
    "PhD": (
        r"\b(?:ph\.?\s*d\.?|doctorate|doctoral\s+degree)\b"
    ),
    "Master's": (
        r"\b(?:master'?s?(?:\s+degree)?|m\.?\s*s\.?|m\.?\s*eng\.?|"
        r"m\.?\s*b\.?\s*a\.?|m\.?\s*a\.?|graduate\s+degree)\b"
    ),
    "Bachelor's": (
        r"\b(?:bachelor'?s?(?:\s+degree)?|b\.?\s*s\.?|b\.?\s*eng\.?|"
        r"b\.?\s*a\.?|undergraduate\s+degree|college\s+degree|"
        r"4-year\s+degree|four[\s-]+year\s+degree)\b"
    ),
}

_COMPILED_DEGREES: dict[str, re.Pattern[str]] = {
    name: re.compile(raw, re.IGNORECASE)
    for name, raw in _RAW_DEGREE_PATTERNS.items()
}

# Return order: highest degree first
_DEGREE_ORDER = ["PhD", "Master's", "Bachelor's"]

# ══════════════════════════════════════════════════════════════════════════════
# Internal helpers
# ══════════════════════════════════════════════════════════════════════════════

def _is_valid(n: float) -> bool:
    return _MIN_VALID_YOE <= n <= _MAX_VALID_YOE


def _find_section_texts(text: str) -> list[str]:
    """
    Return text bodies of every detected requirements/qualifications section,
    in the order they appear.  Each body is trimmed to the next section header
    (or end of text).
    """
    bodies: list[str] = []
    matches = list(_SECTION_RE.finditer(text))
    for i, m in enumerate(matches):
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[start:end].strip()
        if body:
            bodies.append(body)
    return bodies


def _extract_definitive(text: str) -> Optional[tuple[float, float]]:
    """
    Run all YOE patterns (1-6) against *text* and collect every valid match.

    Returns (min_of_all_matches, max_of_all_matches), or None if nothing found.

    Collecting all matches (rather than stopping at the first) handles two
    important cases:
      - Explicit ranges: "3–5 years" → (3, 5)
      - Scattered requirements: "6+ years Kafka, 7+ years C++" → (6, 7)
        These are common in senior/staff postings that never state a single
        overall floor but imply seniority through per-technology requirements.
    """
    collected: list[float] = []

    for label, pat in _COMPILED_YOE:
        for m in pat.finditer(text):
            groups = [g for g in m.groups() if g is not None]
            if not groups:
                continue

            if label in ("range_hyphen", "range_to"):
                lo = to_num(groups[0])
                hi = to_num(groups[1]) if len(groups) > 1 else None
                if lo is not None and hi is not None and _is_valid(lo) and _is_valid(hi):
                    collected.extend([lo, hi])
            else:
                # word_paren, minimum, simple_plus, simple_of_exp
                n = to_num(groups[0])
                if n is not None and _is_valid(n):
                    collected.append(n)

    if not collected:
        return None
    return (min(collected), max(collected))


def _extract_probabilistic(text: str) -> Optional[tuple[float, float]]:
    """
    Collect *all* bare "N years" mentions and return (min, max).

    This catches roles like Senior Engineer that list tool-specific experience
    ("6+ years with Kafka, 7+ years with C++") without a stated overall floor.
    The caller can then combine min/max with the job title to infer seniority.
    """
    collected: list[float] = []
    for m in _BARE_YOE_RE.finditer(text):
        n = to_num(m.group(1))
        if n is not None and _is_valid(n):
            collected.append(n)

    if not collected:
        return None
    return (min(collected), max(collected))


def _find_degrees(text: str) -> list[str]:
    """Return degree names (highest first) that appear anywhere in *text*."""
    found = {name for name, pat in _COMPILED_DEGREES.items() if pat.search(text)}
    return [d for d in _DEGREE_ORDER if d in found]

class ExperienceParser:

    def parse(self, text: str) -> Experience:
        degrees = _find_degrees(text)
         # ── Level 1: search inside each requirements section ────────────────
        for section_body in _find_section_texts(text):
            span = _extract_definitive(section_body)
            if span:
                # Degrees may live outside the section, so scan the full text
                return Experience(
                    min_years=span[0],
                    max_years=span[1],
                    degrees=degrees,
                    source="section",
                )

        # ── Level 2: full-text definitive regex ─────────────────────────────
        span = _extract_definitive(text)
        if span:
            return Experience(
                min_years=span[0],
                max_years=span[1],
                degrees=degrees,
                source="regex",
            )

        # ── Level 3: probabilistic aggregation ──────────────────────────────
        span = _extract_probabilistic(text)
        if span:
            return Experience(
                min_years=span[0],
                max_years=span[1],
                degrees=degrees,
                source="probabilistic",
            )

        # ── Level 4: degree-only fallback ───────────────────────────────────
        if degrees:
            return Experience(degrees=degrees, source="degree_only")

        return Experience(source="not_found")