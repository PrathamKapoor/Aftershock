"""Shared tool argument parsing for production and NVIDIA diagnostics.

Decodes a single tool call's raw ``arguments`` value into a categorical
diagnostic structure. Raw arguments, keys, reasoning and provider bodies are
never returned or printed.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, replace


class _Missing:
    __slots__ = ()


MISSING = _Missing()
"""Sentinel meaning the ``arguments`` key was absent from the tool call."""


@dataclass
class ParsedArguments:
    raw_type: str = "missing"
    missing: bool = True
    null: bool = False
    blank: bool = False
    decoded_ok: bool = False
    decoded_type: str | None = None
    field_count: int | None = None
    double_encoded: bool = False
    valid: bool = False
    category: str = "missing"
    value: dict | None = None


def _looks_like_json_document(text: str) -> bool:
    stripped = text.strip()
    return bool(stripped) and stripped[0] in "{[" and stripped[-1] in "}]"


def parse_tool_arguments(raw=MISSING) -> ParsedArguments:
    """Decode and classify a tool call's raw ``arguments`` value.

    ``valid`` is true only when the value decodes to a plain JSON object that
    is not double-encoded. Callers must still check the expected shape (empty
    object for read-only tools, ``{"objective"}`` for simulate).
    """
    result = ParsedArguments()
    if raw is MISSING:
        return result
    result = replace(result, missing=False)
    result.raw_type = type(raw).__name__
    if raw is None:
        return replace(result, null=True, category="null")
    if isinstance(raw, str):
        if not raw.strip():
            return replace(result, blank=True, category="blank")
        try:
            decoded = json.loads(raw)
        except ValueError:
            return replace(result, decoded_ok=False, category="decode_failed")
        result = replace(result, decoded_ok=True, decoded_type=type(decoded).__name__)
        if isinstance(decoded, str) and _looks_like_json_document(decoded):
            return replace(result, double_encoded=True, category="double_encoded")
        if not isinstance(decoded, dict):
            return replace(
                result, category="not_object", decoded_type=type(decoded).__name__
            )
        return replace(
            result,
            field_count=len(decoded),
            value=decoded,
            valid=True,
            category="",
        )
    if isinstance(raw, dict):
        return replace(
            result,
            decoded_ok=True,
            decoded_type="dict",
            field_count=len(raw),
            value=raw,
            valid=True,
            category="",
        )
    return replace(
        result,
        decoded_ok=True,
        decoded_type=type(raw).__name__,
        category="not_object",
    )


def validate_empty(parsed: ParsedArguments) -> bool:
    """True for zero-argument tools (lookup_schedule, inspect_commitments)."""
    return parsed.valid and parsed.field_count == 0


def validate_simulate(parsed: ParsedArguments, objectives: tuple[str, ...]) -> bool:
    """True for the simulate tool with a single allowed objective."""
    if not parsed.valid or parsed.value is None:
        return False
    return (
        set(parsed.value) == {"objective"}
        and parsed.value["objective"] in objectives
    )
