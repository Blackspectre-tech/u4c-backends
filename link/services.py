from decimal import Decimal, InvalidOperation
from django.utils.dateparse import parse_datetime
from rest_framework.exceptions import PermissionDenied

from .models import BridgeCustomer, BridgeQuote, BridgeTransaction


# --- Ownership Guards ---

def assert_user_owns_customer(user, customer_id: str) -> BridgeCustomer:
    """
    Ensures the user has registered as a Bridge customer and that the
    supplied customer_id belongs to their account.
    """
    if not BridgeCustomer.objects.filter(user=user).exists():
        raise PermissionDenied(
            "You must complete customer onboarding before making a transaction."
        )

    customer = BridgeCustomer.objects.filter(
        user=user,
        bridge_id=customer_id,
    ).first()
    if not customer:
        raise PermissionDenied(
            "This customer_id does not belong to your account."
        )

    return customer


def assert_user_owns_quote(user, quote_id: str, customer_id: str | None = None) -> BridgeQuote:
    """
    Ensures the supplied quote_id belongs to the user (and optionally matches customer_id).
    """
    quote = BridgeQuote.objects.filter(
        user=user,
        bridge_id=quote_id,
    ).first()
    if not quote:
        raise PermissionDenied(
            "This quote_id does not belong to your account."
        )

    if customer_id and quote.customer_bridge_id and quote.customer_bridge_id != customer_id:
        raise PermissionDenied(
            "This quote_id does not match the provided customer_id."
        )

    return quote


def assert_user_owns_transaction(user, payment_id: str) -> BridgeTransaction | None:
    """
    If the payment exists in our database, ensures it belongs to the requesting user.
    """
    tx = BridgeTransaction.objects.filter(bridge_id=payment_id).first()
    if tx and tx.user_id != user.id:
        raise PermissionDenied(
            "This payment_id does not belong to your account."
        )
    return tx


# --- Helpers ---

def _to_decimal(value):
    if value in (None, ""):
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return None


def _parse_iso(value):
    return parse_datetime(value) if value else None


# --- DB Persistence ---

def save_customer(customer_data: dict, user) -> BridgeCustomer | None:
    if not isinstance(customer_data, dict):
        return None

    if isinstance(customer_data.get("customer"), dict):
        customer_data = customer_data["customer"]

    bridge_id = customer_data.get("id")
    if not bridge_id:
        return None

    metadata = customer_data.get("metadata") or {}
    obj, _ = BridgeCustomer.objects.update_or_create(
        bridge_id=bridge_id,
        defaults={
            "user": user,
            "customer_type": customer_data.get("type") or BridgeCustomer.CustomerType.RETAIL,
            "name": customer_data.get("name") or "",
            "first_name": metadata.get("first_name") or "",
            "last_name": metadata.get("last_name") or "",
            "email": customer_data.get("email") or "",
            "phone": customer_data.get("phone") or "",
            "address": customer_data.get("address"),
            "country": customer_data.get("country"),
            "request_id": metadata.get("request_id") or "",
            "metadata": metadata,
        },
    )
    return obj


def save_quote(quote_data: dict, *, user, customer_bridge_id: str = "") -> BridgeQuote | None:
    if not isinstance(quote_data, dict):
        return None

    if isinstance(quote_data.get("quote"), dict):
        quote_data = quote_data["quote"]

    bridge_id = quote_data.get("id")
    if not bridge_id:
        return None

    existing = BridgeQuote.objects.filter(bridge_id=bridge_id).first()
    cust_id = customer_bridge_id or (existing.customer_bridge_id if existing else "")
    customer = BridgeCustomer.objects.filter(bridge_id=cust_id).first() if cust_id else None

    obj, _ = BridgeQuote.objects.update_or_create(
        bridge_id=bridge_id,
        defaults={
            "user": existing.user if existing else user,
            "customer": customer,
            "customer_bridge_id": cust_id,
            "transaction_type": quote_data.get("transaction_type") or BridgeQuote.TransactionType.ONRAMP,
            "source_amount": _to_decimal(quote_data.get("source_amount")) or Decimal("0"),
            "source_currency": quote_data.get("source_currency") or "",
            "target_amount": _to_decimal(quote_data.get("target_amount")) or Decimal("0"),
            "target_currency": quote_data.get("target_currency") or "",
            "rate": _to_decimal(quote_data.get("rate")) or Decimal("0"),
            "payment_method": quote_data.get("payment_method") or "",
            "payout_method": quote_data.get("payout_method") or "",
            "network": quote_data.get("network") or "",
            "processor_fee": _to_decimal(quote_data.get("processor_fee")),
            "vat": _to_decimal(quote_data.get("vat")),
            "amount_expected": _to_decimal(quote_data.get("amount_expected")),
            "expires_at": _parse_iso(quote_data.get("expires_at")),
        },
    )
    return obj


def save_transaction(
    payment_data: dict,
    *,
    user,
    transaction_type: str = "",
    customer_bridge_id: str = "",
    quote_bridge_id: str = "",
    payout_details: dict | None = None,
    source_wallet: dict | None = None,
) -> BridgeTransaction | None:
    if not isinstance(payment_data, dict):
        return None

    if isinstance(payment_data.get("payment"), dict):
        payment_data = payment_data["payment"]

    bridge_id = payment_data.get("id")
    if not bridge_id:
        return None

    existing = BridgeTransaction.objects.filter(bridge_id=bridge_id).first()

    cust_id = payment_data.get("customer_id") or customer_bridge_id or (existing.customer_bridge_id if existing else "")
    qte_id = payment_data.get("quote_id") or quote_bridge_id or (existing.quote_bridge_id if existing else "")
    tx_type = payment_data.get("type") or transaction_type or (existing.transaction_type if existing else "")

    customer = BridgeCustomer.objects.filter(bridge_id=cust_id).first() if cust_id else None
    quote = BridgeQuote.objects.filter(bridge_id=qte_id).first() if qte_id else None
    deposit = payment_data.get("deposit") if isinstance(payment_data.get("deposit"), dict) else {}

    defaults = {
        "user": existing.user if existing else user,
        "customer": customer,
        "customer_bridge_id": cust_id,
        "quote": quote,
        "quote_bridge_id": qte_id,
        "transaction_type": tx_type,
        "status": payment_data.get("status") or (existing.status if existing else "pending"),
        "state": payment_data.get("state") or (existing.state if existing else "initiated"),
        "raw_response": payment_data,
    }

    if payment_data.get("reference_id"):
        defaults["reference_id"] = payment_data["reference_id"]
    if payment_data.get("event_id"):
        defaults["event_id"] = payment_data["event_id"]
    if payment_data.get("transaction_hash"):
        defaults["transaction_hash"] = payment_data["transaction_hash"]

    if quote and not existing:
        defaults["source_amount"] = quote.source_amount
        defaults["source_currency"] = quote.source_currency
        defaults["target_amount"] = quote.target_amount
        defaults["target_currency"] = quote.target_currency
        defaults["rate"] = quote.rate
        defaults["network"] = quote.network

    if deposit:
        defaults["deposit_details"] = deposit
        if deposit.get("amount_expected") is not None:
            defaults["amount_expected"] = _to_decimal(deposit.get("amount_expected"))
        if deposit.get("processor_fee") is not None:
            defaults["processor_fee"] = _to_decimal(deposit.get("processor_fee"))

    if payout_details is not None:
        defaults["payout_details"] = payout_details
    if source_wallet is not None:
        defaults["source_wallet"] = source_wallet

    if payment_data.get("created_at"):
        defaults["bridge_created_at"] = _parse_iso(payment_data["created_at"])
    if payment_data.get("updated_at"):
        defaults["bridge_updated_at"] = _parse_iso(payment_data["updated_at"])

    obj, _ = BridgeTransaction.objects.update_or_create(
        bridge_id=bridge_id,
        defaults=defaults,
    )
    return obj


def update_existing_transaction(payment_data: dict) -> None:
    if not isinstance(payment_data, dict):
        return
    if isinstance(payment_data.get("payment"), dict):
        payment_data = payment_data["payment"]

    bridge_id = payment_data.get("id")
    if not bridge_id:
        return

    tx = BridgeTransaction.objects.filter(bridge_id=bridge_id).first()
    if not tx:
        return

    tx.status = payment_data.get("status") or tx.status
    tx.state = payment_data.get("state") or tx.state
    if payment_data.get("reference_id"):
        tx.reference_id = payment_data["reference_id"]
    if payment_data.get("transaction_hash"):
        tx.transaction_hash = payment_data["transaction_hash"]
    if payment_data.get("updated_at"):
        tx.bridge_updated_at = _parse_iso(payment_data["updated_at"])
    tx.raw_response = payment_data
    tx.save()