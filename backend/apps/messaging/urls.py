from django.urls import path

from .webhooks import MetaWebhookView

urlpatterns = [
    path("meta/<uuid:integration_id>/", MetaWebhookView.as_view(), name="meta-whatsapp-webhook"),
]
