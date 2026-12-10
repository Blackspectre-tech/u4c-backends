from decimal import Decimal, InvalidOperation
import requests
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.utils.dateparse import parse_datetime

LINK_API = getattr(settings, "LINKIO_URL", "").rstrip("/")

KEY_SETTINGS_MAP = {
    "customers": "BRIDGE_CUSTOMERS_KEY",
    "quotes": "BRIDGE_QUOTES_KEY",
    "ramps": "BRIDGE_RAMPS_KEY",
}


def get_bridge_api_key(scope: str) -> str:
    setting_name = KEY_SETTINGS_MAP.get(scope)
    if not setting_name:
        raise ValueError(f"Unknown Bridge API key scope: '{scope}'")

    api_key = getattr(settings, setting_name, None)
    if not api_key:
        raise ImproperlyConfigured(f"{setting_name} is missing or empty in settings.")
    print(api_key)
    return api_key


def _get_headers(scope: str) -> dict:
    return {
        "X-BRIDGE-API-Key": get_bridge_api_key(scope),
        "X-BRIDGE-API-Version": "2026-10-29-atlas",
        "Content-Type": "application/json",
    }


def _handle_request(method: str, url: str, scope: str, **kwargs):
    """Helper to handle requests and return (data, status_code) safely."""
    try:
        response = requests.request(
            method,
            url,
            headers=_get_headers(scope),
            timeout=kwargs.pop("timeout", 30),
            **kwargs,
        )
        try:
            return response.json(), response.status_code
        except ValueError:
            return {"error": response.text or "Invalid JSON response"}, response.status_code
    except requests.exceptions.RequestException as e:
        return {"error": str(e)}, 503


def to_decimal(value):
    if value in (None, ""):
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return None


def parse_iso(value):
    if not value:
        return None
    return parse_datetime(value)


# --- Customers (BRIDGE_CUSTOMERS_KEY) ---

def list_customers(limit=25, page=1):
    url = f"{LINK_API}/customers/list"
    return _handle_request("GET", url, scope="customers", params={"limit": limit, "page": page})


def get_customer(customer_id):
    url = f"{LINK_API}/customers/{customer_id}/details"
    return _handle_request("GET", url, scope="customers")


def add_customer(payload):
    url = f"{LINK_API}/customers/onboard"
    return _handle_request("POST", url, scope="customers", json=payload)


# --- Quotes (BRIDGE_QUOTES_KEY) ---

def get_quote(payload):
    url = f"{LINK_API}/quotes/generate"
    return _handle_request("POST", url, scope="quotes", json=payload)


def refresh_quote(quote_id):
    url = f"{LINK_API}/quotes/{quote_id}/refresh"
    return _handle_request("GET", url, scope="quotes")


# --- Ramps, Banks & Methods (BRIDGE_RAMPS_KEY) ---

def get_supported_banks(currency="NGN"):
    url = f"{LINK_API}/payments/banks"
    return _handle_request("GET", url, scope="ramps", params={"currency": currency})


def get_payment(payment_id, decode=False):
    url = f"{LINK_API}/payments/{payment_id}/details"
    return _handle_request("GET", url, scope="ramps", params={"decode": decode})


def list_payments(
    *,
    limit=None,
    page=None,
    sort=None,
    sort_by=None,
    type=None,
    state=None,
    customer_id=None,
    created_after=None,
    created_before=None,
    decode=None,
):
    url = f"{LINK_API}/payments/list"
    raw_params = {
        "limit": limit,
        "page": page,
        "sort": sort,
        "sort_by": sort_by,
        "type": type,
        "state": state,
        "customer_id": customer_id,
        "created_after": created_after,
        "created_before": created_before,
        "decode": decode,
    }
    params = {k: v for k, v in raw_params.items() if v is not None}
    return _handle_request("GET", url, scope="ramps", params=params)


def initiate_onramp(payload):
    url = f"{LINK_API}/payments/onramp"
    return _handle_request("POST", url, scope="ramps", json=payload)


def initiate_offramp(payload):
    url = f"{LINK_API}/payments/offramp"
    return _handle_request("POST", url, scope="ramps", json=payload)