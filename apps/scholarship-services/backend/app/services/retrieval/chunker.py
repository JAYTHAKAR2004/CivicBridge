"""Deterministic Unicode-NFC chunker for curated official scholarship content.

Preserves scheme/document boundaries, meaningful section headings, and stable
public `chunk_key` identifiers so repeated ingestion is strictly idempotent.
"""

import hashlib
import json
import re
import unicodedata
import uuid
from dataclasses import dataclass
from typing import Any

_NON_SLUG_RE = re.compile(r"[^a-z0-9_-]+")
_MULTI_NEWLINE_RE = re.compile(r"\n{3,}")


@dataclass(frozen=True, slots=True)
class ChunkDraft:
    chunk_key: str
    scheme_id: uuid.UUID
    scheme_code: str
    source_id: uuid.UUID
    chunk_type: str
    language: str
    content: str
    content_sha256: str
    document_code: str | None = None
    section_heading: str | None = None
    chunk_index: int = 0


def normalize_text(text: str) -> str:
    """Apply Unicode NFC normalization and normalize line endings cleanly."""
    nfc = unicodedata.normalize("NFC", text)
    normalized = nfc.replace("\r\n", "\n").replace("\r", "\n")
    normalized = _MULTI_NEWLINE_RE.sub("\n\n", normalized)
    return normalized.strip()


def compute_content_sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _slug(value: str) -> str:
    cleaned = _NON_SLUG_RE.sub("-", value.strip().lower()).strip("-")
    return cleaned or "section"


def make_chunk_key(
    *,
    scheme_code: str,
    language: str,
    chunk_type: str,
    chunk_index: int,
    document_code: str | None = None,
) -> str:
    """Build a deterministic, non-UUID public identifier for a chunk."""
    parts = [_slug(scheme_code), _slug(language), _slug(chunk_type)]
    if document_code:
        parts.append(_slug(document_code))
    parts.append(str(chunk_index))
    return ":".join(parts)


def split_text_deterministically(
    text: str,
    *,
    chunk_size_chars: int = 900,
    chunk_overlap_chars: int = 120,
) -> list[str]:
    """Split normalized text on paragraph/sentence/word boundaries with overlap."""
    if chunk_size_chars <= 0:
        raise ValueError("chunk_size_chars must be positive.")
    if chunk_overlap_chars < 0 or chunk_overlap_chars >= chunk_size_chars:
        raise ValueError("chunk_overlap_chars must satisfy 0 <= overlap < chunk_size_chars.")

    cleaned = normalize_text(text)
    if not cleaned:
        return []
    if len(cleaned) <= chunk_size_chars:
        return [cleaned]

    chunks: list[str] = []
    start = 0
    length = len(cleaned)
    while start < length:
        end = min(start + chunk_size_chars, length)
        if end < length:
            # Prefer paragraph, newline, sentence, or space boundary in the back half.
            window_floor = start + (chunk_size_chars // 2)
            split_at = -1
            for separator in ("\n\n", "\n", ". ", "; ", " "):
                pos = cleaned.rfind(separator, window_floor, end)
                if pos != -1:
                    split_at = pos + (len(separator) if separator in (". ", "; ") else 0)
                    break
            if split_at > start:
                end = split_at

        piece = cleaned[start:end].strip()
        if piece:
            chunks.append(piece)

        if end >= length:
            break
        next_start = max(start + 1, end - chunk_overlap_chars)
        start = next_start
    return chunks


def _format_benefits_text(benefits: dict[str, Any]) -> str:
    lines: list[str] = []
    for key, value in benefits.items():
        label = key.replace("_", " ").strip().capitalize()
        if isinstance(value, dict):
            nested = "; ".join(
                f"{k.replace('_', ' ')}: {v}" for k, v in value.items()
            )
            lines.append(f"- {label}: {nested}")
        elif isinstance(value, list):
            lines.append(f"- {label}: {json.dumps(value, ensure_ascii=False)}")
        else:
            lines.append(f"- {label}: {value}")
    return "\n".join(lines)


def _format_deadline_line(deadline_status: str, application_deadline: Any) -> str:
    if deadline_status == "published" and application_deadline is not None:
        return f"Application deadline: {application_deadline} (published)."
    return f"Application deadline: Not currently verified/published (status: {deadline_status})."


def build_scheme_chunks(
    *,
    scheme_id: uuid.UUID,
    scheme_code: str,
    scheme_name: str,
    provider: str,
    coverage: str,
    categories: list[str],
    education_levels: list[str],
    summary: str,
    financial_benefits: dict[str, Any],
    official_scheme_url: str,
    official_application_url: str | None,
    deadline_status: str,
    application_deadline: Any,
    verification_status: str,
    primary_source_id: uuid.UUID,
    rule_groups: list[dict[str, Any]],
    documents: list[dict[str, Any]],
    language: str = "en",
    chunk_size_chars: int = 900,
    chunk_overlap_chars: int = 120,
) -> list[ChunkDraft]:
    """Generate deterministic provenance-linked chunks for a single non-draft scheme.

    Refuses to generate public retrieval chunks for `draft` schemes.
    """
    if verification_status == "draft":
        return []

    drafts: list[ChunkDraft] = []

    def _emit(
        *,
        chunk_type: str,
        source_id: uuid.UUID,
        heading: str,
        body: str,
        document_code: str | None = None,
    ) -> None:
        full_text = normalize_text(f"{scheme_name} ({scheme_code}) — {heading}\n{body}")
        parts = split_text_deterministically(
            full_text,
            chunk_size_chars=chunk_size_chars,
            chunk_overlap_chars=chunk_overlap_chars,
        )
        for idx, part in enumerate(parts):
            drafts.append(
                ChunkDraft(
                    chunk_key=make_chunk_key(
                        scheme_code=scheme_code,
                        language=language,
                        chunk_type=chunk_type,
                        chunk_index=idx,
                        document_code=document_code,
                    ),
                    scheme_id=scheme_id,
                    scheme_code=scheme_code,
                    source_id=source_id,
                    chunk_type=chunk_type,
                    language=language,
                    content=part,
                    content_sha256=compute_content_sha256(part),
                    document_code=document_code,
                    section_heading=heading,
                    chunk_index=idx,
                )
            )

    # 1. Overview chunk
    levels_str = ", ".join(level.upper() for level in education_levels)
    cats_str = ", ".join(cat.replace("_", " ") for cat in categories)
    app_url_line = official_application_url or official_scheme_url
    overview_body = "\n".join(
        [
            f"Provider: {provider}",
            f"Coverage: {coverage.replace('_', ' ')}",
            f"Categories: {cats_str}",
            f"Education levels: {levels_str}",
            f"Summary: {summary}",
            _format_deadline_line(deadline_status, application_deadline),
            f"Official scheme URL: {official_scheme_url}",
            f"Official application URL: {app_url_line}",
        ]
    )
    _emit(
        chunk_type="overview",
        source_id=primary_source_id,
        heading="Overview & Application Details",
        body=overview_body,
    )

    # 2. Benefits chunk
    if financial_benefits:
        _emit(
            chunk_type="benefits",
            source_id=primary_source_id,
            heading="Financial Benefits",
            body=_format_benefits_text(financial_benefits),
        )

    # 3. Eligibility chunks (grouped by rule group, active rules only).
    # Keep scheme primary_source_id on the chunk row instead of overwriting with
    # the last rule's source, and preserve each rule's official source URL inline.
    if rule_groups:
        elig_lines: list[str] = []
        for group in rule_groups:
            rules = group.get("rules", [])
            if not rules:
                continue
            combinator = group.get("condition_type", "all_of").upper().replace("_", " ")
            heading_note = group.get("description") or group.get("group_code", "group")
            elig_lines.append(f"[{combinator}] {heading_note}")
            for rule in rules:
                line = (
                    f"- {rule['description']} "
                    f"(field: {rule['profile_field']}, "
                    f"{rule['operator']} {rule['expected_value']})"
                )
                if rule.get("exception_notes"):
                    line += f" Exception note: {rule['exception_notes']}"
                if rule.get("source_reference"):
                    line += f" [Source: {rule['source_reference']}]"
                elig_lines.append(line)
        if elig_lines:
            _emit(
                chunk_type="eligibility",
                source_id=primary_source_id,
                heading="Eligibility Criteria",
                body="\n".join(elig_lines),
            )

    # 4. Document chunks (one per document_code to preserve document boundaries & filtering)
    for doc in documents:
        req_label = "Mandatory" if doc["is_mandatory"] else "Optional / Conditional"
        lines = [
            f"Document: {doc['document_name']} ({doc['document_code']})",
            f"Requirement: {req_label}",
        ]
        if doc.get("purpose"):
            lines.append(f"Purpose: {doc['purpose']}")
        if doc.get("condition_note"):
            lines.append(f"Condition: {doc['condition_note']}")
        if doc.get("official_instruction_ref"):
            lines.append(f"Official instructions: {doc['official_instruction_ref']}")
        _emit(
            chunk_type="documents",
            source_id=doc["source_id"],
            heading=f"Required Document: {doc['document_name']}",
            body="\n".join(lines),
            document_code=doc["document_code"],
        )

    return drafts
