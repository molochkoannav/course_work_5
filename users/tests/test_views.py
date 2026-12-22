from django.contrib import admin
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APITestCase

from users.admin import CustomUserAdmin, CustomUserChangeForm, CustomUserCreationForm

User = get_user_model()


class RegisterViewTests(APITestCase):
    def setUp(self):
        self.url = reverse("users:register")

    def test_register_returns_tokens_and_creates_user(self):
        response = self.client.post(
            self.url,
            {"email": "new@example.com", "password": "StrongPass123!"},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["user"]["email"], "new@example.com")
        self.assertNotIn("password", response.data["user"])
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)
        self.assertTrue(User.objects.filter(email="new@example.com").exists())

    def test_register_invalid_payload(self):
        response = self.client.post(
            self.url, {"email": "not-an-email", "password": ""}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("email", response.data)
        self.assertIn("password", response.data)

    def test_register_duplicate_email(self):
        User.objects.create_user("user@example.com", "StrongPass123!")
        response = self.client.post(
            self.url,
            {"email": "user@example.com", "password": "StrongPass123!"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("email", response.data)


class TokenViewsTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user("user@example.com", "StrongPass123!")
        self.login_url = reverse("users:login")
        self.refresh_url = reverse("users:token_refresh")

    def test_login_returns_jwt_pair(self):
        response = self.client.post(
            self.login_url,
            {"email": "user@example.com", "password": "StrongPass123!"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)
        self.refresh_token = response.data["refresh"]

    def test_login_invalid_credentials(self):
        response = self.client.post(
            self.login_url,
            {"email": "user@example.com", "password": "WrongPassword!"},
            format="json",
        )
        self.assertEqual(response.status_code, 401)

    def test_refresh_token(self):
        login = self.client.post(
            self.login_url,
            {"email": "user@example.com", "password": "StrongPass123!"},
            format="json",
        )
        response = self.client.post(
            self.refresh_url, {"refresh": login.data["refresh"]}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("access", response.data)

    def test_refresh_invalid_token(self):
        response = self.client.post(
            self.refresh_url, {"refresh": "invalid.token.value"}, format="json"
        )
        self.assertEqual(response.status_code, 401)

    def test_access_token_authenticates_request(self):
        login = self.client.post(
            self.login_url,
            {"email": "user@example.com", "password": "StrongPass123!"},
            format="json",
        )
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {login.data['access']}")
        response = self.client.get(reverse("users:user-list"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["email"], "user@example.com")


class UserViewSetTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user("user@example.com", "StrongPass123!")
        self.other = User.objects.create_user("other@example.com", "StrongPass123!")
        self.list_url = reverse("users:user-list")
        self.client.force_authenticate(self.user)

    def test_list_returns_only_current_user(self):
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["id"], self.user.pk)

    def test_retrieve_self(self):
        response = self.client.get(reverse("users:user-detail", args=[self.user.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["email"], self.user.email)

    def test_retrieve_other_user_not_found(self):
        response = self.client.get(reverse("users:user-detail", args=[self.other.pk]))
        self.assertEqual(response.status_code, 404)


class UserAdminTests(TestCase):
    def test_admin_registration_and_forms(self):
        self.assertIsInstance(admin.site._registry[User], CustomUserAdmin)
        self.assertIs(CustomUserAdmin.add_form, CustomUserCreationForm)
        self.assertIs(CustomUserAdmin.form, CustomUserChangeForm)
        self.assertEqual(CustomUserCreationForm.Meta.fields, ("email",))
        form = CustomUserCreationForm(
            data={
                "email": "admin@example.com",
                "password1": "StrongPass123!",
                "password2": "StrongPass123!",
            }
        )
        self.assertTrue(form.is_valid(), form.errors)
