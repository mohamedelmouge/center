"""The API's CORS answer must name every header the phone apps send."""
from django.test import TestCase


class CorsHeaderTests(TestCase):
    def test_the_device_header_is_allowed(self):
        response = self.client.options(
            "/api/manage/home/",
            HTTP_ORIGIN="http://127.0.0.1:8000",
            HTTP_ACCESS_CONTROL_REQUEST_HEADERS="x-device-id, authorization",
        )
        allowed = response["Access-Control-Allow-Headers"]
        self.assertIn("X-Device-Id", allowed)
        self.assertIn("Authorization", allowed)

    def test_the_token_header_is_still_allowed(self):
        response = self.client.get("/api/ping/", HTTP_ORIGIN="null")
        self.assertIn("X-Api-Token", response["Access-Control-Allow-Headers"])
        self.assertEqual(response["Access-Control-Allow-Origin"], "*")
