from django.urls import path
from .views import AcceptInvitationView, InviteMemberView, MembershipListView, OrganisationDetailView, OrganisationListCreateView

urlpatterns = [
    path("", OrganisationListCreateView.as_view(), name="organisation-list-create"),
    path("invitations/accept/", AcceptInvitationView.as_view(), name="invitation-accept"),
    path("<uuid:organisation_id>/", OrganisationDetailView.as_view(), name="organisation-detail"),
    path("<uuid:organisation_id>/members/", MembershipListView.as_view(), name="organisation-members"),
    path("<uuid:organisation_id>/invitations/", InviteMemberView.as_view(), name="organisation-invite"),
]
