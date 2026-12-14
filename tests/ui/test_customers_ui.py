"""Customer form on the Orders Console."""
import re

import pytest
from playwright.sync_api import expect

from framework.builders import unique_email, unique_suffix

pytestmark = pytest.mark.ui


@pytest.mark.smoke
def test_create_customer_shows_new_id(console):
    console.add_customer("Asha Rao", unique_email())
    expect(console.customer_message).to_have_text(re.compile(r"^Customer #\d+ created$"))
    expect(console.customer_message).to_have_attribute("data-state", "success")


def test_duplicate_email_shows_error(console):
    email = unique_email()
    console.add_customer("First Person", email)
    expect(console.customer_message).to_contain_text("created")
    console.add_customer("Second Person", email)
    expect(console.customer_message).to_have_text("Error: Email already registered")
    expect(console.customer_message).to_have_attribute("data-state", "error")


@pytest.mark.negative
@pytest.mark.parametrize(
    "name,email",
    [
        pytest.param("", unique_email(), id="empty-name"),
        pytest.param("   ", unique_email(), id="blank-name"),
        pytest.param("Valid Name", "", id="empty-email"),
        pytest.param("Valid Name", "not-an-email", id="email-without-at"),
    ],
)
def test_invalid_customer_is_rejected(console, name, email):
    console.add_customer(name, email)
    expect(console.customer_message).to_have_attribute("data-state", "error")
    expect(console.customer_message).to_contain_text("Error:")


def test_success_message_is_cleared_when_next_submit_fails(console):
    console.add_customer("Valid Name", unique_email())
    expect(console.customer_message).to_have_attribute("data-state", "success")
    console.add_customer("", unique_email())
    expect(console.customer_message).to_have_attribute("data-state", "error")
    expect(console.customer_message).not_to_contain_text("created")


def test_customer_ids_increase(console):
    console.add_customer("One", unique_email())
    expect(console.customer_message).to_contain_text("created")
    first = console.created_id(console.customer_message)
    console.add_customer("Two", unique_email())
    expect(console.customer_message).not_to_have_text(f"Customer #{first} created")
    second = console.created_id(console.customer_message)
    assert second > first


def test_old_message_is_cleared_while_the_next_request_is_running(console, page):
    """Hold the server's answer back and check what the person sees meanwhile."""
    console.add_customer("First", unique_email())
    expect(console.customer_message).to_have_attribute("data-state", "success")

    held = []
    page.route("**/customers", lambda route: held.append(route))  # the request waits here until released
    console.add_customer("Second", unique_email())
    for _ in range(100):  # bounded wait (max 5 s) until the page's request is being held
        if held:
            break
        page.wait_for_timeout(50)
    assert held, "the page never sent the request"

    expect(console.customer_message).to_have_text("")  # the old success message is gone

    held[0].continue_()  # let the request through (the page is discarded after the test)
    expect(console.customer_message).to_contain_text("created")
