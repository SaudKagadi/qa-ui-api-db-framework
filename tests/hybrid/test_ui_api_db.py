"""One scenario crossing all three layers: what the person does in the browser
must match what the API returns and what is stored in the database.

Money check: the UI shows 2-decimals text, the API returns a float, and the
database stores whole cents. All three must agree.
"""
import pytest
from playwright.sync_api import expect

from framework.assertions import assert_status
from framework.builders import customer_payload, order_payload, unique_email

pytestmark = [pytest.mark.hybrid, pytest.mark.ui]


@pytest.mark.smoke
def test_customer_created_in_ui_is_in_api_and_db(console, api, db):
    email = unique_email("Mixed.Case")
    console.add_customer("Meera Shah", email)
    expect(console.customer_message).to_contain_text("created")
    customer_id = console.created_id(console.customer_message)

    api_body = api.get_customer(customer_id).json()
    assert api_body["name"] == "Meera Shah"
    row = db.one("SELECT name, email FROM customers WHERE id = ?", (customer_id,))
    assert row["name"] == "Meera Shah"
    assert row["email"] == api_body["email"]
    assert row["email"] == email.lower()


def test_product_created_in_ui_is_in_api_and_db_in_cents(console, api, db):
    console.add_product("Hybrid pen", "19.99", "12")
    expect(console.product_message).to_contain_text("created")
    product_id = console.created_id(console.product_message)

    body = api.get_product(product_id).json()
    assert (body["name"], body["price"], body["stock"]) == ("Hybrid pen", 19.99, 12)
    row = db.one("SELECT price_cents, stock FROM products WHERE id = ?", (product_id,))
    assert (row["price_cents"], row["stock"]) == (1999, 12)


@pytest.mark.smoke
def test_order_placed_in_ui_is_stored_correctly(console, api, db, customer, product_factory):
    product = product_factory(price=19.99, stock=10)
    console.place_order(customer["id"], product["id"], 3)
    expect(console.order_total).to_have_text("59.97")
    order_id = console.created_id(console.order_message)

    order = api.get_order(order_id).json()
    assert order["total"] == 59.97
    assert order["status"] == "CREATED"

    row = db.one("SELECT customer_id, status, total_cents FROM orders WHERE id = ?", (order_id,))
    assert row == {"customer_id": customer["id"], "status": "CREATED", "total_cents": 5997}
    items = db.all(
        "SELECT product_id, quantity, unit_price_cents FROM order_items WHERE order_id = ?",
        (order_id,),
    )
    assert items == [{"product_id": product["id"], "quantity": 3, "unit_price_cents": 1999}]
    assert db.scalar("SELECT stock FROM products WHERE id = ?", (product["id"],)) == 7


def test_ui_total_equals_api_total_equals_db_total_for_two_lines(console, api, db, customer, product_factory):
    """A two-line order is placed through the API; the UI must show the same figures."""
    a = product_factory(price=0.10, stock=50)
    b = product_factory(price=0.20, stock=50)
    response = api.create_order(order_payload(customer["id"], (a["id"], 3), (b["id"], 3)))
    assert_status(response, 201)
    order_id = response.json()["id"]

    console.find_order(order_id)
    expect(console.order_total).to_have_text("0.90")
    assert db.scalar("SELECT total_cents FROM orders WHERE id = ?", (order_id,)) == 90
    assert api.get_order(order_id).json()["total"] == 0.9
    assert len(console.read_order_lines()) == 2


def test_failed_order_in_ui_changes_nothing_in_db(console, db, customer, product_factory):
    product = product_factory(stock=1)
    orders_before = db.scalar("SELECT COUNT(*) FROM orders")
    console.place_order(customer["id"], product["id"], 5)
    expect(console.order_message).to_contain_text("Insufficient stock")
    assert db.scalar("SELECT COUNT(*) FROM orders") == orders_before
    assert db.scalar("SELECT stock FROM products WHERE id = ?", (product["id"],)) == 1


@pytest.mark.regression
def test_cancel_in_ui_restores_stock_in_db_and_status_in_api(console, api, db, customer, product_factory):
    product = product_factory(stock=10)
    console.place_order(customer["id"], product["id"], 4)
    order_id = console.created_id(console.order_message)
    assert db.scalar("SELECT stock FROM products WHERE id = ?", (product["id"],)) == 6

    console.cancel_order()
    console.wait_for_order_status("CANCELLED")

    assert api.get_order(order_id).json()["status"] == "CANCELLED"
    assert db.scalar("SELECT status FROM orders WHERE id = ?", (order_id,)) == "CANCELLED"
    assert db.scalar("SELECT stock FROM products WHERE id = ?", (product["id"],)) == 10


def test_product_created_through_api_shows_up_in_ui(isolated):
    (product,) = isolated.create_products(1, price=3.50, stock=8)
    console = isolated.open_console()
    expect(console.product_rows).to_have_count(1)
    row = console.read_product_rows()[0]
    assert (row.id, row.name, row.price, row.stock) == (product["id"], product["name"], "3.50", 8)


def test_order_cancelled_through_api_shows_as_cancelled_in_ui(console, api, customer, product_factory):
    product = product_factory(stock=5)
    order = api.create_order(order_payload(customer["id"], (product["id"], 1))).json()
    assert_status(api.cancel_order(order["id"]), 200)
    console.find_order(order["id"])
    expect(console.order_status).to_have_text("CANCELLED")


def test_ui_duplicate_of_api_customer_is_rejected_and_db_has_one_row(console, api, db):
    payload = customer_payload()
    assert_status(api.create_customer(payload), 201)
    console.add_customer("Someone Else", payload["email"])
    expect(console.customer_message).to_have_text("Error: Email already registered")
    assert db.scalar("SELECT COUNT(*) FROM customers WHERE email = ?", (payload["email"].lower(),)) == 1
