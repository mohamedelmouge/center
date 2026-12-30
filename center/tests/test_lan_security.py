"""The network launcher is the one mode other devices can reach, so it is the strict one.

The rules this file protects:

* the key printed in this public repository is never used to sign anything: the
  network settings make their own key on the first run and keep it, and refuse
  to start with the published one;
* the network settings never answer with DEBUG on, and never answer for any host
  name at all;
* the panel stays on the machine that runs the server: a request that came
  through a proxy in front of it is not treated as local;
* the two launcher files really run those settings.
"""
import importlib
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest import mock

from django.test import RequestFactory
from django.test import SimpleTestCase

from smart_center_app import instance

BASE_DIR = Path(__file__).resolve().parent.parent.parent
SETTINGS_MODULE = "smart_center_app.settings.lan"


def load_lan(**env):
    """Import the network settings with this environment, as a launcher would."""
    with mock.patch.dict(os.environ, env, clear=False):
        for key in ("SM_SECRET_KEY", "SM_KEY_FILE", "SM_ALLOWED_HOSTS"):
            if key not in env:
                os.environ.pop(key, None)
        module = importlib.import_module(SETTINGS_MODULE)
        return importlib.reload(module)


class LanKeyTests(SimpleTestCase):
    def test_the_published_key_is_refused(self):
        with self.assertRaises(RuntimeError) as caught:
            load_lan(SM_SECRET_KEY=instance.PUBLISHED_DEV_KEY)
        self.assertIn("instance_secret.key", str(caught.exception))

    def test_the_first_run_makes_its_own_key_and_keeps_it(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "instance_secret.key"
            module = load_lan(SM_KEY_FILE=str(path))
            self.assertNotEqual(module.SECRET_KEY, instance.PUBLISHED_DEV_KEY)
            self.assertGreater(len(module.SECRET_KEY), 30)
            self.assertEqual(path.read_text(encoding="utf-8").strip(), module.SECRET_KEY)
            again = load_lan(SM_KEY_FILE=str(path))
            self.assertEqual(again.SECRET_KEY, module.SECRET_KEY)

    def test_his_own_key_from_the_environment_wins(self):
        module = load_lan(SM_SECRET_KEY="a-key-he-chose-himself-and-keeps")
        self.assertEqual(module.SECRET_KEY, "a-key-he-chose-himself-and-keeps")


class LanSettingsTests(SimpleTestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.module = load_lan(SM_KEY_FILE=str(Path(self.folder.name) / "k.key"))

    def test_debug_is_off_so_no_traceback_reaches_a_phone(self):
        self.assertFalse(self.module.DEBUG)

    def test_the_program_hands_back_its_own_stylesheets(self):
        # DEBUG off also switches off Django's own static handling, and in this
        # mode the program is the web server: without this the panel arrives
        # as raw HTML in his browser.
        self.assertTrue(self.module.SERVE_STATIC_FILES)

    def test_the_hosts_are_named_never_a_wildcard(self):
        self.assertNotIn("*", self.module.ALLOWED_HOSTS)
        self.assertIn("127.0.0.1", self.module.ALLOWED_HOSTS)
        self.assertIn("localhost", self.module.ALLOWED_HOSTS)

    def test_a_host_he_adds_himself_is_answered(self):
        module = load_lan(
            SM_KEY_FILE=str(Path(self.folder.name) / "k.key"),
            SM_ALLOWED_HOSTS="center.local,192.168.1.50",
        )
        self.assertIn("center.local", module.ALLOWED_HOSTS)
        self.assertIn("192.168.1.50", module.ALLOWED_HOSTS)

    def test_the_launchers_run_the_network_settings(self):
        for name in ("run_lan_windows.bat", "run_lan.sh"):
            text = (BASE_DIR / name).read_text(encoding="utf-8", errors="replace")
            self.assertIn(SETTINGS_MODULE, text, name)


class LauncherStartTests(SimpleTestCase):
    """What actually happens when the launcher starts the program."""

    def run_check(self, **env):
        environment = dict(os.environ)
        environment.pop("SM_SECRET_KEY", None)
        environment["DJANGO_SETTINGS_MODULE"] = SETTINGS_MODULE
        environment.update(env)
        return subprocess.run(
            [sys.executable, "manage.py", "check"],
            cwd=str(BASE_DIR),
            env=environment,
            capture_output=True,
            text=True,
        )

    def test_it_refuses_to_start_with_the_published_key(self):
        with tempfile.TemporaryDirectory() as folder:
            result = self.run_check(
                SM_SECRET_KEY=instance.PUBLISHED_DEV_KEY,
                SM_KEY_FILE=str(Path(folder) / "k.key"),
            )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("instance_secret.key", result.stderr + result.stdout)

    def test_it_starts_with_a_key_of_its_own(self):
        with tempfile.TemporaryDirectory() as folder:
            key_file = Path(folder) / "k.key"
            result = self.run_check(SM_KEY_FILE=str(key_file))
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
            self.assertTrue(key_file.exists())


class PanelGuardTests(SimpleTestCase):
    def setUp(self):
        from api.localonly import LocalOnlyMiddleware

        self.middleware = LocalOnlyMiddleware(lambda request: mock.Mock(status_code=200))
        self.factory = RequestFactory()

    def ask(self, **meta):
        request = self.factory.get("/manage/", **meta)
        return self.middleware(request)

    def test_the_machine_itself_reaches_the_panel(self):
        self.assertEqual(self.ask(REMOTE_ADDR="127.0.0.1").status_code, 200)

    def test_another_device_does_not(self):
        self.assertEqual(self.ask(REMOTE_ADDR="192.168.1.20").status_code, 403)

    def test_a_request_that_came_through_a_proxy_is_not_local(self):
        response = self.ask(REMOTE_ADDR="127.0.0.1", HTTP_X_FORWARDED_FOR="192.168.1.20")
        self.assertEqual(response.status_code, 403)

    def test_the_api_is_still_open_to_the_phones(self):
        request = self.factory.get("/api/manage/students/", REMOTE_ADDR="192.168.1.20")
        self.assertEqual(self.middleware(request).status_code, 200)


class NetworkStartCheckTests(SimpleTestCase):
    """Starting the server on the network by hand, with the published key, is an error."""

    def check(self, argv, key):
        from center import security

        with mock.patch.object(sys, "argv", argv), mock.patch.object(
            __import__("django.conf", fromlist=["settings"]).settings,
            "SECRET_KEY",
            key,
        ):
            return security.check_network_with_public_key()

    def test_the_network_with_the_published_key_is_refused(self):
        errors = self.check(
            ["manage.py", "runserver", "0.0.0.0:8000"], instance.PUBLISHED_DEV_KEY
        )
        self.assertEqual([error.id for error in errors], ["center.E001"])

    def test_the_local_machine_may_use_it(self):
        self.assertEqual(
            self.check(["manage.py", "runserver", "127.0.0.1:8000"], instance.PUBLISHED_DEV_KEY),
            [],
        )

    def test_the_network_with_his_own_key_is_fine(self):
        self.assertEqual(
            self.check(["manage.py", "runserver", "0.0.0.0:8000"], "his-own-key"), []
        )

    def test_other_commands_are_not_touched(self):
        self.assertEqual(
            self.check(["manage.py", "migrate"], instance.PUBLISHED_DEV_KEY), []
        )


class LanAddressTests(SimpleTestCase):
    """The address printed for the phone is the machine's real one, not a constant."""

    def choose(self, addresses):
        from smart_center_app import lan_address

        return lan_address.choose(addresses)

    def test_a_home_router_address_beats_a_virtual_adapter(self):
        self.assertEqual(
            self.choose(["172.18.128.1", "192.168.1.5", "127.0.0.1"]), "192.168.1.5"
        )

    def test_the_order_does_not_depend_on_where_it_appears_in_the_list(self):
        self.assertEqual(
            self.choose(["172.18.128.1", "10.0.0.7", "192.168.1.5"]), "192.168.1.5"
        )

    def test_a_ten_network_beats_a_virtual_one(self):
        self.assertEqual(self.choose(["172.18.128.1", "10.0.0.7"]), "10.0.0.7")

    def test_a_virtual_only_machine_still_gets_an_address(self):
        self.assertEqual(self.choose(["172.18.128.1", "127.0.0.1"]), "172.18.128.1")

    def test_loopback_and_self_assigned_are_never_chosen(self):
        self.assertEqual(self.choose(["127.0.0.1", "169.254.10.4", "0.0.0.0"]), "")

    def test_no_addresses_at_all_is_empty(self):
        self.assertEqual(self.choose([]), "")

    def test_the_banner_reads_this_machine(self):
        from smart_center_app import lan_address

        best = lan_address.best()
        self.assertIsInstance(best, str)
        if best:
            self.assertNotIn(best, ("0.0.0.0", "127.0.0.1"))


class DefaultSettingsTests(SimpleTestCase):
    """The settings a plain `update_windows.bat` runs are the strict ones too.

    That launcher does not name a settings module, so it gets
    ``smart_center_app.settings`` - these checks keep that path from drifting
    back to a published key, DEBUG on, or a wildcard host.
    """

    def setUp(self):
        self.text = (BASE_DIR / "smart_center_app" / "settings" / "base.py").read_text(
            encoding="utf-8"
        )

    def test_the_published_key_is_never_used(self):
        self.assertNotIn(instance.PUBLISHED_DEV_KEY, self.text)
        self.assertIn("instance.secret_key", self.text)

    def test_debug_is_off_unless_he_asks_for_it(self):
        self.assertIn('os.environ.get("SM_DEBUG", "0")', self.text)

    def test_the_hosts_are_never_a_wildcard(self):
        self.assertNotIn('"SM_ALLOWED_HOSTS", "*"', self.text)
        self.assertIn("127.0.0.1", self.text)

    def test_the_stylesheets_are_served_with_debug_off(self):
        self.assertIn("SERVE_STATIC_FILES = True", self.text)

    def test_the_update_launcher_runs_the_default_settings(self):
        text = (BASE_DIR / "update_windows.bat").read_text(encoding="utf-8", errors="replace")
        self.assertNotIn("DJANGO_SETTINGS_MODULE", text)
