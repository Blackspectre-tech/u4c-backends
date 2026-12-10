# # Create your models here.
# from django.db import models
# from django.contrib.auth import get_user_model
# from accounts.models import Wallet

# User = get_user_model()



# class LinkioTransaction(models.Model):
#     class TransactionType(models.TextChoices):
#         ONRAMP = 'ONRAMP', 'Onramp (Buy)'
#         OFFRAMP = 'OFFRAMP', 'Offramp (Sell)'

#     class Status(models.TextChoices):
#         PENDING = 'PENDING', 'Pending'
#         PROCESSING = 'PROCESSING', 'Processing' # Added this
#         SUCCESSFUL = 'SUCCESSFUL', 'Successful'
#         FAILED = 'FAILED', 'Failed'

#     # Linkio returns both. It's best to save both.
#     transaction_id = models.CharField(max_length=100, unique=True, db_index=True)
#     reference = models.CharField(max_length=100, unique=True, db_index=True)
    
#     transaction_type = models.CharField(max_length=20, choices=TransactionType.choices)
    
#     # Store exact strings like "15000 NGN" and "10.89 USDC"
#     amount = models.CharField(max_length=50)
#     payout_amount = models.CharField(max_length=50, null=True, blank=True)
    
#     # Store the exchange rate used
#     rate = models.DecimalField(max_digits=20, decimal_places=4, null=True, blank=True)
    
#     # The user's destination (Wallet for Onramp, Bank for Offramp)
#     wallet = models.ForeignKey(Wallet,related_name='link_transactions', blank=True,null=True, on_delete=models.CASCADE)
#     user_bank_name = models.CharField(max_length=100, null=True, blank=True)
#     user_account_number = models.CharField(max_length=50, null=True, blank=True)
    
#     # LINKIO'S Bank Details (Crucial for Onramp: User needs to transfer money here)
#     link_account_name = models.CharField(max_length=255, null=True, blank=True)
#     link_account_number = models.CharField(max_length=50, null=True, blank=True)
#     link_bank_name = models.CharField(max_length=100, null=True, blank=True)

#     status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
#     webhook_data = models.JSONField(null=True, blank=True) 
    
#     created_at = models.DateTimeField(auto_now_add=True)
#     updated_at = models.DateTimeField(auto_now=True)

#     def __str__(self):
#         return f"{self.transaction_type} | {self.reference} | {self.status}"


import uuid
from django.conf import settings
from django.db import models
from django.utils import timezone


class BridgeCustomer(models.Model):
    class CustomerType(models.TextChoices):
        RETAIL = "retail", "Retail"
        BUSINESS = "business", "Business"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="bridge_customers",
    )
    bridge_id = models.CharField(max_length=100, unique=True, db_index=True)
    customer_type = models.CharField(
        max_length=20,
        choices=CustomerType.choices,
        default=CustomerType.RETAIL,
    )
    name = models.CharField(max_length=255)
    first_name = models.CharField(max_length=100, blank=True, default="")
    last_name = models.CharField(max_length=100, blank=True, default="")
    email = models.EmailField(db_index=True)
    phone = models.CharField(max_length=30, blank=True, default="")
    address = models.TextField(null=True, blank=True)
    country = models.CharField(max_length=100, null=True, blank=True)
    request_id = models.CharField(max_length=100, blank=True, default="")
    metadata = models.JSONField(default=dict, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name} ({self.bridge_id})"


class BridgeQuote(models.Model):
    class TransactionType(models.TextChoices):
        ONRAMP = "onramp", "Onramp"
        OFFRAMP = "offramp", "Offramp"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="bridge_quotes",
    )
    customer = models.ForeignKey(
        BridgeCustomer,
        on_delete=models.SET_NULL,
        related_name="quotes",
        null=True,
        blank=True,
    )
    bridge_id = models.CharField(max_length=100, unique=True, db_index=True)
    customer_bridge_id = models.CharField(max_length=100, blank=True, default="", db_index=True)
    transaction_type = models.CharField(max_length=20, choices=TransactionType.choices)

    source_amount = models.DecimalField(max_digits=20, decimal_places=8)
    source_currency = models.CharField(max_length=10)
    target_amount = models.DecimalField(max_digits=20, decimal_places=8)
    target_currency = models.CharField(max_length=10)
    rate = models.DecimalField(max_digits=20, decimal_places=8)

    payment_method = models.CharField(max_length=50, blank=True, default="")
    payout_method = models.CharField(max_length=50, blank=True, default="")
    network = models.CharField(max_length=30, blank=True, default="")

    processor_fee = models.DecimalField(max_digits=20, decimal_places=8, null=True, blank=True)
    vat = models.DecimalField(max_digits=20, decimal_places=8, null=True, blank=True)
    amount_expected = models.DecimalField(max_digits=20, decimal_places=8, null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    @property
    def is_expired(self) -> bool:
        if not self.expires_at:
            return False
        return timezone.now() >= self.expires_at

    def __str__(self):
        return f"{self.bridge_id} ({self.source_amount} {self.source_currency} -> {self.target_amount} {self.target_currency})"


class BridgeTransaction(models.Model):
    class TransactionType(models.TextChoices):
        ONRAMP = "onramp", "Onramp"
        OFFRAMP = "offramp", "Offramp"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="bridge_transactions",
    )
    customer = models.ForeignKey(
        BridgeCustomer,
        on_delete=models.SET_NULL,
        related_name="transactions",
        null=True,
        blank=True,
    )
    quote = models.ForeignKey(
        BridgeQuote,
        on_delete=models.SET_NULL,
        related_name="transactions",
        null=True,
        blank=True,
    )

    bridge_id = models.CharField(max_length=100, unique=True, db_index=True)
    customer_bridge_id = models.CharField(max_length=100, blank=True, default="", db_index=True)
    quote_bridge_id = models.CharField(max_length=100, blank=True, default="", db_index=True)
    reference_id = models.CharField(max_length=100, blank=True, default="", db_index=True)
    event_id = models.CharField(max_length=100, blank=True, default="")

    transaction_type = models.CharField(max_length=20, choices=TransactionType.choices)
    status = models.CharField(max_length=30, default="pending", db_index=True)
    state = models.CharField(max_length=50, default="initiated", db_index=True)

    source_amount = models.DecimalField(max_digits=20, decimal_places=8, null=True, blank=True)
    source_currency = models.CharField(max_length=10, blank=True, default="")
    target_amount = models.DecimalField(max_digits=20, decimal_places=8, null=True, blank=True)
    target_currency = models.CharField(max_length=10, blank=True, default="")
    rate = models.DecimalField(max_digits=20, decimal_places=8, null=True, blank=True)
    amount_expected = models.DecimalField(max_digits=20, decimal_places=8, null=True, blank=True)
    processor_fee = models.DecimalField(max_digits=20, decimal_places=8, null=True, blank=True)

    network = models.CharField(max_length=30, blank=True, default="")
    transaction_hash = models.CharField(max_length=255, blank=True, default="")

    deposit_details = models.JSONField(default=dict, blank=True)
    payout_details = models.JSONField(default=dict, blank=True)
    source_wallet = models.JSONField(default=dict, blank=True)

    bridge_created_at = models.DateTimeField(null=True, blank=True)
    bridge_updated_at = models.DateTimeField(null=True, blank=True)
    raw_response = models.JSONField(default=dict, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.bridge_id} | {self.transaction_type} | {self.status}/{self.state}"