"""The app's server address: set on the server, never on the phone."""
from django.contrib.auth import get_user_model
from django.test import TestCase

from api.models.token import ApiToken
from center.models.center import Center

User = get_user_model()


class ServerAddressTests(TestCase):
    def setUp(self):
        self.manager = User.objects.create_user(username="m", password="Manager!2026", is_staff=True)
        self.token = ApiToken.objects.create(key="t", user=self.manager).key

    def snapshot(self):
        return self.client.get(
            "/api/manage/sync/", HTTP_AUTHORIZATION="Bearer " + self.token
        ).json()

    def test_the_default_address_is_the_center_one(self):
        self.assertEqual(Center.get().api_base, "http://192.168.1.6:8000")
        self.assertEqual(self.snapshot()["server_base"], "http://192.168.1.6:8000")

    def test_changing_it_in_the_settings_page_reaches_the_app_on_the_next_sync(self):
        self.client.force_login(self.manager)
        response = self.client.post(
            "/manage/settings/",
            {"name": "السنتر", "owner": "محمد", "currency": "جنيه", "phone_code": "20",
             "code_start": "1001", "api_base": "http://192.168.1.9:8000"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.snapshot()["server_base"], "http://192.168.1.9:8000")

    def test_the_settings_page_prints_the_scannable_code(self):
        self.client.force_login(self.manager)
        body = self.client.get("/manage/settings/").content.decode()
        self.assertIn("SRV:192.168.1.6:8000", body)
        self.assertIn("<svg", body)
