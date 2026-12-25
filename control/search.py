"""Finding the centers near a student, with H3 cells and real metres.

An H3 cell is a hexagon, not a distance: two centers in the same cell can be two
kilometres apart, and one just across the line is metres away. So the cells are
only used to gather candidates quickly - the ring of neighbouring cells is walked
outward - and the candidates are then ordered by real distance in metres.
"""
import math

import h3

# Resolution 8: a cell is about half a kilometre across, so a ring of four
# around the student reaches roughly two kilometres. Finer (9 or 10) would need
# a much wider ring to cover a city and would return almost nothing per ring;
# coarser (6 or 7) would put a whole district in one cell, so every center in it
# would look equally near until the metres are computed.
SEARCH_RESOLUTION = 8
EARTH_RADIUS_M = 6371000.0


def cell_for(lat, lng, resolution=SEARCH_RESOLUTION):
    """The cell a point falls in, or "" when there is no point."""
    if lat is None or lng is None:
        return ""
    return h3.latlng_to_cell(float(lat), float(lng), resolution)


def distance_m(lat1, lng1, lat2, lng2):
    """Real distance between two points, in metres (haversine)."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = phi2 - phi1
    dlambda = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(a))


def distance_label(metres):
    """How far, the way he wants it read: metres up close, kilometres further out.

    The maths never changes - this is only the words on the screen.
    """
    if metres is None:
        return ""
    metres = float(metres)
    if metres < 1000:
        return f"{int(round(metres))} متر"
    return f"{metres / 1000:.1f} كم"


def ring_cells(cell, ring):
    return h3.grid_disk(cell, ring)


def nearest(listings, lat, lng, limit=20, max_km=15.0, max_ring=12):
    """Published listings ordered by how far they really are from this point.

    ``listings`` is anything with lat/lng; the caller has already decided which
    ones may be seen. Centers with no coordinates come last, never first.
    """
    rows = [row for row in listings if row.lat is not None and row.lng is not None]
    placed = []
    for row in rows:
        metres = distance_m(lat, lng, row.lat, row.lng)
        if metres <= max_km * 1000:
            placed.append((metres, row))
    placed.sort(key=lambda pair: pair[0])
    return placed[:limit]


def candidates_by_ring(listings, lat, lng, max_ring=6):
    """The same rows gathered ring by ring, so a search can stop early.

    The rings only decide *when* to stop looking; the order the caller gets is
    always by metres, never by ring.
    """
    cell = cell_for(lat, lng)
    if not cell:
        return []
    by_cell = {}
    for row in listings:
        key = row.h3_cell or cell_for(row.lat, row.lng)
        by_cell.setdefault(key, []).append(row)
    found = []
    seen = set()
    for ring in range(0, max_ring + 1):
        for key in ring_cells(cell, ring):
            for row in by_cell.get(key, []):
                if row.pk in seen:
                    continue
                seen.add(row.pk)
                found.append(row)
        if found and ring >= 2:
            break
    return found
