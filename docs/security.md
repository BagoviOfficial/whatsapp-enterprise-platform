# Security Controls — Phase 2

## Identity and authentication
- Accounts use a unique email address as the login identifier.
- Passwords are stored using Django password hashers; plaintext passwords are never persisted.
- Public registration creates inactive accounts. Activation is an operational step until verified email delivery is configured.
- JWT access tokens expire after 10 minutes; refresh tokens rotate and are blacklisted after rotation.
- Platform administration is represented by Django superuser/staff flags, not an organisation membership role.

## Organisation isolation
- Users can access only organisations for which they have active membership, unless they are platform superusers.
- Organisation creation atomically creates an active OWNER membership for its creator.
- Membership is unique per user and organisation.
- Member listing and invitations require OWNER or ADMIN membership.
- Invitation acceptance requires an authenticated account with the invited email address.
- Invitation tokens are cryptographically random; only SHA-256 digests are stored; invitations expire after 72 hours and are single-use.

Client-supplied organisation IDs are selectors, never proof of authorisation. All future tenant-owned querysets must be scoped to active membership.

## Audit trail
Security-sensitive actions use a central audit service. Events are immutable through the model instance API and read-only in Django admin. Database administrators can still alter records; production should forward events to protected central logging or immutable storage.

## Before production
- Configure MFA for platform administrators.
- Add verified email delivery and account activation.
- Add rate limiting at the reverse proxy/WAF and monitor authentication anomalies.
- Configure secure key management and secret rotation.
- Review trusted proxy settings before accepting forwarded client IP headers.
- Run migrations, the complete test suite, dependency scanning and deployment checks.
- Configure backups and test restoration.
