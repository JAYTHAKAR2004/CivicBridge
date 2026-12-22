"""Scholarship Services SQLAlchemy ORM models.

Note: `scholarship_embeddings` is intentionally deferred because the embedding
model and vector dimension have not yet been finalized.
"""

from app.models.scholarships import (
    EligibilityRule,
    EligibilityRuleGroup,
    ScholarshipChunk,
    ScholarshipDocument,
    ScholarshipScheme,
    ScholarshipServiceAuditLog,
    ScholarshipSource,
)

__all__ = [
    "EligibilityRule",
    "EligibilityRuleGroup",
    "ScholarshipChunk",
    "ScholarshipDocument",
    "ScholarshipScheme",
    "ScholarshipServiceAuditLog",
    "ScholarshipSource",
]
