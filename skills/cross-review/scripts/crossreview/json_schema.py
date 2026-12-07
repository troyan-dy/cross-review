"""Minimal JSON Schema builders used across panel and dialogue validation."""

from __future__ import annotations

from collections.abc import Mapping

TYPE = "type"


def typed(*names: str, nullable: bool = False, **keywords: object) -> dict:
    """Return a JSON Schema object for one or more primitive types."""
    kinds = [*names, "null"] if nullable else list(names)
    kind: object = kinds[0] if len(kinds) == 1 else kinds
    return {TYPE: kind, **keywords}


def string() -> dict:
    """Return a JSON Schema matching any string."""
    return typed("string")


def enum(*choices: str) -> dict:
    """Return a JSON Schema matching one of the given string choices."""
    return typed("string", enum=list(choices))


def array(element: Mapping) -> dict:
    """Return a JSON Schema matching a list of element."""
    return typed("array", items=element)


def closed(**properties: Mapping) -> dict:
    """Return a closed object schema requiring all listed properties."""
    return typed("object", additionalProperties=False, required=list(properties), properties=properties)
