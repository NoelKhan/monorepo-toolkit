"""Billing HTTP API."""

from acme_core import cents
from fastapi import APIRouter, FastAPI
from notify_worker.jobs import queue_receipt

app = FastAPI(title="Billing API", version="0.4.0")
invoices = APIRouter(prefix="/invoices")


@app.get("/health")
def health() -> dict:
    """Liveness probe."""
    return {"status": "ok"}


@invoices.get("/{invoice_id}")
def get_invoice(invoice_id: int) -> dict:
    """Fetch one invoice."""
    return {"id": invoice_id, "total_cents": cents(12.5)}


@invoices.post("")
def create_invoice() -> dict:
    """Create an invoice and queue its receipt email."""
    queue_receipt(1)
    return {"id": 1}


app.include_router(invoices)
