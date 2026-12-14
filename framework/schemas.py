"""JSON Schemas describing what the API is allowed to return.

The success schemas and the 404/409 error schema set additionalProperties to
False, so a response that grows an unexpected field fails the check instead of
slipping through. The 422 schema only checks the parts the tests rely on.
"""
from __future__ import annotations

TIMESTAMP = {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$"}

CUSTOMER = {
    "type": "object",
    "required": ["id", "name", "email", "created_at"],
    "additionalProperties": False,
    "properties": {
        "id": {"type": "integer", "minimum": 1},
        "name": {"type": "string", "minLength": 1, "maxLength": 100},
        "email": {"type": "string", "pattern": r"^[^@\s]+@[^@\s]+\.[^@\s]+$"},
        "created_at": TIMESTAMP,
    },
}

PRODUCT = {
    "type": "object",
    "required": ["id", "name", "price", "stock"],
    "additionalProperties": False,
    "properties": {
        "id": {"type": "integer", "minimum": 1},
        "name": {"type": "string", "minLength": 1, "maxLength": 100},
        "price": {"type": "number", "exclusiveMinimum": 0},
        "stock": {"type": "integer", "minimum": 0},
    },
}

PRODUCT_PAGE = {
    "type": "object",
    "required": ["items", "total", "limit", "offset"],
    "additionalProperties": False,
    "properties": {
        "items": {"type": "array", "items": PRODUCT},
        "total": {"type": "integer", "minimum": 0},
        "limit": {"type": "integer", "minimum": 1},
        "offset": {"type": "integer", "minimum": 0},
    },
}

ORDER_ITEM = {
    "type": "object",
    "required": ["product_id", "quantity", "unit_price"],
    "additionalProperties": False,
    "properties": {
        "product_id": {"type": "integer", "minimum": 1},
        "quantity": {"type": "integer", "minimum": 1},
        "unit_price": {"type": "number", "exclusiveMinimum": 0},
    },
}

ORDER = {
    "type": "object",
    "required": ["id", "customer_id", "status", "total", "created_at", "items"],
    "additionalProperties": False,
    "properties": {
        "id": {"type": "integer", "minimum": 1},
        "customer_id": {"type": "integer", "minimum": 1},
        "status": {"enum": ["CREATED", "CANCELLED"]},
        "total": {"type": "number", "minimum": 0},
        "created_at": TIMESTAMP,
        "items": {"type": "array", "minItems": 1, "items": ORDER_ITEM},
    },
}

ERROR = {
    "type": "object",
    "required": ["detail"],
    "additionalProperties": False,
    "properties": {"detail": {"type": "string", "minLength": 1}},
}

VALIDATION_ERROR = {
    "type": "object",
    "required": ["detail"],
    "properties": {
        "detail": {
            "type": "array",
            "minItems": 1,
            "items": {
                "type": "object",
                "required": ["type", "loc", "msg"],
                "properties": {
                    "type": {"type": "string"},
                    "loc": {"type": "array", "minItems": 1},
                    "msg": {"type": "string"},
                },
            },
        }
    },
}
