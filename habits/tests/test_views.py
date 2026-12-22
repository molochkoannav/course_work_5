from django.urls import reverse
from rest_framework.test import APIClient, APITestCase

from habits.models import Habit
from habits.pagination import HabitPagination
from habits.permissions import IsOwnerOrReadOnly
from habits.tests.helpers import create_habit, create_user, habit_data


class HabitPermissionsTests(APITestCase):
    def setUp(self):
        self.owner = create_user()
        self.other = create_user("other@example.com")
        self.permission = IsOwnerOrReadOnly()

    def request(self, method, user):
        client = APIClient()
        client.force_authenticate(user=user)
        return client.generic(method, "/habits/").wsgi_request

    def test_safe_method_allows_public_habit_to_others(self):
        habit = create_habit(self.owner, public=True)
        self.assertTrue(
            self.permission.has_object_permission(
                self.request("GET", self.other), None, habit
            )
        )

    def test_safe_method_denies_private_habit_to_others(self):
        habit = create_habit(self.owner, public=False)
        self.assertFalse(
            self.permission.has_object_permission(
                self.request("GET", self.other), None, habit
            )
        )

    def test_safe_method_allows_owner(self):
        habit = create_habit(self.owner)
        self.assertTrue(
            self.permission.has_object_permission(
                self.request("GET", self.owner), None, habit
            )
        )

    def test_unsafe_method_allows_owner_only(self):
        habit = create_habit(self.owner, public=True)
        self.assertTrue(
            self.permission.has_object_permission(
                self.request("DELETE", self.owner), None, habit
            )
        )
        self.assertFalse(
            self.permission.has_object_permission(
                self.request("PATCH", self.other), None, habit
            )
        )


class HabitPaginationTests(APITestCase):
    def test_default_and_max_limit(self):
        self.assertEqual(HabitPagination.default_limit, 5)
        self.assertEqual(HabitPagination.max_limit, 5)


class HabitViewSetTests(APITestCase):
    def setUp(self):
        self.user = create_user()
        self.other = create_user("other@example.com")
        self.client = APIClient()
        self.list_url = reverse("habits:habits-list")

    def detail_url(self, pk):
        return reverse("habits:habits-detail", args=[pk])

    def payload(self, **overrides):
        data = habit_data(**overrides)
        data["time"] = data["time"].strftime("%H:%M:%S")
        return data

    def test_authentication_required(self):
        self.assertEqual(self.client.get(self.list_url).status_code, 401)
        self.assertEqual(
            self.client.post(self.list_url, self.payload()).status_code, 401
        )

    def test_list_returns_only_own_habits_with_pagination(self):
        for i in range(7):
            create_habit(self.user, name_habit=f"Моя {i}")
        create_habit(self.other, name_habit="Чужая")

        self.client.force_authenticate(self.user)
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, 200)
        data = response.data
        self.assertEqual(data["count"], 7)
        self.assertEqual(len(data["results"]), 5)
        self.assertIsNotNone(data["next"])
        self.assertIsNone(data["previous"])
        self.assertTrue(
            all(item["name_habit"].startswith("Моя") for item in data["results"])
        )

        second = self.client.get(self.list_url, {"offset": 5})
        self.assertEqual(len(second.data["results"]), 2)
        self.assertIsNone(second.data["next"])
        self.assertIsNotNone(second.data["previous"])

        capped = self.client.get(self.list_url, {"limit": 20})
        self.assertEqual(len(capped.data["results"]), 5)

    def test_create_habit_assigns_current_user(self):
        self.client.force_authenticate(self.user)
        response = self.client.post(self.list_url, self.payload(), format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(Habit.objects.count(), 1)
        self.assertEqual(Habit.objects.first().user, self.user)
        self.assertIsNotNone(response.data["next_reminder"])

    def test_create_habit_invalid_data(self):
        self.client.force_authenticate(self.user)
        response = self.client.post(
            self.list_url, self.payload(time_to_complete=500), format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("time_to_complete", response.data)

    def test_retrieve_own_habit(self):
        habit = create_habit(self.user)
        self.client.force_authenticate(self.user)
        response = self.client.get(self.detail_url(habit.pk))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["id"], habit.pk)

    def test_retrieve_other_user_habit_is_hidden(self):
        habit = create_habit(self.other, public=True)
        self.client.force_authenticate(self.user)
        response = self.client.get(self.detail_url(habit.pk))
        self.assertEqual(response.status_code, 404)

    def test_update_own_habit_put_and_patch(self):
        habit = create_habit(self.user)
        self.client.force_authenticate(self.user)
        put_data = self.payload(action="Полное обновление", public=True)
        put_response = self.client.put(
            self.detail_url(habit.pk), put_data, format="json"
        )
        self.assertEqual(put_response.status_code, 200)
        habit.refresh_from_db()
        self.assertEqual(habit.action, "Полное обновление")
        self.assertTrue(habit.public)

        patch_response = self.client.patch(
            self.detail_url(habit.pk), {"action": "Частичное обновление"}, format="json"
        )
        self.assertEqual(patch_response.status_code, 200)
        habit.refresh_from_db()
        self.assertEqual(habit.action, "Частичное обновление")

    def test_update_and_delete_other_user_habit_forbidden(self):
        habit = create_habit(self.other, public=True)
        self.client.force_authenticate(self.user)
        self.assertEqual(
            self.client.patch(
                self.detail_url(habit.pk), {"action": "Чужое"}, format="json"
            ).status_code,
            404,
        )
        self.assertEqual(self.client.delete(self.detail_url(habit.pk)).status_code, 404)
        self.assertTrue(Habit.objects.filter(pk=habit.pk).exists())

    def test_delete_own_habit(self):
        habit = create_habit(self.user)
        self.client.force_authenticate(self.user)
        response = self.client.delete(self.detail_url(habit.pk))
        self.assertEqual(response.status_code, 204)
        self.assertFalse(Habit.objects.filter(pk=habit.pk).exists())


class PublicHabitListViewTests(APITestCase):
    def setUp(self):
        self.user = create_user()
        self.other = create_user("other@example.com")
        self.client = APIClient()
        self.url = reverse("habits:public-habits")

    def test_authentication_required(self):
        self.assertEqual(self.client.get(self.url).status_code, 401)

    def test_only_public_habits_are_listed(self):
        create_habit(self.user, public=True, name_habit="Публичная 1")
        create_habit(self.other, public=True, name_habit="Публичная 2")
        create_habit(self.user, public=False, name_habit="Приватная")

        self.client.force_authenticate(self.user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 2)
        self.assertEqual(
            {item["name_habit"] for item in response.data["results"]},
            {"Публичная 1", "Публичная 2"},
        )

    def test_write_methods_are_not_allowed(self):
        self.client.force_authenticate(self.user)
        response = self.client.post(self.url, {}, format="json")
        self.assertEqual(response.status_code, 405)
