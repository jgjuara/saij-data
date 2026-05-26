"""Parsing tolerante para respuestas JSON directas o embebidas."""

from __future__ import annotations

import json
from typing import Any

from saij_data.errors import SaijParseError


def parse_response_payload(text: str) -> dict[str, Any]:
    """Parsea JSON directo o un objeto JSON embebido en HTML/script."""

    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        parsed = _find_embedded_json(text)
    if not isinstance(parsed, dict):
        raise SaijParseError("La respuesta SAIJ no contiene un objeto JSON.")
    return normalize_document_payload(parsed)


def normalize_document_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Normaliza respuestas view-document que traen data como JSON serializado."""

    data = payload.get("data")
    if isinstance(data, str):
        try:
            payload = {**payload, "data": json.loads(data)}
        except json.JSONDecodeError as exc:
            raise SaijParseError(f"No se pudo parsear data como JSON: {exc}") from exc
    return payload


def _find_embedded_json(text: str) -> dict[str, Any]:
    decoder = json.JSONDecoder()
    for index, char in enumerate(text):
        if char != "{":
            continue
        try:
            candidate, _ = decoder.raw_decode(text[index:])
        except json.JSONDecodeError:
            continue
        if isinstance(candidate, dict) and _looks_like_saij_payload(candidate):
            return candidate
    raise SaijParseError("No se encontro JSON SAIJ directo ni embebido en la respuesta.")


def _looks_like_saij_payload(value: dict[str, Any]) -> bool:
    if "searchResults" in value or "queryObjectData" in value:
        return True
    data = value.get("data")
    if isinstance(data, dict) and "document" in data:
        return True
    if isinstance(data, str) and "document" in data:
        return True
    return False
