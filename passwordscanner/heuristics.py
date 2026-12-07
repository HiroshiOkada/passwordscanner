"""Password-shape heuristics.

Rules (also described in the README):

1. ``embedded-symbol`` — a token of at least ``MIN_TOKEN_LEN`` characters
   contains a symbol ordinary English words do not use (``TRIGGER_SYMBOLS``),
   and the token is otherwise word-like. That means either the symbol sits
   between ASCII letters or digits (``acde$efg``) or, once those symbols are
   removed, only ASCII letters and digits remain (``#include``, ``$password``).
   A JSON fragment such as ``{"key":`` is not word-like: quotes and colons
   remain. Wrapping quotes and punctuation that only sits on the edges
   (``. , ; : ! ?``) are removed first, so ``hello!`` is not a hit.
   ``_ - . / :`` are not trigger symbols: they show up constantly in
   identifiers, file names, and paths. ``= ( ) [ ] , ;`` are separators
   (assignments, calls, and argument lists), not part of the token. A token
   that is only a code identifier with an underscore (``UNITY_UINT32``,
   ``cJSON_Parse``) is not treated as a password: sample scans were dominated
   by those names. ``password1`` has no underscore and still matches.

2. ``mixed-shape`` — a token of at least ``MIN_TOKEN_LEN`` characters that does
   not look like an ordinary English word or a calm identifier, and that has
   letters mixed with digits, irregular mixed case, a long consonant run, or
   high Shannon entropy.

3. ``long-string`` — after characters from scripts that do not separate words
   with spaces (Japanese, Chinese, Korean, Thai, and similar) are removed, the
   remaining Latin/symbol run is still at least ``LONG_TOKEN_LEN`` characters.
   A long run that is mostly those scripts is ignored.

Ordinary English words (letters, with optional internal ``'`` or ``-``, in
lower / UPPER / Title case, or mild CamelCase) are not flagged by rule 2.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

from passwordscanner.allowlist import strip_allowlisted

MIN_TOKEN_LEN = 8
LONG_TOKEN_LEN = 40
IRREGULAR_CASE_RATE = 0.6
MIN_VOWEL_RATIO = 0.12
MAX_VOWEL_RATIO = 0.85
MAX_CONSONANT_RUN = 6
MIN_ENTROPY_LEN = 16
ENTROPY_THRESHOLD = 3.8

# Symbols that do not occur inside ordinary English words. See module docstring
# for the characters deliberately left out.
TRIGGER_SYMBOLS = set("@#$%^&*+~\\|<>{}[]!?")

_EDGE = set(".,;:!?\"'`")
_VOWELS = set("aeiouy")
_TOKEN_RE = re.compile(r"\S+")
# Split assignments, calls, and argument lists. `acde$efg` has none of these,
# so it stays one token. `PASSWORD=hunter22` and `foo(acde$efg)` do not.
_PIECE_RE = re.compile(r"[^=()[\],;]+")
_IDENTIFIER_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_WORD_RE = re.compile(r"[A-Za-z]+(?:['-][A-Za-z]+)*")

RULE_EMBEDDED_SYMBOL = "embedded-symbol"
RULE_MIXED_SHAPE = "mixed-shape"
RULE_LONG_STRING = "long-string"


@dataclass(frozen=True)
class Match:
    rule: str
    token: str
    column: int  # 1-based column in the line


def find_in_line(line: str) -> list[Match]:
    """Return password-like chunks on one line, without a trailing newline."""
    found: list[Match] = []
    for raw_match in _TOKEN_RE.finditer(line):
        raw = raw_match.group()
        base = raw_match.start()
        for chunk, offset in _chunks(raw):
            rule = classify(chunk)
            if rule:
                found.append(Match(rule=rule, token=chunk, column=base + offset + 1))
    return found


def classify(token: str) -> str | None:
    """Classify one already-normalized token. ``None`` means do not flag."""
    if not token or token.isspace():
        return None

    core, _ = _strip_edges(strip_unspaced_scripts(token))
    mostly_unspaced = _mostly_unspaced(token)
    target, _ = _strip_edges(core if mostly_unspaced else token)

    if len(target) >= MIN_TOKEN_LEN:
        if _embedded_symbol(target):
            return RULE_EMBEDDED_SYMBOL
        # Underscore identifiers (macros, snake_case, cJSON_Parse) flooded
        # sample scans. They are names, including ones with digits
        # (UNITY_UINT32). A digit stuck to a word (password1) has no underscore.
        if _is_code_identifier(target):
            return None
        if _looks_like_ordinary_word(target):
            if _is_long_string(core):
                return RULE_LONG_STRING
            return None
        if _has_letter_and_digit(target):
            return RULE_MIXED_SHAPE
        if _irregular_case(target):
            return RULE_MIXED_SHAPE
        if max_consonant_run(target) >= MAX_CONSONANT_RUN:
            return RULE_MIXED_SHAPE
        # A still-long Latin/symbol core is the long-string rule, including
        # when CJK characters sit beside it and would inflate entropy.
        if _is_long_string(core):
            return RULE_LONG_STRING
        if _high_entropy(target):
            return RULE_MIXED_SHAPE

    if _is_long_string(core):
        return RULE_LONG_STRING
    return None


def strip_unspaced_scripts(token: str) -> str:
    """Drop characters from scripts that do not use spaces between words."""
    return "".join(ch for ch in token if not is_unspaced_script(ch))


def is_unspaced_script(ch: str) -> bool:
    """True for Han, Hiragana, Katakana, Hangul, Thai, Lao, Khmer, Myanmar."""
    code = ord(ch)
    return (
        0x0E00 <= code <= 0x0E7F  # Thai
        or 0x0E80 <= code <= 0x0EFF  # Lao
        or 0x1000 <= code <= 0x109F  # Myanmar
        or 0x1100 <= code <= 0x11FF  # Hangul Jamo
        or 0x1780 <= code <= 0x17FF  # Khmer
        or 0x3040 <= code <= 0x30FF  # Hiragana and Katakana
        or 0x31F0 <= code <= 0x31FF  # Katakana phonetic extensions
        or 0x3400 <= code <= 0x9FFF  # CJK Extension A and Unified Ideographs
        or 0xA960 <= code <= 0xA97F  # Hangul Jamo Extended-A
        or 0xAC00 <= code <= 0xD7FF  # Hangul syllables and Jamo Extended-B
        or 0xF900 <= code <= 0xFAFF  # CJK compatibility ideographs
        or 0xFF66 <= code <= 0xFF9D  # halfwidth Katakana
        or 0x20000 <= code <= 0x2CEAF  # CJK extensions B–F
    )


def shannon_entropy(text: str) -> float:
    if not text:
        return 0.0
    counts = Counter(text)
    length = len(text)
    return -sum((count / length) * math.log2(count / length) for count in counts.values())


def max_consonant_run(token: str) -> int:
    best = 0
    run = 0
    for ch in token.lower():
        if "a" <= ch <= "z" and ch not in _VOWELS:
            run += 1
            if run > best:
                best = run
        else:
            run = 0
    return best


def _chunks(raw: str) -> list[tuple[str, int]]:
    pieces: list[tuple[str, int]] = []
    for part in _PIECE_RE.finditer(raw):
        stripped, offset = _strip_edges(part.group())
        if not stripped:
            continue
        pieces.extend(_without_allowlist(stripped, part.start() + offset))
    return pieces


def _without_allowlist(stripped: str, offset: int) -> list[tuple[str, int]]:
    """Drop allowlisted spans, then do the same to whatever is left.

    A LaTeX command can sit in front of ``{word``. The first pass removes the
    command and the second pass sees that the leftover is brace-markup.
    """
    leftovers = strip_allowlisted(stripped)
    if leftovers == [stripped]:
        return [(stripped, offset)]

    chunks: list[tuple[str, int]] = []
    cursor = 0
    for chunk in leftovers:
        index = stripped.find(chunk, cursor)
        if index < 0:
            continue
        chunks.extend(_without_allowlist(chunk, offset + index))
        cursor = index + len(chunk)
    return chunks


def _strip_edges(token: str) -> tuple[str, int]:
    """Remove wrapping quotes and punctuation that only touches the edges."""
    start = 0
    end = len(token)
    changed = True
    while changed and end > start:
        changed = False
        while start < end and token[start] in _EDGE:
            start += 1
            changed = True
        while end > start and token[end - 1] in _EDGE:
            end -= 1
            changed = True
        if (
            end - start >= 2
            and token[start] == token[end - 1]
            and token[start] in "\"'`"
        ):
            start += 1
            end -= 1
            changed = True
    return token[start:end], start


def _mostly_unspaced(token: str) -> bool:
    if not token:
        return False
    unspaced = sum(1 for ch in token if is_unspaced_script(ch))
    return unspaced >= 0.5 * len(token)


def _is_long_string(core: str) -> bool:
    """Very long Latin/symbol run. Punctuation banners and identifiers are not.

    Comment rules like ``/*----*/`` have no letter or digit. Sample C trees
    were full of those, and of very long ``snake_case`` names.
    """
    return (
        len(core) >= LONG_TOKEN_LEN
        and _has_ascii_alnum(core)
        and not _is_code_identifier(core)
    )


def _is_code_identifier(token: str) -> bool:
    """True for snake_case / MACRO_NAMES, which sample code is full of."""
    return "_" in token and _IDENTIFIER_RE.fullmatch(token) is not None


def _has_ascii_alnum(token: str) -> bool:
    return any(_is_ascii_alnum(ch) for ch in token)


def _is_ascii_letter(ch: str) -> bool:
    return ("A" <= ch <= "Z") or ("a" <= ch <= "z")


def _is_ascii_digit(ch: str) -> bool:
    return "0" <= ch <= "9"


def _is_ascii_alnum(ch: str) -> bool:
    return _is_ascii_letter(ch) or _is_ascii_digit(ch)


def _embedded_symbol(token: str) -> bool:
    """True when a non-word symbol is inside an otherwise word-like token."""
    if not any(ch in TRIGGER_SYMBOLS for ch in token):
        return False
    for index, ch in enumerate(token):
        if ch not in TRIGGER_SYMBOLS or index == 0 or index == len(token) - 1:
            continue
        if _is_ascii_alnum(token[index - 1]) and _is_ascii_alnum(token[index + 1]):
            return True
    rest = [ch for ch in token if ch not in TRIGGER_SYMBOLS]
    return bool(rest) and all(_is_ascii_alnum(ch) for ch in rest) and any(
        _is_ascii_letter(ch) for ch in rest
    )


def _has_letter_and_digit(token: str) -> bool:
    return any(_is_ascii_letter(ch) for ch in token) and any(
        _is_ascii_digit(ch) for ch in token
    )


def _looks_like_ordinary_word(token: str) -> bool:
    if not _WORD_RE.fullmatch(token):
        return False
    for part in re.split(r"['-]", token):
        if not part or not _ordinary_case(part):
            return False
    letters = re.sub(r"['-]", "", token).lower()
    ratio = _vowel_ratio(letters)
    if ratio < MIN_VOWEL_RATIO or ratio > MAX_VOWEL_RATIO:
        return False
    if max_consonant_run(letters) >= MAX_CONSONANT_RUN:
        return False
    return True


def _ordinary_case(part: str) -> bool:
    if part.islower() or part.isupper():
        return True
    if len(part) >= 2 and part[0].isupper() and part[1:].islower():
        return True
    # Mild CamelCase (JavaScript, getElementById), not alternating random case.
    letters = [ch for ch in part if ch.isalpha()]
    if not letters:
        return False
    has_lower = any(ch.islower() for ch in letters)
    has_upper = any(ch.isupper() for ch in letters)
    if has_lower and has_upper and _case_change_rate(letters) < IRREGULAR_CASE_RATE:
        return True
    return False


def _irregular_case(token: str) -> bool:
    letters = [ch for ch in token if _is_ascii_letter(ch)]
    if len(letters) < 2:
        return False
    if not any(ch.islower() for ch in letters) or not any(ch.isupper() for ch in letters):
        return False
    return _case_change_rate(letters) >= IRREGULAR_CASE_RATE


def _case_change_rate(letters: list[str]) -> float:
    if len(letters) < 2:
        return 0.0
    changes = sum(
        1
        for left, right in zip(letters, letters[1:])
        if left.isupper() != right.isupper()
    )
    return changes / (len(letters) - 1)


def _vowel_ratio(letters: str) -> float:
    if not letters:
        return 0.0
    vowels = sum(1 for ch in letters if ch in _VOWELS)
    return vowels / len(letters)


def _high_entropy(token: str) -> bool:
    """Entropy signal for gibberish that other shape checks did not catch.

    Paths and file names (they contain ``/`` or ``.``) are left to the other
    rules. A dotted name like ``README.md`` should not match on entropy alone.
    """
    if len(token) < MIN_ENTROPY_LEN:
        return False
    if "/" in token or "." in token:
        return False
    return shannon_entropy(token) >= ENTROPY_THRESHOLD
