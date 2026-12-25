"""A refusal from any layer is the JSON shape the apps already understand."""
from django.test import TestCase, override_settings

from center.models.center import Center


class ApiErrorShapeTests(TestCase):
    def setUp(self):
        Center.get()

    @override_settings(DATA_UPLOAD_MAX_MEMORY_SIZE=1024)
    def test_an_oversized_body_is_json_not_a_django_page(self):
        body = b'{"username": "' + b"x" * 4096 + b'", "password": "x"}'
        response = self.client.post(
            "/api/manage/login/", body, content_type="application/json"
        )
        self.assertEqual(response.status_code, 413)
        self.assertEqual(response.json()["code"], "too_big")

    @override_settings(DATA_UPLOAD_MAX_MEMORY_SIZE=1024)
    def test_a_panel_page_keeps_djangos_own_answer(self):
        response = self.client.post("/manage/money/", b"x" * 4096, content_type="text/plain")
        self.assertNotEqual(response.status_code, 413)
