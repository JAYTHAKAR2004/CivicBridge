"""Canonical enums matching the authoritative CivicBridge database design."""

from enum import StrEnum


class Language(StrEnum):
    EN = "en"
    GU = "gu"
    HI = "hi"


class Coverage(StrEnum):
    GUJARAT_STATE = "gujarat_state"
    CENTRAL = "central"


class EducationLevel(StrEnum):
    UG = "ug"
    PG = "pg"


class InstitutionType(StrEnum):
    GOVERNMENT = "government"
    GRANT_IN_AID = "grant_in_aid"
    SELF_FINANCED = "self_financed"
    PRIVATE = "private"
    CENTRAL = "central"
    UNKNOWN = "unknown"


class ScholarshipCategory(StrEnum):
    MERIT = "merit"
    MEANS = "means"
    CATEGORY_SPECIFIC = "category_specific"
    DISABILITY = "disability"
    GENDER_SPECIFIC = "gender_specific"
    SPECIAL = "special"


class EligibilityStatus(StrEnum):
    POTENTIALLY_ELIGIBLE = "potentially_eligible"
    NOT_ELIGIBLE = "not_eligible"
    INSUFFICIENT_INFORMATION = "insufficient_information"


class DeadlineStatus(StrEnum):
    PUBLISHED = "published"
    NOT_PUBLISHED = "not_published"
    CLOSED = "closed"
    ROLLING = "rolling"
    NEEDS_REVERIFICATION = "needs_reverification"


class VerificationStatus(StrEnum):
    VERIFIED = "verified"
    DRAFT = "draft"
    STALE = "stale"
    ARCHIVED = "archived"


class SourceType(StrEnum):
    PORTAL_PAGE = "portal_page"
    OFFICIAL_GUIDELINE_PDF = "official_guideline_pdf"
    GOVERNMENT_NOTIFICATION = "government_notification"
    FAQ = "faq"


class ChunkType(StrEnum):
    OVERVIEW = "overview"
    ELIGIBILITY = "eligibility"
    BENEFITS = "benefits"
    DOCUMENTS = "documents"
    APPLICATION_STEPS = "application_steps"
    FAQ = "faq"


class ConditionType(StrEnum):
    ALL_OF = "all_of"
    ANY_OF = "any_of"


class RuleOperator(StrEnum):
    EQ = "eq"
    NEQ = "neq"
    IN = "in"
    NOT_IN = "not_in"
    GT = "gt"
    GTE = "gte"
    LT = "lt"
    LTE = "lte"
    BETWEEN = "between"
    BOOLEAN_IS = "boolean_is"
    CONTAINS_ANY = "contains_any"


class ConsentDecision(StrEnum):
    APPROVED = "approved"
    DECLINED = "declined"
    REVOKED = "revoked"


class ConsentScope(StrEnum):
    SINGLE_REQUEST = "single_request"
    SESSION_ORIGIN = "session_origin"


class IncomeBand(StrEnum):
    """Provisional canonical INR/year income bands (validate during curation)."""

    BELOW_1_LAKH = "below_1_lakh"
    FROM_1_TO_2_LAKH = "1_to_2_lakh"
    FROM_2_TO_3_LAKH = "2_to_3_lakh"
    FROM_3_TO_6_LAKH = "3_to_6_lakh"
    FROM_6_TO_8_LAKH = "6_to_8_lakh"
    FROM_8_TO_10_LAKH = "8_to_10_lakh"
    ABOVE_10_LAKH = "above_10_lakh"
