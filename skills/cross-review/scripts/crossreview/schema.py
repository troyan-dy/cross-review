"""Stdlib JSON Schema subset checker."""

from __future__ import annotations

from collections.abc import Mapping

SHOWN_ERRORS = 5


def is_type(candidate: object, name: str) -> bool:
    """Check whether candidate matches the JSON type name."""
    if name == "integer":
        return isinstance(candidate, int) and not isinstance(candidate, bool)
    if name == "number":
        return isinstance(candidate, (int, float)) and not isinstance(candidate, bool)
    return isinstance(candidate, _json_type(name))


def check_schema(candidate: object, schema: Mapping, where: str = "answer") -> list[str]:
    """Validate candidate against schema and return human-readable error strings."""
    kind = schema.get("type")
    kinds = [kind] if isinstance(kind, str) else kind or []
    if kinds and not any(is_type(candidate, name) for name in kinds):
        expected = " or ".join(kinds)
        return [f"{where}: expected {expected}"]
    return [
        *_scalar_errors(candidate, schema, where),
        *_object_errors(candidate, schema, where),
        *_array_errors(candidate, schema, where),
    ]


def summary(errors: list[str]) -> str:
    """Join the first few schema errors into a compact diagnostic message."""
    return "; ".join(errors[:SHOWN_ERRORS])


def _json_type(name: str) -> type | tuple[type, ...]:
    table = {
        "object": dict,
        "array": list,
        "string": str,
        "boolean": bool,
        "null": type(None),
    }
    return table[name]


def _scalar_errors(candidate: object, schema: Mapping, where: str) -> list[str]:
    errors: list[str] = []
    allowed = schema.get("enum")
    if allowed is not None and candidate not in allowed:
        choices = ", ".join(map(str, allowed))
        errors.append(f"{where}: {candidate!r} is not one of {choices}")
    if not is_type(candidate, "number"):
        return errors
    minimum = schema.get("minimum")
    maximum = schema.get("maximum")
    if minimum is not None and candidate < minimum:
        errors.append(f"{where}: {candidate} is below {minimum}")
    if maximum is not None and candidate > maximum:
        errors.append(f"{where}: {candidate} is above {maximum}")
    return errors


def _object_errors(candidate: object, schema: Mapping, where: str) -> list[str]:
    if not isinstance(candidate, dict):
        return []
    required = schema.get("required") or []
    errors = [f"{where}.{name}: missing" for name in required if name not in candidate]
    for key, member in candidate.items():
        member_schema = (schema.get("properties") or {}).get(key)
        if member_schema is not None:
            errors.extend(check_schema(member, member_schema, f"{where}.{key}"))
        elif schema.get("additionalProperties") is False:
            errors.append(f"{where}.{key}: unknown key")
    return errors


def _array_errors(candidate: object, schema: Mapping, where: str) -> list[str]:
    item_schema = schema.get("items")
    if not isinstance(candidate, list) or not isinstance(item_schema, Mapping):
        return []
    errors: list[str] = []
    for index, member in enumerate(candidate):
        errors.extend(check_schema(member, item_schema, f"{where}[{index}]"))
    return errors
