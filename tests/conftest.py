"""Shared fixtures.

Two kinds of API server:

* `server` (one per pytest worker, shared): tests that find everything they
  need by id and do not care what else is in the database.
* `isolated` (a brand-new server and database for each test that asks for it):
  tests that depend on the exact contents of the database, such as paging and
  the product table. Slower (about a second), so used only where needed.

The browser comes from the pytest-playwright plugin (`page` fixture, a fresh
browser context for every test).
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, Iterator

import pytest
from playwright.sync_api import Page

pytest.register_assert_rewrite("framework.assertions")

from framework.api_client import ApiClient  # noqa: E402
from framework.assertions import assert_status  # noqa: E402
from framework.builders import customer_payload, product_payload  # noqa: E402
from framework.db_client import DbClient  # noqa: E402
from framework.server import ServerInfo, running_api  # noqa: E402
from pages.console_page import ConsolePage  # noqa: E402


@pytest.fixture(scope="session")
def server(tmp_path_factory: pytest.TempPathFactory) -> Iterator[ServerInfo]:
    with running_api(tmp_path_factory.mktemp("shared-api")) as info:
        yield info


@pytest.fixture(scope="session")
def db(server: ServerInfo) -> Iterator[DbClient]:
    client = DbClient(server.db_path)
    yield client
    client.close()


@pytest.fixture
def api(server: ServerInfo) -> Iterator[ApiClient]:
    client = ApiClient(server.base_url, timeout=float(os.environ.get("REQUEST_TIMEOUT", "10")))
    yield client
    client.close()


@pytest.fixture
def console(page: Page, server: ServerInfo) -> ConsolePage:
    """The Orders Console, opened in a fresh browser page."""
    return ConsolePage(page, server.base_url).open()


@pytest.fixture
def customer(api: ApiClient) -> Dict:
    response = api.create_customer(customer_payload())
    assert_status(response, 201)
    return response.json()


@pytest.fixture
def product_factory(api: ApiClient) -> Callable[..., Dict]:
    def make(**overrides) -> Dict:
        response = api.create_product(product_payload(**overrides))
        assert_status(response, 201)
        return response.json()

    return make


@dataclass
class Isolated:
    """A private server and database, with an API client, a read-only database
    client and a console page that all point at it."""

    api: ApiClient
    db: DbClient
    page: Page
    base_url: str

    def open_console(self) -> ConsolePage:
        return ConsolePage(self.page, self.base_url).open()

    def create_products(self, count: int, **overrides) -> list:
        made = []
        for _ in range(count):
            response = self.api.create_product(product_payload(**overrides))
            assert_status(response, 201)
            made.append(response.json())
        return made


@pytest.fixture
def isolated(page: Page, tmp_path: Path) -> Iterator[Isolated]:
    with running_api(tmp_path) as info:
        api = ApiClient(info.base_url)
        db = DbClient(info.db_path)
        try:
            yield Isolated(api=api, db=db, page=page, base_url=info.base_url)
        finally:
            db.close()
            api.close()
