from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path


def health(request):
    return JsonResponse({"status": "ok", "service": "bagovi-enterprise-platform"})


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health, name="health"),
    path("api/auth/", include("apps.accounts.urls")),
    path("api/organisations/", include("apps.organisations.urls")),
    path("api/integrations/", include("apps.integrations.urls")),
    path("api/webhooks/", include("apps.messaging.urls")),
    path("api/messaging/", include("apps.messaging.policy_urls")),
]
