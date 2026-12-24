"""Centralized privacy boundary applied BEFORE retrieval, embeddings, or LLM calls.

Defense-in-depth rules (Phase C6-01, remediated R-01 through R-04):
1. Redact structured sensitive identifiers (secret tokens, credentials, email,
   UPI VPA, +91/local phone, payment card, Aadhaar, PAN, IFSC, bank account)
   BEFORE any text leaves the request handler toward C5 retrieval, external
   embeddings, Gemini, conversation history, or PostgreSQL persistence.
2. Sanitize COMPLETE history entries BEFORE applying the 400-char prompt limit
   so sensitive values straddling the truncation boundary are never sliced.
3. Fail closed (`allow_external_processing=False`) when free-form credentials
   (password, OTP, CVV, PIN, API key, access token), ambiguous UPI/numeric
   cues, or redaction-heavy messages prevent confident intent preservation.
4. Allow narrowly verified informational portal questions (e.g. "Do I need a
   password to create an account on Digital Gujarat?" or "My income is 200000
   and is bank passbook required for MYSY?") without weakening credential checks.
5. Never treat redacted or ambiguous messages as verified student profile input.
6. Never log raw sensitive content or matched values — return category names only.
"""

import re
from dataclasses import dataclass

REDACTED_AADHAAR = "[REDACTED_AADHAAR]"
REDACTED_PAN = "[REDACTED_PAN]"
REDACTED_IFSC = "[REDACTED_IFSC]"
REDACTED_EMAIL = "[REDACTED_EMAIL]"
REDACTED_UPI = "[REDACTED_UPI]"
REDACTED_PHONE = "[REDACTED_PHONE]"
REDACTED_CARD = "[REDACTED_CARD]"
REDACTED_BANK_ACCOUNT = "[REDACTED_BANK_ACCOUNT]"
REDACTED_SECRET = "[REDACTED_SECRET]"

STORED_UNSAFE_NOTICE = (
    "[redacted: message contained sensitive information and was not sent externally]"
)

_SECRET_TOKEN_RE = re.compile(
    r"Bearer\s+[A-Za-z0-9\-._~+/]+=*"
    r"|\b(?:sk-[A-Za-z0-9_-]{12,}|AIza[A-Za-z0-9_-]{12,}|otk_[A-Za-z0-9_-]{12,}"
    r"|ghp_[A-Za-z0-9]{20,}"
    r"|eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,})\b",
    re.IGNORECASE,
)
_CREDENTIAL_RE = re.compile(
    r"\b(?:password|passwd|passcode|otp|cvv|pin|api[\s_-]?key|access[\s_-]?token|secret)\b"
    r"(\s*(?:is|=|:|-)\s*)([^\s,;]+)",
    re.IGNORECASE,
)
# Email requires a dot in the domain (e.g. student@example.edu); checked before UPI.
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
# Indian UPI VPA: <handle>@<psp> with NO dot after PSP handle (e.g. student@okaxis, 9876543210@ybl).
_UPI_RE = re.compile(r"\b[A-Za-z0-9._-]{2,256}@[A-Za-z][A-Za-z0-9]{1,63}(?!\.[A-Za-z])\b")
# International +91 / 0091 mobile must run BEFORE card/aadhaar so +919876543210 is classified as phone.
_PHONE_INTL_RE = re.compile(r"(?<!\d)(?:\+91|0091)[\s-]?[6-9]\d{4}[\s-]?\d{5}(?!\d)")
# 13-19 digit candidate (grouped 4-4-4-x or contiguous); classified as card vs bank_account below.
_CARD_OR_LONG_NUMBER_RE = re.compile(r"(?<!\d)(?:\d{4}[\s-]?){3}\d{1,7}(?!\d)")
_CARD_BIN_RE = re.compile(r"^(?:4\d*|5[1-5]\d*|2[2-7]\d*|3[47]\d*|6011\d*|65\d*|60\d*|8[12]\d*)$")
_AADHAAR_RE = re.compile(r"(?<!\d)\d{4}[\s-]?\d{4}[\s-]?\d{4}(?!\d)")
_PAN_RE = re.compile(r"\b[A-Za-z]{5}\d{4}[A-Za-z]\b")
_IFSC_RE = re.compile(r"\b[A-Za-z]{4}0[A-Za-z0-9]{6}\b")
_PHONE_LOCAL_RE = re.compile(r"(?<!\d)[6-9]\d{4}[\s-]?\d{5}(?!\d)")
_BANK_ACCOUNT_RE = re.compile(r"(?<!\d)\d{9,18}(?!\d)")

_HIGH_RISK_CREDENTIAL_CUE_RE = re.compile(
    r"\b(?:password|passwd|passcode|otp|cvv|pin|api[\s_-]?key|access[\s_-]?token|bearer|secret)\b",
    re.IGNORECASE,
)
# Narrowly allow harmless single-sentence informational questions about portal password/OTP/PIN
# only when NO personal possessive ("my password"), NO digits, NO assignment syntax, and NO
# high-risk secret keywords (passwd/passcode/cvv/api key/access token/bearer/secret) appear.
_INFORMATIONAL_CREDENTIAL_QUESTION_RE = re.compile(
    r"^\s*(?:do\s+i\s+need|is|are|how\s+(?:do|to|can)\s+i|where\s+(?:do|can)\s+i|can\s+i)\b"
    r"[^.!?;]{0,140}\b(?:password|otp|pin)\b[^.!?;]{0,140}\?\s*$",
    re.IGNORECASE,
)
_DISALLOWED_IN_INFO_QUESTION_RE = re.compile(
    r"\b(?:my|our|their|passwd|passcode|cvv|api[\s_-]?key|access[\s_-]?token|bearer|secret)\b"
    r"|\b(?:is|was|are)\s+(?:the\s+)?(?:password|otp|pin)\s+\S+"
    r"|[=:<>]|\d",
    re.IGNORECASE,
)

_SENSITIVE_ID_CUE_RE = re.compile(
    r"\b(?:aadhaar|aadhar|pan\s*(?:number|card|is)?|bank(?!\s+(?:passbook|statement)\b)"
    r"\s*(?:account|details?|number)?|ifsc|upi|vpa"
    r"|debit\s*card|credit\s*card|mobile\s*(?:number|no)?|phone\s*(?:number|no)?)\b",
    re.IGNORECASE,
)
# Document-name-only phrase ("bank passbook" / "bank statement") used in safe income questions.
_BANK_DOC_PHRASE_RE = re.compile(r"\bbank\s+(?:passbook|statement)\b", re.IGNORECASE)
_EXPLICIT_INCOME_NUMBER_RE = re.compile(
    r"\b(?:income|salary|earning(?:s)?)\s*(?:is|of|around|approx|about|under|below)?\s*"
    r"(?:inr|rs\.?|₹)?\s*(\d{4,7})(?!\d)",
    re.IGNORECASE,
)
_UPI_CUE_RE = re.compile(r"\b(?:upi|vpa)\b", re.IGNORECASE)
_UNREDACTED_LONG_DIGITS_RE = re.compile(r"\d{4,}")
_PLACEHOLDER_RE = re.compile(r"\[REDACTED_[A-Z_]+\]")
_MEANINGFUL_WORD_RE = re.compile(r"[A-Za-z\u0900-\u097F\u0A80-\u0AFF]{2,}")

# High-risk categories that can contain multi-word values (e.g. passphrases) and
# must always short-circuit external processing when detected.
_FAIL_CLOSED_CATEGORIES: frozenset[str] = frozenset({"credential", "secret_token"})

_STOP_WORDS_AFTER_REDACTION: frozenset[str] = frozenset(
    {
        "is",
        "my",
        "here",
        "the",
        "a",
        "an",
        "of",
        "for",
        "to",
        "in",
        "and",
        "or",
        "please",
        "this",
        "that",
        "it",
        "number",
        "no",
        "id",
        "card",
        "account",
        "bank",
        "aadhaar",
        "aadhar",
        "pan",
        "ifsc",
        "upi",
        "vpa",
        "email",
        "phone",
        "mobile",
        "details",
        "detail",
        "hi",
        "hello",
        "hey",
        "ok",
        "thanks",
        "check",
    }
)


@dataclass(frozen=True, slots=True)
class PrivacySanitizationResult:
    """Result of running the centralized privacy boundary on user text."""

    safe_message: str
    stored_message: str
    contains_sensitive_data: bool
    allow_external_processing: bool
    redacted_categories: tuple[str, ...]
    short_circuit_reason: str | None = None


def _passes_luhn(digits: str) -> bool:
    total = 0
    reverse = digits[::-1]
    for idx, ch in enumerate(reverse):
        n = int(ch)
        if idx % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


def _classify_long_number(raw_match: str) -> tuple[str, str]:
    """Classify 13-19 digit sequence accurately as payment card vs bank account.

    Always redacts the value regardless of classification.
    """
    is_grouped = " " in raw_match or "-" in raw_match
    digits_only = re.sub(r"[\s-]", "", raw_match)
    if is_grouped:
        return "card", REDACTED_CARD
    if (
        13 <= len(digits_only) <= 19
        and _CARD_BIN_RE.match(digits_only)
        and _passes_luhn(digits_only)
    ):
        return "card", REDACTED_CARD
    return "bank_account", REDACTED_BANK_ACCOUNT


def _has_preserved_intent(safe_text: str) -> bool:
    """Return True when meaningful non-sensitive query words remain after redaction."""
    without_placeholders = _PLACEHOLDER_RE.sub(" ", safe_text)
    words = [
        w
        for w in _MEANINGFUL_WORD_RE.findall(without_placeholders)
        if w.casefold() not in _STOP_WORDS_AFTER_REDACTION
    ]
    return len(words) >= 2


def _is_safe_informational_credential_question(text: str) -> bool:
    """Allow only unambiguous, value-free informational portal questions."""
    if not _INFORMATIONAL_CREDENTIAL_QUESTION_RE.match(text):
        return False
    return _DISALLOWED_IN_INFO_QUESTION_RE.search(text) is None


def _has_ambiguous_digits_with_sensitive_cue(without_placeholders: str) -> bool:
    """Detect dangling unredacted digits beside sensitive ID cues.

    Only ignores explicit income figures (<= 7 digits, e.g. 'income is 200000')
    when the ONLY bank-related wording is a document phrase ('bank passbook' or
    'bank statement') and no actual ID/account cue appears.
    """
    if _SENSITIVE_ID_CUE_RE.search(without_placeholders):
        return bool(_UNREDACTED_LONG_DIGITS_RE.search(without_placeholders))
    if _BANK_DOC_PHRASE_RE.search(without_placeholders):
        scrubbed_income = _EXPLICIT_INCOME_NUMBER_RE.sub(" ", without_placeholders)
        return bool(_UNREDACTED_LONG_DIGITS_RE.search(scrubbed_income))
    return False


def _truncate_preserving_placeholders(text: str, max_chars: int) -> str:
    """Truncate sanitized text without cutting inside a `[REDACTED_*]` placeholder."""
    if len(text) <= max_chars:
        return text
    truncated = text[:max_chars]
    last_open = truncated.rfind("[")
    last_close = truncated.rfind("]")
    if last_open > last_close:
        tail = truncated[last_open:]
        if "[REDACTED_".startswith(tail) or tail.startswith("[REDACTED_"):
            truncated = truncated[:last_open].rstrip()
    return truncated


def sanitize_user_text(raw_text: str) -> PrivacySanitizationResult:
    """Redact sensitive data and decide whether external processing is safe.

    Never emits raw input values inside returned category metadata.
    """
    text = raw_text
    categories: list[str] = []

    # 1. Secret tokens (Bearer JWT, API keys)
    text, count = _SECRET_TOKEN_RE.subn(REDACTED_SECRET, text)
    if count > 0:
        categories.append("secret_token")

    # 2. Labeled credentials (password = ..., OTP: ..., etc.) — redact value only
    text, count = _CREDENTIAL_RE.subn(
        lambda m: f"{m.group(0)[: m.start(2) - m.start(0)]}{REDACTED_SECRET}",
        text,
    )
    if count > 0:
        categories.append("credential")

    # 3. Email addresses (must run before UPI so emails are never tagged as UPI)
    text, count = _EMAIL_RE.subn(REDACTED_EMAIL, text)
    if count > 0:
        categories.append("email")

    # 4. Indian UPI VPAs (must run before phone/bank so 9876543210@ybl becomes REDACTED_UPI)
    text, count = _UPI_RE.subn(REDACTED_UPI, text)
    if count > 0:
        categories.append("upi")

    # 5. International +91 / 0091 phone (must run before card/aadhaar for accurate labeling)
    text, count = _PHONE_INTL_RE.subn(REDACTED_PHONE, text)
    if count > 0:
        categories.append("phone")

    # 6. 13-19 digit sequences (classified accurately as card vs bank_account)
    def _replace_long(match: re.Match[str]) -> str:
        cat, rep = _classify_long_number(match.group(0))
        categories.append(cat)
        return rep

    text = _CARD_OR_LONG_NUMBER_RE.sub(_replace_long, text)

    # 7. 12-digit Aadhaar (grouped or contiguous)
    text, count = _AADHAAR_RE.subn(REDACTED_AADHAAR, text)
    if count > 0:
        categories.append("aadhaar")

    # 8. PAN (10-char alphanumeric)
    text, count = _PAN_RE.subn(REDACTED_PAN, text)
    if count > 0:
        categories.append("pan")

    # 9. IFSC (11-char branch code)
    text, count = _IFSC_RE.subn(REDACTED_IFSC, text)
    if count > 0:
        categories.append("ifsc")

    # 10. Local 10-digit Indian mobile numbers
    text, count = _PHONE_LOCAL_RE.subn(REDACTED_PHONE, text)
    if count > 0:
        categories.append("phone")

    # 11. Remaining 9-18 digit bank account numbers
    text, count = _BANK_ACCOUNT_RE.subn(REDACTED_BANK_ACCOUNT, text)
    if count > 0:
        categories.append("bank_account")

    has_redactions = bool(categories)
    has_fail_closed_match = any(cat in _FAIL_CLOSED_CATEGORIES for cat in categories)
    has_high_risk_cue = bool(_HIGH_RISK_CREDENTIAL_CUE_RE.search(text))
    without_placeholders = _PLACEHOLDER_RE.sub(" ", text)

    if has_fail_closed_match:
        return PrivacySanitizationResult(
            safe_message=STORED_UNSAFE_NOTICE,
            stored_message=STORED_UNSAFE_NOTICE,
            contains_sensitive_data=True,
            allow_external_processing=False,
            redacted_categories=tuple(dict.fromkeys(categories)),
            short_circuit_reason="credential_or_secret_detected",
        )

    # Fail closed on ambiguous UPI-like tokens (e.g., "my UPI is student@" or "UPI @ybl").
    if _UPI_CUE_RE.search(without_placeholders) and "@" in without_placeholders:
        return PrivacySanitizationResult(
            safe_message=STORED_UNSAFE_NOTICE,
            stored_message=STORED_UNSAFE_NOTICE,
            contains_sensitive_data=True,
            allow_external_processing=False,
            redacted_categories=tuple(dict.fromkeys([*categories, "ambiguous_upi"])),
            short_circuit_reason="ambiguous_upi_value",
        )

    if has_high_risk_cue and bool(_UNREDACTED_LONG_DIGITS_RE.search(without_placeholders)):
        return PrivacySanitizationResult(
            safe_message=STORED_UNSAFE_NOTICE,
            stored_message=STORED_UNSAFE_NOTICE,
            contains_sensitive_data=True,
            allow_external_processing=False,
            redacted_categories=tuple(dict.fromkeys([*categories, "ambiguous_credential"])),
            short_circuit_reason="ambiguous_credential_value",
        )

    if has_high_risk_cue and not _is_safe_informational_credential_question(raw_text):
        # Fail closed when a credential keyword appears without safe informational framing
        # (e.g. "my password hunter2" or multi-word passphrases).
        return PrivacySanitizationResult(
            safe_message=STORED_UNSAFE_NOTICE,
            stored_message=STORED_UNSAFE_NOTICE,
            contains_sensitive_data=True,
            allow_external_processing=False,
            redacted_categories=tuple(dict.fromkeys([*categories, "credential_cue"])),
            short_circuit_reason="ambiguous_credential_cue",
        )

    if _has_ambiguous_digits_with_sensitive_cue(without_placeholders):
        return PrivacySanitizationResult(
            safe_message=STORED_UNSAFE_NOTICE,
            stored_message=STORED_UNSAFE_NOTICE,
            contains_sensitive_data=True,
            allow_external_processing=False,
            redacted_categories=tuple(dict.fromkeys([*categories, "ambiguous_sensitive_number"])),
            short_circuit_reason="ambiguous_sensitive_number",
        )

    if has_redactions and not _has_preserved_intent(text):
        return PrivacySanitizationResult(
            safe_message=STORED_UNSAFE_NOTICE,
            stored_message=STORED_UNSAFE_NOTICE,
            contains_sensitive_data=True,
            allow_external_processing=False,
            redacted_categories=tuple(dict.fromkeys(categories)),
            short_circuit_reason="intent_ambiguous_after_redaction",
        )

    return PrivacySanitizationResult(
        safe_message=text,
        stored_message=text if has_redactions else raw_text,
        contains_sensitive_data=has_redactions,
        allow_external_processing=True,
        redacted_categories=tuple(dict.fromkeys(categories)),
        short_circuit_reason=None,
    )


def redact_history_entries(
    history: list[dict[str, str]],
    *,
    max_chars: int = 400,
) -> list[dict[str, str]]:
    """Sanitize COMPLETE history entries BEFORE applying `max_chars` truncation.

    Applies equally to both user and assistant entries and fails closed to
    `STORED_UNSAFE_NOTICE` for unsafe entries so sensitive values straddling the
    truncation boundary can never leak partial fragments into LLM prompts.
    """
    sanitized: list[dict[str, str]] = []
    for entry in history:
        role = entry.get("role", "")
        content = entry.get("content", "")
        res = sanitize_user_text(content)
        safe_content = res.safe_message if res.allow_external_processing else STORED_UNSAFE_NOTICE
        sanitized.append(
            {
                "role": role,
                "content": _truncate_preserving_placeholders(safe_content, max_chars),
            }
        )
    return sanitized


def build_privacy_clarification_message(language_value: str) -> str:
    """Return a deterministic privacy-safe clarification message without echoing raw input."""
    if language_value == "gu":
        return (
            "ગોપનીયતા સૂચના: તમારા સંદેશમાં સંવેદનશીલ વ્યક્તિગત અથવા લોગિન માહિતી મળી આવી છે, "
            "તેથી સુરક્ષા માટે તે બાહ્ય શોધ અથવા AI સેવાને મોકલવામાં આવી નથી. "
            "કૃપા કરીને આધાર, PAN, UPI ID, બેંક ખાતાની વિગતો, OTP અથવા પાસવર્ડ વિના "
            "તમારો શિષ્યવૃત્તિ પ્રશ્ન ફરીથી પૂછો."
        )
    if language_value == "hi":
        return (
            "गोपनीयता सूचना: आपके संदेश में संवेदनशील व्यक्तिगत या लॉगिन जानकारी पाई गई है, "
            "इसलिए सुरक्षा के लिए इसे बाहरी खोज या AI सेवा को नहीं भेजा गया है। "
            "कृपया आधार, PAN, UPI ID, बैंक खाते का विवरण, OTP या पासवर्ड हटाकर "
            "अपना छात्रवृत्ति प्रश्न दोबारा पूछें।"
        )
    return (
        "Privacy notice: Your message appeared to include sensitive personal or account "
        "credentials, so it was NOT sent to external search or AI services. Please rephrase "
        "your scholarship question without Aadhaar, PAN, UPI IDs, bank account numbers, IFSC, "
        "phone numbers, email addresses, OTPs, or passwords."
    )
