"""Check that the test suite can actually fail.

For each entry below, the script copies the project to a temporary folder,
breaks one thing in the page's JavaScript or the API's code, runs the test suite, and reports whether
at least one test failed ("CAUGHT") or all tests still passed ("SURVIVED").
For a caught bug it prints the first test that failed, so you can see that the
right test noticed.

A survivor is either a gap in the tests or a change nobody can observe from
outside. The entries marked "expected to survive" are the second kind, and the
reason is part of the description.

Usage:  python tools/inject_bugs.py
Exit code: 0 when every result matches what is expected, otherwise 1.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parents[1]

# (file, original text, broken text, description, expected to be caught?)
BUGS = [
    # ---- web page (JavaScript) ----
    ("app/static/app.js", "return Number(value).toFixed(2);", "return String(Number(value));",
     "money is shown without two decimals (5 instead of 5.00)", True),
    ("app/static/app.js", "const PAGE_SIZE = 5;", "const PAGE_SIZE = 4;",
     "the table shows 4 rows per page instead of 5", True),
    ("app/static/app.js", "state.page = Math.ceil((state.total + 1) / PAGE_SIZE) - 1;",
     "state.page = Math.ceil((state.total + 1) / PAGE_SIZE);",
     "after adding a product the page jumps one page too far "
     "(expected to survive: the loader clamps the page back to the last one, so nobody can see the difference)", False),
    ("app/static/app.js", "$(\"next-page\").disabled = state.page >= pages - 1;",
     "$(\"next-page\").disabled = false;",
     "the Next button is never disabled", True),
    ("app/static/app.js", "$(\"previous-page\").disabled = state.page === 0;",
     "$(\"previous-page\").disabled = false;",
     "the Previous button is never disabled", True),
    ("app/static/app.js", "const pages = Math.max(1, Math.ceil(total / PAGE_SIZE));",
     "const pages = Math.max(1, Math.floor(total / PAGE_SIZE));",
     "page count rounds down, so the last partial page is unreachable", True),
    ("app/static/app.js", "$(\"products-empty\").hidden = total !== 0;",
     "$(\"products-empty\").hidden = true;",
     "the 'No products yet' message never appears", True),
    ("app/static/app.js", "cell.textContent = text;", "cell.innerHTML = text;",
     "server text is inserted as HTML (cross-site scripting)", True),
    ("app/static/app.js", "element.textContent = text;", "element.innerHTML = text;",
     "messages are inserted as HTML "
     "(expected to survive: messages contain only numbers and fixed text, never what the user typed)", False),
    ("app/static/app.js", "setMessage(id, `Error: ${text}`, \"error\");",
     "setMessage(id, `Error: ${text}`, \"success\");",
     "error messages are marked as success", True),
    ("app/static/app.js", "setMessage(id, `Error: ${text}`, \"error\");",
     "setMessage(id, text, \"error\");",
     "error messages lose their 'Error:' prefix", True),
    ("app/static/app.js", "    clearMessage(messageId);\n    try {", "    try {",
     "an old message stays on screen while the next request runs", True),
    ("app/static/app.js", "$(\"cancel-order\").disabled = order.status !== \"CREATED\";",
     "$(\"cancel-order\").disabled = false;",
     "the Cancel button stays enabled for a cancelled order", True),
    ("app/static/app.js", "cancelled`);\n    await loadProducts();", "cancelled`);",
     "the product table is not refreshed after a cancel, so stock looks wrong", True),
    ("app/static/app.js", "button.disabled = !state.order || state.order.status", "button.disabled = state.order.status",
     "a failed cancel crashes the page script if another lookup hid the order meanwhile", True),
    ("app/static/app.js", "    showOrder(result.body);\n    await loadProducts();",
     "    showOrder(result.body);",
     "the product table is not refreshed after an order, so stock looks wrong", True),
    ("app/static/app.js", "  } else {\n    hideOrder();\n    showError(\"lookup-message\", describeError(result));",
     "  } else {\n    showError(\"lookup-message\", describeError(result));",
     "a failed lookup leaves the previous order on screen", True),
    ("app/static/app.js", "if (!/^-?\\d+$/.test(text)) {", "if (false) {",
     "whole-number check removed (1.5 is accepted as a quantity)", True),
    ("app/static/app.js", "payload = {\n      name: $(\"product-name\").value,\n      price: parsePrice($(\"product-price\").value),",
     "payload = {\n      name: $(\"product-name\").value,\n      price: parsePrice($(\"product-price\").value) * 100,",
     "the price is sent in cents instead of rupees/dollars", True),
    ("app/static/app.js", "email: $(\"customer-email\").value,", "email: $(\"customer-name\").value,",
     "the customer form sends the name as the email", True),
    ("app/static/app.js", "`Customer #${result.body.id} created`", "`Customer #${result.body.id + 1} created`",
     "the success message shows the wrong customer id", True),
    ("app/static/app.js", "    if (button.disabled) {\n      return;\n    }\n    button.disabled = true;\n", "",
     "double-submit guard removed from the form handler (a double click sends the form twice)", True),
    # ---- API ----
    ("app/main.py", 'if product["stock"] < item.quantity:',
     'if product["stock"] < item.quantity - 1:',
     "API: stock check is off by one", True),
    ("app/main.py", 'total_cents += product["price_cents"] * item.quantity',
     'total_cents += product["price_cents"]',
     "API: order total ignores quantity", True),
    ("app/main.py", '"UPDATE products SET stock = stock - ? WHERE id = ?"',
     '"UPDATE products SET stock = stock - 0 * ? WHERE id = ?"',
     "API: placing an order does not reduce stock", True),
    ("app/main.py", 'if row["status"] != "CREATED":', "if False:",
     "API: an order can be cancelled twice", True),
    ("app/main.py", '"UPDATE products SET stock = stock + "',
     '"UPDATE products SET stock = stock + 0 * "',
     "API: cancelling does not return stock", True),
    ("app/main.py", "raise HTTPException(status_code=409, detail=\"Email already registered\")",
     "raise HTTPException(status_code=400, detail=\"Email already registered\")",
     "API: duplicate email returns 400 instead of 409", True),
    ("app/main.py", "ORDER BY id LIMIT ? OFFSET ?", "ORDER BY id DESC LIMIT ? OFFSET ?",
     "API: product list is in reverse order", True),
    ("app/schemas.py", "return value.lower()", "return value",
     "API: email is not lower-cased", True),
    ("app/schemas.py", "strip_whitespace=True, ", "",
     "API: names are not trimmed (a name of only spaces is accepted)", True),
    ("app/schemas.py", "quantity: int = Field(ge=1, le=1000)",
     "quantity: int = Field(ge=0, le=1000)",
     "API: quantity 0 passes validation (the database then refuses it, so the API returns 500)", True),
    ("app/static/index.html", "<title>Orders Console</title>", "<title>Console</title>",
     "page title changed (expected to survive: no test checks the browser tab title)", False),
]


def run_suite(project: Path) -> tuple[bool, Optional[str]]:
    """Return (all tests passed, first failing test or reason)."""
    env = {k: v for k, v in os.environ.items()
           if k not in {"API_BASE_URL", "DB_PATH", "PYTEST_XDIST_WORKER"}}
    try:
        result = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "-x", "-n", "4", "--no-header", "-p", "no:cacheprovider"],
            cwd=project, capture_output=True, text=True, timeout=300, env=env,
        )
    except subprocess.TimeoutExpired:
        return False, "the test run hung (timed out after 300 s)"
    if result.returncode == 0:
        return True, None
    for line in result.stdout.splitlines():
        if line.startswith(("FAILED ", "ERROR ")):
            return False, line.split(" - ")[0]
    return False, f"pytest exited with code {result.returncode}"


def main() -> int:
    baseline_passed, detail = run_suite(ROOT)
    if not baseline_passed:
        print(f"The unmodified suite does not pass ({detail}); fix that first.")
        return 1

    problems = 0
    with tempfile.TemporaryDirectory() as tmp:
        for relative, original, broken, description, should_catch in BUGS:
            project = Path(tmp) / "project"
            if project.exists():
                shutil.rmtree(project)
            shutil.copytree(
                ROOT, project,
                ignore=shutil.ignore_patterns(
                    "__pycache__", ".pytest_cache", ".git", ".venv", "venv", "reports", "data"
                ),
            )
            target = project / relative
            source = target.read_text(encoding="utf-8")
            if source.count(original) != 1:
                print(f"ERROR     {description}\n          text to replace found "
                      f"{source.count(original)} times in {relative}")
                problems += 1
                continue
            target.write_text(source.replace(original, broken), encoding="utf-8")
            passed, first_failure = run_suite(project)
            caught = not passed
            if caught == should_catch:
                label = "CAUGHT   " if caught else "SURVIVED "
            else:
                label = "MISSED   " if should_catch else "UNEXPECTED"
                problems += 1
            print(f"{label} {description}")
            if caught:
                print(f"          first failure: {first_failure}")

    expected = sum(1 for bug in BUGS if bug[4])
    print(f"\n{len(BUGS)} bugs injected, {expected} expected to be caught, "
          f"{len(BUGS) - expected} expected to survive, {problems} unexpected result(s).")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
