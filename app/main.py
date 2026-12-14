"""Orders API: the system under test for this framework.

Customers place orders for products. Creating an order reserves stock,
cancelling it puts the stock back.
"""
from __future__ import annotations

import sqlite3
from contextlib import asynccontextmanager
from typing import Any, Dict

from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.db import init_db, read_conn, transaction
from app.schemas import (
    MAX_ID,
    CustomerCreate,
    CustomerOut,
    OrderCreate,
    OrderOut,
    ProductCreate,
    ProductOut,
    ProductPage,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(title="Orders API", version="1.0.0", lifespan=lifespan)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(_, exc: RequestValidationError) -> JSONResponse:
    # Only type, location and message are returned. The default handler also
    # echoes the rejected input, which cannot always be written as JSON
    # (for example NaN) and would turn a 422 into a 500.
    detail = [
        {"type": e["type"], "loc": list(e["loc"]), "msg": e["msg"]}
        for e in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": detail})


def _cents(value: float) -> int:
    return round(value * 100)


def _require_possible_id(value: int, what: str) -> None:
    """Ids start at 1 and cannot exceed SQLite's largest integer, so anything
    outside that range is simply a thing that does not exist."""
    if not 0 < value <= MAX_ID:
        raise HTTPException(status_code=404, detail=f"{what} not found")


def _product_out(row: sqlite3.Row) -> Dict[str, Any]:
    return {
        "id": row["id"],
        "name": row["name"],
        "price": row["price_cents"] / 100,
        "stock": row["stock"],
    }


def _order_out(conn: sqlite3.Connection, order_id: int) -> Dict[str, Any] | None:
    order = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    if order is None:
        return None
    items = conn.execute(
        "SELECT product_id, quantity, unit_price_cents FROM order_items "
        "WHERE order_id = ? ORDER BY product_id",
        (order_id,),
    ).fetchall()
    return {
        "id": order["id"],
        "customer_id": order["customer_id"],
        "status": order["status"],
        "total": order["total_cents"] / 100,
        "created_at": order["created_at"],
        "items": [
            {
                "product_id": i["product_id"],
                "quantity": i["quantity"],
                "unit_price": i["unit_price_cents"] / 100,
            }
            for i in items
        ],
    }


STATIC_DIR = Path(__file__).resolve().parent / "static"
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
def console() -> FileResponse:
    """The Orders Console web page."""
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/health")
def health() -> Dict[str, str]:
    return {"status": "ok"}


# ---------------------------------------------------------------- customers


@app.post("/customers", response_model=CustomerOut, status_code=201)
def create_customer(payload: CustomerCreate):
    try:
        with transaction() as conn:
            cur = conn.execute(
                "INSERT INTO customers (name, email) VALUES (?, ?)",
                (payload.name, payload.email),
            )
            row = conn.execute(
                "SELECT * FROM customers WHERE id = ?", (cur.lastrowid,)
            ).fetchone()
    except sqlite3.IntegrityError as exc:
        if "UNIQUE" in str(exc):
            raise HTTPException(status_code=409, detail="Email already registered")
        raise
    return dict(row)


@app.get("/customers/{customer_id}", response_model=CustomerOut)
def get_customer(customer_id: int):
    _require_possible_id(customer_id, "Customer")
    with read_conn() as conn:
        row = conn.execute(
            "SELECT * FROM customers WHERE id = ?", (customer_id,)
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    return dict(row)


# ----------------------------------------------------------------- products


@app.post("/products", response_model=ProductOut, status_code=201)
def create_product(payload: ProductCreate):
    with transaction() as conn:
        cur = conn.execute(
            "INSERT INTO products (name, price_cents, stock) VALUES (?, ?, ?)",
            (payload.name, _cents(payload.price), payload.stock),
        )
        row = conn.execute(
            "SELECT * FROM products WHERE id = ?", (cur.lastrowid,)
        ).fetchone()
    return _product_out(row)


@app.get("/products", response_model=ProductPage)
def list_products(
    limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0, le=MAX_ID)
):
    with read_conn() as conn:
        total = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        rows = conn.execute(
            "SELECT * FROM products ORDER BY id LIMIT ? OFFSET ?", (limit, offset)
        ).fetchall()
    return {
        "items": [_product_out(r) for r in rows],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@app.get("/products/{product_id}", response_model=ProductOut)
def get_product(product_id: int):
    _require_possible_id(product_id, "Product")
    with read_conn() as conn:
        row = conn.execute(
            "SELECT * FROM products WHERE id = ?", (product_id,)
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Product not found")
    return _product_out(row)


# ------------------------------------------------------------------- orders


@app.post("/orders", response_model=OrderOut, status_code=201)
def create_order(payload: OrderCreate):
    with transaction() as conn:
        customer = conn.execute(
            "SELECT id FROM customers WHERE id = ?", (payload.customer_id,)
        ).fetchone()
        if customer is None:
            raise HTTPException(status_code=404, detail="Customer not found")

        lines = []
        total_cents = 0
        for item in payload.items:
            product = conn.execute(
                "SELECT id, price_cents, stock FROM products WHERE id = ?",
                (item.product_id,),
            ).fetchone()
            if product is None:
                raise HTTPException(
                    status_code=404, detail=f"Product {item.product_id} not found"
                )
            if product["stock"] < item.quantity:
                raise HTTPException(
                    status_code=409,
                    detail=f"Insufficient stock for product {item.product_id}",
                )
            lines.append((item, product["price_cents"]))
            total_cents += product["price_cents"] * item.quantity

        cur = conn.execute(
            "INSERT INTO orders (customer_id, status, total_cents) "
            "VALUES (?, 'CREATED', ?)",
            (payload.customer_id, total_cents),
        )
        order_id = cur.lastrowid
        for item, unit_price_cents in lines:
            conn.execute(
                "INSERT INTO order_items "
                "(order_id, product_id, quantity, unit_price_cents) "
                "VALUES (?, ?, ?, ?)",
                (order_id, item.product_id, item.quantity, unit_price_cents),
            )
            conn.execute(
                "UPDATE products SET stock = stock - ? WHERE id = ?",
                (item.quantity, item.product_id),
            )
        order = _order_out(conn, order_id)
    return order


@app.get("/orders/{order_id}", response_model=OrderOut)
def get_order(order_id: int):
    _require_possible_id(order_id, "Order")
    with read_conn() as conn:
        order = _order_out(conn, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    return order


@app.post("/orders/{order_id}/cancel", response_model=OrderOut)
def cancel_order(order_id: int):
    _require_possible_id(order_id, "Order")
    with transaction() as conn:
        row = conn.execute(
            "SELECT id, status FROM orders WHERE id = ?", (order_id,)
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Order not found")
        if row["status"] != "CREATED":
            raise HTTPException(
                status_code=409, detail="Only CREATED orders can be cancelled"
            )
        conn.execute("UPDATE orders SET status = 'CANCELLED' WHERE id = ?", (order_id,))
        conn.execute(
            "UPDATE products SET stock = stock + "
            "(SELECT quantity FROM order_items "
            " WHERE order_items.order_id = ? AND order_items.product_id = products.id) "
            "WHERE id IN (SELECT product_id FROM order_items WHERE order_id = ?)",
            (order_id, order_id),
        )
        order = _order_out(conn, order_id)
    return order
