from django.urls import path

from .policy_views import ConsentGrantView, ConsentRevokeView, MessagingPolicyView, TemplateRegisterView

urlpatterns = [
    path("policy/", MessagingPolicyView.as_view(), name="messaging-policy"),
    path("consents/", ConsentGrantView.as_view(), name="messaging-consent-grant"),
    path("consents/<int:consent_id>/revoke/", ConsentRevokeView.as_view(), name="messaging-consent-revoke"),
    path("templates/", TemplateRegisterView.as_view(), name="messaging-template-register"),
]
