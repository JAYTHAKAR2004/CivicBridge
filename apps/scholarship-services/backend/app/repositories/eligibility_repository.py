"""Async SQLAlchemy repository for loading scholarship schemes and active eligibility rules."""

import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.scholarships import (
    EligibilityRule,
    EligibilityRuleGroup,
    ScholarshipScheme,
    ScholarshipSource,
)


@dataclass(frozen=True, slots=True)
class LoadedEligibilityRule:
    rule_code: str
    group_code: str
    profile_field: str
    operator: str
    expected_value: Any
    is_mandatory: bool
    description: str
    source_reference: str
    exception_notes: str | None = None
    last_verified_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class LoadedEligibilityGroup:
    group_code: str
    condition_type: str
    is_mandatory: bool
    display_order: int
    description: str | None = None
    rules: tuple[LoadedEligibilityRule, ...] = ()


@dataclass(frozen=True, slots=True)
class LoadedSchemeRules:
    scheme_id: uuid.UUID
    scheme_code: str
    verification_status: str
    last_verified_at: datetime
    groups: tuple[LoadedEligibilityGroup, ...] = ()


def _try_parse_uuid(value: str) -> uuid.UUID | None:
    try:
        return uuid.UUID(value)
    except (ValueError, AttributeError, TypeError):
        return None


class ScholarshipEligibilityRepository:
    """Read-only repository fetching scheme rule definitions from PostgreSQL."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_scheme_with_active_rules(self, identifier: str) -> LoadedSchemeRules | None:
        """Load a scholarship scheme by UUID or scheme_code with its active rules.

        Returns None when no matching scholarship scheme exists.
        """
        cleaned = identifier.strip()
        if not cleaned:
            return None

        parsed_uuid = _try_parse_uuid(cleaned)
        if parsed_uuid is not None:
            scheme_stmt = select(ScholarshipScheme).where(ScholarshipScheme.id == parsed_uuid)
        else:
            scheme_stmt = select(ScholarshipScheme).where(ScholarshipScheme.scheme_code == cleaned)

        scheme_result = await self._session.execute(scheme_stmt)
        scheme = scheme_result.scalar_one_or_none()
        if scheme is None:
            return None

        groups_stmt = (
            select(EligibilityRuleGroup)
            .where(EligibilityRuleGroup.scheme_id == scheme.id)
            .order_by(EligibilityRuleGroup.display_order.asc(), EligibilityRuleGroup.group_code.asc())
        )
        groups_result = await self._session.execute(groups_stmt)
        group_rows = list(groups_result.scalars().all())

        rules_stmt = (
            select(EligibilityRule, ScholarshipSource.official_url)
            .join(ScholarshipSource, EligibilityRule.source_id == ScholarshipSource.id)
            .where(
                EligibilityRule.scheme_id == scheme.id,
                EligibilityRule.is_active.is_(True),
            )
            .order_by(EligibilityRule.rule_code.asc(), EligibilityRule.rule_version.asc())
        )
        rules_result = await self._session.execute(rules_stmt)

        group_code_by_id = {group.id: group.group_code for group in group_rows}
        rules_by_group: dict[uuid.UUID, list[LoadedEligibilityRule]] = {
            group.id: [] for group in group_rows
        }

        for rule_row, source_url in rules_result.all():
            bucket = rules_by_group.get(rule_row.rule_group_id)
            if bucket is None:
                continue
            bucket.append(
                LoadedEligibilityRule(
                    rule_code=rule_row.rule_code,
                    group_code=group_code_by_id[rule_row.rule_group_id],
                    profile_field=rule_row.profile_field,
                    operator=rule_row.operator,
                    expected_value=rule_row.expected_value,
                    is_mandatory=rule_row.is_mandatory,
                    description=rule_row.description,
                    source_reference=source_url,
                    exception_notes=rule_row.exception_notes,
                    last_verified_at=rule_row.last_verified_at,
                )
            )

        loaded_groups = tuple(
            LoadedEligibilityGroup(
                group_code=group.group_code,
                condition_type=group.condition_type,
                is_mandatory=group.is_mandatory,
                display_order=group.display_order,
                description=group.description,
                rules=tuple(rules_by_group[group.id]),
            )
            for group in group_rows
        )

        return LoadedSchemeRules(
            scheme_id=scheme.id,
            scheme_code=scheme.scheme_code,
            verification_status=scheme.verification_status,
            last_verified_at=scheme.last_verified_at,
            groups=loaded_groups,
        )
