from django.contrib import admin

from .models import MessagingPolicy, WebhookEvent, WhatsAppConsent, WhatsAppContact, WhatsAppTemplate


@admin.register(MessagingPolicy)
class MessagingPolicyAdmin(admin.ModelAdmin):
    list_display = ("organisation", "enabled", "require_opt_in", "allow_marketing", "updated_at")
    list_filter = ("enabled", "require_opt_in", "allow_marketing")
    readonly_fields = ("updated_at",)


@admin.register(WhatsAppContact)
class WhatsAppContactAdmin(admin.ModelAdmin):
    list_display = ("wa_id", "organisation", "integration", "last_inbound_at")
    search_fields = ("wa_id", "display_name")
    readonly_fields = ("id", "created_at", "updated_at", "last_inbound_at", "last_inbound_message_id")


@admin.register(WhatsAppConsent)
class WhatsAppConsentAdmin(admin.ModelAdmin):
    list_display = ("contact", "purpose", "status", "source", "updated_at")
    list_filter = ("purpose", "status")
    readonly_fields = ("updated_at",)


@admin.register(WhatsAppTemplate)
class WhatsAppTemplateAdmin(admin.ModelAdmin):
    list_display = ("name", "organisation", "language", "category", "status")
    list_filter = ("category", "status", "language")
    search_fields = ("name", "provider_template_id")
    readonly_fields = ("updated_at",)


@admin.register(WebhookEvent)
class WebhookEventAdmin(admin.ModelAdmin):
    list_display = ("event_type", "organisation", "integration", "status", "received_at")
    list_filter = ("status", "event_type")
    search_fields = ("event_key", "external_message_id", "wa_id")
    readonly_fields = tuple(field.name for field in WebhookEvent._meta.fields)
    def has_add_permission(self, request):
        return False
    def has_change_permission(self, request, obj=None):
        return False
    def has_delete_permission(self, request, obj=None):
        return False
