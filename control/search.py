"""Finding the centers near a student: gather candidates, then order by metres.

Two ways to gather, one way to order.

* With the ``h3`` package importable, a center's cell is a hexagon id and the
  ring of neighbouring cells is walked outward.
* Without it - and on a Windows machine where Application Control blocks the
  package's native DLL, so the import itself fails - the cell is a small grid
  square key, and the ring is the squares around it.

Either way the cells only decide *which* centers to look at and when to stop
looking. The order the student sees is always real distance in metres, computed
here with plain maths. ``BACKEND`` says which path is live, and
``backend_note()`` explains a missing package in words a manager can act on.
"""
import math

# The package is optional on purpose: it is a convenience for gathering, and a
# machine that refuses to load it must still be able to search.
try:  # pragma: no cover - the branch taken depends on the machine
    import h3 as _h3
except Exception as _error:  # ImportError, or a DLL the machine's policy blocks
    _h3 = None
    _H3_ERROR = f"{type(_error).__name__}: {_error}"
else:
    _H3_ERROR = ""

H3_AVAILABLE = _h3 is not None
BACKEND = "h3" if H3_AVAILABLE else "grid"

# Resolution 8: a cell is about half a kilometre across, so a ring of four
# around the student reaches roughly two kilometres. Finer (9 or 10) would need
# a much wider ring to cover a city and would return almost nothing per ring;
# coarser (6 or 7) would put a whole district in one cell, so every center in it
# would look equally near until the metres are computed.
SEARCH_RESOLUTION = 8
EARTH_RADIUS_M = 6371000.0

# The grid square used when h3 is missing: two decimals is about 1.1 km of
# latitude, close enough to the hexagon above that a ring of four still covers
# a couple of kilometres.
GRID_STEP = 0.01
GRID_PREFIX = "g"


def backend_note():
    """Why the grid is in use, in one line, or "" when h3 is doing the work."""
    if H3_AVAILABLE:
        return ""
    return (
        "مكتبة h3 مش متاحة على الجهاز ده (" + _H3_ERROR + ")، "
        "فالبحث بالمسافة شغال بالحساب العادي بدلها."
    )


def _grid_key(lat, lng):
    row = int(math.floor(float(lat) / GRID_STEP))
    col = int(math.floor(float(lng) / GRID_STEP))
    return f"{GRID_PREFIX}:{row}:{col}"


def _grid_ring(lat, lng, ring):
    """The squares at exactly this ring around the student's square."""
    row = int(math.floor(float(lat) / GRID_STEP))
    col = int(math.floor(float(lng) / GRID_STEP))
    if ring == 0:
        return [f"{GRID_PREFIX}:{row}:{col}"]
    keys = []
    for step in range(-ring, ring + 1):
        keys.append(f"{GRID_PREFIX}:{row + step}:{col - ring}")
        keys.append(f"{GRID_PREFIX}:{row + step}:{col + ring}")
    for step in range(-ring + 1, ring):
        keys.append(f"{GRID_PREFIX}:{row - ring}:{col + step}")
        keys.append(f"{GRID_PREFIX}:{row + ring}:{col + step}")
    return keys


def cell_for(lat, lng, resolution=SEARCH_RESOLUTION):
    """The cell a point falls in, or "" when there is no point."""
    if lat is None or lng is None:
        return ""
    if H3_AVAILABLE:
        return _h3.latlng_to_cell(float(lat), float(lng), resolution)
    return _grid_key(lat, lng)


def ring_cells(cell, ring, lat=None, lng=None):
    """The cells at this ring around one cell.

    With h3 the id alone is enough. With the grid the ring is built from the
    square's own numbers, so the coordinates are passed along.
    """
    if not cell:
        return []
    if H3_AVAILABLE:
        return _h3.grid_disk(cell, ring)
    if lat is None or lng is None:
        return [cell] if ring == 0 else []
    return _grid_ring(lat, lng, ring)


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


def _cell_of(row, lat, lng):
    """Which cell this row belongs in, for the path that is running.

    A cell saved by the other backend means nothing here, so it is recomputed
    from the coordinates rather than trusted.
    """
    stored = row.h3_cell or ""
    if H3_AVAILABLE:
        return stored or cell_for(row.lat, row.lng)
    return _grid_key(row.lat, row.lng) if row.lat is not None else ""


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
        key = _cell_of(row, lat, lng)
        if not key:
            continue
        by_cell.setdefault(key, []).append(row)
    found = []
    seen = set()
    for ring in range(0, max_ring + 1):
        for key in ring_cells(cell, ring, lat=lat, lng=lng):
            for row in by_cell.get(key, []):
                if row.pk in seen:
                    continue
                seen.add(row.pk)
                found.append(row)
        if found and ring >= 2:
            break
    return found
