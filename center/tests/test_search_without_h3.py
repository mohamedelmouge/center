"""Search must work on a machine that refuses to load h3.

His Windows laptop blocks the native DLL inside h3 (Application Control), so the
import itself fails there. These tests take h3 away on purpose and check that
the app still searches, still orders by real metres, and says plainly which path
it is on.

The rules this file protects:

* without h3 the module reports itself as the grid path, and says why;
* the grid cell is a bucket, not a distance: ordering is still by metres;
* a cell saved by h3 is never trusted by the grid path - it is recomputed;
* the student's search answers the same, nearest first, with the same labels.
"""
import builtins
import importlib
import unittest
from contextlib import contextmanager

from django.test import TestCase

from control import search
from control.models import CenterListing
from center.tests.test_hub_centers import HubBase

BLOCKED = OSError(
    "DLL load failed while importing memory: An Application Control policy has blocked this file."
)


@contextmanager
def without_h3(error=None):
    """Import control.search with h3 refusing to load, then put the real one back."""
    real_import = builtins.__import__

    def fake_import(name, *args, **kwargs):
        if name == "h3":
            raise error or ImportError("No module named 'h3'")
        return real_import(name, *args, **kwargs)

    builtins.__import__ = fake_import
    try:
        yield importlib.reload(search)
    finally:
        builtins.__import__ = real_import
        importlib.reload(search)


class GridPathTests(TestCase):
    databases = {"default", "control"}

    def setUp(self):
        self.addCleanup(lambda: importlib.reload(search))

    def test_the_module_says_which_path_it_is_on(self):
        with without_h3() as module:
            self.assertFalse(module.H3_AVAILABLE)
            self.assertEqual(module.BACKEND, "grid")

    def test_a_blocked_dll_counts_as_missing(self):
        with without_h3(BLOCKED) as module:
            self.assertEqual(module.BACKEND, "grid")
            self.assertIn("h3", module.backend_note())

    @unittest.skipUnless(search.H3_AVAILABLE, "h3 is not installed on this machine")
    def test_the_note_is_empty_when_h3_is_there(self):
        self.assertEqual(search.backend_note(), "")
        self.assertEqual(search.BACKEND, "h3")

    def test_a_point_falls_in_a_grid_square(self):
        with without_h3() as module:
            cell = module.cell_for(30.0444, 31.2357)
            self.assertTrue(cell.startswith("g:"))
            self.assertEqual(cell, module.cell_for(30.0449, 31.2351))
            self.assertNotEqual(cell, module.cell_for(30.0624, 31.2357))

    def test_no_point_means_no_cell(self):
        with without_h3() as module:
            self.assertEqual(module.cell_for(None, 31.2), "")

    def test_the_ring_around_a_square_has_the_squares_next_to_it(self):
        with without_h3() as module:
            ring0 = module.ring_cells(module.cell_for(30.0, 31.0), 0, lat=30.0, lng=31.0)
            ring1 = module.ring_cells(module.cell_for(30.0, 31.0), 1, lat=30.0, lng=31.0)
            self.assertEqual(len(ring0), 1)
            self.assertEqual(len(ring1), 8)
            self.assertNotIn(ring0[0], ring1)


class OrderingWithoutH3Tests(TestCase):
    databases = {"default", "control"}

    def setUp(self):
        self.base = (30.0444, 31.2357)

    def row(self, pk, lat, lng, cell=""):
        row = CenterListing(lat=lat, lng=lng, h3_cell=cell, area="المعادي", published=True)
        row.pk = pk
        return row

    def test_a_center_300_metres_away_still_comes_first(self):
        near = self.row(1, self.base[0] + 0.0027, self.base[1])
        far = self.row(2, self.base[0] + 0.018, self.base[1])
        with without_h3() as module:
            ordered = [row for _metres, row in module.nearest([far, near], *self.base)]
        self.assertEqual(ordered, [near, far])

    def test_the_gathering_finds_rows_that_carry_an_h3_cell(self):
        # A row saved while h3 was installed carries a hexagon id. The grid path
        # must ignore it and use the coordinates, or the center would vanish.
        near = self.row(3, self.base[0] + 0.0027, self.base[1], cell="8828308281fffff")
        with without_h3() as module:
            found = module.candidates_by_ring([near], *self.base)
        self.assertEqual(found, [near])

    def test_the_gathering_stops_after_the_second_ring(self):
        near = self.row(4, self.base[0] + 0.0027, self.base[1])
        far = self.row(5, self.base[0] + 0.30, self.base[1])
        with without_h3() as module:
            found = module.candidates_by_ring([near, far], *self.base)
        self.assertIn(near, found)
        self.assertNotIn(far, found)

    def test_the_labels_do_not_change(self):
        with without_h3() as module:
            self.assertEqual(module.distance_label(340), "340 متر")
            self.assertEqual(module.distance_label(1240), "1.2 كم")


class HubSearchWithoutH3Tests(HubBase):
    def test_the_listing_is_nearest_first_and_labelled(self):
        with without_h3():
            response = self.get("/api/centers/", lat=30.0444, lng=31.2357)
        self.assertEqual(response.status_code, 200, response.content)
        rows = response.json()["centers"]
        self.assertEqual([row["name"] for row in rows][0], "سنتر النور")
        self.assertIn("متر", rows[0]["distance_label"])

    def test_a_search_without_a_location_still_answers(self):
        with without_h3():
            response = self.get("/api/centers/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()["centers"]), 2)

    def test_a_search_by_area_still_works(self):
        with without_h3():
            response = self.get("/api/centers/", area="المعادي")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()["centers"]), 2)
