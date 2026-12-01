from django.db import transaction
from django.utils.text import slugify
from rest_framework import serializers
from .models import Membership, Organisation

class OrganisationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Organisation
        fields = ("id", "name", "slug", "legal_name", "email", "phone_number", "status", "created_at")
        read_only_fields = ("id", "slug", "status", "created_at")

class OrganisationCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Organisation
        fields = ("id", "name", "slug", "legal_name", "email", "phone_number", "status", "created_at")
        read_only_fields = ("id", "slug", "status", "created_at")
    @transaction.atomic
    def create(self, validated_data):
        base = slugify(validated_data["name"])[:170] or "organisation"
        slug, suffix = base, 2
        while Organisation.objects.filter(slug=slug).exists():
            slug = f"{base}-{suffix}"
            suffix += 1
        organisation = Organisation.objects.create(**validated_data, slug=slug, status=Organisation.Status.ACTIVE)
        Membership.objects.create(organisation=organisation, user=self.context["request"].user, role=Membership.Role.OWNER, status=Membership.Status.ACTIVE)
        return organisation

class MembershipSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(source="user.email", read_only=True)
    first_name = serializers.CharField(source="user.first_name", read_only=True)
    last_name = serializers.CharField(source="user.last_name", read_only=True)
    class Meta:
        model = Membership
        fields = ("id", "email", "first_name", "last_name", "role", "status", "joined_at")
        read_only_fields = fields
