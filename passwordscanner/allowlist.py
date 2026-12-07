"""Non-secret patterns ignored by the scanner.

Every pattern was added after it showed up as a repeated false positive in the
public clones under samples/ (see samples/NOTES.md). Do not add a pattern
without a repository citation.

Patterns are searched inside a whitespace-delimited token. Matching spans are
removed and the leftovers are checked again, so a real secret next to markup
is still reported. ``acde$efg`` does not match any pattern below: the ``$``
is between letters, and the shell / LaTeX patterns require a leading sigil
or a ``$...$`` pair that actually looks like math.
"""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class AllowPattern:
    """One allowlisted span."""

    name: str
    regex: str
    reason: str
    evidence: tuple[str, ...]


# Counts are findings in the pre-allowlist scan that contained this shape.
# They are summarized again in samples/NOTES.md.
PATTERNS: tuple[AllowPattern, ...] = (
    AllowPattern(
        name="latex-command",
        regex=r"\\[A-Za-z]+(?:\[[^\[\]]*\]|\{[^{}]*\})*",
        reason=(
            "バックスラッシュで始まるコマンド。数式の \\overrightarrow{CD} や "
            "\\usepackage、C の \\n / \\uXXXX が同じ形で大量に出た。"
            "ノートでは x\\in や \\times\\overrightarrow のように直前の文字へ"
            "くっついているので、直前が英字でも外す。そのため acde\\efg は残らない。"
            "acde$efg はバックスラッシュが無いので残る。"
        ),
        evidence=(
            "dalcde/cam-notes（コマンド約 14.5 万件、\\overrightarrow 36 件: AB, AC, BC など）",
            "stanfordnlp/cs224n-winter17-notes（コマンド 3682 件、\\overrightarrow 16 件: king, h_t など）",
            "nyu-dl/dl4mt-tutorial（コマンド 288 件、\\newcommand{\\ora}{\\overrightarrow}）",
            "sb2nov/resume（コマンド 122 件）",
            "DaveGamble/cJSON（\\n や \\uXXXX など 234 件）",
        ),
    ),
    AllowPattern(
        name="latex-inline-math",
        regex="\\$[^$\n]{0,400}(?:\\\\[A-Za-z]+|[_^])[^$\n]{0,400}\\$",
        reason=(
            "$...$ で囲み、中にコマンドか下付き _ か上付き ^ があるインライン数式。"
            "$\\overrightarrow{CD}$ はここで落ちる。$ が一つの acde$efg や、"
            "中身がただの単語の $secret$ には当てはめない。"
        ),
        evidence=(
            "dalcde/cam-notes（$...$ を含むトークン約 1.2 万件）",
            "stanfordnlp/cs224n-winter17-notes（145 件。$\\alpha$ や $x_{t-1}$）",
            "nyu-dl/dl4mt-tutorial（78 件）",
        ),
    ),
    AllowPattern(
        name="latex-brace-word",
        regex=r"^(?:\{[A-Za-z]+\}|[A-Za-z]+\}|\{[A-Za-z]+)+$",
        reason=(
            "英単語と波括弧だけの LaTeX の引数。{equation} や definition}、"
            "Technology}{Atlanta のように閉じ括弧と次の引数がくっついた形。"
            "括弧が単語の途中にある acde}efg には当てはめない。"
        ),
        evidence=(
            "dalcde/cam-notes（末尾が } の単語が数千件）",
            "stanfordnlp/cs224n-winter17-notes（definition} や {equation} など 283 件）",
            "sb2nov/resume（{article} や Technology}{Atlanta）",
        ),
    ),
    AllowPattern(
        name="latex-comment-word",
        regex=r"^%[A-Za-z]+$",
        reason=(
            "行コメントの % が直後の英単語にくっついたもの（%Suppose など）。"
            "単語の途中の %（acde%efg）には当てはめない。"
        ),
        evidence=(
            "dalcde/cam-notes（%Suppose, %Therefore など 100 件）",
            "stanfordnlp/cs224n-winter17-notes（%Similarly など 5 件）",
        ),
    ),
    AllowPattern(
        name="scientific-notation",
        regex=r"^\d+\.\d+[eE][+-]?\d+$",
        reason="指数表記の数値。password1 のような英字混じりには当てはめない。",
        evidence=(
            "dalcde/cam-notes（6.18...e-11 の形が 5182 件、ほぼすべて別の数値）",
        ),
    ),
    AllowPattern(
        name="hash-identifier",
        regex=r"(?<![A-Za-z0-9])#[A-Za-z_][A-Za-z0-9_]*",
        reason=(
            "先頭が # の識別子。C の #include / #define、Makefile や Perl の "
            "コメント語。直前が英数字の acde#efg には当てはめない。"
        ),
        evidence=(
            "DaveGamble/cJSON（#include を中心に 478 件）",
            "nyu-dl/dl4mt-tutorial（Perl の #special など 51 件）",
            "pypa/sampleproject（11 件）",
            "dalcde/cam-notes（30 件）",
        ),
    ),
    AllowPattern(
        name="shell-braced-var",
        regex=r"^\$\{[A-Za-z_][A-Za-z0-9_]*\}$",
        reason="トークン全体が ${VAR} のときだけ。acde${secret} のような混在は残す。",
        evidence=(
            "DaveGamble/cJSON（CMake / Travis の ${...} 78 件）",
            "nyu-dl/dl4mt-tutorial（シェルの ${...} 40 件）",
        ),
    ),
    AllowPattern(
        name="shell-var",
        regex=r"^\$[A-Za-z_][A-Za-z0-9_]*$",
        reason="トークン全体が $VAR のときだけ。途中に $ がある acde$efg は残す。",
        evidence=(
            "nyu-dl/dl4mt-tutorial（Perl の $reference など、$識別子を含むトークン 118 件）",
            "DaveGamble/cJSON（シェルの $VAR を含むトークン 16 件）",
            "stanfordnlp/cs224n-winter17-notes（$識別子を含むトークン 42 件。数式の $x も含むため、トークン全体が $VAR のときだけ外す）",
        ),
    ),
    AllowPattern(
        name="url",
        regex=r"^https?://[^\s@]+$",
        reason=(
            "トークン全体が http(s) URL で、@ を含まないとき。"
            "https://user:secret@host のように @ があるものは残し、埋め込み記号として見る。"
        ),
        evidence=(
            "DaveGamble/cJSON（176 件）",
            "pypa/sampleproject（20 件）",
            "stanfordnlp/cs224n-winter17-notes（50 件）",
            "nyu-dl/dl4mt-tutorial（17 件）",
            "dalcde/cam-notes（20 件）",
            "sb2nov/resume（3 件）",
        ),
    ),
    AllowPattern(
        name="email",
        regex=r"(?<![A-Za-z0-9:])[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}",
        reason=(
            "ドメインにドットがあるメールアドレス。acde@efg のようにドットがないものは残す。"
            "直前が : のときは当てはめないので、URL の user:secret@host は隠さない。"
        ),
        evidence=(
            "DaveGamble/cJSON（ksm@pobox.com など 6 件）",
            "pypa/sampleproject（author@example.com, maintainer@example.com）",
            "sb2nov/resume（mailto: のアドレス）",
            "dalcde/cam-notes（<coolwanglu@gmail.com>）",
        ),
    ),
    AllowPattern(
        name="c-pointer",
        regex=r"(?<![A-Za-z0-9])\*[A-Za-z_][A-Za-z0-9_]*",
        reason=(
            "先頭が * の C のポインタ名（*pointer, *filename）。"
            "途中の *（acde*efg）には当てはめない。"
        ),
        evidence=("DaveGamble/cJSON（*pointer など 161 件、58 種類）",),
    ),
    AllowPattern(
        name="github-action",
        regex=r"^[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)+@(?:v\d+|master|release/v\d+)$",
        reason=(
            "GitHub Actions の uses: 行。owner/repo@v3 や @master、@release/v1。"
            "スラッシュが無く @ が単語の途中にある acde@efg には当てはめない。"
        ),
        evidence=(
            "pypa/sampleproject（actions/checkout@v3 など 5 件、このリポジトリの残り全部）",
            "DaveGamble/cJSON（actions/checkout@v2 と oss-fuzz の @master）",
            "sindresorhus/is-plain-obj（actions/checkout@v4, actions/setup-node@v4）",
            "sb2nov/resume（actions/checkout@v4, addnab/docker-run-action@v3 など）",
        ),
    ),
    AllowPattern(
        name="at-identifier",
        regex=r"(?<![A-Za-z0-9])@[A-Za-z][A-Za-z0-9]*",
        reason=(
            "先頭が @ の識別子。Unity の @options や変更履歴の @ユーザ名。"
            "途中の @（acde@efg）には当てはめない。"
        ),
        evidence=(
            "DaveGamble/cJSON（@options が 76 件、@名前 を含め 123 件）",
        ),
    ),
)


_COMPILED: tuple[tuple[AllowPattern, re.Pattern[str]], ...] = tuple(
    (pattern, re.compile(pattern.regex)) for pattern in PATTERNS
)


def compiled_patterns() -> tuple[tuple[AllowPattern, re.Pattern[str]], ...]:
    return _COMPILED


def strip_allowlisted(token: str) -> list[str]:
    """Return the pieces of ``token`` that did not match an allowlisted span."""
    spans: list[tuple[int, int]] = []
    for _pattern, cre in _COMPILED:
        for match in cre.finditer(token):
            if match.end() > match.start():
                spans.append((match.start(), match.end()))
    if not spans:
        return [token]

    spans.sort()
    merged: list[tuple[int, int]] = []
    for start, end in spans:
        if not merged or start > merged[-1][1]:
            merged.append((start, end))
        else:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))

    chunks: list[str] = []
    cursor = 0
    for start, end in merged:
        if start > cursor:
            chunks.append(token[cursor:start])
        cursor = end
    if cursor < len(token):
        chunks.append(token[cursor:])
    return [chunk for chunk in chunks if chunk.strip()]
