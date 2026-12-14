"""A small API and database check set. The full API suite lives in the
companion project (qa-api-db-framework); this one only guards what the web
page depends on."""
import pytest

from framework.assertions import assert_status
from framework.builders import customer_payload, order_payload, product_payload

pytestmark = pytest.mark.api


@pytest.mark.smoke
def test_health(api):
    assert_status(api.health(), 200)


@pytest.mark.smoke
def test_console_page_and_script_are_served(api):
    page = api.request("GET", "/")
    assert_status(page, 200)
    assert "text/html" in page.headers["content-type"]
    assert "Orders Console" in page.text
    assert_status(api.request("GET", "/static/app.js"), 200)
    assert_status(api.request("GET", "/static/style.css"), 200)


@pytest.mark.db
def test_order_math_in_cents(api, db):
    customer = api.create_customer(customer_payload()).json()
    product = api.create_product(product_payload(price=19.99, stock=10)).json()
    order = api.create_order(order_payload(customer["id"], (product["id"], 3)))
    assert_status(order, 201)
    assert order.json()["total"] == 59.97
    assert db.scalar("SELECT total_cents FROM orders WHERE id = ?", (order.json()["id"],)) == 5997


@pytest.mark.db
@pytest.mark.negative
def test_second_cancel_is_rejected_and_stock_restored_once(api, db):
    customer = api.create_customer(customer_payload()).json()
    product = api.create_product(product_payload(stock=10)).json()
    order = api.create_order(order_payload(customer["id"], (product["id"], 4))).json()
    assert_status(api.cancel_order(order["id"]), 200)
    assert_status(api.cancel_order(order["id"]), 409)
    assert db.scalar("SELECT stock FROM products WHERE id = ?", (product["id"],)) == 10


@pytest.mark.negative
def test_insufficient_stock_is_409(api):
    customer = api.create_customer(customer_payload()).json()
    product = api.create_product(product_payload(stock=1)).json()
    assert_status(api.create_order(order_payload(customer["id"], (product["id"], 2))), 409)


@pytest.mark.negative
def test_duplicate_email_is_409(api):
    payload = customer_payload()
    assert_status(api.create_customer(payload), 201)
    assert_status(api.create_customer(payload), 409)


@pytest.mark.negative
@pytest.mark.boundary
def test_quantity_zero_is_a_422_not_a_server_error(api):
    customer = api.create_customer(customer_payload()).json()
    product = api.create_product(product_payload()).json()
    assert_status(api.create_order(order_payload(customer["id"], (product["id"], 0))), 422)
