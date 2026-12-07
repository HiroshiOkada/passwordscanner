"""Heuristic checks, including the required symbol example."""

import unittest

from passwordscanner.heuristics import (
    RULE_EMBEDDED_SYMBOL,
    RULE_LONG_STRING,
    RULE_MIXED_SHAPE,
    classify,
    find_in_line,
)


def rules(text: str) -> list[str]:
    return [match.rule for line in text.splitlines() for match in find_in_line(line)]


def tokens(text: str) -> list[str]:
    return [match.token for line in text.splitlines() for match in find_in_line(line)]


class EmbeddedSymbolTests(unittest.TestCase):
    def test_dollar_inside_letters_matches(self) -> None:
        self.assertEqual(tokens("acde$efg"), ["acde$efg"])
        self.assertEqual(rules("acde$efg"), [RULE_EMBEDDED_SYMBOL])

    def test_at_hash_percent_and_similar_match(self) -> None:
        for secret in ("acde@efg", "acde#efg", "acde%efg", "acde&efg", "word!word"):
            with self.subTest(secret=secret):
                self.assertIn(secret, tokens(secret))

    def test_quoted_secret_matches(self) -> None:
        self.assertEqual(tokens('password = "acde$efg"'), ["acde$efg"])

    def test_env_assignment_keeps_the_value(self) -> None:
        self.assertEqual(tokens("value=acde$efg"), ["acde$efg"])
        self.assertEqual(rules("PASSWORD=hunter22"), [RULE_MIXED_SHAPE])

    def test_call_separators_keep_the_secret(self) -> None:
        self.assertEqual(tokens("foo(acde$efg)"), ["acde$efg"])
        self.assertEqual(tokens("foo(acde$efg, other)"), ["acde$efg"])

    def test_edge_punctuation_does_not_flag_a_word(self) -> None:
        self.assertEqual(tokens("wonderful!"), [])
        self.assertEqual(tokens('"beautiful"'), [])

    def test_short_symbol_token_is_ignored(self) -> None:
        self.assertEqual(tokens("$hort"), [])
        self.assertEqual(tokens("a$b"), [])

    def test_infix_hash_still_matches_when_hash_prefix_does_not(self) -> None:
        # Leading "#include" is allowlisted. A hash between letters is not.
        self.assertEqual(rules("acde#efg"), [RULE_EMBEDDED_SYMBOL])
        self.assertEqual(tokens("#include"), [])

    def test_json_syntax_is_not_a_word_with_a_symbol(self) -> None:
        self.assertEqual(tokens('{"unexclude":'), [])
        self.assertEqual(tokens('["dist"]}'), [])


class OrdinaryWordTests(unittest.TestCase):
    def test_english_words_are_not_flagged(self) -> None:
        words = [
            "password",
            "beautiful",
            "wonderful",
            "architecture",
            "something",
            "language",
            "Beautiful",
            "PASSWORD",
            "strengths",
            "JavaScript",
            "getElementById",
            "HTMLParser",
            "snake_case_name",
            "README.md",
            "package-lock.json",
            "cJSON_Parse",
            "UNITY_UINT32",
            "utf8_length",
            "snake_case_name2",
        ]
        for word in words:
            with self.subTest(word=word):
                self.assertEqual(classify(word), None)
                self.assertEqual(tokens(word), [])

    def test_irregular_mixed_case_is_flagged(self) -> None:
        self.assertEqual(classify("aBxZqWkp"), RULE_MIXED_SHAPE)

    def test_consonant_cluster_is_flagged(self) -> None:
        self.assertEqual(classify("bcdfghjkl"), RULE_MIXED_SHAPE)

    def test_letters_mixed_with_digits_are_flagged(self) -> None:
        self.assertEqual(classify("password1"), RULE_MIXED_SHAPE)
        self.assertEqual(classify("P@ssw0rd"), RULE_EMBEDDED_SYMBOL)


class LongStringTests(unittest.TestCase):
    def test_punctuation_banner_is_not_flagged(self) -> None:
        banner = "/*" + ("-" * 50) + "*/"
        self.assertGreaterEqual(len(banner), 40)
        self.assertEqual(classify(banner), None)

    def test_long_latin_string_is_flagged(self) -> None:
        token = "thequickbrownfoxjumpsoverthelazydogextra"
        self.assertGreaterEqual(len(token), 40)
        self.assertEqual(classify(token), RULE_LONG_STRING)

    def test_long_japanese_is_not_flagged(self) -> None:
        sentence = "これはパスワードではなく普通の文章です空白を挟まずに長く続いていても検出してはいけません"
        text = sentence * 5
        self.assertGreater(len(text), 40)
        self.assertEqual(classify(text), None)

    def test_long_korean_and_thai_are_not_flagged(self) -> None:
        korean = "이것은비밀번호가아니라일반문장입니다" * 4
        thai = "นี่เป็นประโยคภาษาไทยที่ไม่มีช่องว่างระหว่างคำ" * 4
        self.assertEqual(classify(korean), None)
        self.assertEqual(classify(thai), None)

    def test_long_latin_hidden_in_japanese_is_flagged(self) -> None:
        latin = "thequickbrownfoxjumpsoverthelazydogextra"
        text = ("前置きの文章" * 3) + latin + ("後書きの文章" * 3)
        self.assertEqual(classify(text), RULE_LONG_STRING)

    def test_symbol_token_hidden_in_japanese_is_flagged(self) -> None:
        text = "前置きacde$efg後書き"
        self.assertEqual(tokens(text), ["前置きacde$efg後書き"])
        self.assertEqual(rules(text), [RULE_EMBEDDED_SYMBOL])


class LinePositionTests(unittest.TestCase):
    def test_column_is_one_based(self) -> None:
        matches = find_in_line("  acde$efg")
        self.assertEqual(matches[0].column, 3)

    def test_two_tokens_on_one_line(self) -> None:
        found = tokens("see acde$efg and password1 please")
        self.assertEqual(found, ["acde$efg", "password1"])


if __name__ == "__main__":
    unittest.main()
