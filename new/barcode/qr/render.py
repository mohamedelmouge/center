from django.utils.html import escape
from django.utils.safestring import mark_safe

from barcode.qr.encoder import qr_matrix

def qr_svg(text, module=3.0, quiet=4, dark="#111111"):
    """Render `text` as an inline SVG QR code, safe for direct template output.

    `module` is the size of one square in pixels, `quiet` the number of empty
    modules kept around the code (the standard asks for at least 4).
    """
    matrix = qr_matrix(text)
    size = len(matrix)
    module = float(module)
    total = (size + quiet * 2) * module
    parts = []
    for y, row in enumerate(matrix):
        run_start = None
        for x in range(size + 1):
            dark_cell = x < size and row[x]
            if dark_cell and run_start is None:
                run_start = x
            elif not dark_cell and run_start is not None:
                parts.append(
                    '<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f"/>'
                    % (
                        (run_start + quiet) * module,
                        (y + quiet) * module,
                        (x - run_start) * module,
                        module,
                    )
                )
                run_start = None
    return mark_safe(
        '<svg class="qr" xmlns="http://www.w3.org/2000/svg" width="%.0f" height="%.0f" '
        'viewBox="0 0 %.0f %.0f" shape-rendering="crispEdges" role="img" '
        'aria-label="%s">'
        '<rect width="100%%" height="100%%" fill="#ffffff"/>'
        '<g fill="%s">%s</g></svg>'
        % (total, total, total, total, escape(str(text)), dark, "".join(parts))
    )
