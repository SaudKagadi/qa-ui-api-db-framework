"""Assertion helpers that explain themselves when they fail."""
from __future__ import annotations

from typing import Any, Dict, Set

import requests
from jsonschema import Draft202012Validator


def describe(response: requests.Response) -> str:
    return (
        f"{response.request.method} {response.url} -> "
        f"{response.status_code}: {response.text[:300]}"
    )


def assert_status(response: requests.Response, expected: int) -> None:
    assert response.status_code == expected, (
        f"expected HTTP {expected}, got {describe(response)}"
    )


def assert_json_content_type(response: requests.Response) -> None:
    content_type = response.headers.get("Content-Type", "")
    assert content_type.startswith("application/json"), (
        f"expected a JSON response, got Content-Type {content_type!r}"
    )


def assert_matches_schema(instance: Any, schema: Dict[str, Any]) -> None:
    errors = sorted(
        Draft202012Validator(schema).iter_errors(instance),
        key=lambda e: list(e.absolute_path),
    )
    assert not errors, "schema violations:\n" + "\n".join(
        f"  at {list(e.absolute_path)}: {e.message}" for e in errors
    )


def error_fields(response: requests.Response) -> Set[str]:
    """Names of the fields a 422 response complains about."""
    return {str(item["loc"][-1]) for item in response.json()["detail"]}
