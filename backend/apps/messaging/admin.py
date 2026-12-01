from django.contrib import admin

from .models import MessagingPolicy, OutboundMessage, WebhookEvent, WhatsAppConsent, WhatsAppContact, WhatsAppTemplate


class ReadOnlyAdmin(admin.ModelAdmin):
    def has_view_permission(self, request, obj=None):
        return True

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(MessagingPolicy)
class MessagingPolicyAdmin(ReadOnlyAdmin):
    list_display = ("organisation", "enabled", "require_opt_in", "allow_marketing", "updated_at")
    list_filter = ("enabled", "require_opt_in", "allow_marketing")
    readonly_fields = tuple(field.name for field in MessagingPolicy._meta.fields)


@admin.register(WhatsAppContact)
class WhatsAppContactAdmin(ReadOnlyAdmin):
    list_display = ("wa_id", "organisation", "integration", "last_inbound_at")
    search_fields = ("wa_id", "display_name")
    readonly_fields = tuple(field.name for field in WhatsAppContact._meta.fields)


@admin.register(WhatsAppConsent)
class WhatsAppConsentAdmin(ReadOnlyAdmin):
    list_display = ("contact", "purpose", "status", "source", "updated_at")
    list_filter = ("purpose", "status")
    readonly_fields = tuple(field.name for field in WhatsAppConsent._meta.fields)


@admin.register(WhatsAppTemplate)
class WhatsAppTemplateAdmin(ReadOnlyAdmin):
    list_display = ("name", "organisation", "language", "category", "status")
    list_filter = ("category", "status", "language")
    search_fields = ("name", "provider_template_id")
    readonly_fields = tuple(field.name for field in WhatsAppTemplate._meta.fields)


@admin.register(WebhookEvent)
class WebhookEventAdmin(ReadOnlyAdmin):
    list_display = ("event_type", "organisation", "integration", "status", "received_at")
    list_filter = ("status", "event_type")
    search_fields = ("event_key", "external_message_id", "wa_id")
    readonly_fields = tuple(field.name for field in WebhookEvent._meta.fields)


@admin.register(OutboundMessage)
class OutboundMessageAdmin(ReadOnlyAdmin):
    list_display = ("id", "organisation", "integration", "status", "attempt_count", "created_at")
    list_filter = ("status", "purpose", "created_at")
    search_fields = ("idempotency_key", "provider_message_id")
    readonly_fields = tuple(field.name for field in OutboundMessage._meta.fields if field.name != "body")
    exclude = ("body",)
