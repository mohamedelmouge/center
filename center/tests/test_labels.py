"""The one dictionary of closed sets: numbers in the database, words on screen."""
from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase

from center import labels


class LabelTests(SimpleTestCase):
    def test_a_number_reads_back_as_its_word(self):
        self.assertEqual(labels.label("attendance.attendance.status", 1), "حضور")
        self.assertEqual(labels.label("attendance.attendance.status", 2), "تعويض")
        self.assertEqual(labels.label("payment.payment.kind", 1), "اشتراك شهر")

    def test_a_code_the_models_still_use_reads_the_same_word(self):
        self.assertEqual(labels.label("attendance.attendance.status", "present"), "حضور")
        self.assertEqual(labels.number("attendance.attendance.status", "makeup"), 2)

    def test_an_unknown_set_or_value_fails_loudly(self):
        with self.assertRaises(ImproperlyConfigured):
            labels.label("nothing.like.this", 1)
        with self.assertRaises(ImproperlyConfigured):
            labels.label("attendance.attendance.status", 99)
        with self.assertRaises(ImproperlyConfigured):
            labels.number("attendance.attendance.status", "not-a-code")

    def test_every_closed_set_in_the_models_has_a_word(self):
        # the same check the app runs at startup
        self.assertTrue(labels.validate())
