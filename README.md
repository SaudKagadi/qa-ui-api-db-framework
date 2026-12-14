# QA UI + API + Database Test Framework

[![tests](https://github.com/SaudKagadi/qa-ui-api-db-framework/actions/workflows/tests.yml/badge.svg)](https://github.com/SaudKagadi/qa-ui-api-db-framework/actions/workflows/tests.yml)

An automated test framework in Python that drives a web page in a real browser,
then checks that the API and the SQL database agree with what the page showed.

The system under test is a small **Orders Console** that I built for this
project: a web page (HTML and JavaScript), a REST API (FastAPI) and a SQLite
database. I built it so I could test all three layers and the places where they
can disagree, for example a price that is shown as `19.99`, returned as `19.99`
and stored as `1999` cents.

**64 tests · Python · pytest · Playwright (Chromium) · Page Object Model · SQL (SQLite) · GitHub Actions**

## What it checks

| Set | Tests | What it does |
|---|---|---|
| UI (`tests/ui`) | 48 | Customer, product, order and lookup forms; messages and validation; the product table and paging; cancelling; markup in user input |
| UI + API + DB (`tests/hybrid`) | 9 | Do something in the browser, then check the API response and read the database rows. Also the reverse: create data through the API and check the page shows it |
| API + DB (`tests/api`) | 7 | Short guard set for what the page depends on: the page and its files are served, order maths in cents, status codes |

By label: 8 smoke, 5 regression, 27 negative, 7 boundary. 57 carry `ui` (the 9 hybrid
tests carry it too), 9 `hybrid`, 7 `api`, 2 `db`. A test can have more than one label and
the labels describe a test's main purpose; many UI and hybrid tests also read the
database without carrying `db`.

Things worth looking at:

- **Page Object Model.** `pages/console_page.py` holds every locator. Tests read
  like `console.place_order(customer_id, product_id, 3)`. Locators use visible
  labels, button names and `data-testid`, never CSS classes.
- **No fixed sleeps.** Playwright's `expect(...)` retries until a condition is true.
  Two tests that hold a request back with `page.route` use a bounded wait of at most
  5 seconds to see that the page's request has reached the handler.
- **The three layers are compared.** `test_order_placed_in_ui_is_stored_correctly`
  places an order in the browser and checks the order card, the API response and the
  `orders`, `order_items` and `products` rows.
- **Isolation.** Tests create their own data (unique emails on the shared server; a few use fixed values, only on their private database). Tests
  that depend on exactly what is in the table (paging, stock in the table) get a
  brand-new server and database through the `isolated` fixture.
- **Failures leave evidence.** A failed test saves a screenshot and a Playwright
  trace in `reports/artifacts/`.
- **The tests were tested.** `tools/inject_bugs.py` breaks the page and the API on
  purpose in 33 ways and checks that the suite fails when it should (see below).

## Project layout

```
app/                  the Orders Console being tested (app/static = page, main.py = API)
pages/                Page Object for the console
framework/            api_client, db_client (read-only), server starter, data builders
tests/ui/             browser tests
tests/hybrid/         UI + API + database scenarios
tests/api/            short API + database set
tools/inject_bugs.py  proves the tests can fail
docs/                 test plan, manual test cases, bug report template
.github/workflows/    CI
```

## Run it

Python 3.11 or newer.

```bash
git clone https://github.com/SaudKagadi/qa-ui-api-db-framework.git
cd qa-ui-api-db-framework
python -m venv .venv
source .venv/bin/activate          # Windows: see below
pip install -r requirements.txt
python -m playwright install chromium     # one time: downloads the browser
pytest
```

The suite starts its own copy of the app on a free port with a fresh database and
shuts it down afterwards. Nothing else needs to be running.

On Windows (Command Prompt) you do not need to activate the environment; call
the Python inside it directly:

```bat
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m playwright install chromium
.venv\Scripts\python.exe -m pytest
```

Useful variations:

```bash
pytest -m smoke                         # quick check of the main paths
pytest tests/hybrid                     # the three-layer scenarios
pytest -n 4                             # parallel (each worker starts its own app and database)
pytest --headed --slowmo 500            # watch the browser work (good for demos)
pytest --html=reports/report.html --self-contained-html
pytest --tracing on                     # keep a trace of every test, not only failures
python -m playwright show-trace reports/artifacts/<test-folder>/trace.zip
python tools/inject_bugs.py             # confirm the tests catch bugs (about 15 minutes)
```

On Windows without activating the environment, put `.venv\Scripts\python.exe -m` in front of
each of these (for example `.venv\Scripts\python.exe -m pytest -m smoke`,
`.venv\Scripts\python.exe tools\inject_bugs.py`).

To explore the page yourself: `python -m uvicorn app.main:app` and open
http://127.0.0.1:8000/. `docs/MANUAL_TEST_CASES.md` has 28 manual cases to try first.

## Do the tests catch bugs?

`python tools/inject_bugs.py` copies the project, breaks one thing, runs the suite
(`-x`, 4 workers) and records whether a test failed and which one. 22 bugs are in
the page's JavaScript, 10 in the API and 1 is a cosmetic change.

Output on this repository (shortened):

```
CAUGHT    money is shown without two decimals (5 instead of 5.00)
CAUGHT    the table shows 4 rows per page instead of 5
CAUGHT    server text is inserted as HTML (cross-site scripting)
CAUGHT    an old message stays on screen while the next request runs
CAUGHT    the product table is not refreshed after a cancel, so stock looks wrong
CAUGHT    double-submit guard removed from the form handler (a double click sends the form twice)
CAUGHT    API: order total ignores quantity
CAUGHT    API: an order can be cancelled twice
...       (30 caught in total)
SURVIVED  after adding a product the page jumps one page too far
SURVIVED  messages are inserted as HTML
SURVIVED  page title changed

33 bugs injected, 30 expected to be caught, 3 expected to survive, 0 unexpected result(s).
```

The three survivors are explained, not hidden:

- **Page jumps one page too far:** the loader clamps the page number back to the
  last page, so nobody can see the difference. The bug cannot be observed.
- **Messages inserted as HTML:** every message holds only numbers and fixed text, never
  what the user typed, so there is nothing to inject. The same change in the table
  cells *is* caught, by `test_html_in_product_name_is_shown_as_text`.
- **Page title changed:** no test checks the browser tab title. That is a gap I chose
  to leave; it would be a one-line test.

The first run of this tool found real gaps in my tests: a duplicate email was not
checked for status 409, quantity 0 was not checked for a clean 422, a product name
containing markup was not tested, and nothing checked that an old message is
cleared while the next request is running. I added a test for each and ran it again.

The double-click test catches the removed guard. I ran that one mutant 12 times
and it was caught 12 times. That is a result on this machine; the real browser can
vary.


## Known limits

- **Chromium only.** The workflow and the suite install and run Chromium. Firefox and
  WebKit were not run.
- **The GitHub Actions workflow has not been run on GitHub.** The same commands were
  run locally; the first push will show whether CI needs any change.
- **No visual testing, no accessibility audit, no load testing.** Narrow-screen layout
  and keyboard use are listed as manual cases (MC-26, MC-27) and are not automated.
- **The app is a test target.** It has no login and was not built for production.
- **Verified on Linux and Windows.** Tested locally on Windows with Python 3.13 (all 64 tests passing both serially and with `-n 4`).
- Not tested: the messages for an unreachable server or a failed product load.
- The API is tested in depth in a separate project (`qa-api-db-framework`, 208 tests).
  This project only keeps 7 API tests, the ones the page depends on.
