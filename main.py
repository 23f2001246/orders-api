from fastapi import FastAPI, Header, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import time
import uuid
import base64
from fastapi.responses import JSONResponse
app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

TOTAL_ORDERS = 52
RATE_LIMIT = 18
WINDOW = 10  # seconds

# -----------------------------
# Fixed catalog
# -----------------------------
orders_catalog = [
    {
        "id": i,
        "item": f"Item {i}",
        "price": i * 10
    }
    for i in range(1, TOTAL_ORDERS + 1)
]

# -----------------------------
# Idempotency storage
# -----------------------------
idempotency_store = {}

# -----------------------------
# Rate limit storage
# -----------------------------
client_requests = {}

from fastapi import Body

@app.post("/orders", status_code=201)
def create_order(
    response: Response,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    order: dict = Body(default={})
):
    if idempotency_key in idempotency_store:
        return idempotency_store[idempotency_key]

    new_order = {
        "id": str(uuid.uuid4()),
        "item": order.get("item"),
        "quantity": order.get("quantity")
    }

    idempotency_store[idempotency_key] = new_order
    return new_order

@app.get("/orders")
def list_orders(
    response: Response,
    limit: int = 10,
    cursor: str | None = None,
    x_client_id: str = Header("default", alias="X-Client-Id"),
):

    # -------------------------
    # Rate limiting
    # -------------------------
    now = time.time()

    if x_client_id not in client_requests:
        client_requests[x_client_id] = []

    client_requests[x_client_id] = [
        t for t in client_requests[x_client_id]
        if now - t < WINDOW
    ]

    if len(client_requests[x_client_id]) >= RATE_LIMIT:
        return JSONResponse(
            status_code=429,
            content={"detail": "Rate limit exceeded"},
            headers={"Retry-After": "10"},
        )

    client_requests[x_client_id].append(now)

    # -------------------------
    # Cursor pagination
    # -------------------------
    start = 0

    if cursor:
        start = int(base64.b64decode(cursor).decode())

    end = min(start + limit, TOTAL_ORDERS)

    items = orders_catalog[start:end]

    next_cursor = None

    if end < TOTAL_ORDERS:
        next_cursor = base64.b64encode(
            str(end).encode()
        ).decode()

    return {
        "items": items,
        "next_cursor": next_cursor
    }