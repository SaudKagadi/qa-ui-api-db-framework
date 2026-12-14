"""Test data builders. Every generated email and name is unique, so tests never
collide with each other and never need to clean up."""
from __future__ import annotations

import uuid
from typing import Any, Dict, Tuple


def unique_suffix() -> str:
    return uuid.uuid4().hex[:12]


def unique_email(prefix: str = "qa") -> str:
    return f"{prefix}.{unique_suffix()}@example.com"


def customer_payload(**overrides: Any) -> Dict[str, Any]:
    payload: Dict[str, Any] = {
        "name": f"Customer {unique_suffix()}",
        "email": unique_email(),
    }
    payload.update(overrides)
    return payload


def product_payload(**overrides: Any) -> Dict[str, Any]:
    payload: Dict[str, Any] = {
        "name": f"Product {unique_suffix()}",
        "price": 10.00,
        "stock": 10,
    }
    payload.update(overrides)
    return payload


def order_payload(customer_id: Any, *lines: Tuple[Any, Any]) -> Dict[str, Any]:
    """order_payload(customer_id, (product_id, quantity), ...)"""
    return {
        "customer_id": customer_id,
        "items": [{"product_id": pid, "quantity": qty} for pid, qty in lines],
    }


def without(payload: Dict[str, Any], key: str) -> Dict[str, Any]:
    return {k: v for k, v in payload.items() if k != key}
