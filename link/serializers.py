import re
from decimal import Decimal, InvalidOperation
from rest_framework import serializers

from .models import BridgeCustomer, BridgeQuote, BridgeTransaction


# --- Shared Constants & Validators ---

NETWORK_CHOICES = ("base", "polygon", "bsc", "ethereum", "tron", "solana")
TRANSACTION_TYPE_CHOICES = ("onramp", "offramp")
CUSTOMER_TYPE_CHOICES = ("retail", "business")
PARTY_CHOICES = ("1st", "3rd")

FIAT_CURRENCIES = {"NGN", "GHS", "KES", "ZAR", "USD", "GBP", "EUR"}
STABLECOIN_CURRENCIES = {"USDC", "USDT"}

CURRENCY_MAX_DECIMALS = {
    "NGN": 2,
    "GHS": 2,
    "KES": 2,
    "ZAR": 2,
    "USD": 2,
    "GBP": 2,
    "EUR": 2,
    "USDC": 6,
    "USDT": 6,
}

EVM_NETWORKS = {"base", "polygon", "bsc", "ethereum"}
EVM_ADDRESS_RE = re.compile(r"^0x[a-fA-F0-9]{40}$")
TRON_ADDRESS_RE = re.compile(r"^T[1-9A-HJ-NP-Za-km-z]{33}$")
SOLANA_ADDRESS_RE = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{32,44}$")
PHONE_RE = re.compile(r"^\+?[1-9]\d{7,14}$")


def validate_customer_id(value: str) -> str:
    if not value.startswith("cus_") or len(value) <= 4:
        raise serializers.ValidationError("invalid customer_id.")
    return value


def validate_wallet_address(address: str, network: str) -> None:
    if network in EVM_NETWORKS:
        if not EVM_ADDRESS_RE.match(address):
            raise serializers.ValidationError(
                {"address": f"Invalid EVM wallet address for {network}."}
            )
    elif network == "tron":
        if not TRON_ADDRESS_RE.match(address):
            raise serializers.ValidationError(
                {"address": "Invalid Tron wallet address (must start with 'T' and be 34 chars)."}
            )
    elif network == "solana":
        if not SOLANA_ADDRESS_RE.match(address):
            raise serializers.ValidationError(
                {"address": "Invalid Solana wallet address."}
            )


# --- Input Serializers ---

class CustomerOboardingSerializer(serializers.Serializer):
    type = serializers.ChoiceField(
        choices=CUSTOMER_TYPE_CHOICES,
        default="retail",
        required=False,
    )
    first_name = serializers.CharField(min_length=2, max_length=100, trim_whitespace=True)
    last_name = serializers.CharField(min_length=2, max_length=100, trim_whitespace=True)
    email = serializers.EmailField()
    phone = serializers.CharField(max_length=20, trim_whitespace=True)

    def validate_phone(self, value: str) -> str:
        cleaned = re.sub(r"[\s\-()]", "", value)
        if not PHONE_RE.match(cleaned):
            raise serializers.ValidationError(
                "Enter a valid phone number in international format (e.g. +2348012345678)."
            )
        return cleaned


class GetQuoteSerializer(serializers.Serializer):
    customer_id = serializers.CharField(validators=[validate_customer_id])
    transaction_type = serializers.ChoiceField(choices=TRANSACTION_TYPE_CHOICES)
    source_amount = serializers.CharField()
    source_currency = serializers.CharField(max_length=10)
    target_currency = serializers.CharField(max_length=10)
    network = serializers.ChoiceField(choices=NETWORK_CHOICES, default="polygon")
    payment_method = serializers.CharField(required=False, allow_blank=False)
    payout_method = serializers.CharField(required=False, allow_blank=False)

    def validate_source_currency(self, value: str) -> str:
        return value.strip().upper()

    def validate_target_currency(self, value: str) -> str:
        return value.strip().upper()

    def validate_source_amount(self, value: str) -> str:
        try:
            amount = Decimal(value)
        except InvalidOperation:
            raise serializers.ValidationError("source_amount must be a valid numeric string.")
        if amount <= 0:
            raise serializers.ValidationError("source_amount must be greater than 0.")
        return value.strip()

    def validate(self, attrs):
        tx_type = attrs["transaction_type"]
        source_currency = attrs["source_currency"]
        target_currency = attrs["target_currency"]

        if source_currency == target_currency:
            raise serializers.ValidationError(
                {"target_currency": "target_currency must differ from source_currency."}
            )

        max_decimals = CURRENCY_MAX_DECIMALS.get(source_currency)
        if max_decimals is not None:
            amount = Decimal(attrs["source_amount"])
            exponent = amount.as_tuple().exponent
            actual_decimals = -exponent if isinstance(exponent, int) and exponent < 0 else 0
            if actual_decimals > max_decimals:
                raise serializers.ValidationError(
                    {"source_amount": f"{source_currency} allows at most {max_decimals} decimal places."}
                )

        if tx_type == "onramp":
            if source_currency not in FIAT_CURRENCIES:
                raise serializers.ValidationError(
                    {"source_currency": "For onramp, source_currency must be a supported fiat currency."}
                )
            if target_currency not in STABLECOIN_CURRENCIES:
                raise serializers.ValidationError(
                    {"target_currency": "For onramp, target_currency must be a supported stablecoin."}
                )
            if not attrs.get("payment_method"):
                raise serializers.ValidationError(
                    {"payment_method": "payment_method is required for onramp quotes."}
                )
            if attrs.get("payout_method"):
                raise serializers.ValidationError(
                    {"payout_method": "payout_method is only allowed for offramp quotes."}
                )

        elif tx_type == "offramp":
            if source_currency not in STABLECOIN_CURRENCIES:
                raise serializers.ValidationError(
                    {"source_currency": "For offramp, source_currency must be a supported stablecoin."}
                )
            if target_currency not in FIAT_CURRENCIES:
                raise serializers.ValidationError(
                    {"target_currency": "For offramp, target_currency must be a supported fiat currency."}
                )
            if not attrs.get("payout_method"):
                raise serializers.ValidationError(
                    {"payout_method": "payout_method is required for offramp quotes."}
                )
            if attrs.get("payment_method"):
                raise serializers.ValidationError(
                    {"payment_method": "payment_method is only allowed for onramp quotes."}
                )

        return attrs


class OnrampSerializer(serializers.Serializer):
    customer_id = serializers.CharField(validators=[validate_customer_id])
    quote_id = serializers.CharField(max_length=100)
    currency = serializers.CharField(max_length=10)
    address = serializers.CharField(max_length=100, trim_whitespace=True)
    network = serializers.ChoiceField(choices=NETWORK_CHOICES, default="polygon")

    def validate_currency(self, value: str) -> str:
        currency = value.strip().upper()
        if currency not in STABLECOIN_CURRENCIES:
            raise serializers.ValidationError("currency must be a supported stablecoin.")
        return currency

    def validate(self, attrs):
        validate_wallet_address(attrs["address"], attrs["network"])
        return attrs


class OfframpSerializer(serializers.Serializer):
    customer_id = serializers.CharField(validators=[validate_customer_id])
    quote_id = serializers.CharField(max_length=100)
    party = serializers.ChoiceField(
        choices=PARTY_CHOICES,
        default="1st",
        required=False,
    )

    target_currency = serializers.CharField(max_length=10)
    bank_code = serializers.CharField(max_length=50, trim_whitespace=True)
    account_number = serializers.CharField(max_length=34, trim_whitespace=True)
    account_name = serializers.CharField(min_length=2, max_length=100, trim_whitespace=True)

    source_currency = serializers.CharField(max_length=10)
    source_address = serializers.CharField(max_length=100, trim_whitespace=True)
    source_network = serializers.ChoiceField(choices=NETWORK_CHOICES, default="polygon")

    def validate_target_currency(self, value: str) -> str:
        currency = value.strip().upper()
        if currency not in FIAT_CURRENCIES:
            raise serializers.ValidationError("target_currency must be a supported fiat currency.")
        return currency

    def validate_source_currency(self, value: str) -> str:
        currency = value.strip().upper()
        if currency not in STABLECOIN_CURRENCIES:
            raise serializers.ValidationError("source_currency must be a supported stablecoin.")
        return currency

    def validate(self, attrs):
        if attrs["target_currency"] == "NGN":
            if not re.fullmatch(r"\d{10}", attrs["account_number"]):
                raise serializers.ValidationError(
                    {"account_number": "NGN account numbers must be exactly 10 digits."}
                )

        try:
            validate_wallet_address(attrs["source_address"], attrs["source_network"])
        except serializers.ValidationError as exc:
            raise serializers.ValidationError({"source_address": exc.detail["address"]})

        return attrs


# --- Local DB Output Serializers ---

class BridgeCustomerSerializer(serializers.ModelSerializer):
    class Meta:
        model = BridgeCustomer
        fields = [
            "id",
            "bridge_id",
            "customer_type",
            "name",
            "first_name",
            "last_name",
            "email",
            "phone",
            "address",
            "country",
            "created_at",
            "updated_at",
        ]


class BridgeQuoteSerializer(serializers.ModelSerializer):
    is_expired = serializers.BooleanField(read_only=True)

    class Meta:
        model = BridgeQuote
        fields = [
            "id",
            "bridge_id",
            "customer_bridge_id",
            "transaction_type",
            "source_amount",
            "source_currency",
            "target_amount",
            "target_currency",
            "rate",
            "payment_method",
            "payout_method",
            "network",
            "processor_fee",
            "vat",
            "amount_expected",
            "expires_at",
            "is_expired",
            "created_at",
            "updated_at",
        ]


class BridgeTransactionSerializer(serializers.ModelSerializer):
    class Meta:
        model = BridgeTransaction
        fields = [
            "id",
            "bridge_id",
            "customer_bridge_id",
            "quote_bridge_id",
            "reference_id",
            "event_id",
            "transaction_type",
            "status",
            "state",
            "source_amount",
            "source_currency",
            "target_amount",
            "target_currency",
            "rate",
            "amount_expected",
            "processor_fee",
            "network",
            "transaction_hash",
            "deposit_details",
            "payout_details",
            "source_wallet",
            "bridge_created_at",
            "bridge_updated_at",
            "created_at",
            "updated_at",
        ]