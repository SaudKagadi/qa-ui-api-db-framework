"""Page Object for the Orders Console.

Tests never contain selectors. They call the actions below and look at the
locators this class exposes. Locators use what a person sees (labels, button
names) or a data-testid, never CSS classes or page structure, so a visual
redesign does not break the tests. Waiting is done by Playwright's `expect`,
which retries until the condition holds; there are no fixed sleeps.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List

from playwright.sync_api import Locator, Page, expect


@dataclass(frozen=True)
class ProductRow:
    id: int
    name: str
    price: str
    stock: int


@dataclass(frozen=True)
class OrderLine:
    product_id: int
    quantity: int
    unit_price: str


def id_from_message(text: str) -> int:
    """'Customer #12 created' -> 12"""
    match = re.search(r"#(\d+)", text)
    assert match, f"no id found in message {text!r}"
    return int(match.group(1))


class ConsolePage:
    def __init__(self, page: Page, base_url: str) -> None:
        self.page = page
        self.base_url = base_url.rstrip("/")

    def created_id(self, message: Locator) -> int:
        """Wait until a message contains '#<id>' and return that id."""
        expect(message).to_have_text(re.compile(r"#\d+"))
        return id_from_message(message.inner_text())

    def open(self) -> "ConsolePage":
        self.page.goto(f"{self.base_url}/")
        # the page has finished its first load once the pager text is filled in
        expect(self.page_info).to_have_text(re.compile(r"^Page \d+ of \d+$"))
        return self

    # ---------------------------------------------------------- customers

    @property
    def customer_message(self) -> Locator:
        return self.page.get_by_test_id("customer-message")

    def fill_customer(self, name: str, email: str) -> None:
        self.page.get_by_label("Customer name", exact=True).fill(name)
        self.page.get_by_label("Customer email", exact=True).fill(email)

    def add_customer(self, name: str, email: str) -> None:
        self.fill_customer(name, email)
        self.page.get_by_role("button", name="Add customer").click()

    @property
    def customer_name_field(self) -> Locator:
        return self.page.get_by_label("Customer name", exact=True)

    @property
    def customer_email_field(self) -> Locator:
        return self.page.get_by_label("Customer email", exact=True)

    # ----------------------------------------------------------- products

    @property
    def product_message(self) -> Locator:
        return self.page.get_by_test_id("product-message")

    def fill_product(self, name: str, price: str, stock: str) -> None:
        self.page.get_by_label("Product name", exact=True).fill(name)
        self.page.get_by_label("Price", exact=True).fill(price)
        self.page.get_by_label("Stock", exact=True).fill(stock)

    def add_product(self, name: str, price: str, stock: str) -> None:
        self.fill_product(name, price, stock)
        self.page.get_by_role("button", name="Add product").click()

    @property
    def product_rows(self) -> Locator:
        return self.page.get_by_test_id("product-row")

    def product_row(self, product_id: int) -> Locator:
        return self.page.locator(f"[data-testid='product-row'][data-product-id='{product_id}']")

    def read_product_rows(self) -> List[ProductRow]:
        """The rows now on screen. Call after waiting for the page to settle."""
        rows = []
        for row in self.product_rows.all():
            cells = row.locator("td").all_inner_texts()
            rows.append(ProductRow(int(cells[0]), cells[1], cells[2], int(cells[3])))
        return rows

    @property
    def products_total(self) -> Locator:
        return self.page.get_by_test_id("products-total")

    @property
    def products_empty(self) -> Locator:
        return self.page.get_by_test_id("products-empty")

    @property
    def products_table(self) -> Locator:
        return self.page.get_by_test_id("products-table")

    @property
    def page_info(self) -> Locator:
        return self.page.get_by_test_id("page-info")

    @property
    def previous_button(self) -> Locator:
        return self.page.get_by_role("button", name="Previous page")

    @property
    def next_button(self) -> Locator:
        return self.page.get_by_role("button", name="Next page")

    def next_page(self) -> None:
        self.next_button.click()

    def previous_page(self) -> None:
        self.previous_button.click()

    # ------------------------------------------------------------- orders

    @property
    def order_message(self) -> Locator:
        return self.page.get_by_test_id("order-message")

    def fill_order(self, customer_id: str, product_id: str, quantity: str) -> None:
        self.page.get_by_label("Customer ID", exact=True).fill(customer_id)
        self.page.get_by_label("Product ID", exact=True).fill(product_id)
        self.page.get_by_label("Quantity", exact=True).fill(quantity)

    def place_order(self, customer_id, product_id, quantity) -> None:
        self.fill_order(str(customer_id), str(product_id), str(quantity))
        self.page.get_by_role("button", name="Place order").click()

    @property
    def place_order_button(self) -> Locator:
        return self.page.get_by_role("button", name="Place order")

    @property
    def lookup_message(self) -> Locator:
        return self.page.get_by_test_id("lookup-message")

    def find_order(self, order_id) -> None:
        self.page.get_by_label("Order ID", exact=True).fill(str(order_id))
        self.page.get_by_role("button", name="Find order").click()

    def cancel_order(self) -> None:
        self.cancel_button.click()

    @property
    def cancel_button(self) -> Locator:
        return self.page.get_by_role("button", name="Cancel order")

    @property
    def order_card(self) -> Locator:
        return self.page.get_by_test_id("order-card")

    @property
    def order_id(self) -> Locator:
        return self.page.get_by_test_id("order-id")

    @property
    def order_customer(self) -> Locator:
        return self.page.get_by_test_id("order-customer")

    @property
    def order_status(self) -> Locator:
        return self.page.get_by_test_id("order-status")

    @property
    def order_total(self) -> Locator:
        return self.page.get_by_test_id("order-total")

    def read_order_lines(self) -> List[OrderLine]:
        lines = []
        for row in self.page.get_by_test_id("order-item-row").all():
            cells = row.locator("td").all_inner_texts()
            lines.append(OrderLine(int(cells[0]), int(cells[1]), cells[2]))
        return lines

    # ---------------------------------------------------- markup checks

    def injected_image_count(self) -> int:
        """Images created from user input (the tests type <img src=x ...>)."""
        return self.page.locator("img[src='x']").count()

    def bold_text_in_table_count(self) -> int:
        return self.products_table.locator("b").count()

    def wait_for_order_status(self, status: str) -> None:
        expect(self.order_status).to_have_text(status)
