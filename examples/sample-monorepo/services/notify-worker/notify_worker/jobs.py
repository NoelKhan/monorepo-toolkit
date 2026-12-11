"""Background jobs."""

from billing_api.models import Invoice


def queue_receipt(invoice_id: int) -> Invoice:
    """Pretend to queue a receipt email."""
    return Invoice(invoice_id, 0)
