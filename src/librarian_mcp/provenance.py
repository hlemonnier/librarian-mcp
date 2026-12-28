"""Document comparisons shared by the local and HTTP tools."""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Annotated, Any


def _load_text(path: str) -> str | None:
    """Safely load text from a file path."""
    p = Path(path)
    if not p.exists():
        return None
    try:
        return p.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def _extract_sections(text: str) -> list[str]:
    """Extract markdown section headers from text."""
    return [line.strip() for line in text.splitlines() if line.strip().startswith("#")]


def _terms(value: str | Sequence[str | int | float] | None) -> list[str]:
    """Accept an SDK-decoded array, JSON array string, or comma-separated text."""
    if value is None:
        return []
    if isinstance(value, str):
        if value.lstrip().startswith("["):
            try:
                items = json.loads(value)
            except json.JSONDecodeError:
                items = value.split(",")
        else:
            items = value.split(",")
    else:
        items = value
    return [term for item in items if (term := str(item).strip())]


def _figure_pattern(value: str) -> str:
    """Keep signs and internal separators attached to digits, allowing final punctuation."""
    left = r"(?<![\d+−-])(?<!\d[.,])" if value[0].isdigit() else ""
    right = r"(?!\d|[.,]\d)" if value[-1].isdigit() else ""
    return left + re.escape(value) + right


def _find_missing_phrases(
    canonical: str, candidate: str, phrases: list[str], *, figures: bool = False
) -> tuple[list[str], list[str]]:
    """Only score phrases found in the original document."""
    missing: list[str] = []
    preserved: list[str] = []
    for phrase in phrases:
        pattern = re.compile(_figure_pattern(phrase) if figures else re.escape(phrase), re.IGNORECASE)
        if pattern.search(canonical):
            if pattern.search(candidate):
                preserved.append(phrase)
            else:
                missing.append(phrase)
    return missing, preserved


def _count_paragraphs(text: str) -> int:
    """Count non-empty paragraphs (separated by blank lines)."""
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    return len(paragraphs)


def _verdict_from_score(score: int) -> str:
    if score == 0:
        return "clean"
    if score < 5:
        return "minor"
    if score < 15:
        return "significant"
    return "severe"


def prose_provenance(
    canonical_path: Annotated[str, "Path to the canonical (original/golden) version of the document"],
    candidate_path: Annotated[str, "Path to the candidate (new/revised) version to check against canonical"],
    doc_type: Annotated[str, "Document type: letter | scaffold | proposal | tribute | generic"] = "generic",
    keystones: Annotated[str | list[str] | None, "Phrases to preserve, as an array or JSON array string"] = None,
    canonical_numbers: Annotated[
        str | list[str | int | float] | None, "Figures to check. Use strings for formatting such as 2,267 or 5%."
    ] = None,
) -> dict[str, Any]:
    """Deterministic drift detection between two versions of any document.

    Checks for:
    - Keystone phrases (voice anchors) silently dropped from the candidate
    - Canonical numbers/values changed or removed
    - Section structure changes (headers added/removed)
    - Paragraph count delta (significant expansion or contraction)

    Returns a structured drift report with a severity verdict (clean/minor/significant/severe).
    """
    canonical_text = _load_text(canonical_path)
    if canonical_text is None:
        return {"error": f"Cannot read canonical file: {canonical_path}"}

    candidate_text = _load_text(candidate_path)
    if candidate_text is None:
        return {"error": f"Cannot read candidate file: {candidate_path}"}

    ks_missing, ks_preserved = _find_missing_phrases(canonical_text, candidate_text, _terms(keystones))
    cn_missing, cn_preserved = _find_missing_phrases(
        canonical_text, candidate_text, _terms(canonical_numbers), figures=True
    )
    drift_score = len(ks_missing) * 3 + len(cn_missing) * 2

    canon_sections = _extract_sections(canonical_text)
    cand_sections = _extract_sections(candidate_text)
    sections_added = [s for s in cand_sections if s not in canon_sections]
    sections_removed = [s for s in canon_sections if s not in cand_sections]
    drift_score += len(sections_removed) * 2 + len(sections_added)

    canon_paras = _count_paragraphs(canonical_text)
    cand_paras = _count_paragraphs(candidate_text)
    para_delta = cand_paras - canon_paras
    if abs(para_delta) > 5:
        drift_score += abs(para_delta) // 3

    len_ratio = len(candidate_text) / max(len(canonical_text), 1)
    if len_ratio < 0.5 or len_ratio > 2.0:
        drift_score += 5

    return {
        "canonical_path": canonical_path,
        "candidate_path": candidate_path,
        "doc_type": doc_type,
        "drift_score": drift_score,
        "verdict": _verdict_from_score(drift_score),
        "keystones_missing": ks_missing,
        "keystones_preserved": ks_preserved,
        "canonical_numbers_missing": cn_missing,
        "canonical_numbers_preserved": cn_preserved,
        "sections_added": sections_added,
        "sections_removed": sections_removed,
        "paragraph_count_canonical": canon_paras,
        "paragraph_count_candidate": cand_paras,
        "paragraph_delta": para_delta,
        "length_ratio": round(len_ratio, 3),
        "version": "v0.2.0",
    }
