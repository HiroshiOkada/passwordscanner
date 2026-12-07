"""Command-line entry point. Local files only; no network calls."""

from __future__ import annotations

import argparse
import json
import os
import sys

from passwordscanner import __version__
from passwordscanner.config import resolve_excludes
from passwordscanner.scanner import DEFAULT_MAX_BYTES, Hit, scan_tree


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="passwordscanner",
        description=(
            "ディレクトリを走査し、パスワードやパスフレーズらしい文字列を探す。"
            "スキャンはローカル完結で、通信しない。"
        ),
    )
    parser.add_argument("path", nargs="?", default=".", help="走査するディレクトリ（既定: .）")
    parser.add_argument(
        "--exclude",
        action="append",
        default=[],
        metavar="DIR",
        help="除外するディレクトリ名を追加する（繰り返し指定可）",
    )
    parser.add_argument(
        "--unexclude",
        action="append",
        default=[],
        metavar="DIR",
        help="既定または設定ファイルの除外を外す（繰り返し指定可）",
    )
    parser.add_argument(
        "--config",
        metavar="FILE",
        help="除外設定の JSON ファイル。未指定時は走査先の .passwordscanner.json",
    )
    parser.add_argument(
        "--show-match",
        action="store_true",
        help="デバッグ用に一致した文字列そのものを表示する（既定は伏せ字）",
    )
    parser.add_argument(
        "--first-per-file",
        action="store_true",
        help="各ファイルの最初の検出だけを表示する（既定はすべて）",
    )
    parser.add_argument(
        "--format",
        choices=("text", "json"),
        default="text",
        help="出力形式（既定: text）",
    )
    parser.add_argument(
        "--max-bytes",
        type=int,
        default=DEFAULT_MAX_BYTES,
        help=f"この大きさを超えるファイルは読まない（既定: {DEFAULT_MAX_BYTES}）",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if not os.path.isdir(args.path):
        print(f"ディレクトリではありません: {args.path}", file=sys.stderr)
        return 2
    try:
        exclude = resolve_excludes(
            config_path=args.config,
            scan_root=args.path,
            extra_exclude=args.exclude,
            unexclude=args.unexclude,
        )
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"設定を読めません: {exc}", file=sys.stderr)
        return 2

    hits = scan_tree(
        args.path,
        exclude=exclude,
        max_bytes=args.max_bytes,
        show_match=args.show_match,
    )
    if args.first_per_file:
        hits = _first_per_file(hits)
    if args.format == "json":
        json.dump(
            [_hit_dict(hit) for hit in hits],
            sys.stdout,
            ensure_ascii=False,
            indent=2,
        )
        sys.stdout.write("\n")
    else:
        for hit in hits:
            shown = f" match={hit.match}" if hit.match is not None else ""
            print(
                f"{hit.path}:{hit.line}:{hit.column}: "
                f"[{hit.rule}] {hit.preview} (len {hit.length}){shown}"
            )
    print(f"{len(hits)} 件", file=sys.stderr)
    return 1 if hits else 0


def _first_per_file(hits: list[Hit]) -> list[Hit]:
    """Keep the earliest hit in each file. Scan order is the file order."""
    seen: set[str] = set()
    kept: list[Hit] = []
    for hit in hits:
        if hit.path in seen:
            continue
        seen.add(hit.path)
        kept.append(hit)
    return kept


def _hit_dict(hit: Hit) -> dict[str, object]:
    payload: dict[str, object] = {
        "path": hit.path,
        "line": hit.line,
        "column": hit.column,
        "rule": hit.rule,
        "preview": hit.preview,
        "length": hit.length,
    }
    if hit.match is not None:
        payload["match"] = hit.match
    return payload
