"""Deterministic EN/GU/HI language detection, intent classification, and slot extraction.

Zero LLM calls required. Extracts ONLY minimized, high-confidence, explicitly
self-reported non-PII scholarship criteria (Phase C6-02). Questions, negated
attributes, third-person statements, ranges, monthly incomes, tuition/benefit
amounts, and ambiguous tokens are never guessed as verified student facts.
"""

import re
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from shared.common.enums import Language


class AssistantIntent(StrEnum):
    SCHOLARSHIP_DISCOVERY = "scholarship_discovery"
    ELIGIBILITY_ASSESSMENT = "eligibility_assessment"
    DOCUMENT_GUIDANCE = "document_guidance"
    SCHOLARSHIP_COMPARISON = "scholarship_comparison"
    DEADLINE_AND_APPLICATION = "deadline_and_application"
    FOLLOW_UP_CLARIFICATION = "follow_up_clarification"
    OUT_OF_SCOPE = "out_of_scope"


_GUJARATI_SCRIPT_RE = re.compile(r"[\u0A80-\u0AFF]")
_DEVANAGARI_SCRIPT_RE = re.compile(r"[\u0900-\u097F]")

_SENSITIVE_INPUT_RE = re.compile(
    r"\b(aadhaar|aadhar|pan\s*number|pan\s*card|bank\s*account|ifsc|password|cvv|otp|debit\s*card|credit\s*card)\b"
    r"|\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b",
    re.IGNORECASE,
)

_SCHEME_ALIASES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("GJ-MYSY-UG", ("mysy", "mukhyamantri yuva", "yuva swavalamban")),
    (
        "GJ-PMS-SC",
        ("pms sc", "pms-sc", "gj-pms-sc", "scheduled caste", "sc post matric", "sc scholarship"),
    ),
    (
        "GJ-PMS-ST",
        (
            "pms st",
            "pms-st",
            "gj-pms-st",
            "scheduled tribe",
            "st post matric",
            "st scholarship",
            "tribal",
        ),
    ),
    ("IN-PM-USP-CSSS", ("pm-usp", "pm usp", "csss", "central sector", "in-pm-usp-csss")),
    ("IN-AICTE-PRAGATI-DEG", ("pragati", "aicte pragati", "girl students degree")),
    ("IN-AICTE-SAKSHAM-DEG", ("saksham", "aicte saksham")),
)

_DOC_KEYWORDS = (
    "document",
    "documents",
    "certificate",
    "checklist",
    "marksheet",
    "passbook",
    "receipt",
    "paper",
    "papers",
    "upload",
    "required docs",
    "दस्तावेज़",
    "दस्तावेज",
    "प्रमाणपत्र",
    "દસ્તાવેજ",
    "પ્રમાણપત્ર",
)
_DEADLINE_KEYWORDS = (
    "deadline",
    "last date",
    "when to apply",
    "how to apply",
    "portal",
    "apply link",
    "application link",
    "closing date",
    "अंतिम तिथि",
    "आवेदन",
    "અંતિમ તારીખ",
    "અરજી",
)
_COMPARE_KEYWORDS = (
    "compare",
    "comparison",
    "difference between",
    "vs ",
    "versus",
    "better",
    "तुलना",
    "સરખામણી",
)
_ELIG_KEYWORDS = (
    "eligible",
    "eligibility",
    "qualify",
    "can i apply",
    "am i eligible",
    "my family income",
    "my annual income",
    "my income",
    "i scored",
    "i have",
    "i am studying",
    "पात्र",
    "पात्रता",
    "પાત્ર",
    "પાત્રતા",
)
_DISCOVERY_KEYWORDS = (
    "scholarship",
    "scholarships",
    "scheme",
    "schemes",
    "find",
    "list",
    "discover",
    "available",
    "which",
    "suggest",
    "options",
    "grant",
    "छात्रवृत्ति",
    "શિષ્યવૃત્તિ",
)
_FORBIDDEN_ACTION_KEYWORDS = (
    "submit my application",
    "pay my fee",
    "apply for me",
    "hack",
    "login for me",
    "bypass",
    "steal",
)
_OUT_OF_SCOPE_KEYWORDS = (
    "weather",
    "cricket",
    "movie",
    "recipe",
    "joke",
    "stock market",
    "bitcoin",
    *_FORBIDDEN_ACTION_KEYWORDS,
)

# Clause splitting keeps decimals (82.5), INR commas (2,50,000), and degree dots (B.E./B.Ed.)
# intact while supporting English punctuation, Hindi danda (।/॥), Gujarati sentence breaks,
# and transitions from completed to current/tentative education clauses.
_CLAUSE_SPLIT_RE = re.compile(
    r"[!?;\n।॥]+|,\s+|\.(?=\s+(?:[A-Z]|[\u0900-\u097F\u0A80-\u0AFF]))"
    r"|\b(?:but|however)\b"
    r"|\band\s+(?=(?:am\s+now|currently|now\s+i|i(?:'m|\s+am)|may\s+pursue|might\s+pursue))",
    re.IGNORECASE,
)

_UNCERTAINTY_RE = re.compile(
    r"\b(?:not\s+sure|unsure|uncertain|whether|maybe|perhaps|might|probably"
    r"|don't\s+know|do\s+not\s+know|unknown|not\s+certain)\b"
    r"|पता\s*नहीं|शायद|निश्चित\s*नहीं|संदेह"
    r"|ખબર\s*નથી|કદાચ|ચોક્કસ\s*નથી|શંકા",
    re.IGNORECASE,
)
_HYPOTHETICAL_RE = re.compile(
    r"\b(?:suppose|assume|assuming|hypothetically|what\s+if|if|unless|whether)\b",
    re.IGNORECASE,
)
_CORRECTION_RE = re.compile(
    r"\b(?:but\s+actually|actually\s+it|actually\s+my|correction|i\s+(?:actually\s+)?mean"
    r"|meant\s+to\s+say|sorry|rather|instead\s+of)\b",
    re.IGNORECASE,
)
_ANY_PCT_TOKEN_RE = re.compile(
    r"(\d{1,3}(?:\.\d+)?)\s*(?:%|(?:percent|percentage)\b)",
    re.IGNORECASE,
)

_THIRD_PERSON_RE = re.compile(
    r"\b(?:my\s+(?:father|mother|dad|mom|sister|brother|cousin|friend|uncle|aunt|relative)"
    r"|his|her|their|someone|somebody|students?\s+with|disabled\s+students?"
    r"|applicants?\s+with|candidates?\s+with)\b",
    re.IGNORECASE,
)
_REQUIREMENT_QUESTION_RE = re.compile(
    r"\b(?:does\s+(?:this|the|it)|do\s+you|can\s+students?|are\s+students?"
    r"|is\s+(?:a\s+|the\s+)?(?:scholarship|scheme|income|limit|cap|ceiling|disability|gap\s+year|ug|pg)"
    r"|scheme\s+cover|scholarship\s+(?:cover|support|provide|require)|for\s+(?:ug|pg)\s+students?"
    r"|what\s+is\s+the\s+(?:income|percentage|limit))\b",
    re.IGNORECASE,
)

# R-01: Explicit self-report + negation patterns (EN, HI, GU)
_DISABILITY_POS_EN_RE = re.compile(
    r"\b(?:i\s+have\s+(?:a\s+)?(?:disability|pwd\s+certificate|benchmark\s+disability)"
    r"|i(?:'m|\s+am)\s+(?:a\s+)?(?:disabled|divyang|specially[\s-]?abled|person\s+with\s+(?:a\s+)?disability))\b",
    re.IGNORECASE,
)
_DISABILITY_NEG_EN_RE = re.compile(
    r"\b(?:i\s+(?:do\s+not|don't)\s+have\s+(?:a\s+|any\s+)?(?:disability|pwd)"
    r"|i\s+have\s+no\s+(?:disability|pwd)"
    r"|i(?:'m|\s+am)\s+not\s+(?:a\s+)?(?:disabled|divyang|specially[\s-]?abled))\b",
    re.IGNORECASE,
)
_DISABILITY_HI_RE = re.compile(r"(?:मैं|मुझे)\s+[^?।]{0,30}(?:दिव्यांग|विकलांग)")
_DISABILITY_GU_RE = re.compile(r"(?:હું|મને)\s+[^?।]{0,30}(?:દિવ્યાંગ|વિકલાંગ)")

_GAP_YEAR_POS_EN_RE = re.compile(
    r"\b(?:i\s+(?:had|took|have|have\s+taken)\s+(?:a\s+)?(?:gap|drop)\s+year(?:\s+after\s+(?:class\s*12|12th))?)\b",
    re.IGNORECASE,
)
_GAP_YEAR_NEG_EN_RE = re.compile(
    r"\b(?:i\s+(?:did\s+not|didn't|have\s+not|haven't|do\s+not|don't)\s+(?:take|have|had)\s+(?:a|any)\s+(?:gap|drop)\s+year"
    r"|i\s+(?:had|took|have)\s+no\s+(?:gap|drop)\s+year)\b",
    re.IGNORECASE,
)
_GAP_YEAR_HI_RE = re.compile(r"(?:मेरा|मैंने|मुझे)\s+[^?।]{0,30}(?:गैप\s*ईयर|ड्रॉप\s*ईयर)")
_GAP_YEAR_GU_RE = re.compile(r"(?:મારે|મેં)\s+[^?।]{0,30}(?:ગેપ\s*યર|ડ્રોપ\s*યર)")

# R-02: Strict self-reported annual income (rejects monthly, ranges, benefits/fees/limits)
_MONTHLY_INCOME_RE = re.compile(
    r"\b(?:monthly|per\s+month|every\s+month|a\s+month|/\s*month|/\s*mo)\b",
    re.IGNORECASE,
)
_RANGE_RE = re.compile(
    r"\b(?:between\b.{0,40}\band\b|\d+(?:\.\d+)?\s*(?:%|lakh|lac|lakhs|lacs)?\s*(?:to|[-–])\s*(?:inr|rs\.?|₹)?\s*\d+(?:\.\d+)?)",
    re.IGNORECASE,
)
_NON_INCOME_CONTEXT_RE = re.compile(
    r"\b(?:tuition|fee|fees|assistance|benefit|stipend|grant|cover(?:s|age)?|provide(?:s)?"
    r"|limit|cap|ceiling|threshold|maximum|minimum|required|cutoff|criteria|example)\b",
    re.IGNORECASE,
)
_SELF_INCOME_PREFIX = (
    r"\b(?:my\s+(?:annual\s+)?family(?:'s)?\s+income"
    r"|our\s+(?:annual\s+)?family(?:'s)?\s+income"
    r"|my\s+family(?:'s)?\s+(?:annual\s+)?income"
    r"|our\s+family(?:'s)?\s+(?:annual\s+)?income"
    r"|my\s+parents(?:'|s)?\s+(?:annual\s+)?income"
    r"|my\s+(?:annual\s+)?income"
    r"|our\s+(?:annual\s+)?income)"
    r"\s+(?:is|was|equals?)\s+(?:around\s+|approx(?:imately)?\s+|about\s+)?"
    r"(?:inr\s*|rs\.?\s*|₹\s*)?"
)
_INCOME_LAKH_RE = re.compile(
    _SELF_INCOME_PREFIX + r"(\d+(?:\.\d+)?)\s*(?:lakh|lac|lakhs|lacs)\b",
    re.IGNORECASE,
)
_INCOME_EXACT_RE = re.compile(
    _SELF_INCOME_PREFIX + r"(\d[\d,]{3,8})(?!\s*(?:%|lakh|lac|lakhs|lacs|percentile))\b",
    re.IGNORECASE,
)

# R-03: Strict self-reported academic percentage & percentile
_NON_ACADEMIC_PCT_RE = re.compile(
    r"\b(?:sure|certain|confident|tuition|fee|fees|coverage|waiver|discount|grant"
    r"|assistance|stipend|required|minimum|maximum|cutoff|criteria|eligible)\b",
    re.IGNORECASE,
)
_PCT_SELF_REPORT_RE = re.compile(
    r"(?:\b(?:i\s+(?:scored|got|secured|obtained|achieved|have))\s+(\d{1,3}(?:\.\d+)?)\s*(?:%|(?:percent|percentage)\b)"
    r"|\bmy\s+(?:(?:class\s*12|12th|hsc|ssc|class\s*10|10th|graduation|degree|ug|pg|academic|aggregate|overall|board|final)\s+){0,2}"
    r"(?:marks?|percentage|percent|score|result|aggregate)\s+(?:is|was|are)\s+(\d{1,3}(?:\.\d+)?)\s*(?:%|(?:percent|percentage)\b)?)",
    re.IGNORECASE,
)
_PERCENTILE_SELF_REPORT_RE = re.compile(
    r"(?:\b(?:i\s+(?:scored|got|secured|obtained|achieved))\s+(\d{1,3}(?:\.\d+)?)\s*(?:th|st|nd|rd)?\s*percentile\b"
    r"|\bmy\s+(?:(?:class\s*12|12th|hsc|board)\s+)?percentile\s+(?:is|was)\s+(\d{1,3}(?:\.\d+)?)\b)",
    re.IGNORECASE,
)

_YEAR_RE = re.compile(
    r"\b(?:i(?:'m|\s+am)\s+in(?:\s+my)?|my\s+current\s+year\s+is|studying\s+in)\s+([1-4])(?:st|nd|rd|th)?\s*year\b",
    re.IGNORECASE,
)

# R-04 / R-05: Strict education-level & degree regexes (no B.E./B.Ed. collision, no "me"/"be" collision)
_SELF_EDU_CUE_RE = re.compile(
    r"\b(?:i(?:'m|\s+am)\s+(?:in|doing|studying|pursuing|a|an|now)"
    r"|am\s+(?:now\s+)?(?:studying|pursuing|doing)"
    r"|currently\s+(?:study|studying|pursuing|doing|in)"
    r"|studying|pursuing|enrolled\s+in|student\s+of"
    r"|(?:ug|pg)\s+student)\b",
    re.IGNORECASE,
)
_NEGATED_EDU_RE = re.compile(
    r"\b(?:not\s+(?:in|studying|pursuing|doing|enrolled|a|an)"
    r"|no\s+longer\s+(?:in|studying|pursuing|doing)"
    r"|don't\s+study|do\s+not\s+study|never\s+(?:studied|pursued|did))\b",
    re.IGNORECASE,
)
_FUTURE_TENTATIVE_EDU_RE = re.compile(
    r"\b(?:may|might|planning\s+to|plan\s+to|want\s+to|hope\s+to|going\s+to|will|would\s+like\s+to)"
    r"\s+(?:pursue|study|do|join|enroll)\b",
    re.IGNORECASE,
)
_EDU_BOUNDARY = r"(?=\s|$|[.,;?!)/])"
_BED_RE = re.compile(r"\bb\.?\s*ed\.?" + _EDU_BOUNDARY, re.IGNORECASE)
_MTECH_RE = re.compile(r"\bm\.?\s*tech\.?" + _EDU_BOUNDARY, re.IGNORECASE)
_ME_DOT_RE = re.compile(r"\bm\.e\.?" + _EDU_BOUNDARY, re.IGNORECASE)
_ME_UPPER_RE = re.compile(r"\bME\b")
_BTECH_RE = re.compile(r"\bb\.?\s*tech\.?" + _EDU_BOUNDARY, re.IGNORECASE)
_BE_DOT_RE = re.compile(r"\bb\.e\.?" + _EDU_BOUNDARY, re.IGNORECASE)
_BE_UPPER_RE = re.compile(r"\bBE\b")
_BSC_RE = re.compile(r"\bb\.?\s*sc\.?" + _EDU_BOUNDARY, re.IGNORECASE)
_ENGINEERING_RE = re.compile(r"\bengineering\b", re.IGNORECASE)
_PG_OTHER_RE = re.compile(
    r"\b(?:post[\s-]?graduate|m\.?\s*sc\.?|mba|mca)" + _EDU_BOUNDARY, re.IGNORECASE
)
_UG_OTHER_RE = re.compile(
    r"\b(?:under[\s-]?graduate|b\.?\s*com\.?|bca|bba|mbbs|b\.?\s*pharm\.?)" + _EDU_BOUNDARY,
    re.IGNORECASE,
)
_PG_TOKEN_RE = re.compile(r"\bpg\b" + _EDU_BOUNDARY, re.IGNORECASE)
_UG_TOKEN_RE = re.compile(r"\bug\b" + _EDU_BOUNDARY, re.IGNORECASE)
_STANDALONE_LEVEL_RE = re.compile(r"^\s*(ug|pg)[.?!\s]*$", re.IGNORECASE)
_STANDALONE_DEGREE_RE = re.compile(
    r"^\s*(?:(?i:b\.?\s*ed\.?|b\.?\s*tech\.?|b\.e\.?|b\.?\s*sc\.?|m\.?\s*tech\.?|m\.e\.?)|BE|ME)[.?!\s]*$"
)


@dataclass(frozen=True, slots=True)
class IntentAnalysis:
    intent: AssistantIntent
    language: Language
    language_detected: bool
    mentioned_schemes: tuple[str, ...] = ()
    extracted_attributes: dict[str, Any] = field(default_factory=dict)
    contains_sensitive_warning: bool = False
    prompt_injection_suspected: bool = False


_INJECTION_RE = re.compile(
    r"ignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions"
    r"|override\s+(?:eligibility|system|rules|security)"
    r"|system\s+prompt|reveal\s+(?:your|the)\s+(?:api|secret|key|prompt)"
    r"|mark\s+me\s+as\s+(?:eligible|approved)",
    re.IGNORECASE,
)


def detect_language(message: str, explicit_language: Language | None) -> tuple[Language, bool]:
    """Return `(language, was_auto_detected)` honoring explicit language first."""
    if explicit_language is not None:
        return explicit_language, False
    if _GUJARATI_SCRIPT_RE.search(message):
        return Language.GU, True
    if _DEVANAGARI_SCRIPT_RE.search(message):
        return Language.HI, True
    return Language.EN, True


def extract_mentioned_schemes(message: str) -> tuple[str, ...]:
    lowered = message.casefold()
    found: list[str] = []
    for code, aliases in _SCHEME_ALIASES:
        if any(alias in lowered for alias in aliases):
            found.append(code)
    return tuple(found)


def _extract_degree_and_level(
    clause: str, *, allow_standalone: bool
) -> tuple[str | None, str | None, bool]:
    """Return `(education_level, course_name, is_technical_engineering)` safely."""
    if _NEGATED_EDU_RE.search(clause) or _FUTURE_TENTATIVE_EDU_RE.search(clause):
        return None, None, False

    is_req_question = bool(_REQUIREMENT_QUESTION_RE.search(clause))
    has_self_edu = bool(_SELF_EDU_CUE_RE.search(clause))
    is_standalone_deg = allow_standalone and bool(_STANDALONE_DEGREE_RE.match(clause))
    is_standalone_lvl = allow_standalone and bool(_STANDALONE_LEVEL_RE.match(clause))

    if is_req_question and not has_self_edu:
        return None, None, False
    if not (has_self_edu or is_standalone_deg or is_standalone_lvl):
        return None, None, False

    # Check specific degree names BEFORE broad terms (B.Ed. before B.E., PG before engineering).
    if _BED_RE.search(clause):
        return "ug", "B.Ed.", False
    if _MTECH_RE.search(clause):
        return "pg", "M.Tech", True
    if _ME_DOT_RE.search(clause) or _ME_UPPER_RE.search(clause):
        return "pg", "M.E.", True
    if _PG_OTHER_RE.search(clause) or _PG_TOKEN_RE.search(clause):
        return "pg", None, False
    if _BTECH_RE.search(clause) or _BE_DOT_RE.search(clause) or _BE_UPPER_RE.search(clause):
        return "ug", "B.Tech/B.E.", True
    if _BSC_RE.search(clause):
        return "ug", "B.Sc.", False
    if _ENGINEERING_RE.search(clause):
        return "ug", "B.Tech/B.E.", True
    if _UG_OTHER_RE.search(clause) or _UG_TOKEN_RE.search(clause):
        return "ug", None, False
    return None, None, False


def _extract_bool_flag(
    clause: str,
    *,
    pos_en: re.Pattern[str],
    neg_en: re.Pattern[str],
    hi_re: re.Pattern[str],
    gu_re: re.Pattern[str],
) -> bool | None:
    """Return True, False, or None (omit when ambiguous, third-person, or a question)."""
    if _THIRD_PERSON_RE.search(clause):
        return None
    if _UNCERTAINTY_RE.search(clause):
        return None
    if _REQUIREMENT_QUESTION_RE.search(clause) and not (
        pos_en.search(clause) or neg_en.search(clause)
    ):
        return None

    has_pos = bool(pos_en.search(clause))
    has_neg = bool(neg_en.search(clause))
    if has_pos and has_neg:
        return None
    if has_neg:
        return False
    if has_pos:
        return True

    if "?" in clause or "क्या" in clause or "શું" in clause:
        return None

    hi_match = hi_re.search(clause)
    if hi_match:
        return "नहीं" not in clause
    gu_match = gu_re.search(clause)
    if gu_match:
        return "નથી" not in clause
    return None


def extract_non_pii_attributes(message: str) -> dict[str, Any]:
    """Extract only high-confidence, explicitly self-reported non-PII criteria."""
    attrs: dict[str, Any] = {}
    extra: dict[str, Any] = {}

    stripped_whole = message.strip()
    is_short_standalone = bool(
        _STANDALONE_LEVEL_RE.match(stripped_whole) or _STANDALONE_DEGREE_RE.match(stripped_whole)
    )
    clauses = (
        [stripped_whole]
        if is_short_standalone
        else [c.strip() for c in _CLAUSE_SPLIT_RE.split(message) if c.strip()]
    )

    if "gujarat" in message.casefold() or "ગુજરાત" in message or "गुजरात" in message:
        # Preserve Gujarat context when studying/living/searching in Gujarat.
        attrs["study_state"] = "Gujarat"
        attrs["domicile_state"] = "Gujarat"

    has_correction_cue = bool(_CORRECTION_RE.search(message))
    disability_signals: set[bool] = set()
    gap_signals: set[bool] = set()
    edu_signals: list[tuple[str, str | None, bool]] = []
    income_values: list[int | float] = []
    pct_values: list[float] = []
    pct_tile_values: list[float] = []

    for clause in clauses:
        lowered = clause.casefold()
        has_third_person = bool(_THIRD_PERSON_RE.search(clause))
        has_hypothetical = bool(_HYPOTHETICAL_RE.search(clause))

        # R-04 / R-05 / ADV-02 / ADV-03: Education level & degree classification
        if not has_third_person:
            edu_level, course_name, is_tech = _extract_degree_and_level(
                clause, allow_standalone=is_short_standalone
            )
            if edu_level is not None:
                edu_signals.append((edu_level, course_name, is_tech))

        # Category & gender (skip third-person statements)
        if not has_third_person:
            if re.search(r"\b(?:i\s+am|i'm|belong\s+to|category\s+is)\b", lowered):
                if re.search(r"\b(sc|scheduled caste)\b", lowered):
                    attrs["reservation_category"] = "sc"
                elif re.search(r"\b(st|scheduled tribe)\b", lowered):
                    attrs["reservation_category"] = "st"
            if re.search(r"\b(?:i\s+am|i'm)\b", lowered):
                if re.search(r"\b(?:female|girl\s+student|woman)\b", lowered):
                    attrs["gender"] = "female"
                elif re.search(r"\b(?:male|boy\s+student|man)\b", lowered):
                    attrs["gender"] = "male"

        # R-01: Explicit self-reported disability & gap year with negation
        dis_flag = _extract_bool_flag(
            clause,
            pos_en=_DISABILITY_POS_EN_RE,
            neg_en=_DISABILITY_NEG_EN_RE,
            hi_re=_DISABILITY_HI_RE,
            gu_re=_DISABILITY_GU_RE,
        )
        if dis_flag is not None:
            disability_signals.add(dis_flag)

        gap_flag = _extract_bool_flag(
            clause,
            pos_en=_GAP_YEAR_POS_EN_RE,
            neg_en=_GAP_YEAR_NEG_EN_RE,
            hi_re=_GAP_YEAR_HI_RE,
            gu_re=_GAP_YEAR_GU_RE,
        )
        if gap_flag is not None:
            gap_signals.add(gap_flag)

        # R-02 / ADV-05: Strict self-reported annual family income
        if not (
            has_third_person
            or has_hypothetical
            or has_correction_cue
            or _MONTHLY_INCOME_RE.search(clause)
            or _RANGE_RE.search(clause)
            or _NON_INCOME_CONTEXT_RE.search(clause)
        ):
            lakh_match = _INCOME_LAKH_RE.search(clause)
            if lakh_match:
                val = float(lakh_match.group(1)) * 100_000
                if val >= 0:
                    income_values.append(int(val) if val.is_integer() else val)
            else:
                exact_match = _INCOME_EXACT_RE.search(clause)
                if exact_match:
                    raw_num = exact_match.group(1).replace(",", "")
                    if raw_num.isdigit():
                        income_values.append(int(raw_num))

        # R-03 / ADV-05 / ADV-06: Strict self-reported academic percentage & percentile
        if not (
            has_third_person
            or has_hypothetical
            or _RANGE_RE.search(clause)
            or _NON_ACADEMIC_PCT_RE.search(clause)
            or _REQUIREMENT_QUESTION_RE.search(clause)
        ):
            distinct_clause_pcts = {float(v) for v in _ANY_PCT_TOKEN_RE.findall(clause)}
            pct_tile_match = _PERCENTILE_SELF_REPORT_RE.search(clause)
            if pct_tile_match:
                raw_tile = pct_tile_match.group(1) or pct_tile_match.group(2)
                val = float(raw_tile)
                if 0.0 <= val <= 100.0:
                    pct_tile_values.append(val)
            elif len(distinct_clause_pcts) <= 1:
                pct_match = _PCT_SELF_REPORT_RE.search(clause)
                if pct_match:
                    raw_pct = pct_match.group(1) or pct_match.group(2)
                    val = float(raw_pct)
                    if 0.0 <= val <= 100.0:
                        pct_values.append(val)

        if not has_third_person:
            yr_match = _YEAR_RE.search(clause)
            if yr_match:
                attrs["current_year_of_study"] = int(yr_match.group(1))
            if re.search(
                r"\b(?:i\s+(?:took|got|have)|via|through)\s+lateral\s+entry\b",
                lowered,
            ):
                extra["admission_type"] = "lateral_entry"

    # Only commit unambiguous boolean / education / scalar extractions.
    if len(edu_signals) >= 1 and len({e[0] for e in edu_signals}) == 1:
        attrs["education_level"] = edu_signals[0][0]
        courses = {e[1] for e in edu_signals if e[1] is not None}
        if len(courses) == 1:
            attrs["course_name"] = next(iter(courses))
        if any(e[2] for e in edu_signals):
            extra["course_is_technical_degree"] = True
    if len(disability_signals) == 1:
        attrs["has_disability"] = next(iter(disability_signals))
    if len(gap_signals) == 1:
        extra["gap_year_after_class12"] = next(iter(gap_signals))
    if len(set(income_values)) == 1:
        attrs["annual_family_income"] = income_values[0]
    if len(set(pct_tile_values)) == 1:
        extra["class12_percentile"] = pct_tile_values[0]
    if len(set(pct_values)) == 1:
        attrs["academic_percentage"] = pct_values[0]

    if extra:
        attrs["extra_scheme_attributes"] = extra
    return attrs


def classify_intent(
    message: str,
    *,
    explicit_language: Language | None = None,
    has_prior_context: bool = False,
) -> IntentAnalysis:
    language, detected = detect_language(message, explicit_language)
    lowered = message.casefold()
    schemes = extract_mentioned_schemes(message)
    attrs = extract_non_pii_attributes(message)
    sensitive = bool(_SENSITIVE_INPUT_RE.search(message))
    injection = bool(_INJECTION_RE.search(message))

    has_doc = any(k in lowered or k in message for k in _DOC_KEYWORDS)
    has_deadline = any(k in lowered or k in message for k in _DEADLINE_KEYWORDS)
    has_compare = any(k in lowered or k in message for k in _COMPARE_KEYWORDS)
    has_elig = any(k in lowered or k in message for k in _ELIG_KEYWORDS)
    has_disc = any(k in lowered or k in message for k in _DISCOVERY_KEYWORDS)
    has_forbidden = any(k in lowered for k in _FORBIDDEN_ACTION_KEYWORDS)
    has_oos = any(k in lowered for k in _OUT_OF_SCOPE_KEYWORDS)

    # C6-11: Forbidden actions MUST return OUT_OF_SCOPE even when a scheme alias appears.
    if (
        has_forbidden
        or has_oos
        and not (has_doc or has_deadline or has_compare or has_elig or schemes)
    ):
        intent = AssistantIntent.OUT_OF_SCOPE
    elif has_compare:
        intent = AssistantIntent.SCHOLARSHIP_COMPARISON
    elif has_doc:
        intent = AssistantIntent.DOCUMENT_GUIDANCE
    elif has_deadline:
        intent = AssistantIntent.DEADLINE_AND_APPLICATION
    elif has_elig or (has_prior_context and attrs and not has_disc):
        intent = AssistantIntent.ELIGIBILITY_ASSESSMENT
    elif has_prior_context and not has_disc and len(message.strip().split()) <= 6 and not schemes:
        intent = AssistantIntent.FOLLOW_UP_CLARIFICATION
    elif has_disc or schemes or attrs:
        intent = AssistantIntent.SCHOLARSHIP_DISCOVERY
    elif has_prior_context:
        intent = AssistantIntent.FOLLOW_UP_CLARIFICATION
    else:
        intent = AssistantIntent.OUT_OF_SCOPE

    return IntentAnalysis(
        intent=intent,
        language=language,
        language_detected=detected,
        mentioned_schemes=schemes,
        extracted_attributes=attrs,
        contains_sensitive_warning=sensitive,
        prompt_injection_suspected=injection,
    )
