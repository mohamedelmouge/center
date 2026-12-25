"""The one dictionary of closed sets: numbers in the database, words on screen."""
import json
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase

from center import labels


class LabelTests(SimpleTestCase):
    def test_a_number_reads_back_as_its_word(self):
        self.assertEqual(labels.label("attendance_status", 1), "حضور")
        self.assertEqual(labels.label("attendance_status", 2), "تعويض")
        self.assertEqual(labels.label("payment_kind", 1), "اشتراك شهر")

    def test_a_code_the_models_still_use_reads_the_same_word(self):
        self.assertEqual(labels.label("exam_mode", 1), "درجات بإيد المدرس")
        self.assertEqual(labels.label("exam_mode", 2), "امتحان أونلاين")

    def test_an_unknown_set_or_value_fails_loudly(self):
        with self.assertRaises(ImproperlyConfigured):
            labels.label("nothing_like_this", 1)
        with self.assertRaises(ImproperlyConfigured):
            labels.label("attendance_status", 99)
        with self.assertRaises(ImproperlyConfigured):
            labels.number("attendance_status", "not-a-code")

    def test_every_closed_set_in_the_models_has_a_word(self):
        # the same check the app runs at startup
        self.assertTrue(labels.validate())

    def test_the_file_itself_is_the_shape_we_promise(self):
        raw = Path(labels.PATH).read_text(encoding="utf-8")
        data = json.loads(raw)
        self.assertTrue(labels.check_shape(data))
        self.assertEqual(list(data), sorted(data))              # kinds alphabetical
        self.assertEqual(raw, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


class ShapeTests(SimpleTestCase):
    """A wrong file stops the app, so the checks are tested on purpose."""

    def test_a_set_that_is_not_a_mapping_is_refused(self):
        with self.assertRaises(ImproperlyConfigured):
            labels.check_shape({"attendance_status": ["حضور", "تعويض"]})

    def test_unsorted_sets_are_refused(self):
        with self.assertRaises(ImproperlyConfigured):
            labels.check_shape({"payment_kind": {"1": "أخرى"}, "attendance_status": {"1": "حضور"}})

    def test_a_gap_in_the_numbers_is_refused(self):
        with self.assertRaises(ImproperlyConfigured):
            labels.check_shape({"attendance_status": {"1": "حضور", "3": "تعويض"}})

    def test_a_repeated_word_inside_one_set_is_refused(self):
        with self.assertRaises(ImproperlyConfigured):
            labels.check_shape({"attendance_status": {"1": "حضور", "2": "حضور"}})

    def test_a_key_that_is_not_a_number_is_refused(self):
        with self.assertRaises(ImproperlyConfigured):
            labels.check_shape({"attendance_status": {"present": "حضور"}})

    def test_a_number_with_no_word_is_refused(self):
        with self.assertRaises(ImproperlyConfigured):
            labels.check_shape({"attendance_status": {"1": "  "}})

    def test_an_empty_file_is_refused(self):
        with self.assertRaises(ImproperlyConfigured):
            labels.check_shape({})
