"""Thin HTTP client for the Orders API.

Methods return the raw requests.Response so each test decides what to assert,
including the status code. Every call is logged; pytest shows that log when a
test fails.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, Optional

import requests

logger = logging.getLogger("framework.api")


class ApiClient:
    def __init__(self, base_url: str, timeout: float = 10.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._session = requests.Session()
        # never route test traffic through a proxy configured on the machine
        self._session.trust_env = False

    def close(self) -> None:
        self._session.close()

    def request(self, method: str, path: str, **kwargs: Any) -> requests.Response:
        url = f"{self.base_url}{path}"
        logger.info("-> %s %s %s", method, url, kwargs.get("json", ""))
        response = self._session.request(method, url, timeout=self.timeout, **kwargs)
        logger.info(
            "<- %s in %.0f ms: %s",
            response.status_code,
            response.elapsed.total_seconds() * 1000,
            response.text[:500],
        )
        return response

    # health
    def health(self) -> requests.Response:
        return self.request("GET", "/health")

    # customers
    def create_customer(self, payload: Dict[str, Any]) -> requests.Response:
        return self.request("POST", "/customers", json=payload)

    def get_customer(self, customer_id: Any) -> requests.Response:
        return self.request("GET", f"/customers/{customer_id}")

    # products
    def create_product(self, payload: Dict[str, Any]) -> requests.Response:
        return self.request("POST", "/products", json=payload)

    def get_product(self, product_id: Any) -> requests.Response:
        return self.request("GET", f"/products/{product_id}")

    def list_products(self, params: Optional[Dict[str, Any]] = None) -> requests.Response:
        return self.request("GET", "/products", params=params)

    # orders
    def create_order(self, payload: Dict[str, Any]) -> requests.Response:
        return self.request("POST", "/orders", json=payload)

    def get_order(self, order_id: Any) -> requests.Response:
        return self.request("GET", f"/orders/{order_id}")

    def cancel_order(self, order_id: Any) -> requests.Response:
        return self.request("POST", f"/orders/{order_id}/cancel")
