"""Canonical domain constants synchronized with ACP v1.0 and database-design.md."""

from shared.common.enums import EligibilityStatus, IncomeBand, Language

ALLOWED_LOCALES: tuple[str, ...] = (
    Language.EN.value,
    Language.GU.value,
    Language.HI.value,
)

# Provisional INR/year half-open intervals [lower, upper).
# Upper bound None represents +infinity.
# Validate against official Gujarat/central scheme thresholds during curation.
INCOME_BAND_INTERVALS: dict[IncomeBand, tuple[int, int | None]] = {
    IncomeBand.BELOW_1_LAKH: (0, 100_000),
    IncomeBand.FROM_1_TO_2_LAKH: (100_000, 200_000),
    IncomeBand.FROM_2_TO_3_LAKH: (200_000, 300_000),
    IncomeBand.FROM_3_TO_6_LAKH: (300_000, 600_000),
    IncomeBand.FROM_6_TO_8_LAKH: (600_000, 800_000),
    IncomeBand.FROM_8_TO_10_LAKH: (800_000, 1_000_000),
    IncomeBand.ABOVE_10_LAKH: (1_000_000, None),
}

ELIGIBILITY_STATUS_LABELS: dict[EligibilityStatus, str] = {
    EligibilityStatus.POTENTIALLY_ELIGIBLE: "Potentially eligible",
    EligibilityStatus.NOT_ELIGIBLE: "Not eligible based on known criteria",
    EligibilityStatus.INSUFFICIENT_INFORMATION: "Insufficient information",
}

ALLOWED_PROFILE_FIELDS: frozenset[str] = frozenset(
    {
        "study_state",
        "study_district",
        "education_level",
        "course_name",
        "institution_type",
        "academic_percentage",
        "current_year_of_study",
        "domicile_state",
        "annual_family_income",
        "income_band",
        "reservation_category",
        "gender",
        "has_disability",
        "is_minority",
        "extra_scheme_attributes",
    }
)

DISALLOWED_PII_FIELDS: frozenset[str] = frozenset(
    {
        "aadhaar",
        "aadhaar_number",
        "pan",
        "pan_number",
        "bank_account",
        "bank_account_number",
        "ifsc",
        "ration_card",
        "ration_card_number",
        "phone",
        "phone_number",
        "parent_phone",
        "date_of_birth",
        "dob",
        "street_address",
        "home_address",
        "id_scan",
        "certificate_file",
    }
)

DEFAULT_SEARCH_TOP_K = 10
MIN_SEARCH_TOP_K = 1
MAX_SEARCH_TOP_K = 20
MAX_PAGE_SIZE = 50
MAX_QUERY_CHARS = 1000
MAX_DELEGATED_REQUEST_CHARS = 140
STALENESS_THRESHOLD_DAYS = 90
