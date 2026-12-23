"""Verified official-source scholarship seed dataset (Phase C2).

Strictly synchronized with docs/research/phase-c2-source-verification.md.
- Zero fabricated deadlines, PDF URLs, benefits, or eligibility criteria.
- GJ-PMS-SEBC is intentionally deferred.
- IN-AICTE-SAKSHAM-DEG is kept as a `draft` candidate with `is_active=False`
  rules and zero activated document records until official guidelines are verified.
- Percentile criteria (`class12_percentile`) are kept strictly distinct from
  percentage (`academic_percentage`).
"""

from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from typing import Any

VERIFIED_AT = datetime(2026, 12, 23, 0, 0, 0, tzinfo=UTC)


@dataclass(frozen=True, slots=True)
class SourceSeed:
    key: str
    portal_name: str
    authority: str
    official_url: str
    source_type: str
    last_verified_at: datetime = VERIFIED_AT


@dataclass(frozen=True, slots=True)
class RuleSeed:
    rule_code: str
    profile_field: str
    operator: str
    expected_value: Any
    description: str
    source_key: str
    is_mandatory: bool = True
    is_active: bool = True
    rule_version: int = 1
    exception_notes: str | None = None
    last_verified_at: datetime = VERIFIED_AT


@dataclass(frozen=True, slots=True)
class RuleGroupSeed:
    group_code: str
    condition_type: str
    is_mandatory: bool
    display_order: int
    description: str
    rules: tuple[RuleSeed, ...] = ()


@dataclass(frozen=True, slots=True)
class DocumentSeed:
    document_code: str
    document_name: str
    source_key: str
    is_mandatory: bool = True
    condition_note: str | None = None
    purpose: str | None = None
    official_instruction_ref: str | None = None
    localized_names: dict[str, str] = field(default_factory=dict)
    last_verified_at: datetime = VERIFIED_AT


@dataclass(frozen=True, slots=True)
class SchemeSeed:
    scheme_code: str
    name: str
    provider: str
    coverage: str
    categories: list[str]
    education_levels: list[str]
    financial_benefits: dict[str, Any]
    summary: str
    deadline_status: str
    official_scheme_url: str
    primary_source_key: str
    verification_status: str
    official_application_url: str | None = None
    application_start: date | None = None
    application_deadline: date | None = None
    localized_names: dict[str, str] = field(default_factory=dict)
    localized_summaries: dict[str, str] = field(default_factory=dict)
    application_steps: list[dict[str, Any]] = field(default_factory=list)
    rule_groups: tuple[RuleGroupSeed, ...] = ()
    documents: tuple[DocumentSeed, ...] = ()
    last_verified_at: datetime = VERIFIED_AT


OFFICIAL_SOURCES: tuple[SourceSeed, ...] = (
    SourceSeed(
        key="mysy_portal",
        portal_name="MYSY Official Portal",
        authority="Government of Gujarat (Higher & Technical Education Department)",
        official_url="https://mysy.guj.nic.in",
        source_type="portal_page",
    ),
    SourceSeed(
        key="digital_gujarat",
        portal_name="Digital Gujarat Portal",
        authority="Government of Gujarat",
        official_url="https://www.digitalgujarat.gov.in",
        source_type="portal_page",
    ),
    SourceSeed(
        key="nsp_portal",
        portal_name="National Scholarship Portal (NSP)",
        authority="Government of India",
        official_url="https://scholarships.gov.in",
        source_type="portal_page",
    ),
    SourceSeed(
        key="aicte_portal",
        portal_name="AICTE Official Portal",
        authority="All India Council for Technical Education, Ministry of Education, GoI",
        official_url="https://www.aicte.gov.in",
        source_type="portal_page",
    ),
    SourceSeed(
        key="myscheme_portal",
        portal_name="myScheme National Platform",
        authority="Digital India Corporation, Government of India",
        official_url="https://www.myscheme.gov.in",
        source_type="portal_page",
    ),
    SourceSeed(
        key="dosje_portal",
        portal_name="Department of Social Justice & Empowerment",
        authority="Ministry of Social Justice & Empowerment, Government of India",
        official_url="https://dosje.gov.in",
        source_type="portal_page",
    ),
    SourceSeed(
        key="tribal_ministry",
        portal_name="Ministry of Tribal Affairs",
        authority="Government of India",
        official_url="https://tribal.nic.in",
        source_type="portal_page",
    ),
)


SEED_SCHEMES: tuple[SchemeSeed, ...] = (
    # -----------------------------------------------------------------------
    # 1. GJ-MYSY-UG (Merit + Means, Gujarat State)
    # -----------------------------------------------------------------------
    SchemeSeed(
        scheme_code="GJ-MYSY-UG",
        name="Mukhyamantri Yuva Swavalamban Yojana (MYSY)",
        provider="Government of Gujarat (Higher & Technical Education Department)",
        coverage="gujarat_state",
        categories=["merit", "means"],
        education_levels=["ug"],
        financial_benefits={
            "currency": "INR",
            "period": "annual",
            "tuition_support": {
                "medical_dental": "Up to INR 2,00,000/year",
                "engineering_tech_pharmacy_nursing": "Up to INR 50,000/year or 50% of fees, whichever is less",
                "general_ug_ba_bsc_bcom_bca_bba": "Up to INR 10,000/year",
            },
            "hostel_assistance": "INR 12,000/year (when eligible)",
            "first_year_books_grant": {
                "medical_dental": 10000,
                "engineering_tech_pharmacy_nursing": 5000,
            },
            "notes": "Verify course-specific caps against the active academic year MYSY portal guidelines.",
        },
        summary=(
            "Flagship Gujarat merit-cum-means scholarship supporting eligible undergraduate "
            "students with tuition assistance, hostel support, and first-year book grants."
        ),
        deadline_status="needs_reverification",
        application_deadline=None,
        official_scheme_url="https://mysy.guj.nic.in",
        official_application_url="https://mysy.guj.nic.in",
        primary_source_key="mysy_portal",
        verification_status="verified",
        rule_groups=(
            RuleGroupSeed(
                group_code="core_eligibility",
                condition_type="all_of",
                is_mandatory=True,
                display_order=1,
                description="Core mandatory criteria for fresh UG MYSY applicants.",
                rules=(
                    RuleSeed(
                        rule_code="mysy_study_state",
                        profile_field="study_state",
                        operator="eq",
                        expected_value="Gujarat",
                        description="Student must be pursuing eligible studies in Gujarat.",
                        source_key="mysy_portal",
                    ),
                    RuleSeed(
                        rule_code="mysy_education_level",
                        profile_field="education_level",
                        operator="eq",
                        expected_value="ug",
                        description="CivicBridge evaluates undergraduate (UG) degree eligibility for this entry.",
                        source_key="mysy_portal",
                        exception_notes="Diploma courses are also covered under MYSY outside the UG scope.",
                    ),
                    RuleSeed(
                        rule_code="mysy_income_cap",
                        profile_field="annual_family_income",
                        operator="lte",
                        expected_value=600000,
                        description="Annual family income from all sources must not exceed INR 6,00,000.",
                        source_key="myscheme_portal",
                    ),
                    RuleSeed(
                        rule_code="mysy_class12_percentile",
                        profile_field="extra_scheme_attributes.class12_percentile",
                        operator="gte",
                        expected_value=80,
                        description="Fresh degree applicants must score at least the 80th percentile in Class 12 (not percentage).",
                        source_key="mysy_portal",
                        exception_notes=(
                            "Medical/Dental uses NEET merit. Diploma-to-Degree (D2D) requires 65% in diploma. "
                            "Renewals require 50% marks and 75% attendance."
                        ),
                    ),
                ),
            ),
        ),
        documents=(
            DocumentSeed("aadhaar_card", "Aadhaar Card", "myscheme_portal", purpose="Identity verification and DBT seeding."),
            DocumentSeed("income_certificate", "Annual Family Income Certificate (Mamlatdar/TDO)", "myscheme_portal", purpose="Verify annual family income <= INR 6,00,000."),
            DocumentSeed("class_12_marksheet", "Class 10 & Class 12 Marksheet", "myscheme_portal", purpose="Verify percentile merit criterion."),
            DocumentSeed("admission_letter", "Admission / Seat Allotment Letter", "mysy_portal", purpose="Confirm eligible UG course admission."),
            DocumentSeed("fee_receipt", "Self-attested Tuition Fee Receipt", "mysy_portal", purpose="Verify tuition support claim."),
            DocumentSeed("bank_passbook", "Aadhaar-seeded Bank Passbook / Cancelled Cheque", "mysy_portal", purpose="Direct Benefit Transfer disbursement."),
            DocumentSeed(
                "hostel_fee_receipt",
                "Hostel Admission Letter & Fee Receipt",
                "mysy_portal",
                is_mandatory=False,
                condition_note="Required only if claiming hostel assistance.",
                purpose="Verify hostel assistance eligibility.",
            ),
        ),
    ),
    # -----------------------------------------------------------------------
    # 2. GJ-PMS-SC (Category-specific + Means, Gujarat State)
    # -----------------------------------------------------------------------
    SchemeSeed(
        scheme_code="GJ-PMS-SC",
        name="Post-Matric Scholarship for SC Students (Gujarat)",
        provider="Director, Scheduled Caste Welfare, Social Justice & Empowerment Department, Government of Gujarat",
        coverage="gujarat_state",
        categories=["category_specific", "means"],
        education_levels=["ug", "pg"],
        financial_benefits={
            "currency": "INR",
            "period": "annual",
            "tuition_fees": "Reimbursement of compulsory non-refundable fees as prescribed.",
            "academic_allowance_range": "INR 2,500 to INR 13,500/year (per myScheme summary; varies by course group and hosteller/day-scholar status).",
            "exact_group_rates": "unknown",
            "notes": "Verify current course-group maintenance rates on Digital Gujarat / state GR.",
        },
        summary=(
            "Centrally sponsored Post-Matric Scholarship implemented in Gujarat for Scheduled Caste "
            "students pursuing recognized undergraduate or postgraduate studies."
        ),
        deadline_status="needs_reverification",
        application_deadline=None,
        official_scheme_url="https://www.digitalgujarat.gov.in",
        official_application_url="https://www.digitalgujarat.gov.in",
        primary_source_key="digital_gujarat",
        verification_status="verified",
        rule_groups=(
            RuleGroupSeed(
                group_code="core_eligibility",
                condition_type="all_of",
                is_mandatory=True,
                display_order=1,
                description="Core mandatory criteria aligned with official MoSJE Post-Matric SC guidelines.",
                rules=(
                    RuleSeed(
                        rule_code="pms_sc_domicile",
                        profile_field="domicile_state",
                        operator="eq",
                        expected_value="Gujarat",
                        description="Applicant must be a permanent resident/domicile of Gujarat.",
                        source_key="myscheme_portal",
                    ),
                    RuleSeed(
                        rule_code="pms_sc_category",
                        profile_field="reservation_category",
                        operator="eq",
                        expected_value="sc",
                        description="Applicant must belong to a notified Scheduled Caste (SC) category.",
                        source_key="dosje_portal",
                    ),
                    RuleSeed(
                        rule_code="pms_sc_education_level",
                        profile_field="education_level",
                        operator="in",
                        expected_value=["ug", "pg"],
                        description="Applicant must be enrolled in a recognized UG or PG post-matric course.",
                        source_key="dosje_portal",
                        exception_notes="Class 11–12, ITI, Diploma, and PhD courses are also covered outside CivicBridge UG/PG scope.",
                    ),
                    RuleSeed(
                        rule_code="pms_sc_income_cap",
                        profile_field="annual_family_income",
                        operator="lte",
                        expected_value=250000,
                        description="Annual parental/guardian family income from all sources must not exceed INR 2,50,000.",
                        source_key="nsp_portal",
                        exception_notes="Confirm whether any separate Gujarat state-funded top-up scheme applies for higher income brackets.",
                    ),
                ),
            ),
        ),
        documents=(
            DocumentSeed("aadhaar_card", "Aadhaar Card", "digital_gujarat", purpose="Identity verification and DBT."),
            DocumentSeed("sc_caste_certificate", "SC Digital Caste Certificate", "digital_gujarat", purpose="Verify Scheduled Caste eligibility."),
            DocumentSeed("income_certificate", "Annual Family Income Certificate (Mamlatdar)", "nsp_portal", purpose="Verify annual income <= INR 2,50,000."),
            DocumentSeed("domicile_certificate", "Gujarat Domicile Certificate", "myscheme_portal", purpose="Verify Gujarat residency."),
            DocumentSeed("bonafide_and_fee_receipt", "Institution Bonafide Certificate & Fee Receipt", "digital_gujarat", purpose="Confirm enrollment and compulsory non-refundable fees."),
            DocumentSeed("previous_marksheet", "Previous Qualifying Examination Marksheet", "myscheme_portal", purpose="Confirm academic progression."),
            DocumentSeed("bank_passbook", "Aadhaar-seeded Bank Passbook", "digital_gujarat", purpose="Direct Benefit Transfer disbursement."),
        ),
    ),
    # -----------------------------------------------------------------------
    # 3. GJ-PMS-ST (Category-specific + Means, Gujarat State)
    # -----------------------------------------------------------------------
    SchemeSeed(
        scheme_code="GJ-PMS-ST",
        name="Post-Matric Scholarship for ST Students (Gujarat)",
        provider="Tribal Development Department, Government of Gujarat",
        coverage="gujarat_state",
        categories=["category_specific", "means"],
        education_levels=["ug", "pg"],
        financial_benefits={
            "currency": "INR",
            "period": "annual",
            "tuition_fees": "Coverage of mandatory/prescribed non-refundable tuition fees as per state guidelines.",
            "maintenance_allowance": "unknown",
            "notes": "Exact per-group maintenance/stipend rates pending direct Gujarat GR PDF verification.",
        },
        summary=(
            "Centrally sponsored Post-Matric Scholarship implemented via Gujarat Tribal Development "
            "Department for Scheduled Tribe students pursuing recognized UG or PG courses."
        ),
        deadline_status="needs_reverification",
        application_deadline=None,
        official_scheme_url="https://www.digitalgujarat.gov.in",
        official_application_url="https://www.digitalgujarat.gov.in",
        primary_source_key="digital_gujarat",
        verification_status="verified",
        rule_groups=(
            RuleGroupSeed(
                group_code="core_eligibility",
                condition_type="all_of",
                is_mandatory=True,
                display_order=1,
                description="Core mandatory criteria aligned with official Ministry of Tribal Affairs guidelines.",
                rules=(
                    RuleSeed(
                        rule_code="pms_st_domicile",
                        profile_field="domicile_state",
                        operator="eq",
                        expected_value="Gujarat",
                        description="Applicant must be a permanent resident/domicile of Gujarat.",
                        source_key="myscheme_portal",
                    ),
                    RuleSeed(
                        rule_code="pms_st_category",
                        profile_field="reservation_category",
                        operator="eq",
                        expected_value="st",
                        description="Applicant must belong to a notified Scheduled Tribe (ST) community.",
                        source_key="tribal_ministry",
                    ),
                    RuleSeed(
                        rule_code="pms_st_education_level",
                        profile_field="education_level",
                        operator="in",
                        expected_value=["ug", "pg"],
                        description="Applicant must be enrolled in a recognized UG or PG post-matric course.",
                        source_key="tribal_ministry",
                        exception_notes="Class 11–12, ITI, Diploma, and PhD courses are also covered outside CivicBridge UG/PG scope.",
                    ),
                    RuleSeed(
                        rule_code="pms_st_income_cap",
                        profile_field="annual_family_income",
                        operator="lte",
                        expected_value=250000,
                        description="Annual family income from all sources must not exceed INR 2,50,000.",
                        source_key="tribal_ministry",
                    ),
                ),
            ),
        ),
        documents=(
            DocumentSeed("aadhaar_card", "Aadhaar Card", "digital_gujarat", purpose="Identity verification and DBT."),
            DocumentSeed("st_caste_certificate", "ST Digital Caste Certificate", "digital_gujarat", purpose="Verify Scheduled Tribe eligibility."),
            DocumentSeed("income_certificate", "Annual Family Income Certificate (Mamlatdar)", "tribal_ministry", purpose="Verify annual income <= INR 2,50,000."),
            DocumentSeed("domicile_certificate", "Gujarat Domicile Certificate", "myscheme_portal", purpose="Verify Gujarat residency."),
            DocumentSeed("bonafide_and_fee_receipt", "Institution Bonafide Certificate & Fee Receipt", "digital_gujarat", purpose="Confirm enrollment and prescribed fees."),
            DocumentSeed("previous_marksheet", "Previous Qualifying Examination Marksheet", "myscheme_portal", purpose="Confirm academic progression."),
            DocumentSeed("bank_passbook", "Aadhaar-seeded Bank Passbook", "digital_gujarat", purpose="Direct Benefit Transfer disbursement."),
        ),
    ),
    # -----------------------------------------------------------------------
    # 4. IN-PM-USP-CSSS (Merit + Means, Central, published deadline 2026-12-31)
    # -----------------------------------------------------------------------
    SchemeSeed(
        scheme_code="IN-PM-USP-CSSS",
        name="PM-USP Central Sector Scheme of Scholarship for College and University Students",
        provider="Department of Higher Education, Ministry of Education, Government of India",
        coverage="central",
        categories=["merit", "means"],
        education_levels=["ug", "pg"],
        financial_benefits={
            "currency": "INR",
            "period": "annual",
            "ug_first_three_years": 12000,
            "ug_fourth_fifth_year_professional_and_integrated": 20000,
            "pg_level": 20000,
            "notes": "Direct Benefit Transfer via NSP; renewal requires 50% marks and 75% attendance.",
        },
        summary=(
            "Central merit-cum-means scholarship for students above the 80th percentile of Class 12 "
            "board stream pursuing regular UG or PG courses with family income up to INR 4.5 lakh."
        ),
        deadline_status="published",
        application_deadline=date(2026, 12, 31),
        official_scheme_url="https://scholarships.gov.in",
        official_application_url="https://scholarships.gov.in",
        primary_source_key="nsp_portal",
        verification_status="verified",
        rule_groups=(
            RuleGroupSeed(
                group_code="core_eligibility",
                condition_type="all_of",
                is_mandatory=True,
                display_order=1,
                description="Core mandatory criteria from official NSP PM-USP CSSS guidelines.",
                rules=(
                    RuleSeed(
                        rule_code="csss_education_level",
                        profile_field="education_level",
                        operator="in",
                        expected_value=["ug", "pg"],
                        description="Applicant must be enrolled in a recognized UG or PG degree course.",
                        source_key="nsp_portal",
                    ),
                    RuleSeed(
                        rule_code="csss_income_cap",
                        profile_field="annual_family_income",
                        operator="lte",
                        expected_value=450000,
                        description="Gross annual parental/family income must not exceed INR 4,50,000.",
                        source_key="nsp_portal",
                    ),
                    RuleSeed(
                        rule_code="csss_class12_percentile",
                        profile_field="extra_scheme_attributes.class12_percentile",
                        operator="gte",
                        expected_value=80,
                        description="Must fall above the 80th percentile in Class 12 board stream (percentile, not percentage).",
                        source_key="nsp_portal",
                    ),
                    RuleSeed(
                        rule_code="csss_study_mode",
                        profile_field="extra_scheme_attributes.study_mode",
                        operator="eq",
                        expected_value="regular",
                        description="Course must be pursued in regular mode (distance/correspondence/diploma excluded).",
                        source_key="nsp_portal",
                    ),
                    RuleSeed(
                        rule_code="csss_no_other_scholarship",
                        profile_field="extra_scheme_attributes.is_receiving_other_scholarship",
                        operator="boolean_is",
                        expected_value=False,
                        description="Must not be availing benefits from any other scholarship or fee waiver scheme.",
                        source_key="nsp_portal",
                    ),
                    RuleSeed(
                        rule_code="csss_no_gap_year",
                        profile_field="extra_scheme_attributes.gap_year_after_class12",
                        operator="boolean_is",
                        expected_value=False,
                        description="Students with a gap/drop year after Class 12 are generally ineligible for fresh awards.",
                        source_key="nsp_portal",
                    ),
                ),
            ),
        ),
        documents=(
            DocumentSeed("aadhaar_otr", "Aadhaar Card & NSP One-Time Registration (OTR)", "nsp_portal", purpose="Identity verification and NSP login."),
            DocumentSeed("class_12_marksheet", "Class 12 Marksheet & Passing Certificate", "nsp_portal", purpose="Verify 80th percentile board stream eligibility."),
            DocumentSeed("income_certificate", "Family Income Certificate (Competent Authority)", "nsp_portal", purpose="Verify gross annual income <= INR 4,50,000."),
            DocumentSeed("admission_proof", "Current Year Admission Proof / Fee Receipt / Student ID", "nsp_portal", purpose="Confirm regular UG/PG enrollment."),
            DocumentSeed("bank_passbook", "Aadhaar-seeded Student Bank Passbook", "nsp_portal", purpose="Direct Benefit Transfer disbursement."),
        ),
    ),
    # -----------------------------------------------------------------------
    # 5. IN-AICTE-PRAGATI-DEG (Gender-specific + Special + Means, Central)
    # -----------------------------------------------------------------------
    SchemeSeed(
        scheme_code="IN-AICTE-PRAGATI-DEG",
        name="AICTE Pragati Scholarship Scheme for Girl Students (Degree)",
        provider="All India Council for Technical Education (AICTE), Ministry of Education, GoI",
        coverage="central",
        categories=["gender_specific", "special", "means"],
        education_levels=["ug"],
        financial_benefits={
            "currency": "INR",
            "period": "annual",
            "lump_sum_amount": 50000,
            "duration_regular_years": 4,
            "duration_lateral_entry_years": 3,
            "notes": "No separate hostel/medical grant; covers tuition, books, computer, equipment, software.",
        },
        summary=(
            "AICTE scholarship providing INR 50,000/year to eligible female students admitted to "
            "technical degree courses at AICTE-approved institutions."
        ),
        deadline_status="needs_reverification",
        application_deadline=None,
        official_scheme_url="https://www.aicte.gov.in",
        official_application_url="https://scholarships.gov.in",
        primary_source_key="aicte_portal",
        verification_status="verified",
        rule_groups=(
            RuleGroupSeed(
                group_code="core_eligibility",
                condition_type="all_of",
                is_mandatory=True,
                display_order=1,
                description="Mandatory criteria for AICTE Pragati Degree scholarship.",
                rules=(
                    RuleSeed(
                        rule_code="pragati_gender",
                        profile_field="gender",
                        operator="eq",
                        expected_value="female",
                        description="Scheme is restricted to girl/female students.",
                        source_key="aicte_portal",
                        exception_notes="Maximum of two girl children per family (verified at application, not auto-evaluated).",
                    ),
                    RuleSeed(
                        rule_code="pragati_education_level",
                        profile_field="education_level",
                        operator="eq",
                        expected_value="ug",
                        description="Applies to undergraduate degree level courses.",
                        source_key="aicte_portal",
                    ),
                    RuleSeed(
                        rule_code="pragati_income_cap",
                        profile_field="annual_family_income",
                        operator="lte",
                        expected_value=800000,
                        description="Annual family income from all sources must not exceed INR 8,00,000.",
                        source_key="aicte_portal",
                    ),
                    RuleSeed(
                        rule_code="pragati_aicte_institution",
                        profile_field="extra_scheme_attributes.institution_aicte_approved",
                        operator="boolean_is",
                        expected_value=True,
                        description="Institution must be approved by AICTE.",
                        source_key="aicte_portal",
                    ),
                    RuleSeed(
                        rule_code="pragati_technical_degree",
                        profile_field="extra_scheme_attributes.course_is_technical_degree",
                        operator="boolean_is",
                        expected_value=True,
                        description="Course must be a recognized technical degree program (e.g., B.E./B.Tech/B.Pharm/B.Arch).",
                        source_key="aicte_portal",
                    ),
                    RuleSeed(
                        rule_code="pragati_no_other_scholarship",
                        profile_field="extra_scheme_attributes.is_receiving_other_scholarship",
                        operator="boolean_is",
                        expected_value=False,
                        description="Must not be receiving any other central/state/AICTE scholarship simultaneously.",
                        source_key="aicte_portal",
                    ),
                ),
            ),
            RuleGroupSeed(
                group_code="entry_pathway",
                condition_type="any_of",
                is_mandatory=True,
                display_order=2,
                description="Student must enter via 1st-year regular admission or lateral entry.",
                rules=(
                    RuleSeed(
                        rule_code="pragati_first_year_entry",
                        profile_field="current_year_of_study",
                        operator="eq",
                        expected_value=1,
                        description="Admitted to the 1st year of a technical degree course.",
                        source_key="aicte_portal",
                    ),
                    RuleSeed(
                        rule_code="pragati_lateral_entry",
                        profile_field="extra_scheme_attributes.admission_type",
                        operator="eq",
                        expected_value="lateral_entry",
                        description="Admitted to 2nd year via lateral entry pathway.",
                        source_key="aicte_portal",
                        exception_notes="Lateral entry applies specifically to 2nd-year degree admission.",
                    ),
                ),
            ),
        ),
        documents=(
            DocumentSeed("admission_letter", "Admission Letter & Bonafide Certificate", "aicte_portal", purpose="Confirm admission in an AICTE-approved institution."),
            DocumentSeed("academic_marksheets", "Class 10 & Class 12 Marksheets (plus Diploma if lateral entry)", "aicte_portal", purpose="Verify qualifying academic record."),
            DocumentSeed("income_certificate", "Family Income Certificate (Competent Authority)", "aicte_portal", purpose="Verify annual family income <= INR 8,00,000."),
            DocumentSeed("aadhaar_card", "Aadhaar Card", "nsp_portal", purpose="Identity verification and OTR."),
            DocumentSeed("bank_passbook", "Aadhaar-seeded Student Bank Passbook", "aicte_portal", purpose="Direct Benefit Transfer disbursement."),
            DocumentSeed("tuition_fee_receipt", "Tuition Fee Receipt", "aicte_portal", purpose="Verify institutional fee record."),
        ),
    ),
    # -----------------------------------------------------------------------
    # 6. IN-AICTE-SAKSHAM-DEG (CANDIDATE DRAFT — NO active rules/docs)
    # -----------------------------------------------------------------------
    SchemeSeed(
        scheme_code="IN-AICTE-SAKSHAM-DEG",
        name="AICTE Saksham Scholarship Scheme for Specially-Abled Students (Degree)",
        provider="All India Council for Technical Education (AICTE), Ministry of Education, GoI",
        coverage="central",
        categories=["disability", "special", "means"],
        education_levels=["ug"],
        financial_benefits={
            "status": "unknown_pending_verification",
            "notes": "Candidate record only — benefits will be activated after official AICTE Saksham guidelines PDF verification.",
        },
        summary=(
            "Candidate scholarship record for specially-abled undergraduate technical students. "
            "Eligibility rules, benefits, and document checklists remain inactive pending official guidelines verification."
        ),
        deadline_status="needs_reverification",
        application_deadline=None,
        official_scheme_url="https://www.aicte.gov.in",
        official_application_url="https://scholarships.gov.in",
        primary_source_key="aicte_portal",
        verification_status="draft",
        rule_groups=(
            RuleGroupSeed(
                group_code="core_eligibility_candidate",
                condition_type="all_of",
                is_mandatory=True,
                display_order=1,
                description="Inactive candidate criteria pending direct verification of official AICTE Saksham guidelines PDF.",
                rules=(
                    RuleSeed(
                        rule_code="saksham_has_disability",
                        profile_field="has_disability",
                        operator="boolean_is",
                        expected_value=True,
                        description="[CANDIDATE] Applicant must be a specially-abled student.",
                        source_key="aicte_portal",
                        is_active=False,
                    ),
                    RuleSeed(
                        rule_code="saksham_disability_percentage",
                        profile_field="extra_scheme_attributes.disability_percentage",
                        operator="gte",
                        expected_value=40,
                        description="[CANDIDATE] Disability percentage must be at least 40%.",
                        source_key="aicte_portal",
                        is_active=False,
                    ),
                    RuleSeed(
                        rule_code="saksham_education_level",
                        profile_field="education_level",
                        operator="eq",
                        expected_value="ug",
                        description="[CANDIDATE] Undergraduate technical degree course.",
                        source_key="aicte_portal",
                        is_active=False,
                    ),
                    RuleSeed(
                        rule_code="saksham_income_cap",
                        profile_field="annual_family_income",
                        operator="lte",
                        expected_value=800000,
                        description="[CANDIDATE] Annual family income cap INR 8,00,000.",
                        source_key="aicte_portal",
                        is_active=False,
                    ),
                    RuleSeed(
                        rule_code="saksham_aicte_institution",
                        profile_field="extra_scheme_attributes.institution_aicte_approved",
                        operator="boolean_is",
                        expected_value=True,
                        description="[CANDIDATE] Institution must be AICTE-approved.",
                        source_key="aicte_portal",
                        is_active=False,
                    ),
                    RuleSeed(
                        rule_code="saksham_technical_degree",
                        profile_field="extra_scheme_attributes.course_is_technical_degree",
                        operator="boolean_is",
                        expected_value=True,
                        description="[CANDIDATE] Technical degree program.",
                        source_key="aicte_portal",
                        is_active=False,
                    ),
                    RuleSeed(
                        rule_code="saksham_no_other_scholarship",
                        profile_field="extra_scheme_attributes.is_receiving_other_scholarship",
                        operator="boolean_is",
                        expected_value=False,
                        description="[CANDIDATE] Must not receive another government/AICTE scholarship.",
                        source_key="aicte_portal",
                        is_active=False,
                    ),
                ),
            ),
            RuleGroupSeed(
                group_code="entry_pathway_candidate",
                condition_type="any_of",
                is_mandatory=True,
                display_order=2,
                description="Inactive candidate entry pathway group pending official guidelines verification.",
                rules=(
                    RuleSeed(
                        rule_code="saksham_first_year_entry",
                        profile_field="current_year_of_study",
                        operator="eq",
                        expected_value=1,
                        description="[CANDIDATE] Admitted to 1st year degree course.",
                        source_key="aicte_portal",
                        is_active=False,
                    ),
                ),
            ),
        ),
        documents=(),  # Zero activated documents until official PDF verification (Condition #5 & #6).
    ),
)
