from django.contrib import admin
from .models import BridgeCustomer, BridgeQuote, BridgeTransaction


class ImmutableBridgeAdmin(admin.ModelAdmin):
    """
    Strictly read-only admin base class.
    Blocks add, edit, and delete permissions for all users, including superusers.
    """

    actions = None

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def get_readonly_fields(self, request, obj=None):
        return [field.name for field in self.model._meta.fields]


@admin.register(BridgeCustomer)
class BridgeCustomerAdmin(ImmutableBridgeAdmin):
    list_display = (
        "bridge_id",
        "user",
        "customer_type",
        "name",
        "email",
        "phone",
        "created_at",
    )
    list_filter = ("customer_type", "country", "created_at")
    search_fields = ("bridge_id", "name", "email", "phone", "user__email")
    ordering = ("-created_at",)


@admin.register(BridgeQuote)
class BridgeQuoteAdmin(ImmutableBridgeAdmin):
    list_display = (
        "bridge_id",
        "user",
        "transaction_type",
        "source_amount",
        "source_currency",
        "target_amount",
        "target_currency",
        "rate",
        "network",
        "expires_at",
        "created_at",
    )
    list_filter = ("transaction_type", "source_currency", "target_currency", "network", "created_at")
    search_fields = ("bridge_id", "customer_bridge_id", "user__email")
    ordering = ("-created_at",)


@admin.register(BridgeTransaction)
class BridgeTransactionAdmin(ImmutableBridgeAdmin):
    list_display = (
        "bridge_id",
        "user",
        "transaction_type",
        "status",
        "state",
        "source_amount",
        "source_currency",
        "target_amount",
        "target_currency",
        "network",
        "created_at",
    )
    list_filter = (
        "transaction_type",
        "status",
        "state",
        "source_currency",
        "target_currency",
        "network",
        "created_at",
    )
    search_fields = (
        "bridge_id",
        "reference_id",
        "event_id",
        "customer_bridge_id",
        "quote_bridge_id",
        "transaction_hash",
        "user__email",
    )
    ordering = ("-created_at",)