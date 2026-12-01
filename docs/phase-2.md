# Phase 2 — Identity, Organisations and Access Control

## Delivered source components

1. **Custom user model:** UUID primary key and unique email login, with Django password hashing and password validators in public registration.
2. **Organisation management:** organisation records, generated unique slugs and atomic owner membership creation.
3. **Platform Super Administrator:** Django superuser privilege is separate from organisation roles and can access tenant administration endpoints.
4. **Organisation roles:** owner, administrator, supervisor, agent and analyst roles, with a capability map in organisations/rbac.py.
5. **Tenant boundaries:** organisation list/detail queries are scoped to active membership; member and invitation operations require manager permission or platform superuser access.
6. **Invitation workflow:** random one-time invitation tokens, SHA-256 digest storage, 72-hour expiry, invited-email matching and account activation/creation on acceptance.
7. **Audit logging:** central audit service records organisation creation, invitations and invitation acceptance. Django admin exposes audit events as read-only records.
8. **Tests:** tests cover email normalisation, superuser invariants, organisation ownership, tenant member-list isolation, role capabilities and audit-event immutability.

## Role capability matrix

| Capability | Owner | Admin | Supervisor | Agent | Analyst |
| --- | --- | --- | --- | --- | --- |
| Manage organisation | Yes | Yes | No | No | No |
| Manage members | Yes | Yes | No | No | No |
| Manage integrations | Yes | Yes | No | No | No |
| View inbox | Yes | Yes | Yes | Yes | Yes |
| Reply to conversations | Yes | Yes | Yes | Yes | No |
| Assign conversations | Yes | Yes | Yes | No | No |
| Manage contacts | Yes | Yes | No | No | No |
| Manage campaigns | Yes | Yes | No | No | No |
| View reports | Yes | Yes | Yes | No | Yes |
| View audit events | Yes | Yes | No | No | No |

Platform Super Administrators bypass organisation capability checks. This role is granted only through Django's superuser provisioning path; public registration cannot grant staff or superuser flags.

## Important implementation notes

- Public registration deliberately creates inactive accounts. Invitation acceptance is currently the account activation path.
- The invitation endpoint returns a raw token once; an email delivery service has not yet been connected. Do not expose this endpoint response to untrusted logs or analytics.
- The audit model blocks normal instance updates/deletes and the admin UI is read-only. This is not tamper-proof against direct database access; production must export audit events to protected central logging.
- The capability map is groundwork for subsequent feature endpoints. Each new endpoint must explicitly apply the appropriate capability check and organisation-scoped queryset.

## Migration and CI verification

Permanent initial migrations are committed for the custom user, organisation, membership, invitation and audit models. The GitHub Actions backend job now checks that model state matches committed migrations, applies all migrations against PostgreSQL 17, and runs the Django test suite. The frontend job installs dependencies and completes a React production build.

The latest verified workflow run completed successfully: [Application CI](https://github.com/BagoviOfficial/whatsapp-enterprise-platform/actions/runs/46675898772).

## Outstanding before Phase 2 can be called complete
- Add email verification and transactional invitation email delivery.
- Add MFA for platform Super Administrators.
- Add an operational bootstrap procedure for the first platform Super Administrator.
- Add security tests for invitation expiry, replay, wrong-email acceptance, role escalation and cross-tenant object access.
- Review audit retention, access and external immutable log shipping.
