"""Exclusion list: built-in defaults, optional JSON, then CLI flags.

Config file (UTF-8 JSON object):

    {"exclude": ["extra_dir"], "unexclude": ["dist"]}

``exclude`` adds directory names. ``unexclude`` drops names, including
defaults. CLI flags are applied after the file. If a name is both excluded
and unexcluded, the exclusion wins.
"""

from __future__ import annotations

import json
import os

from passwordscanner.scanner import DEFAULT_EXCLUDES


def resolve_excludes(
    *,
    config_path: str | None,
    scan_root: str,
    extra_exclude: list[str],
    unexclude: list[str],
) -> set[str]:
    names = set(DEFAULT_EXCLUDES)
    file_exclude: list[str] = []
    file_unexclude: list[str] = []

    path = config_path
    if path is None:
        candidate = os.path.join(scan_root, ".passwordscanner.json")
        if os.path.isfile(candidate):
            path = candidate
    if path is not None:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
        if not isinstance(data, dict):
            raise ValueError("config must be a JSON object")
        file_exclude = _name_list(data.get("exclude", []), "exclude")
        file_unexclude = _name_list(data.get("unexclude", []), "unexclude")

    for name in file_unexclude:
        names.discard(name)
    for name in file_exclude:
        names.add(name)
    for name in unexclude:
        names.discard(name)
    for name in extra_exclude:
        names.add(name)
    return names


def _name_list(value: object, key: str) -> list[str]:
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ValueError(f"config key {key} must be a list of strings")
    return list(value)
