
def _mark_active(items, path):
    for item in items:
        base = item["url"].rstrip("/")
        if base.endswith("/manage") or base.endswith("/student") or base == "":
            item["active"] = path.rstrip("/") == base
        else:
            item["active"] = path.startswith(item["url"])
    return items
