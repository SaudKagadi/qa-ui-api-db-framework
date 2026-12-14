# AGENTS.md

Project: UI + API + database test framework for a small Orders Console. Owner: Saud (final-year B.Sc. IT, Mumbai), building a portfolio for software testing / QA internships. He must be able to explain every file in an interview, so keep code plain and explain choices.

## Commands
- Install: `pip install -r requirements.txt` then `python -m playwright install chromium`
- All tests: `pytest` (about 30 s serial, about 20 s with `-n 4`)
- Smoke: `pytest -m smoke`; watch the browser: `pytest --headed --slowmo 500`
- Prove tests can fail: `python tools/inject_bugs.py` (about 15 min)
- Windows Command Prompt: call `.venv\Scripts\python.exe` directly, do not activate.

## Structure
- `app/` is the system under test (FastAPI + SQLite + `app/static` page). Changing it changes what tests must expect.
- `pages/console_page.py` is the only place with locators. Tests must not contain selectors.
- `tests/conftest.py`: `server` (shared per worker), `isolated` (new server and database per test), `console`, `api`, `db`.
- `framework/db_client.py` is read-only on purpose.

## Rules
- Never use fixed sleeps. Use `expect(...)` auto-waiting.
- Every test makes its own data with the builders (unique names and emails). No test may depend on another.
- Tests that depend on exact table contents must use `isolated`.
- New markers must be registered in `pytest.ini` (`--strict-markers` is on).
- After changing `app/`, add or adjust a bug entry in `tools/inject_bugs.py` and run it.
- Do not claim "all", "every" or "100%" in docs unless literally true. State known limits. Counts in README and docs must be recounted after adding tests (`pytest --collect-only -q`).
- No Selenium, Postman or Docker claims anywhere; none are used.
- Do not push to GitHub or change git remotes unless asked.
