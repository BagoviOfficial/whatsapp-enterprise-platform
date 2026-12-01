from django.contrib import admin

from .models import Integration, IntegrationCredential


@admin.register(Integration)
class IntegrationAdmin(admin.ModelAdmin):
    list_display = ("display_name", "provider", "scope", "status", "updated_at")
    list_filter = ("provider", "status")
    search_fields = ("display_name", "provider", "slug")
    readonly_fields = ("id", "organisation", "provider", "slug", "config", "created_at", "updated_at", "created_by", "updated_by")


    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.display(description="Scope")
    def scope(self, obj):
        return obj.scope


@admin.register(IntegrationCredential)
class IntegrationCredentialAdmin(admin.ModelAdmin):
    list_display = ("integration", "key_version", "updated_at")
    readonly_fields = ("integration", "key_version", "updated_at")
    fields = ("integration", "key_version", "updated_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def get_queryset(self, request):
        return super().get_queryset(request).defer("encrypted_payload")
