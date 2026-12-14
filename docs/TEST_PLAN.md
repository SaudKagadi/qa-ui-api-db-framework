# Test plan: Orders Console (UI + API + database)

## 1. What is being tested

A small order-management system, written for this project so every layer can be
inspected:

* **Web page** (`app/static/`): the Orders Console. Four forms (add customer,
  add product, place order, find order), a paged product table and an order card.
* **API** (`app/main.py`): FastAPI, JSON over HTTP.
* **Database**: SQLite. Prices are stored as whole cents.

The application is a test target. It is not a product, and nothing here claims
production readiness.

## 2. Scope

In scope: the four forms, their success and error messages (not the network-failure messages),  product paging, order placement and
cancellation (including stock changes), and whether what the page shows agrees
with the API response and the database rows.

Out of scope (not tested here):

* The API in depth (208 API and database tests are in the companion project `qa-api-db-framework`)
* Browsers other than Chromium
* Performance, load, accessibility audits, security testing beyond one markup-injection check
* Mobile devices (the layout has a narrow-screen rule but no test opens a narrow window)

## 3. Approach

| Layer | How | Where |
|-------|-----|-------|
| UI | Playwright drives Chromium through a Page Object | `tests/ui/`, `pages/` |
| UI + API + DB | One scenario: act in the browser, then check the API response and read the database | `tests/hybrid/` |
| API + DB | Short set that guards what the page depends on | `tests/api/` |

Design rules:

* Tests contain no selectors; the Page Object holds them. Locators use visible
  labels, button names or `data-testid`, never CSS classes.
* No fixed sleeps. Playwright's `expect` retries until the condition is true or 5 s pass.
* Tests create their own data (unique emails on the shared server; a few tests use fixed values, only on their private `isolated` database), so tests are
  independent and can run in any order or in parallel.
* Tests that depend on the exact table contents (paging, stock shown in the table)
  get a brand-new server and database (`isolated` fixture). The rest share one
  server per pytest worker.
* The database is opened read-only by the tests, so a test can never "fix" the
  state it is checking.
* On failure Playwright saves a screenshot and a trace in `reports/artifacts/`.

## 4. Risks and how they are covered

| Risk | Covered by |
|------|-----------|
| Page shows a different number than the database holds (cents, rounding) | `test_order_placed_in_ui_is_stored_correctly`, `test_ui_total_equals_api_total_equals_db_total_for_two_lines` |
| Stock wrong after order or cancel | order and cancel tests in UI, hybrid and API sets |
| Paging off by one | paging tests with 5, 6 and 7 products |
| Stale or misleading messages | `test_success_message_is_cleared_when_next_submit_fails` |
| Markup injection from user input | `test_html_in_product_name_is_shown_as_text` (the only place user text is shown) |
| Double submit creates two orders | `test_double_click_on_place_order_creates_one_order` |
| Tests that cannot fail | `tools/inject_bugs.py` |

## 5. Entry and exit

* Entry: dependencies installed, Chromium installed (`python -m playwright install chromium`).
* Exit for this project: all tests pass serially and in parallel (`-n 4`), and `tools/inject_bugs.py` reports no unexpected result.

## 6. Known limits

* Chromium only. Firefox and WebKit were not run.
* The CI workflow has not been run on GitHub. The same commands were run locally.
* No visual-regression testing.
* Not tested: the messages shown when the server cannot be reached or the product list cannot load.
* Labels (`smoke`, `negative`, ...) classify a test by its main purpose; they are not exhaustive.
