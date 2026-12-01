from django.contrib import admin
from .models import Invitation, Membership, Organisation

class MembershipInline(admin.TabularInline):
    model = Membership
    extra = 0
    autocomplete_fields = ("user",)

@admin.register(Organisation)
class OrganisationAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "status", "created_at")
    list_filter = ("status",)
    search_fields = ("name", "slug", "email")
    inlines = (MembershipInline,)

@admin.register(Membership)
class MembershipAdmin(admin.ModelAdmin):
    list_display = ("user", "organisation", "role", "status", "joined_at")
    list_filter = ("role", "status")
    search_fields = ("user__email", "organisation__name")

@admin.register(Invitation)
class InvitationAdmin(admin.ModelAdmin):
    list_display = ("email", "organisation", "role", "expires_at", "accepted_at")
    readonly_fields = ("token_digest", "invited_by", "created_at", "accepted_at")
    search_fields = ("email", "organisation__name")
