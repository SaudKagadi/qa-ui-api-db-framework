# Manual test cases: Orders Console

Run these by hand in a browser before automating anything. Start the app with
`python -m uvicorn app.main:app` (on Windows: `.venv\Scripts\python.exe -m uvicorn app.main:app`) and open http://127.0.0.1:8000/. Each case lists the
steps, the expected result, and the automated test that repeats it (if there is one).

Start from an empty database for the product cases (delete `data/orders.db` and
restart), because the table contents matter there.

| ID | Area | Steps | Expected | Automated by |
|----|------|-------|----------|--------------|
| MC-01 | Customer | Name `Asha Rao`, a new email, click Add customer | Green message `Customer #N created`; form is cleared | `test_create_customer_shows_new_id` |
| MC-02 | Customer | Add the same email again with another name | Red message `Error: Email already registered` | `test_duplicate_email_shows_error` |
| MC-03 | Customer | Leave the name empty, click Add customer | Red `Error:` message; no customer is created | `test_invalid_customer_is_rejected` |
| MC-04 | Customer | Email `not-an-email` | Red `Error:` message | `test_invalid_customer_is_rejected` |
| MC-05 | Product | Product name `<b>bold</b><img src=x onerror=alert(1)>` | The table shows that text literally; no alert box, no bold text, no broken image. (A customer name is never displayed on the page, so there is nothing to inject there.) | `test_html_in_product_name_is_shown_as_text` |
| MC-06 | Customer | Create one customer, then submit an invalid one | The old green message disappears and the red one shows | `test_success_message_is_cleared_when_next_submit_fails` |
| MC-07 | Product | Open the page with an empty database | `No products yet.`, table hidden, `Page 1 of 1`, both pager buttons disabled | `test_empty_state_before_any_product` (the pager buttons are checked by hand only) |
| MC-08 | Product | Add `Notebook`, price `19.99`, stock `12` | `Product #1 created`; one row: 1, Notebook, 19.99, 12 | `test_create_product_appears_in_table` |
| MC-09 | Product | Add a product with price `5` | The table shows `5.00` | `test_price_is_shown_with_two_decimals` |
| MC-10 | Product | Price `abc`, then price empty, then stock `1.5` | `Price must be a number such as 19.99` / `Stock must be a whole number` | `test_client_side_validation_messages` |
| MC-11 | Product | Price `0`, price `-1`, stock `-1` | Red `Error:` message from the server; nothing added | `test_server_rejected_product_shows_error_and_adds_nothing` |
| MC-12 | Product | Stock `0` | Allowed; the row shows stock 0 | `test_zero_stock_is_allowed` |
| MC-13 | Paging | Add 5 products | One page, `Page 1 of 1`, Next disabled | `test_five_products_fit_on_one_page` |
| MC-14 | Paging | Add a 6th product | The view jumps to `Page 2 of 2` with 1 row; Previous enabled, Next disabled | `test_adding_a_product_jumps_to_the_last_page` (page text and row only; the buttons are checked by hand and in `test_sixth_product_creates_second_page`) |
| MC-15 | Paging | With 7 products click Next, then Previous | Rows 6-7, then rows 1-5 again; the page text follows | `test_paging_forward_and_back_shows_the_right_products` |
| MC-16 | Order | Place an order of 3 for a 19.99 product with stock 10 | `Order #N placed. Total: 59.97`; order card shows CREATED and 59.97; table stock is 7 | `test_place_order_shows_id_and_total` (card only), `test_placing_an_order_reduces_stock_in_the_table` (stock) |
| MC-17 | Order | Order more than the stock | `Error: Insufficient stock for product N`; no card; stock unchanged | `test_insufficient_stock_is_reported_and_stock_unchanged` |
| MC-18 | Order | Unknown customer id, then unknown product id | `Error: Customer not found` / `Error: Product N not found` | `test_unknown_customer_is_reported`, `test_unknown_product_is_reported` |
| MC-19 | Order | Quantity `0`, then `-1`, then `1.5` | Rejected each time with a red message; no order | `test_quantity_below_one_is_rejected`, `test_order_form_client_side_validation` |
| MC-20 | Order | Order exactly the remaining stock | Works; stock shows 0 | `test_ordering_all_remaining_stock_works` |
| MC-21 | Lookup | Enter an existing order id, click Find order | Order card with the right id, status, total and lines | `test_find_order_shows_the_order` (id, status, total), `test_order_line_is_listed_in_the_card` (lines) |
| MC-22 | Lookup | Look up a missing id after showing a real order | `Error: Order not found` and the card disappears | `test_find_unknown_order_shows_error_and_hides_card` |
| MC-23 | Cancel | Cancel a fresh order | Status CANCELLED, `Order #N cancelled`, Cancel button disabled, table stock restored | `test_cancel_order_updates_card_and_disables_button`, `test_cancel_restores_stock_in_the_table` |
| MC-24 | Cancel | Look up an order that is already cancelled | Cancel button is disabled | `test_cancel_button_is_disabled_for_an_already_cancelled_order` |
| MC-25 | Resilience | Double-click Place order quickly | Exactly one order is created | `test_double_click_on_place_order_creates_one_order` (the removed guard is caught; see README) |
| MC-26 | Layout | Narrow the window below 520 px | Page stays readable; no sideways scrolling | **not automated** |
| MC-27 | Keyboard | Tab through a form and press Enter in a field | The form submits; focus order follows the visual order | **not automated** |
| MC-28 | Browsers | Repeat MC-01, MC-08, MC-16 in Firefox and Safari | Same results | **not automated; the suite runs in Chromium only** |

MC-26 to MC-28 are listed because a tester would run them and the suite does not.
