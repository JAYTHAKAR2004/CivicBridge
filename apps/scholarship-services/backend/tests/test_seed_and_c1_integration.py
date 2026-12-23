"""Seed dataset validation and PostgreSQL + Phase C1 integration tests (Phase C2).

Unit validation tests always execute.
PostgreSQL integration tests run when RUN_POSTGRES_INTEGRATION_TESTS=1 and
SCHOLARSHIPS_DATABASE_URL points to a migrated PostgreSQL database.
"""

import asyncio
import os
from datetime import date

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.db.seeds.official_sources import OFFICIAL_SOURCES, SEED_SCHEMES
from app.db.seeds.seed_scholarships import seed_official_scholarships
from app.models.scholarships import (
    EligibilityRule,
    EligibilityRuleGroup,
    ScholarshipDocument,
    ScholarshipScheme,
    ScholarshipSource,
)
from app.repositories.eligibility_repository import ScholarshipEligibilityRepository
from app.schemas.eligibility import StudentEligibilityProfile
from app.services.eligibility import parse_rule, parse_rule_group
from app.services.eligibility_service import EligibilityEvaluationService
from shared.common.enums import EligibilityStatus

RUN_PG_TESTS = os.getenv("RUN_POSTGRES_INTEGRATION_TESTS") == "1"


# ---------------------------------------------------------------------------
# Always-on seed dataset integrity tests (no database required)
# ---------------------------------------------------------------------------


def test_seed_inventory_matches_phase_c2_approval_conditions():
    codes = {s.scheme_code for s in SEED_SCHEMES}
    assert codes == {
        "GJ-MYSY-UG",
        "GJ-PMS-SC",
        "GJ-PMS-ST",
        "IN-PM-USP-CSSS",
        "IN-AICTE-PRAGATI-DEG",
        "IN-AICTE-SAKSHAM-DEG",
    }
    assert "GJ-PMS-SEBC" not in codes

    by_code = {s.scheme_code: s for s in SEED_SCHEMES}

    # Deadline policy: only PM-USP CSSS has a published deadline (2026-12-31).
    assert by_code["IN-PM-USP-CSSS"].deadline_status == "published"
    assert by_code["IN-PM-USP-CSSS"].application_deadline == date(2026, 12, 31)
    for code, scheme in by_code.items():
        if code != "IN-PM-USP-CSSS":
            assert scheme.application_deadline is None, f"{code} deadline must remain NULL"
            assert scheme.deadline_status == "needs_reverification"

    # Saksham remains an unactivated draft candidate.
    saksham = by_code["IN-AICTE-SAKSHAM-DEG"]
    assert saksham.verification_status == "draft"
    assert saksham.documents == ()
    saksham_rules = [r for g in saksham.rule_groups for r in g.rules]
    assert saksham_rules
    assert all(not r.is_active for r in saksham_rules)


def test_all_seed_rules_pass_c1_parser_and_preserve_percentile_distinction():
    source_urls = {src.key: src.official_url for src in OFFICIAL_SOURCES}
    for url in source_urls.values():
        assert url.startswith("https://")

    for scheme in SEED_SCHEMES:
        assert scheme.official_scheme_url.startswith("https://")
        if scheme.official_application_url is not None:
            assert scheme.official_application_url.startswith("https://")
        for group in scheme.rule_groups:
            parsed_rules = []
            for rule in group.rules:
                # Percentile requirements must never be encoded as academic_percentage.
                if "percentile" in rule.rule_code or "percentile" in rule.description.lower():
                    assert rule.profile_field == "extra_scheme_attributes.class12_percentile"
                parsed_rules.append(
                    parse_rule(
                        rule_code=rule.rule_code,
                        group_code=group.group_code,
                        profile_field=rule.profile_field,
                        operator=rule.operator,
                        expected_value=rule.expected_value,
                        is_mandatory=rule.is_mandatory,
                        description=rule.description,
                        source_reference=source_urls[rule.source_key],
                        exception_notes=rule.exception_notes,
                        last_verified_at=rule.last_verified_at,
                    )
                )
            parse_rule_group(
                group_code=group.group_code,
                condition_type=group.condition_type,
                is_mandatory=group.is_mandatory,
                display_order=group.display_order,
                description=group.description,
                rules=parsed_rules,
            )


# ---------------------------------------------------------------------------
# Live PostgreSQL integration tests (run against a migrated Postgres database)
# ---------------------------------------------------------------------------


@pytest.mark.skipif(not RUN_PG_TESTS, reason="Set RUN_POSTGRES_INTEGRATION_TESTS=1 to run against Postgres")
def test_postgres_seed_idempotency_provenance_and_c1_evaluation():
    db_url = os.environ["SCHOLARSHIPS_DATABASE_URL"]

    async def _run() -> None:
        engine = create_async_engine(db_url, pool_pre_ping=True, future=True)
        factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
        try:
            # 1. First seed run
            async with factory() as session, session.begin():
                first = await seed_official_scholarships(session)
            assert first.sources_inserted == 7
            assert first.schemes_inserted == 6
            assert first.groups_inserted == 8
            assert first.rules_inserted == 34
            assert first.documents_inserted == 32

            # 2. Second seed run must be strictly idempotent (0 inserts, no duplicates)
            async with factory() as session, session.begin():
                second = await seed_official_scholarships(session)
            assert second.sources_inserted == 0
            assert second.schemes_inserted == 0
            assert second.groups_inserted == 0
            assert second.rules_inserted == 0
            assert second.documents_inserted == 0

            async with factory() as session:
                assert await session.scalar(select(func.count()).select_from(ScholarshipSource)) == 7
                assert await session.scalar(select(func.count()).select_from(ScholarshipScheme)) == 6
                assert await session.scalar(select(func.count()).select_from(EligibilityRuleGroup)) == 8
                assert await session.scalar(select(func.count()).select_from(EligibilityRule)) == 34
                assert (
                    await session.scalar(
                        select(func.count())
                        .select_from(EligibilityRule)
                        .where(EligibilityRule.is_active.is_(True))
                    )
                    == 26
                )
                assert await session.scalar(select(func.count()).select_from(ScholarshipDocument)) == 32

                # Source provenance check: every rule joins to an HTTPS active source
                non_https = await session.scalar(
                    select(func.count())
                    .select_from(EligibilityRule)
                    .join(ScholarshipSource, EligibilityRule.source_id == ScholarshipSource.id)
                    .where(~ScholarshipSource.official_url.like("https://%"))
                )
                assert non_https == 0

                # Real C1 evaluations via repository + service
                service = EligibilityEvaluationService(ScholarshipEligibilityRepository(session))

                # GJ-MYSY-UG: percentile >= 80 distinct from percentage
                mysy_ok = await service.evaluate(
                    scholarship_id="GJ-MYSY-UG",
                    student_profile=StudentEligibilityProfile(
                        study_state="Gujarat",
                        education_level="ug",
                        annual_family_income=450000,
                        academic_percentage=76,
                        extra_scheme_attributes={"class12_percentile": 84.5},
                    ),
                )
                assert mysy_ok.eligibility_status is EligibilityStatus.POTENTIALLY_ELIGIBLE

                mysy_miss_pct = await service.evaluate(
                    scholarship_id="GJ-MYSY-UG",
                    student_profile=StudentEligibilityProfile(
                        study_state="Gujarat",
                        education_level="ug",
                        annual_family_income=450000,
                        academic_percentage=95,  # high % must NOT satisfy missing percentile!
                    ),
                )
                assert mysy_miss_pct.eligibility_status is EligibilityStatus.INSUFFICIENT_INFORMATION

                # GJ-PMS-SC & GJ-PMS-ST (income <= 250000)
                sc_ok = await service.evaluate(
                    scholarship_id="GJ-PMS-SC",
                    student_profile=StudentEligibilityProfile(
                        domicile_state="Gujarat",
                        reservation_category="sc",
                        education_level="pg",
                        annual_family_income=250000,
                    ),
                )
                assert sc_ok.eligibility_status is EligibilityStatus.POTENTIALLY_ELIGIBLE

                st_fail = await service.evaluate(
                    scholarship_id="GJ-PMS-ST",
                    student_profile=StudentEligibilityProfile(
                        domicile_state="Gujarat",
                        reservation_category="st",
                        education_level="ug",
                        annual_family_income=250001,
                    ),
                )
                assert st_fail.eligibility_status is EligibilityStatus.NOT_ELIGIBLE

                # IN-PM-USP-CSSS
                csss_ok = await service.evaluate(
                    scholarship_id="IN-PM-USP-CSSS",
                    student_profile=StudentEligibilityProfile(
                        education_level="ug",
                        annual_family_income=400000,
                        extra_scheme_attributes={
                            "class12_percentile": 88,
                            "study_mode": "regular",
                            "is_receiving_other_scholarship": False,
                            "gap_year_after_class12": False,
                        },
                    ),
                )
                assert csss_ok.eligibility_status is EligibilityStatus.POTENTIALLY_ELIGIBLE

                # IN-AICTE-PRAGATI-DEG (any_of entry pathway)
                pragati_lat = await service.evaluate(
                    scholarship_id="IN-AICTE-PRAGATI-DEG",
                    student_profile=StudentEligibilityProfile(
                        gender="female",
                        education_level="ug",
                        current_year_of_study=2,
                        annual_family_income=600000,
                        extra_scheme_attributes={
                            "institution_aicte_approved": True,
                            "course_is_technical_degree": True,
                            "is_receiving_other_scholarship": False,
                            "admission_type": "lateral_entry",
                        },
                    ),
                )
                assert pragati_lat.eligibility_status is EligibilityStatus.POTENTIALLY_ELIGIBLE

                pragati_yr3 = await service.evaluate(
                    scholarship_id="IN-AICTE-PRAGATI-DEG",
                    student_profile=StudentEligibilityProfile(
                        gender="female",
                        education_level="ug",
                        current_year_of_study=3,
                        annual_family_income=600000,
                        extra_scheme_attributes={
                            "institution_aicte_approved": True,
                            "course_is_technical_degree": True,
                            "is_receiving_other_scholarship": False,
                            "admission_type": "regular",
                        },
                    ),
                )
                assert pragati_yr3.eligibility_status is EligibilityStatus.NOT_ELIGIBLE

                # IN-AICTE-SAKSHAM-DEG (draft, all rules inactive -> fails closed)
                saksham = await service.evaluate(
                    scholarship_id="IN-AICTE-SAKSHAM-DEG",
                    student_profile=StudentEligibilityProfile(
                        has_disability=True,
                        education_level="ug",
                        current_year_of_study=1,
                        annual_family_income=300000,
                        extra_scheme_attributes={
                            "disability_percentage": 50,
                            "institution_aicte_approved": True,
                            "course_is_technical_degree": True,
                            "is_receiving_other_scholarship": False,
                        },
                    ),
                )
                assert saksham.eligibility_status is EligibilityStatus.INSUFFICIENT_INFORMATION
                assert saksham.satisfied_criteria == []
                assert saksham.unmet_criteria == []
        finally:
            await engine.dispose()

    asyncio.run(_run())
