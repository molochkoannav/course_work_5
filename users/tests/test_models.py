from django.contrib.auth import get_user_model
from django.test import TestCase

from users.serializers import RegisterSerializer, UserSerializer

User = get_user_model()


class CustomUserModelTests(TestCase):
    def test_create_user(self):
        user = User.objects.create_user("User@Example.COM", "StrongPass123!")
        self.assertEqual(user.email, "User@example.com")
        self.assertTrue(user.check_password("StrongPass123!"))
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertEqual(str(user), "User@example.com")
        self.assertEqual(User.USERNAME_FIELD, "email")
        self.assertEqual(User.EMAIL_FIELD, "email")
        self.assertEqual(User.REQUIRED_FIELDS, [])

    def test_create_user_requires_email(self):
        with self.assertRaises(ValueError):
            User.objects.create_user("", "StrongPass123!")

    def test_create_superuser(self):
        admin = User.objects.create_superuser("admin@example.com", "StrongPass123!")
        self.assertTrue(admin.is_staff)
        self.assertTrue(admin.is_superuser)

    def test_create_superuser_rejects_invalid_flags(self):
        with self.assertRaises(ValueError):
            User.objects.create_superuser(
                "admin@example.com", "StrongPass123!", is_staff=False
            )
        with self.assertRaises(ValueError):
            User.objects.create_superuser(
                "admin@example.com", "StrongPass123!", is_superuser=False
            )

    def test_optional_profile_fields(self):
        user = User.objects.create_user(
            "profile@example.com",
            "StrongPass123!",
            phone_number="+79990000000",
            city="Москва",
        )
        self.assertEqual(user.phone_number, "+79990000000")
        self.assertEqual(user.city, "Москва")
        self.assertEqual(User._meta.verbose_name, "Пользователь")
        self.assertEqual(User._meta.verbose_name_plural, "Пользователи")


class UserSerializerTests(TestCase):
    def test_user_serializer_fields_are_read_only(self):
        user = User.objects.create_user("user@example.com", "StrongPass123!")
        serializer = UserSerializer(user)
        self.assertEqual(serializer.data, {"id": user.pk, "email": user.email})
        self.assertTrue(UserSerializer().fields["id"].read_only)
        self.assertTrue(UserSerializer().fields["email"].read_only)

    def test_register_serializer_creates_user_with_hashed_password(self):
        serializer = RegisterSerializer(
            data={"email": "new@example.com", "password": "StrongPass123!"}
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)
        user = serializer.save()
        self.assertEqual(user.email, "new@example.com")
        self.assertTrue(user.check_password("StrongPass123!"))
        self.assertNotIn("password", serializer.data)
        self.assertTrue(RegisterSerializer().fields["password"].write_only)

    def test_register_serializer_rejects_duplicate_email(self):
        User.objects.create_user("user@example.com", "StrongPass123!")
        serializer = RegisterSerializer(
            data={"email": "user@example.com", "password": "StrongPass123!"}
        )
        self.assertFalse(serializer.is_valid())
        self.assertIn("email", serializer.errors)
