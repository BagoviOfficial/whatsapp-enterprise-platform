from django.urls import path

from .outbound_views import OutboundMessageCreateView
from .policy_views import ConsentGrantView, ConsentRevokeView, MessagingPolicyView, TemplateRegisterView

urlpatterns = [
    path("policy/", MessagingPolicyView.as_view(), name="messaging-policy"),
    path("consents/", ConsentGrantView.as_view(), name="messaging-consent-grant"),
    path("consents/<int:consent_id>/revoke/", ConsentRevokeView.as_view(), name="messaging-consent-revoke"),
    path("templates/", TemplateRegisterView.as_view(), name="messaging-template-register"),
    path("messages/", OutboundMessageCreateView.as_view(), name="messaging-outbound-create"),
]
