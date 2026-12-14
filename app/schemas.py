"""Request and response models for the Orders API."""
from __future__ import annotations

from typing import Annotated, List

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
)

EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"

# Largest integer SQLite can store. A bigger id cannot exist in the database,
# and passing it to SQLite raises OverflowError, so it is rejected up front.
MAX_ID = 2**63 - 1

# Spaces are trimmed first, then the length limits apply to what is left.
Name = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]


class _Request(BaseModel):
    # strict: "5" is not accepted for an int field; extra: unknown fields are rejected
    model_config = ConfigDict(extra="forbid", strict=True)


class CustomerCreate(_Request):
    name: Name
    email: str = Field(max_length=254, pattern=EMAIL_PATTERN)

    @field_validator("email")
    @classmethod
    def _email(cls, value: str) -> str:
        return value.lower()


class ProductCreate(_Request):
    name: Name
    price: float = Field(gt=0, le=1_000_000, allow_inf_nan=False)
    stock: int = Field(ge=0, le=1_000_000)

    @field_validator("price")
    @classmethod
    def _price(cls, value: float) -> float:
        if round(value, 2) != value:
            raise ValueError("must have at most 2 decimal places")
        return value


class OrderItemCreate(_Request):
    product_id: int = Field(ge=1, le=MAX_ID)
    quantity: int = Field(ge=1, le=1000)


class OrderCreate(_Request):
    customer_id: int = Field(ge=1, le=MAX_ID)
    items: List[OrderItemCreate] = Field(min_length=1, max_length=50)

    @field_validator("items")
    @classmethod
    def _unique_products(cls, items: List[OrderItemCreate]) -> List[OrderItemCreate]:
        ids = [item.product_id for item in items]
        if len(ids) != len(set(ids)):
            raise ValueError("each product may appear only once per order")
        return items


class CustomerOut(BaseModel):
    id: int
    name: str
    email: str
    created_at: str


class ProductOut(BaseModel):
    id: int
    name: str
    price: float
    stock: int


class ProductPage(BaseModel):
    items: List[ProductOut]
    total: int
    limit: int
    offset: int


class OrderItemOut(BaseModel):
    product_id: int
    quantity: int
    unit_price: float


class OrderOut(BaseModel):
    id: int
    customer_id: int
    status: str
    total: float
    created_at: str
    items: List[OrderItemOut]
