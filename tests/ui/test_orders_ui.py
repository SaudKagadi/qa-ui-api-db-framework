"""Order form, order lookup and cancel."""
import re

import pytest
from playwright.sync_api import expect

from framework.assertions import assert_status
from framework.builders import order_payload

pytestmark = pytest.mark.ui


def _api_order(api, customer, product, quantity):
    response = api.create_order(order_payload(customer["id"], (product["id"], quantity)))
    assert_status(response, 201)
    return response.json()


@pytest.mark.smoke
def test_place_order_shows_id_and_total(console, customer, product_factory):
    product = product_factory(price=19.99, stock=10)
    console.place_order(customer["id"], product["id"], 3)
    expect(console.order_message).to_have_text(re.compile(r"^Order #\d+ placed\. Total: 59\.97$"))
    expect(console.order_card).to_be_visible()
    expect(console.order_status).to_have_text("CREATED")
    expect(console.order_total).to_have_text("59.97")
    expect(console.order_customer).to_have_text(str(customer["id"]))


def test_placing_an_order_reduces_stock_in_the_table(isolated):
    (product,) = isolated.create_products(1, price=4.00, stock=10)
    customer = isolated.api.create_customer({"name": "Buyer", "email": "buyer@example.com"}).json()
    console = isolated.open_console()
    console.place_order(customer["id"], product["id"], 4)
    expect(console.order_message).to_contain_text("placed")
    expect(console.product_row(product["id"]).locator("td").nth(3)).to_have_text("6")


def test_order_line_is_listed_in_the_card(console, customer, product_factory):
    product = product_factory(price=2.50, stock=10)
    console.place_order(customer["id"], product["id"], 2)
    expect(console.order_card).to_be_visible()
    lines = console.read_order_lines()
    assert [(l.product_id, l.quantity, l.unit_price) for l in lines] == [(product["id"], 2, "2.50")]


@pytest.mark.negative
def test_insufficient_stock_is_reported_and_stock_unchanged(console, db, customer, product_factory):
    product = product_factory(stock=2)
    console.place_order(customer["id"], product["id"], 3)
    expect(console.order_message).to_have_text(f"Error: Insufficient stock for product {product['id']}")
    expect(console.order_card).to_be_hidden()
    assert db.scalar("SELECT stock FROM products WHERE id = ?", (product["id"],)) == 2


@pytest.mark.negative
def test_unknown_customer_is_reported(console, product_factory):
    product = product_factory()
    console.place_order(999999999, product["id"], 1)
    expect(console.order_message).to_have_text("Error: Customer not found")


@pytest.mark.negative
def test_unknown_product_is_reported(console, customer):
    console.place_order(customer["id"], 999999999, 1)
    expect(console.order_message).to_have_text("Error: Product 999999999 not found")


@pytest.mark.negative
@pytest.mark.parametrize(
    "customer_id,product_id,quantity,expected",
    [
        pytest.param("abc", "1", "1", "Customer ID must be a whole number", id="customer-not-number"),
        pytest.param("1", "", "1", "Product ID must be a whole number", id="product-empty"),
        pytest.param("1", "1", "1.5", "Quantity must be a whole number", id="quantity-decimal"),
    ],
)
def test_order_form_client_side_validation(console, customer_id, product_id, quantity, expected):
    console.fill_order(customer_id, product_id, quantity)
    console.place_order_button.click()
    expect(console.order_message).to_have_text(f"Error: {expected}")


@pytest.mark.negative
@pytest.mark.boundary
@pytest.mark.parametrize("quantity", ["0", "-1"])
def test_quantity_below_one_is_rejected(console, customer, product_factory, quantity):
    product = product_factory()
    console.place_order(customer["id"], product["id"], quantity)
    expect(console.order_message).to_have_attribute("data-state", "error")
    expect(console.order_card).to_be_hidden()
    # a clean rejection, not a server crash
    expect(console.order_message).not_to_contain_text("Unexpected response")


@pytest.mark.boundary
def test_ordering_all_remaining_stock_works(console, db, customer, product_factory):
    product = product_factory(stock=3)
    console.place_order(customer["id"], product["id"], 3)
    expect(console.order_message).to_contain_text("placed")
    assert db.scalar("SELECT stock FROM products WHERE id = ?", (product["id"],)) == 0


@pytest.mark.smoke
def test_find_order_shows_the_order(console, api, customer, product_factory):
    product = product_factory(price=7.00, stock=5)
    order = _api_order(api, customer, product, 2)
    console.find_order(order["id"])
    expect(console.order_card).to_be_visible()
    expect(console.order_id).to_have_text(f"#{order['id']}")
    expect(console.order_status).to_have_text("CREATED")
    expect(console.order_total).to_have_text("14.00")


@pytest.mark.negative
def test_find_unknown_order_shows_error_and_hides_card(console, api, customer, product_factory):
    order = _api_order(api, customer, product_factory(), 1)
    console.find_order(order["id"])
    expect(console.order_card).to_be_visible()
    console.find_order(999999999)
    expect(console.lookup_message).to_have_text("Error: Order not found")
    expect(console.order_card).to_be_hidden()


@pytest.mark.negative
def test_find_order_with_non_numeric_id(console):
    console.find_order("abc")
    expect(console.lookup_message).to_have_text("Error: Order ID must be a whole number")


@pytest.mark.regression
def test_cancel_order_updates_card_and_disables_button(console, customer, product_factory):
    product = product_factory(stock=10)
    console.place_order(customer["id"], product["id"], 3)
    expect(console.order_status).to_have_text("CREATED")
    order_id = console.created_id(console.order_message)
    expect(console.cancel_button).to_be_enabled()
    console.cancel_order()
    console.wait_for_order_status("CANCELLED")
    expect(console.lookup_message).to_have_text(f"Order #{order_id} cancelled")
    expect(console.cancel_button).to_be_disabled()


def test_cancel_button_is_disabled_for_an_already_cancelled_order(console, api, customer, product_factory):
    order = _api_order(api, customer, product_factory(), 1)
    assert_status(api.cancel_order(order["id"]), 200)
    console.find_order(order["id"])
    expect(console.order_status).to_have_text("CANCELLED")
    expect(console.cancel_button).to_be_disabled()


def test_cancel_restores_stock_in_the_table(isolated):
    (product,) = isolated.create_products(1, stock=10)
    customer = isolated.api.create_customer({"name": "Buyer", "email": "b2@example.com"}).json()
    console = isolated.open_console()
    console.place_order(customer["id"], product["id"], 4)
    expect(console.product_row(product["id"]).locator("td").nth(3)).to_have_text("6")
    console.cancel_order()
    expect(console.product_row(product["id"]).locator("td").nth(3)).to_have_text("10")


@pytest.mark.regression
def test_double_click_on_place_order_creates_one_order(console, db, customer, product_factory):
    product = product_factory(stock=10)
    console.fill_order(str(customer["id"]), str(product["id"]), "1")
    console.place_order_button.dblclick()
    expect(console.order_message).to_contain_text("placed")
    expect(console.order_message).to_have_attribute("data-state", "success")
    assert db.scalar("SELECT COUNT(*) FROM orders WHERE customer_id = ?", (customer["id"],)) == 1
    assert db.scalar("SELECT stock FROM products WHERE id = ?", (product["id"],)) == 9


@pytest.mark.regression
def test_cancel_answered_after_a_failed_lookup_does_not_break_the_page(console, page, customer, product_factory):
    """Cancel is sent, then the person runs a lookup that fails (hiding the order),
    and only then does the server answer Cancel with an error."""
    product = product_factory(stock=5)
    console.place_order(customer["id"], product["id"], 1)
    expect(console.order_card).to_be_visible()
    order_id = console.created_id(console.order_message)

    page_errors = []
    page.on("pageerror", lambda error: page_errors.append(str(error)))
    held = []
    page.route(f"**/orders/{order_id}/cancel", lambda route: held.append(route))

    console.cancel_order()
    for _ in range(100):  # bounded wait (max 5 s) until the cancel request is being held
        if held:
            break
        page.wait_for_timeout(50)
    assert held, "the page never sent the cancel request"

    console.find_order(999999999)
    expect(console.lookup_message).to_have_text("Error: Order not found")
    expect(console.order_card).to_be_hidden()

    held[0].fulfill(status=409, content_type="application/json",
                    body='{"detail": "Only CREATED orders can be cancelled"}')
    expect(console.lookup_message).to_have_text("Error: Only CREATED orders can be cancelled")
    assert page_errors == []
