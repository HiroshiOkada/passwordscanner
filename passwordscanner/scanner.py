"""Walk a directory tree and report password-like strings.

No network access. Binary files (NUL bytes or a known binary extension) and
configured directory names are skipped.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

from passwordscanner.heuristics import find_in_line

DEFAULT_EXCLUDES = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        "node_modules",
        "vendor",
        "dist",
        "build",
        "target",
        "__pycache__",
        ".venv",
        "venv",
        ".tox",
        ".nox",
        ".mypy_cache",
        ".pytest_cache",
        ".ruff_cache",
        "coverage",
        ".next",
        ".nuxt",
        "bower_components",
        "Pods",
        ".gradle",
    }
)

# Extensions that are not useful text. Content is not decoded.
BINARY_EXTENSIONS = frozenset(
    {
        ".png",
        ".jpg",
        ".jpeg",
        ".gif",
        ".webp",
        ".ico",
        ".bmp",
        ".tif",
        ".tiff",
        ".pdf",
        ".zip",
        ".gz",
        ".tgz",
        ".bz2",
        ".xz",
        ".7z",
        ".rar",
        ".woff",
        ".woff2",
        ".ttf",
        ".otf",
        ".eot",
        ".exe",
        ".dll",
        ".so",
        ".dylib",
        ".class",
        ".jar",
        ".war",
        ".mp3",
        ".mp4",
        ".mov",
        ".avi",
        ".webm",
        ".ogg",
        ".wav",
        ".wasm",
        ".pyc",
        ".pyo",
        ".o",
        ".a",
        ".lib",
        ".sqlite",
        ".db",
        ".bin",
        ".dmg",
        ".iso",
    }
)

DEFAULT_MAX_BYTES = 1_048_576


@dataclass(frozen=True)
class Hit:
    path: str
    line: int
    column: int
    rule: str
    preview: str
    length: int
    match: str | None = None


def redact(token: str) -> str:
    """Preview that does not reveal the full value.

    Short tokens keep one character on each side. Longer tokens keep two.
    The middle is always a fixed ``***``, so the preview is not the secret.
    """
    if len(token) <= 2:
        return "*" * len(token)
    if len(token) < 12:
        return f"{token[0]}***{token[-1]}"
    return f"{token[:2]}***{token[-2:]}"


def scan_tree(
    root: str,
    *,
    exclude: set[str],
    max_bytes: int = DEFAULT_MAX_BYTES,
    show_match: bool = False,
) -> list[Hit]:
    """Scan ``root`` recursively. ``exclude`` matches directory base names."""
    root = os.path.abspath(root)
    hits: list[Hit] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(name for name in dirnames if name not in exclude)
        for name in sorted(filenames):
            path = os.path.join(dirpath, name)
            if os.path.islink(path) or not os.path.isfile(path):
                continue
            display = os.path.relpath(path, root)
            hits.extend(
                scan_file(
                    path,
                    display,
                    max_bytes=max_bytes,
                    show_match=show_match,
                )
            )
    return hits


def scan_file(
    path: str,
    display: str,
    *,
    max_bytes: int,
    show_match: bool,
) -> list[Hit]:
    ext = os.path.splitext(path)[1].lower()
    if ext in BINARY_EXTENSIONS:
        return []
    try:
        if os.path.getsize(path) > max_bytes:
            return []
        with open(path, "rb") as handle:
            data = handle.read()
    except OSError:
        return []
    if b"\x00" in data:
        return []
    if data.startswith(b"\xef\xbb\xbf"):
        data = data[3:]
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return []

    hits: list[Hit] = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        for match in find_in_line(line):
            hits.append(
                Hit(
                    path=display,
                    line=lineno,
                    column=match.column,
                    rule=match.rule,
                    preview=redact(match.token),
                    length=len(match.token),
                    match=match.token if show_match else None,
                )
            )
    return hits
