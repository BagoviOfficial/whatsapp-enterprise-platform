from django.urls import path

from .views import (
    IntegrationCollectionView,
    IntegrationCredentialRotateView,
    IntegrationCredentialView,
    IntegrationDetailView,
)

urlpatterns = [
    path("", IntegrationCollectionView.as_view(), name="integration-collection"),
    path("<uuid:integration_id>/", IntegrationDetailView.as_view(), name="integration-detail"),
    path("<uuid:integration_id>/credentials/", IntegrationCredentialView.as_view(), name="integration-credentials"),
    path("<uuid:integration_id>/credentials/rotate/", IntegrationCredentialRotateView.as_view(), name="integration-credentials-rotate"),
]
