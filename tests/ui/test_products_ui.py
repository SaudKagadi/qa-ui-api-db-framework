"""Product form, product table and paging.

Tests that depend on exactly what is in the table use the `isolated` fixture
(a new server and database for that one test).
"""
import re

import pytest
from playwright.sync_api import expect

pytestmark = pytest.mark.ui


@pytest.mark.smoke
def test_create_product_appears_in_table(isolated):
    console = isolated.open_console()
    console.add_product("Notebook", "19.99", "12")
    expect(console.product_message).to_have_text("Product #1 created")
    expect(console.product_rows).to_have_count(1)
    row = console.read_product_rows()[0]
    assert (row.id, row.name, row.price, row.stock) == (1, "Notebook", "19.99", 12)
    expect(console.products_total).to_have_text("1 product")


def test_empty_state_before_any_product(isolated):
    console = isolated.open_console()
    expect(console.products_empty).to_be_visible()
    expect(console.products_table).to_be_hidden()
    expect(console.page_info).to_have_text("Page 1 of 1")


def test_empty_state_goes_away_after_first_product(isolated):
    console = isolated.open_console()
    console.add_product("Pen", "2.50", "3")
    expect(console.product_rows).to_have_count(1)
    expect(console.products_empty).to_be_hidden()
    expect(console.products_table).to_be_visible()


@pytest.mark.regression
def test_price_is_shown_with_two_decimals(isolated):
    console = isolated.open_console()
    console.add_product("Whole price", "5", "1")
    expect(console.product_rows).to_have_count(1)
    assert console.read_product_rows()[0].price == "5.00"


@pytest.mark.negative
@pytest.mark.parametrize(
    "name,price,stock,expected",
    [
        pytest.param("Item", "abc", "5", "Price must be a number such as 19.99", id="price-not-number"),
        pytest.param("Item", "", "5", "Price must be a number such as 19.99", id="price-empty"),
        pytest.param("Item", "5", "x", "Stock must be a whole number", id="stock-not-number"),
        pytest.param("Item", "5", "1.5", "Stock must be a whole number", id="stock-decimal"),
    ],
)
def test_client_side_validation_messages(isolated, name, price, stock, expected):
    console = isolated.open_console()
    console.add_product(name, price, stock)
    expect(console.product_message).to_have_text(f"Error: {expected}")
    expect(console.products_empty).to_be_visible()  # nothing was created


@pytest.mark.negative
@pytest.mark.parametrize(
    "name,price,stock",
    [
        pytest.param("Item", "0", "5", id="price-zero"),
        pytest.param("Item", "-1", "5", id="price-negative"),
        pytest.param("Item", "5", "-1", id="stock-negative"),
        pytest.param("", "5", "5", id="name-empty"),
    ],
)
def test_server_rejected_product_shows_error_and_adds_nothing(isolated, name, price, stock):
    console = isolated.open_console()
    console.add_product(name, price, stock)
    expect(console.product_message).to_have_attribute("data-state", "error")
    expect(console.product_message).to_contain_text("Error:")
    assert isolated.db.scalar("SELECT COUNT(*) FROM products") == 0


@pytest.mark.boundary
def test_zero_stock_is_allowed(isolated):
    console = isolated.open_console()
    console.add_product("Out of stock", "1.00", "0")
    expect(console.product_message).to_contain_text("created")
    expect(console.product_rows).to_have_count(1)
    assert console.read_product_rows()[0].stock == 0


@pytest.mark.boundary
def test_five_products_fit_on_one_page(isolated):
    isolated.create_products(5)
    console = isolated.open_console()
    expect(console.product_rows).to_have_count(5)
    expect(console.page_info).to_have_text("Page 1 of 1")
    expect(console.next_button).to_be_disabled()
    expect(console.previous_button).to_be_disabled()


@pytest.mark.boundary
def test_sixth_product_creates_second_page(isolated):
    isolated.create_products(6)
    console = isolated.open_console()
    expect(console.page_info).to_have_text("Page 1 of 2")
    expect(console.product_rows).to_have_count(5)
    expect(console.previous_button).to_be_disabled()
    console.next_page()
    expect(console.page_info).to_have_text("Page 2 of 2")
    expect(console.product_rows).to_have_count(1)
    expect(console.next_button).to_be_disabled()
    expect(console.previous_button).to_be_enabled()


def test_paging_forward_and_back_shows_the_right_products(isolated):
    made = isolated.create_products(7)
    ids = [p["id"] for p in made]
    console = isolated.open_console()
    first_page = [r.id for r in console.read_product_rows()]
    assert first_page == ids[:5]
    console.next_page()
    expect(console.page_info).to_have_text("Page 2 of 2")
    expect(console.product_rows).to_have_count(2)
    assert [r.id for r in console.read_product_rows()] == ids[5:]
    console.previous_page()
    expect(console.page_info).to_have_text("Page 1 of 2")
    expect(console.product_rows).to_have_count(5)
    assert [r.id for r in console.read_product_rows()] == ids[:5]


def test_adding_a_product_jumps_to_the_last_page(isolated):
    isolated.create_products(5)
    console = isolated.open_console()
    console.add_product("Newest", "3.00", "4")
    expect(console.page_info).to_have_text("Page 2 of 2")
    expect(console.product_rows).to_have_count(1)
    assert console.read_product_rows()[0].name == "Newest"


def test_total_counts_all_products_not_just_this_page(isolated):
    isolated.create_products(7)
    console = isolated.open_console()
    expect(console.products_total).to_have_text("7 products")


@pytest.mark.negative
def test_html_in_product_name_is_shown_as_text(isolated):
    """The product name is written into the table; markup must stay plain text."""
    page = isolated.page
    dialogs = []
    page.on("dialog", lambda d: (dialogs.append(d.message), d.dismiss()))
    console = isolated.open_console()
    name = "<b>bold</b><img src=x onerror=alert(1)>"
    console.add_product(name, "1.00", "1")
    expect(console.product_rows).to_have_count(1)
    assert console.read_product_rows()[0].name == name
    assert console.injected_image_count() == 0
    assert console.bold_text_in_table_count() == 0
    assert dialogs == []
