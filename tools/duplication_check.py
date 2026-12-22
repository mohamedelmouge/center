"""Find the same block of code written more than once.

    python tools/duplication_check.py            # summary for the whole repo
    python tools/duplication_check.py --top 10   # the worst offenders

It reads every Python, JavaScript and Java file, throws away comments and blank
lines, collapses whitespace, and looks for runs of the same lines in two
different places. A run has to be at least MIN_LINES real lines long, so shared
import lists and single closing braces do not count.

Exit code 1 when the duplicated share is above MAX_SHARE, so a build or a hook
can refuse it.
"""
import argparse
import hashlib
import os
import sys
from collections import defaultdict

MIN_LINES = 10
MAX_SHARE = 12.0
SKIP_DIRS = {
    "__pycache__", "node_modules", ".git", "build", "migrations", "staticfiles",
    "venv", ".venv", "gen", "releases", "android-sdk",
}
SKIP_NAMES = {"db.sqlite3"}
SUFFIXES = {".py": "python", ".js": "js", ".java": "java"}


def code_lines(path):
    """The lines that carry code, with comments and blank lines dropped."""
    try:
        raw = open(path, encoding="utf-8", errors="ignore").read().split("\n")
    except OSError:
        return []
    out = []
    in_block = False
    for line in raw:
        text = line.strip()
        if not text:
            continue
        if in_block:
            if "*/" in text:
                in_block = False
            continue
        if text.startswith("/*"):
            in_block = "*/" not in text
            continue
        if text.startswith("//") or text.startswith("#"):
            continue
        if text in ("{", "}", "});", "})();", "};", "]", "["):
            continue
        out.append(" ".join(text.split()))
    return out


def files_under(root):
    for base, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        if os.path.basename(base) == "assets" and "shared" in dirs:
            dirs.remove("shared")      # copied in by build_apk.sh, not source
        for name in sorted(names):
            if name in SKIP_NAMES:
                continue
            suffix = os.path.splitext(name)[1]
            if suffix in SUFFIXES:
                yield os.path.join(base, name), SUFFIXES[suffix]


def scan(root, min_lines=MIN_LINES):
    """Return per-language counts and the duplicated blocks."""
    stats = defaultdict(lambda: {"lines": 0, "dup": 0})
    windows = defaultdict(list)
    per_file = {}
    for path, language in files_under(root):
        lines = code_lines(path)
        per_file[path] = lines
        stats[language]["lines"] += len(lines)
        for start in range(len(lines) - min_lines + 1):
            block = "\n".join(lines[start:start + min_lines])
            digest = hashlib.sha1(block.encode("utf-8")).hexdigest()
            windows[(language, digest)].append((path, start))
    seen = defaultdict(set)
    for (language, _digest), places in windows.items():
        if len({path for path, _start in places}) < 2:
            continue
        for path, start in places:
            seen[path].update(range(start, start + min_lines))
    for path, hits in seen.items():
        language = SUFFIXES[os.path.splitext(path)[1]]
        stats[language]["dup"] += len(hits)
    return stats, seen, per_file


def report(root, top=0, min_lines=MIN_LINES):
    stats, seen, per_file = scan(root, min_lines)
    total = sum(s["lines"] for s in stats.values())
    dup = sum(s["dup"] for s in stats.values())
    share = (100.0 * dup / total) if total else 0.0
    print("lines: %d   duplicated: %d   share: %.1f%%   (blocks of %d+ lines)" % (total, dup, share, min_lines))
    for language in sorted(stats):
        s = stats[language]
        lang_share = (100.0 * s["dup"] / s["lines"]) if s["lines"] else 0.0
        print("  %-7s lines %6d  duplicated %6d  %5.1f%%" % (language, s["lines"], s["dup"], lang_share))
    if top:
        ranked = sorted(seen.items(), key=lambda item: -len(item[1]))[:top]
        for path, hits in ranked:
            print("  %5d lines  %s" % (len(hits), os.path.relpath(path, root)))
    return share


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".")
    parser.add_argument("--top", type=int, default=0)
    parser.add_argument("--min-lines", type=int, default=MIN_LINES)
    parser.add_argument("--max-share", type=float, default=MAX_SHARE)
    args = parser.parse_args()
    share = report(args.root, args.top, args.min_lines)
    return 1 if share > args.max_share else 0


if __name__ == "__main__":
    sys.exit(main())
