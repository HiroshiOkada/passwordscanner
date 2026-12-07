"""Allowlist behaviour that the sample scans were meant to lock in."""

import unittest

from passwordscanner.allowlist import PATTERNS, compiled_patterns
from passwordscanner.heuristics import RULE_EMBEDDED_SYMBOL, find_in_line


def tokens(text: str) -> list[str]:
    return [match.token for line in text.splitlines() for match in find_in_line(line)]


class AllowlistEvidenceTests(unittest.TestCase):
    def test_every_pattern_cites_a_repo_and_does_not_match_empty(self) -> None:
        self.assertGreaterEqual(len(PATTERNS), 1)
        for pattern, cre in compiled_patterns():
            self.assertTrue(pattern.reason.strip(), pattern.name)
            self.assertTrue(pattern.evidence, pattern.name)
            self.assertTrue(any("/" in item for item in pattern.evidence), pattern.name)
            self.assertIsNone(cre.fullmatch(""))
            self.assertEqual(list(cre.finditer("")), [])


class RequiredExamplesTests(unittest.TestCase):
    def test_embedded_dollar_still_matches(self) -> None:
        self.assertEqual(tokens("acde$efg"), ["acde$efg"])
        self.assertEqual(find_in_line("acde$efg")[0].rule, RULE_EMBEDDED_SYMBOL)

    def test_similar_infix_symbols_still_match(self) -> None:
        for secret in ("acde@efg", "acde#efg", "acde%efg", "acde*efg", "xx$password"):
            with self.subTest(secret=secret):
                self.assertIn(secret, tokens(secret))

    def test_overrightarrow_does_not_match(self) -> None:
        self.assertEqual(tokens(r"$\overrightarrow{CD}$"), [])
        self.assertEqual(tokens(r"\overrightarrow{CD}"), [])
        self.assertEqual(tokens(r"\overrightarrow{AB}"), [])
        self.assertEqual(tokens(r"\overrightarrow{h}_t"), [])
        self.assertEqual(tokens(r"\times\overrightarrow{OB}|$"), [])
        # Commands are removed even when glued to the previous letters.
        self.assertEqual(tokens(r"something\in"), [])

    def test_secret_next_to_math_still_matches(self) -> None:
        line = r"The vector $\overrightarrow{CD}$ then acde$efg."
        self.assertEqual(tokens(line), ["acde$efg"])
        glued = r"\indexsetup{othercode"
        self.assertEqual(tokens(glued), [])


class SamplePatternTests(unittest.TestCase):
    def test_code_and_mail_shapes_from_the_scans(self) -> None:
        quiet = [
            "#include",
            "$password",
            "${TRAVIS}",
            "$(CFLAGS)",
            "*pointer",
            "@options",
            "author@example.com",
            "https://example.com/docs/password-scanner/readme.html",
            r"\usepackage{sectsty}",
            "{equation}",
            "definition}",
            "%Suppose",
            "6.181637495665343e-11",
            "actions/checkout@v3",
            "pypa/gh-action-pypi-publish@release/v1",
            "google/oss-fuzz/infra/cifuzz/actions/build_fuzzers@master",
            "password",
            "UNITY_UINT32",
        ]
        for text in quiet:
            with self.subTest(text=text):
                self.assertEqual(tokens(text), [], text)

    def test_credential_url_is_not_allowlisted(self) -> None:
        self.assertTrue(tokens("https://user:secret@example.com/path"))

    def test_password_with_a_digit_still_matches(self) -> None:
        self.assertEqual(tokens("password1"), ["password1"])


if __name__ == "__main__":
    unittest.main()
