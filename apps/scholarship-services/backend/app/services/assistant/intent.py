"""Deterministic EN/GU/HI language detection, intent classification, and slot extraction.

Zero LLM calls required. Extracts ONLY minimized non-PII scholarship criteria
and explicitly rejects/flags sensitive identifiers (Aadhaar, PAN, bank account, password).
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
    ("GJ-PMS-SC", ("pms sc", "pms-sc", "gj-pms-sc", "scheduled caste", "sc post matric", "sc scholarship")),
    ("GJ-PMS-ST", ("pms st", "pms-st", "gj-pms-st", "scheduled tribe", "st post matric", "st scholarship", "tribal")),
    ("IN-PM-USP-CSSS", ("pm-usp", "pm usp", "csss", "central sector", "in-pm-usp-csss")),
    ("IN-AICTE-PRAGATI-DEG", ("pragati", "aicte pragati", "girl students degree")),
    ("IN-AICTE-SAKSHAM-DEG", ("saksham", "aicte saksham")),
)

_DOC_KEYWORDS = (
    "document", "documents", "certificate", "checklist", "marksheet", "passbook",
    "receipt", "paper", "papers", "upload", "required docs", "दस्तावेज़", "दस्तावेज",
    "प्रमाणपत्र", "દસ્તાવેજ", "પ્રમાણપત્ર",
)
_DEADLINE_KEYWORDS = (
    "deadline", "last date", "when to apply", "how to apply", "portal", "apply link",
    "application link", "closing date", "अंतिम तिथि", "आवेदन", "અંતિમ તારીખ", "અરજી",
)
_COMPARE_KEYWORDS = ("compare", "comparison", "difference between", "vs ", "versus", "better", "तुलना", "સરખામણી")
_ELIG_KEYWORDS = (
    "eligible", "eligibility", "qualify", "can i apply", "am i eligible",
    "my family income", "my income", "i scored", "i have", "i am studying",
    "पात्र", "पात्रता", "પાત્ર", "પાત્રતા",
)
_DISCOVERY_KEYWORDS = (
    "scholarship", "scholarships", "scheme", "schemes", "find", "list", "discover",
    "available", "which", "suggest", "options", "grant", "छात्रवृत्ति", "શિષ્યવૃત્તિ",
)
_OUT_OF_SCOPE_KEYWORDS = (
    "weather", "cricket", "movie", "recipe", "joke", "stock market", "bitcoin",
    "submit my application", "pay my fee", "apply for me", "hack", "login for me",
)

_INCOME_LAKH_RE = re.compile(
    r"(?:income|salary|earn(?:ing)?|family)?\s*(?:is|of|around|approx|about|under|below)?\s*"
    r"(?:inr|rs\.?|₹)?\s*(\d+(?:\.\d+)?)\s*(?:lakh|lac|lakhs|lacs)\b",
    re.IGNORECASE,
)
_INCOME_EXACT_RE = re.compile(
    r"(?:income|salary|₹|rs\.?|inr)\s*(?:is|of|around|about)?\s*(\d[\d,]{4,8})(?!\s*%)",
    re.IGNORECASE,
)
_PERCENTILE_RE = re.compile(r"(\d{1,3}(?:\.\d+)?)\s*(?:th|st|nd|rd)?\s*percentile\b", re.IGNORECASE)
_PERCENTAGE_RE = re.compile(r"(\d{1,3}(?:\.\d+)?)\s*(?:%|(?:percent|percentage)\b)", re.IGNORECASE)
_YEAR_RE = re.compile(r"\b([1-4])(?:st|nd|rd|th)?\s*year\b", re.IGNORECASE)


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


def extract_non_pii_attributes(message: str) -> dict[str, Any]:
    """Extract only safe, allowlisted scholarship criteria from free text."""
    lowered = message.casefold()
    attrs: dict[str, Any] = {}
    extra: dict[str, Any] = {}

    if "gujarat" in lowered or "ગુજરાત" in message or "गुजरात" in message:
        attrs["study_state"] = "Gujarat"
        attrs["domicile_state"] = "Gujarat"

    if any(tok in lowered for tok in ("postgraduate", "post graduate", "pg ", "m.tech", "mtech", "mba", "msc", "m.sc", "mca")):
        attrs["education_level"] = "pg"
    elif any(tok in lowered for tok in ("undergraduate", "under graduate", "ug ", "engineering", "b.tech", "btech", "b.e", "degree", "bsc", "b.sc", "bcom", "b.com", "bca", "bba", "mbbs", "bpharm")):
        attrs["education_level"] = "ug"

    if "engineering" in lowered or "b.tech" in lowered or "btech" in lowered or "b.e" in lowered:
        attrs["course_name"] = "B.Tech/B.E."
        extra["course_is_technical_degree"] = True

    if re.search(r"\b(sc|scheduled caste)\b", lowered):
        attrs["reservation_category"] = "sc"
    elif re.search(r"\b(st|scheduled tribe)\b", lowered):
        attrs["reservation_category"] = "st"

    if any(tok in lowered for tok in ("female", "girl student", "woman", "women")):
        attrs["gender"] = "female"
    elif re.search(r"\b(male|boy student)\b", lowered):
        attrs["gender"] = "male"

    if any(tok in lowered for tok in ("disability", "disabled", "divyang", "pwd", "specially abled")):
        attrs["has_disability"] = True

    lakh_match = _INCOME_LAKH_RE.search(message)
    if lakh_match:
        val = float(lakh_match.group(1)) * 100_000
        if val >= 0:
            attrs["annual_family_income"] = int(val) if val.is_integer() else val
    else:
        exact_match = _INCOME_EXACT_RE.search(message)
        if exact_match:
            raw_num = exact_match.group(1).replace(",", "")
            if raw_num.isdigit():
                attrs["annual_family_income"] = int(raw_num)

    # Strictly preserve percentile vs percentage distinction!
    pct_tile = _PERCENTILE_RE.search(message)
    if pct_tile:
        val = float(pct_tile.group(1))
        if 0.0 <= val <= 100.0:
            extra["class12_percentile"] = val

    pct_age = _PERCENTAGE_RE.search(message)
    if pct_age:
        val = float(pct_age.group(1))
        if 0.0 <= val <= 100.0:
            attrs["academic_percentage"] = val

    yr_match = _YEAR_RE.search(message)
    if yr_match:
        attrs["current_year_of_study"] = int(yr_match.group(1))

    if "lateral entry" in lowered:
        extra["admission_type"] = "lateral_entry"

    if "gap year" in lowered or "drop year" in lowered:
        extra["gap_year_after_class12"] = True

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
    has_oos = any(k in lowered for k in _OUT_OF_SCOPE_KEYWORDS)

    if has_oos and not (has_doc or has_deadline or has_compare or has_elig or schemes):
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
