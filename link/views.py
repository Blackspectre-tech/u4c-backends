from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from . import serializers, services, utils
from .models import BridgeCustomer, BridgeQuote, BridgeTransaction

ALLOWED_PAYMENT_FILTERS = (
    "limit",
    "page",
    "sort",
    "sort_by",
    "type",
    "state",
    "customer_id",
    "created_after",
    "created_before",
    "decode",
)


# --- Ramps, Banks & Methods ---

class SupportedBanksView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, *args, **kwargs):
        currency = request.query_params.get("currency", "NGN")
        data, status_code = utils.get_supported_banks(currency)
        return Response(data, status=status_code)


class GetPaymentView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, *args, **kwargs):
        payment_id = request.query_params.get("payment_id")
        if not payment_id:
            return Response(
                {"error": "Missing required query param 'payment_id'"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        services.assert_user_owns_transaction(request.user, payment_id)

        decode = request.query_params.get("decode", "false").lower() == "true"
        data, status_code = utils.get_payment(payment_id, decode)

        if 200 <= status_code < 300:
            services.update_existing_transaction(data)

        return Response(data, status=status_code)


class PaymentListView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, *args, **kwargs):
        filters = {
            key: request.query_params[key]
            for key in ALLOWED_PAYMENT_FILTERS
            if key in request.query_params
        }

        if "customer_id" in filters:
            services.assert_user_owns_customer(request.user, filters["customer_id"])

        response_data, status_code = utils.list_payments(**filters)
        return Response(response_data, status=status_code)


class InitiateOnrampView(generics.GenericAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = serializers.OnrampSerializer

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        # Enforce registration and ownership before calling Bridge
        services.assert_user_owns_customer(request.user, data["customer_id"])
        services.assert_user_owns_quote(
            request.user,
            data["quote_id"],
            customer_id=data["customer_id"],
        )

        payout_details = {
            "type": "stablecoin",
            "currency": data["currency"],
            "details": {
                "address": data["address"],
                "network": data["network"],
            },
        }
        payload = {
            "customer_id": data["customer_id"],
            "quote_id": data["quote_id"],
            "payment_details": payout_details,
        }
        response_data, status_code = utils.initiate_onramp(payload)

        if 200 <= status_code < 300:
            services.save_transaction(
                response_data,
                user=request.user,
                transaction_type=BridgeTransaction.TransactionType.ONRAMP,
                customer_bridge_id=data["customer_id"],
                quote_bridge_id=data["quote_id"],
                payout_details=payout_details,
            )

        return Response(response_data, status=status_code)


class InitiateOfframpView(generics.GenericAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = serializers.OfframpSerializer

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        # Enforce registration and ownership before calling Bridge
        services.assert_user_owns_customer(request.user, data["customer_id"])
        services.assert_user_owns_quote(
            request.user,
            data["quote_id"],
            customer_id=data["customer_id"],
        )

        payout_details = {
            "type": "bank_transfer",
            "currency": data["target_currency"],
            "details": {
                "bank_code": data["bank_code"],
                "account_number": data["account_number"],
                "account_name": data["account_name"],
            },
        }
        source_wallet = {
            "currency": data["source_currency"],
            "address": data["source_address"],
            "network": data["source_network"],
        }
        payload = {
            "customer_id": data["customer_id"],
            "quote_id": data["quote_id"],
            "party": data.get("party", "1st"),
            "payment_details": payout_details,
            "source_wallet": source_wallet,
        }
        response_data, status_code = utils.initiate_offramp(payload)

        if 200 <= status_code < 300:
            services.save_transaction(
                response_data,
                user=request.user,
                transaction_type=BridgeTransaction.TransactionType.OFFRAMP,
                customer_bridge_id=data["customer_id"],
                quote_bridge_id=data["quote_id"],
                payout_details=payout_details,
                source_wallet=source_wallet,
            )

        return Response(response_data, status=status_code)


# --- Customers ---

class ListCustomersView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, *args, **kwargs):
        limit = request.query_params.get("limit", 25)
        page = request.query_params.get("page", 1)
        data, status_code = utils.list_customers(limit, page)
        return Response(data, status=status_code)


class GetCustomerView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, *args, **kwargs):
        customer_id = request.query_params.get("customer_id")
        if not customer_id:
            return Response(
                {"error": "Missing required query param 'customer_id'"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        services.assert_user_owns_customer(request.user, customer_id)

        data, status_code = utils.get_customer(customer_id)
        return Response(data, status=status_code)


class CustomerOnboardingView(generics.GenericAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = serializers.CustomerOboardingSerializer

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        payload = {
            "type": data.get("type", "retail"),
            "details": {
                "first_name": data["first_name"],
                "last_name": data["last_name"],
                "email": data["email"],
                "phone": data["phone"],
            },
        }
        response_data, status_code = utils.add_customer(payload)

        if 200 <= status_code < 300:
            services.save_customer(response_data, user=request.user)

        return Response(response_data, status=status_code)


# --- Quotes ---

class GetQuoteView(generics.GenericAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = serializers.GetQuoteSerializer

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        validated = serializer.validated_data

        # Enforce registration and ownership before calling Bridge
        services.assert_user_owns_customer(request.user, validated["customer_id"])

        response_data, status_code = utils.get_quote(validated)

        if 200 <= status_code < 300:
            services.save_quote(
                response_data,
                user=request.user,
                customer_bridge_id=validated["customer_id"],
            )

        return Response(response_data, status=status_code)


class RefreshQuoteView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, *args, **kwargs):
        quote_id = request.query_params.get("quote_id")
        if not quote_id:
            return Response(
                {"error": "Missing required query param 'quote_id'"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        services.assert_user_owns_quote(request.user, quote_id)

        data, status_code = utils.refresh_quote(quote_id)

        if 200 <= status_code < 300:
            services.save_quote(data, user=request.user)

        return Response(data, status=status_code)


# --- Local DB Endpoints (For Frontend to Fetch Logged-in User's Saved IDs & Records) ---

class UserBridgeCustomersView(generics.ListAPIView):
    """Returns the logged-in user's saved Bridge customer profile(s) & IDs."""
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = serializers.BridgeCustomerSerializer

    def get_queryset(self):
        return BridgeCustomer.objects.filter(user=self.request.user)


class UserBridgeQuotesView(generics.ListAPIView):
    """Returns the logged-in user's saved quotes."""
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = serializers.BridgeQuoteSerializer

    def get_queryset(self):
        return BridgeQuote.objects.filter(user=self.request.user)


class UserBridgeTransactionsView(generics.ListAPIView):
    """Returns the logged-in user's saved onramp/offramp transactions."""
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = serializers.BridgeTransactionSerializer

    def get_queryset(self):
        qs = BridgeTransaction.objects.filter(user=self.request.user)
        if tx_type := self.request.query_params.get("type"):
            qs = qs.filter(transaction_type=tx_type)
        if tx_status := self.request.query_params.get("status"):
            qs = qs.filter(status=tx_status)
        if state := self.request.query_params.get("state"):
            qs = qs.filter(state=state)
        return qs