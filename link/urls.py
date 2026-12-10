from django.urls import path
from . import views

urlpatterns = [
    # Banks
    path("banks/", views.SupportedBanksView.as_view(), name="supported-banks"),

    # Customers
    path("customers/", views.ListCustomersView.as_view(), name="list-customers"),
    path("customers/detail/", views.GetCustomerView.as_view(), name="get-customer"),
    path("customers/onboarding/", views.CustomerOnboardingView.as_view(), name="customer-onboarding"),

    # Quotes
    path("quotes/", views.GetQuoteView.as_view(), name="get-quote"),
    path("quotes/refresh/", views.RefreshQuoteView.as_view(), name="refresh-quote"),

    # Payments
    path("payments/", views.PaymentListView.as_view(), name="list-payments"),
    path("payments/detail/", views.GetPaymentView.as_view(), name="get-payment"),

    # Onramp & Offramp
    path("onramp/initiate/", views.InitiateOnrampView.as_view(), name="initiate-onramp"),
    path("offramp/initiate/", views.InitiateOfframpView.as_view(), name="initiate-offramp"),

    # Local DB records for the logged-in user
    path("me/customers/", views.UserBridgeCustomersView.as_view(), name="user-bridge-customers"),
    path("me/quotes/", views.UserBridgeQuotesView.as_view(), name="user-bridge-quotes"),
    path("me/transactions/", views.UserBridgeTransactionsView.as_view(), name="user-bridge-transactions"),
]