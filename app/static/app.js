"use strict";

// Orders Console: talks to the Orders API on the same origin.
// Text from the server is always written with textContent, never innerHTML,
// so a name such as <script> is shown as text and never runs.

const PAGE_SIZE = 5;
const state = { page: 0, total: 0, order: null };

const $ = (id) => document.getElementById(id);

async function call(method, path, body) {
  let response;
  try {
    response = await fetch(path, {
      method,
      headers: body === undefined ? {} : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch (error) {
    return { status: 0, body: null };
  }
  let data = null;
  try {
    data = await response.json();
  } catch (error) {
    // the response had no JSON body
  }
  return { status: response.status, body: data };
}

// Plain-language versions of the validation errors a person is likely to see.
// Anything not listed here is shown with the server's own message.
const FRIENDLY_ERRORS = {
  string_pattern_mismatch: "has an invalid format",
  string_too_short: "is too short or empty",
  string_too_long: "is too long",
  missing: "is required",
};

function describeError(result) {
  if (result.status === 0) {
    return "Could not reach the server";
  }
  const detail = result.body && result.body.detail;
  if (typeof detail === "string") {
    return detail;
  }
  if (Array.isArray(detail)) {
    return detail
      .map((item) => {
        const field = item.loc[item.loc.length - 1];
        return `${field}: ${FRIENDLY_ERRORS[item.type] || item.msg}`;
      })
      .join("; ");
  }
  return `Unexpected response (HTTP ${result.status})`;
}

function setMessage(id, text, kind) {
  const element = $(id);
  element.textContent = text;
  element.dataset.state = kind;
}

function showSuccess(id, text) {
  setMessage(id, text, "success");
}

function showError(id, text) {
  setMessage(id, `Error: ${text}`, "error");
}

function clearMessage(id) {
  setMessage(id, "", "");
}

function parseInteger(raw, label) {
  const text = raw.trim();
  if (!/^-?\d+$/.test(text)) {
    throw new Error(`${label} must be a whole number`);
  }
  return Number(text);
}

function parsePrice(raw) {
  const text = raw.trim();
  if (!/^-?\d+(\.\d+)?$/.test(text)) {
    throw new Error("Price must be a number such as 19.99");
  }
  return Number(text);
}

function formatMoney(value) {
  return Number(value).toFixed(2);
}

// Runs a form handler once at a time: the submit button stays disabled while
// the request is in flight, so a double click cannot send the form twice.
// The form's message is cleared first, so an old result is never mistaken for
// the result of the request that is running now.
function onSubmit(formId, messageId, handler) {
  const form = $(formId);
  const button = form.querySelector("button[type=submit]");
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (button.disabled) {
      return;
    }
    button.disabled = true;
    clearMessage(messageId);
    try {
      await handler();
    } finally {
      button.disabled = false;
    }
  });
}

function addCell(row, text) {
  const cell = document.createElement("td");
  cell.textContent = text;
  row.appendChild(cell);
}

// ---------------------------------------------------------------- products

async function fetchProductPage() {
  return call("GET", `/products?limit=${PAGE_SIZE}&offset=${state.page * PAGE_SIZE}`);
}

async function loadProducts() {
  let result = await fetchProductPage();
  if (result.status !== 200) {
    showError("product-message", "Could not load products");
    return;
  }
  const lastPage = Math.max(0, Math.ceil(result.body.total / PAGE_SIZE) - 1);
  if (state.page > lastPage) {
    state.page = lastPage;
    result = await fetchProductPage();
    if (result.status !== 200) {
      showError("product-message", "Could not load products");
      return;
    }
  }

  const { items, total } = result.body;
  state.total = total;
  const pages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  const body = $("products-table").querySelector("tbody");
  body.replaceChildren();
  for (const product of items) {
    const row = document.createElement("tr");
    row.dataset.testid = "product-row";
    row.dataset.productId = String(product.id);
    addCell(row, String(product.id));
    addCell(row, product.name);
    addCell(row, formatMoney(product.price));
    addCell(row, String(product.stock));
    body.appendChild(row);
  }

  $("products-empty").hidden = total !== 0;
  $("products-table").hidden = total === 0;
  $("products-total").textContent = total === 1 ? "1 product" : `${total} products`;
  $("page-info").textContent = `Page ${state.page + 1} of ${pages}`;
  $("previous-page").disabled = state.page === 0;
  $("next-page").disabled = state.page >= pages - 1;
}

onSubmit("product-form", "product-message", async () => {
  let payload;
  try {
    payload = {
      name: $("product-name").value,
      price: parsePrice($("product-price").value),
      stock: parseInteger($("product-stock").value, "Stock"),
    };
  } catch (error) {
    showError("product-message", error.message);
    return;
  }
  const result = await call("POST", "/products", payload);
  if (result.status === 201) {
    showSuccess("product-message", `Product #${result.body.id} created`);
    $("product-form").reset();
    // show the new product: it has the highest id, so it is on the last page
    state.page = Math.ceil((state.total + 1) / PAGE_SIZE) - 1;
    await loadProducts();
  } else {
    showError("product-message", describeError(result));
  }
});

$("previous-page").addEventListener("click", async () => {
  state.page = Math.max(0, state.page - 1);
  await loadProducts();
});

$("next-page").addEventListener("click", async () => {
  state.page += 1;
  await loadProducts();
});

// --------------------------------------------------------------- customers

onSubmit("customer-form", "customer-message", async () => {
  const result = await call("POST", "/customers", {
    name: $("customer-name").value,
    email: $("customer-email").value,
  });
  if (result.status === 201) {
    showSuccess("customer-message", `Customer #${result.body.id} created`);
    $("customer-form").reset();
  } else {
    showError("customer-message", describeError(result));
  }
});

// ------------------------------------------------------------------ orders

function showOrder(order) {
  state.order = order;
  $("order-id").textContent = `#${order.id}`;
  $("order-customer").textContent = String(order.customer_id);
  $("order-status").textContent = order.status;
  $("order-total").textContent = formatMoney(order.total);

  const body = $("order-items-body");
  body.replaceChildren();
  for (const item of order.items) {
    const row = document.createElement("tr");
    row.dataset.testid = "order-item-row";
    addCell(row, String(item.product_id));
    addCell(row, String(item.quantity));
    addCell(row, formatMoney(item.unit_price));
    body.appendChild(row);
  }

  $("cancel-order").disabled = order.status !== "CREATED";
  $("order-card").hidden = false;
}

function hideOrder() {
  state.order = null;
  $("order-card").hidden = true;
}

onSubmit("order-form", "order-message", async () => {
  let payload;
  try {
    payload = {
      customer_id: parseInteger($("order-customer-id").value, "Customer ID"),
      items: [
        {
          product_id: parseInteger($("order-product-id").value, "Product ID"),
          quantity: parseInteger($("order-quantity").value, "Quantity"),
        },
      ],
    };
  } catch (error) {
    showError("order-message", error.message);
    return;
  }
  const result = await call("POST", "/orders", payload);
  if (result.status === 201) {
    showSuccess(
      "order-message",
      `Order #${result.body.id} placed. Total: ${formatMoney(result.body.total)}`
    );
    $("order-form").reset();
    clearMessage("lookup-message");
    showOrder(result.body);
    await loadProducts();
  } else {
    showError("order-message", describeError(result));
  }
});

onSubmit("lookup-form", "lookup-message", async () => {
  clearMessage("order-message");
  let orderId;
  try {
    orderId = parseInteger($("lookup-order-id").value, "Order ID");
  } catch (error) {
    hideOrder();
    showError("lookup-message", error.message);
    return;
  }
  const result = await call("GET", `/orders/${orderId}`);
  if (result.status === 200) {
    clearMessage("lookup-message");
    showOrder(result.body);
  } else {
    hideOrder();
    showError("lookup-message", describeError(result));
  }
});

$("cancel-order").addEventListener("click", async () => {
  if (!state.order) {
    return;
  }
  const button = $("cancel-order");
  button.disabled = true;
  clearMessage("lookup-message");
  const orderId = state.order.id;
  const result = await call("POST", `/orders/${orderId}/cancel`);
  if (result.status === 200) {
    // the person may have looked up another order while this request ran
    if (state.order && state.order.id === orderId) {
      showOrder(result.body);
    }
    showSuccess("lookup-message", `Order #${orderId} cancelled`);
    await loadProducts();
  } else {
    button.disabled = !state.order || state.order.status !== "CREATED";
    showError("lookup-message", describeError(result));
  }
});

loadProducts();
