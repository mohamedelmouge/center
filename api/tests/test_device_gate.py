"""The device gate: nothing talks to the server without an approved phone."""
import json
from unittest import mock
from decimal import Decimal

from django.test import Client, TestCase, override_settings

from api import devices as device_rules
from api.models.device import STATUS_APPROVED, STATUS_PENDING,  Device
from api.models.token import ApiToken
from api.tokens import issue_token
from center.models.center import Center
from center.models.stage import Stage
from center.tests.helpers import make_manager, make_student_account
from groupe.models.group import Group
from parent.models import ParentLink
from parent.tests.helpers import make_parent, make_student


@override_settings(ALLOW_UNREGISTERED_DEVICES=False)
class DeviceGateTests(TestCase):
    def setUp(self):
        Center.get()
        stage = Stage.objects.create(name="ثانوي")
        group = Group.objects.create(name="مجموعة", code="G1", stage=stage, monthly_fee=Decimal("500"))
        self.student = make_student("علي", "1001", group)
        self.student_account = make_student_account(self.student)
        self.manager = make_manager()
        self.parent = make_parent("أب", "01000000002", "Parent!2026")
        ParentLink.objects.create(parent=self.parent, student=self.student)

    def register(self, key="phone-1", name="موبايل الاستقبال", platform="android"):
        return self.client.post(
            "/api/device/register/",
            data=json.dumps({"device_id": key, "name": name, "platform": platform, "app": "manager"}),
            content_type="application/json",
        )

    def test_registration_creates_a_pending_device(self):
        response = self.register()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], STATUS_PENDING)
        self.assertFalse(response.json()["approved"])

    def test_an_unregistered_device_is_refused(self):
        response = self.client.get("/api/home/", HTTP_X_DEVICE_ID="never-seen")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "unknown_device")

    def test_ping_stays_open_so_the_app_can_find_the_server(self):
        self.assertEqual(self.client.get("/api/ping/", HTTP_X_DEVICE_ID="never-seen").status_code, 200)

    def test_a_pending_device_is_refused_with_a_clear_message(self):
        self.register()
        response = self.client.get("/api/home/", HTTP_X_DEVICE_ID="phone-1")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "device_pending")

    def test_an_approved_device_gets_through(self):
        self.register()
        Device.objects.filter(key="phone-1").update(status=STATUS_APPROVED)
        self.assertEqual(self.client.get("/api/ping/", HTTP_X_DEVICE_ID="phone-1").status_code, 200)

    def test_login_requires_an_approved_device(self):
        self.register()
        response = self.client.post(
            "/api/manage/login/",
            data=json.dumps({"username": "manager", "password": "Manager!2026"}),
            content_type="application/json",
            HTTP_X_DEVICE_ID="phone-1",
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "device_pending")

    def test_a_token_bound_to_another_device_is_refused(self):
        device_a, _ = device_rules.register("phone-a", name="A")
        device_b, _ = device_rules.register("phone-b", name="B")
        Device.objects.filter(key__in=["phone-a", "phone-b"]).update(status=STATUS_APPROVED)
        token = issue_token(self.student_account, device_a)
        response = self.client.get(
            "/api/home/", HTTP_AUTHORIZATION=f"Bearer {token}", HTTP_X_DEVICE_ID="phone-b"
        )
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["code"], "wrong_device")
        ok = self.client.get("/api/home/", HTTP_AUTHORIZATION=f"Bearer {token}", HTTP_X_DEVICE_ID="phone-a")
        self.assertEqual(ok.status_code, 200)

    def test_revoking_a_device_kills_its_tokens(self):
        device, _ = device_rules.register("phone-x", name="X")
        device.approve()
        token = issue_token(self.student_account, device)
        self.assertEqual(
            self.client.get("/api/home/", HTTP_AUTHORIZATION=f"Bearer {token}", HTTP_X_DEVICE_ID="phone-x").status_code,
            200,
        )
        device.revoke()
        self.assertFalse(ApiToken.objects.filter(key=token).exists())
        response = self.client.get("/api/home/", HTTP_AUTHORIZATION=f"Bearer {token}", HTTP_X_DEVICE_ID="phone-x")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "device_revoked")

    def test_the_parent_api_is_gated_too(self):
        self.register(key="parent-phone")
        response = self.client.post(
            "/api/parent/login/",
            data=json.dumps({"phone": "01000000002", "password": "Parent!2026"}),
            content_type="application/json",
            HTTP_X_DEVICE_ID="parent-phone",
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "device_pending")


@override_settings(ALLOW_UNREGISTERED_DEVICES=False)
class WebPanelIsLocalOnlyTests(TestCase):
    def test_a_browser_on_the_network_gets_nothing_from_the_panel(self):
        response = self.client.get("/manage/", REMOTE_ADDR="192.168.1.50")
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, "لوحة الإدارة مش متاحة من الشبكة", status_code=403)

    def test_the_manager_on_the_server_machine_still_works(self):
        manager = make_manager()
        client = Client()
        client.force_login(manager)
        self.assertEqual(client.get("/manage/", REMOTE_ADDR="127.0.0.1").status_code, 200)

    def test_the_api_stays_open_to_the_lan(self):
        self.assertEqual(self.client.get("/api/ping/", REMOTE_ADDR="192.168.1.50").status_code, 200)


class PanelFromTheServerItselfTests(TestCase):
    """Sitting at the server and opening its LAN address is still "the machine itself"."""

    def setUp(self):
        self.own = ["192.168.1.5", "172.18.128.1"]
        patcher = mock.patch.object(
            __import__("smart_center_app.lan_address", fromlist=["own_addresses"]),
            "own_addresses",
            lambda: list(self.own),
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    def get(self, remote, host):
        return self.client.get("/manage/", REMOTE_ADDR=remote, HTTP_HOST=host)

    def test_loopback_with_the_lan_address_in_the_browser_is_allowed(self):
        self.assertNotEqual(self.get("127.0.0.1", "192.168.1.5:8000").status_code, 403)

    def test_the_machine_itself_using_its_own_lan_address_is_allowed(self):
        self.assertNotEqual(self.get("192.168.1.5", "192.168.1.5:8000").status_code, 403)

    def test_a_phone_on_the_same_network_is_still_refused(self):
        response = self.get("192.168.1.20", "192.168.1.5:8000")
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, "لوحة الإدارة مش متاحة من الشبكة", status_code=403)

    def test_this_machine_but_a_foreign_host_is_refused(self):
        self.assertEqual(self.get("192.168.1.5", "example.com").status_code, 403)

    def test_a_virtual_adapter_address_does_not_open_the_panel(self):
        # 172.18.128.1 is one of this machine's addresses, but a phone cannot
        # reach it; it must not become a way in either.
        self.assertEqual(self.get("192.168.1.20", "172.18.128.1:8000").status_code, 403)
