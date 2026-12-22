"""The center's colours and logo: chosen once, checked, and used everywhere."""
import io
import shutil
import tempfile

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.test import override_settings
from PIL import Image

from api.tokens import center_payload
from center.models.center import Center
from center.theme import logo as theme_logo
from center.theme import palette as theme_palette


def png_bytes(size=(120, 120), colour=(40, 70, 120)):
    buffer = io.BytesIO()
    Image.new("RGB", size, colour).save(buffer, format="PNG")
    return buffer.getvalue()


def upload(name="logo.png", size=(120, 120)):
    return SimpleUploadedFile(name, png_bytes(size), content_type="image/png")


class PaletteTests(TestCase):
    def test_every_ready_made_palette_is_readable(self):
        for name, preset in theme_palette.PALETTES.items():
            problems = theme_palette.check(
                preset["primary"], preset["accent"], preset["surface"], preset["background"]
            )
            self.assertEqual(problems, [], "%s: %s" % (name, problems))

    def test_colours_that_make_text_unreadable_are_refused(self):
        problems = theme_palette.check("#f2f2f2", "#efefef", "#ffffff", "#fafafa")
        self.assertTrue(problems)
        fields = {problem["field"] for problem in problems}
        self.assertIn("primary", fields)

    def test_a_bad_hex_is_refused(self):
        problems = theme_palette.check("blue", "#5b7fb9", "#ffffff", "#f4f5f7")
        self.assertEqual(problems[0]["field"], "primary")

    def test_the_soft_tint_is_lighter_than_the_brand_colour(self):
        chosen = theme_palette.for_center(Center.get())
        variables = theme_palette.css_variables(chosen)
        self.assertGreater(
            theme_palette.contrast(variables["--accent-weak"], chosen.surface),
            1.0,
        )
        self.assertGreater(
            theme_palette.contrast(chosen.surface, variables["--accent-weak"]),
            1.0,
        )

    def test_the_palette_travels_to_the_phone(self):
        center = Center.get()
        center.palette = "sage"
        center.save()
        payload = center_payload()
        self.assertEqual(payload["palette"]["name"], "sage")
        self.assertEqual(payload["theme"]["--accent"], theme_palette.PALETTES["sage"]["primary"])

    def test_a_custom_palette_is_used_when_the_center_saved_one(self):
        center = Center.get()
        center.palette = "custom"
        center.color_primary = "#44515c"
        center.color_accent = "#6f8291"
        center.color_surface = "#ffffff"
        center.color_background = "#f4f6f7"
        center.save()
        chosen = theme_palette.for_center(center)
        self.assertEqual(chosen.primary, "#44515c")
        self.assertEqual(chosen.name, "custom")


class LogoTests(TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.override = override_settings(MEDIA_ROOT=self.folder, MEDIA_URL="media/")
        self.override.enable()
        self.addCleanup(self.override.disable)
        self.addCleanup(shutil.rmtree, self.folder, True)
        self.center = Center.get()

    def test_an_upload_makes_the_two_sizes_the_screens_need(self):
        problems = theme_logo.save(self.center, upload(size=(800, 800)))
        self.assertEqual(problems, [])
        self.center.refresh_from_db()
        self.assertTrue(self.center.logo_small_name.endswith("-small.png"))
        self.assertTrue(self.center.logo_large_name.endswith("-large.png"))
        small = Image.open(self.folder + "/" + self.center.logo_small_name)
        large = Image.open(self.folder + "/" + self.center.logo_large_name)
        self.assertLessEqual(max(small.size), theme_logo.SMALL)
        self.assertLessEqual(max(large.size), theme_logo.LARGE)
        self.assertGreater(max(large.size), max(small.size))

    def test_a_second_upload_replaces_the_first(self):
        theme_logo.save(self.center, upload())
        theme_logo.save(self.center, upload(size=(200, 200)))
        files = list((__import__("pathlib").Path(self.folder) / "logo").glob("*"))
        self.assertEqual(len(files), 2, [f.name for f in files])

    def test_a_file_that_is_not_an_image_is_refused(self):
        bad = SimpleUploadedFile("logo.png", b"not an image at all", content_type="image/png")
        self.assertTrue(theme_logo.problems(bad))

    def test_a_wrong_type_is_refused(self):
        bad = SimpleUploadedFile("logo.gif", png_bytes(), content_type="image/gif")
        self.assertTrue(theme_logo.problems(bad))

    def test_removing_the_logo_deletes_its_files(self):
        theme_logo.save(self.center, upload())
        theme_logo.remove(self.center)
        self.center.refresh_from_db()
        self.assertEqual(self.center.logo_small_name, "")
        self.assertEqual(list((__import__("pathlib").Path(self.folder) / "logo").glob("*")), [])

    def test_without_a_logo_the_screens_use_the_default_mark(self):
        self.assertIsNone(theme_logo.urls(self.center))


class AppearanceScreenTests(TestCase):
    def setUp(self):
        self.manager = get_user_model().objects.create_user("mgr", password="Manager!2026")
        self.manager.is_staff = True
        self.manager.save()
        self.client.force_login(self.manager)

    def test_the_screen_opens(self):
        response = self.client.get("/manage/settings/appearance/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "لوحة الألوان")

    def test_choosing_a_ready_made_palette_saves_its_colours(self):
        response = self.client.post("/manage/settings/appearance/", {"palette": "clay"})
        self.assertEqual(response.status_code, 302)
        center = Center.get()
        self.assertEqual(center.palette, "clay")
        self.assertEqual(center.color_primary, theme_palette.PALETTES["clay"]["primary"])

    def test_unreadable_custom_colours_are_refused(self):
        response = self.client.post("/manage/settings/appearance/", {
            "palette": "custom",
            "color_primary": "#f4f4f4",
            "color_accent": "#eeeeee",
            "color_surface": "#ffffff",
            "color_background": "#fafafa",
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Center.get().palette, theme_palette.DEFAULT_PALETTE)
        self.assertContains(response, "مش مقروء")

    def test_the_page_paints_the_saved_palette(self):
        center = Center.get()
        center.palette = "plum"
        center.save()
        response = self.client.get("/manage/")
        css = theme_palette.css_text(theme_palette.for_center(center))
        self.assertContains(response, css[:40])
