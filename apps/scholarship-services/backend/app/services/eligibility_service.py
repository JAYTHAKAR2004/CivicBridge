"""Application service orchestrating deterministic eligibility evaluation."""

import logging

from app.core.exceptions import AppError
from app.repositories.eligibility_repository import ScholarshipEligibilityRepository
from app.schemas.eligibility import (
    CriterionOutcomeSchema,
    EligibilityEvaluateResponse,
    StudentEligibilityProfile,
)
from app.services.eligibility.evaluator import evaluate_scheme
from app.services.eligibility.models import CriterionResult, RuleValidationError
from app.services.eligibility.parser import parse_rule, parse_rule_group

logger = logging.getLogger(__name__)


def _to_criterion_schema(item: CriterionResult) -> CriterionOutcomeSchema:
    return CriterionOutcomeSchema(
        rule_code=item.rule_code,
        group_code=item.group_code,
        profile_field=item.profile_field,
        operator=item.operator,
        outcome=item.outcome,
        is_mandatory=item.is_mandatory,
        description=item.description,
        reason=item.reason,
        source_reference=item.source_reference,
        expected_value=item.expected_value,
        provided_value_present=item.provided_value_present,
        exception_notes=item.exception_notes,
        last_verified_at=item.last_verified_at,
    )


class EligibilityEvaluationService:
    """Coordinates repository reads, rule validation, and deterministic evaluation."""

    def __init__(self, repository: ScholarshipEligibilityRepository) -> None:
        self._repository = repository

    async def evaluate(
        self,
        *,
        scholarship_id: str,
        student_profile: StudentEligibilityProfile,
    ) -> EligibilityEvaluateResponse:
        loaded = await self._repository.get_scheme_with_active_rules(scholarship_id)
        if loaded is None:
            raise AppError(
                code="SCHOLARSHIP_NOT_FOUND",
                message="Scholarship not found.",
                status_code=404,
                retryable=False,
            )

        try:
            parsed_groups = [
                parse_rule_group(
                    group_code=group.group_code,
                    condition_type=group.condition_type,
                    is_mandatory=group.is_mandatory,
                    display_order=group.display_order,
                    description=group.description,
                    rules=[
                        parse_rule(
                            rule_code=rule.rule_code,
                            group_code=rule.group_code,
                            profile_field=rule.profile_field,
                            operator=rule.operator,
                            expected_value=rule.expected_value,
                            is_mandatory=rule.is_mandatory,
                            description=rule.description,
                            source_reference=rule.source_reference,
                            exception_notes=rule.exception_notes,
                            last_verified_at=rule.last_verified_at,
                        )
                        for rule in group.rules
                    ],
                )
                for group in loaded.groups
            ]
        except RuleValidationError as exc:
            logger.error(
                "Invalid stored eligibility rule configuration",
                extra={
                    "extra_data": {
                        "scholarship_id": loaded.scheme_code,
                        "error_type": type(exc).__name__,
                    }
                },
            )
            raise AppError(
                code="RULE_CONFIGURATION_ERROR",
                message="Scholarship eligibility rules are currently unavailable.",
                status_code=500,
                retryable=False,
            ) from None

        profile_dict = student_profile.model_dump(mode="python")
        result = evaluate_scheme(
            scholarship_id=loaded.scheme_code,
            groups=parsed_groups,
            profile=profile_dict,
        )

        # Log non-PII evaluation metadata only; never log student profile values.
        logger.info(
            "Eligibility evaluation completed",
            extra={
                "extra_data": {
                    "scholarship_id": result.scholarship_id,
                    "eligibility_status": result.eligibility_status.value,
                    "satisfied_count": len(result.satisfied_criteria),
                    "unmet_count": len(result.unmet_criteria),
                    "missing_count": len(result.missing_information),
                    "warning_count": len(result.warnings),
                }
            },
        )

        return EligibilityEvaluateResponse(
            scholarship_id=result.scholarship_id,
            eligibility_status=result.eligibility_status,
            status_label=result.status_label,
            evaluated_at=result.evaluated_at,
            satisfied_criteria=[_to_criterion_schema(c) for c in result.satisfied_criteria],
            unmet_criteria=[_to_criterion_schema(c) for c in result.unmet_criteria],
            missing_information=[_to_criterion_schema(c) for c in result.missing_information],
            warnings=list(result.warnings),
            explanation=result.explanation,
            profile_fields_used=list(result.profile_fields_used),
            disclaimer=result.disclaimer,
        )
