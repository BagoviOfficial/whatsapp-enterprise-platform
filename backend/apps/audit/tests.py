from django.test import TestCase
from .models import AuditEvent

class AuditEventTests(TestCase):
    def test_audit_events_cannot_be_updated_or_deleted(self):
        event = AuditEvent.objects.create(action="test.event")
        with self.assertRaises(ValueError): event.save()
        with self.assertRaises(ValueError): event.delete()
