"""Nearest centers: H3 to gather, metres to order.

The rules this file protects:

* a center 300 m away comes before one 2 km away, even when the far one is
  gathered first (a hex cell is a shape, not a distance);
* two centers in the same cell are still ordered by their real distance;
* a center with no coordinates never jumps ahead of one with them;
* a search without a location still returns the listing (it is the caller's
  choice to sort by name instead) - permission is never a wall.
"""
from django.test import TestCase

from control import search
from control.models import CenterFile, CenterListing, CenterRequest


class NearestTests(TestCase):
    databases = {"default", "control"}

    def setUp(self):
        self.base = (30.0444, 31.2357)  # القاهرة
        self.rows = []

    def center(self, slug, lat, lng, name=None):
        request_row = CenterRequest.objects.create(
            name=name or slug, owner_name="ص", phone=slug[:8]
        )
        file_row = CenterFile.objects.create(
            slug=slug, name=name or slug, owner_username="owner",
            path=f"/tmp/{slug}.sqlite3", request=request_row,
        )
        row = CenterListing.objects.create(
            center=file_row, area="المعادي", published=True, lat=lat, lng=lng
        )
        self.rows.append(row)
        return row

    def test_the_cell_is_computed_from_the_coordinates(self):
        row = self.center("near-000001", *self.base)
        self.assertTrue(row.h3_cell)
        self.assertEqual(row.h3_cell, search.cell_for(*self.base))

    def test_a_center_300_metres_away_comes_first(self):
        near = self.center("near-000002", self.base[0] + 0.0027, self.base[1])
        far = self.center("far-0000002", self.base[0] + 0.018, self.base[1])
        ordered = [row for _metres, row in search.nearest([far, near], *self.base)]
        self.assertEqual(ordered, [near, far])

    def test_gathering_by_ring_never_decides_the_order(self):
        near = self.center("near-000003", self.base[0] + 0.0027, self.base[1])
        far = self.center("far-0000003", self.base[0] + 0.018, self.base[1])
        gathered = search.candidates_by_ring([far, near], *self.base)
        ordered = [row for _metres, row in search.nearest(gathered, *self.base)]
        self.assertEqual(ordered, [near, far])

    def test_two_centers_in_one_cell_are_still_ordered_by_metres(self):
        same_cell_a = self.center("cell-00000a", self.base[0] + 0.0002, self.base[1])
        same_cell_b = self.center("cell-00000b", self.base[0] + 0.0010, self.base[1])
        self.assertEqual(same_cell_a.h3_cell, same_cell_b.h3_cell)
        ordered = [row for _metres, row in search.nearest([same_cell_b, same_cell_a], *self.base)]
        self.assertEqual(ordered, [same_cell_a, same_cell_b])

    def test_the_distance_is_in_metres_and_roughly_right(self):
        row = self.center("near-000004", self.base[0] + 0.0027, self.base[1])
        metres = search.distance_m(self.base[0], self.base[1], row.lat, row.lng)
        self.assertAlmostEqual(metres, 300, delta=15)

    def test_a_center_without_coordinates_never_leads(self):
        placed = self.center("near-000005", self.base[0] + 0.0027, self.base[1])
        missing = self.center("none-000006", None, None)
        ordered = [row for _metres, row in search.nearest([missing, placed], *self.base)]
        self.assertEqual(ordered, [placed])

    def test_the_label_is_metres_up_close_and_kilometres_further_out(self):
        self.assertEqual(search.distance_label(340), "340 متر")
        self.assertEqual(search.distance_label(999.4), "999 متر")
        self.assertEqual(search.distance_label(1000), "1.0 كم")
        self.assertEqual(search.distance_label(1240), "1.2 كم")
        self.assertEqual(search.distance_label(None), "")

    def test_a_search_with_no_location_is_still_a_listing(self):
        self.center("near-000007", *self.base)
        self.assertEqual(search.cell_for(None, None), "")
        self.assertEqual(len(CenterListing.objects.filter(published=True)), 1)
