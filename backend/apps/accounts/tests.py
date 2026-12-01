from django.contrib.auth import get_user_model
from django.test import TestCase
User = get_user_model()

class UserModelTests(TestCase):
    def test_email_is_normalised(self):
        user = User.objects.create_user(email="Test.User@Example.COM", password="A-strong-test-password-123")
        self.assertEqual(user.email, "test.user@example.com")
    def test_superuser_requires_staff_and_superuser_flags(self):
        with self.assertRaises(ValueError):
            User.objects.create_superuser(email="root@example.com", password="A-strong-test-password-123", is_staff=False)
