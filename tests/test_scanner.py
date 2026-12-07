"""Directory walk, exclusions, binary skip, and redacted output."""

import json
import os
import subprocess
import sys
import tempfile
import unittest

from passwordscanner.scanner import redact, scan_tree


SECRET = "acde$efg"


def write(path: str, text: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


class RedactTests(unittest.TestCase):
    def test_short_token_keeps_edges_only(self) -> None:
        preview = redact(SECRET)
        self.assertNotIn(SECRET, preview)
        self.assertNotIn("$", preview)
        self.assertTrue(preview.startswith("a"))
        self.assertTrue(preview.endswith("g"))


class ScanTreeTests(unittest.TestCase):
    def test_default_excludes_skip_vendor_trees(self) -> None:
        with tempfile.TemporaryDirectory() as root:
            write(os.path.join(root, "src", "app.txt"), f"token = {SECRET}\n")
            write(os.path.join(root, "node_modules", "lib.txt"), SECRET + "\n")
            write(os.path.join(root, "dist", "bundle.txt"), SECRET + "\n")
            write(os.path.join(root, "build", "out.txt"), SECRET + "\n")
            write(os.path.join(root, "vendor", "lib.txt"), SECRET + "\n")
            write(os.path.join(root, ".git", "config"), SECRET + "\n")
            write(os.path.join(root, "src", "note.txt"), "wonderful architecture\n")
            hits = scan_tree(root, exclude={"node_modules", "dist", "build", "vendor", ".git"})
            self.assertEqual(len(hits), 1)
            self.assertEqual(hits[0].path, os.path.join("src", "app.txt"))
            self.assertNotIn(SECRET, hits[0].preview)

    def test_unexclude_scans_that_directory(self) -> None:
        with tempfile.TemporaryDirectory() as root:
            write(os.path.join(root, "dist", "bundle.txt"), SECRET + "\n")
            hits = scan_tree(root, exclude=set())
            self.assertEqual(len(hits), 1)

    def test_binary_nul_and_extension_are_skipped(self) -> None:
        with tempfile.TemporaryDirectory() as root:
            binary = os.path.join(root, "data.txt")
            with open(binary, "wb") as handle:
                handle.write(b"before\x00" + SECRET.encode() + b"\n")
            write(os.path.join(root, "photo.png"), SECRET + "\n")
            hits = scan_tree(root, exclude=set())
            self.assertEqual(hits, [])

    def test_show_match_keeps_the_token_for_debugging(self) -> None:
        with tempfile.TemporaryDirectory() as root:
            write(os.path.join(root, "secret.txt"), SECRET + "\n")
            hidden = scan_tree(root, exclude=set(), show_match=False)
            shown = scan_tree(root, exclude=set(), show_match=True)
            self.assertIsNone(hidden[0].match)
            self.assertEqual(shown[0].match, SECRET)


class CliTests(unittest.TestCase):
    def test_cli_redacts_by_default_and_config_unexclude(self) -> None:
        with tempfile.TemporaryDirectory() as root:
            write(os.path.join(root, "dist", "bundle.txt"), f"value={SECRET}\n")
            write(os.path.join(root, "keep.txt"), "wonderful\n")
            config = os.path.join(root, "scanner.json")
            with open(config, "w", encoding="utf-8") as handle:
                json.dump({"unexclude": ["dist"]}, handle)

            redacted = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "passwordscanner",
                    root,
                    "--config",
                    config,
                    "--format",
                    "json",
                ],
                cwd=os.path.abspath(os.path.join(os.path.dirname(__file__), "..")),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(redacted.returncode, 1, redacted.stderr)
            payload = json.loads(redacted.stdout)
            self.assertEqual(len(payload), 1)
            self.assertNotIn(SECRET, redacted.stdout)
            self.assertNotIn("match", payload[0])

            shown = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "passwordscanner",
                    root,
                    "--config",
                    config,
                    "--show-match",
                    "--format",
                    "json",
                ],
                cwd=os.path.abspath(os.path.join(os.path.dirname(__file__), "..")),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(shown.returncode, 1, shown.stderr)
            revealed = json.loads(shown.stdout)
            self.assertEqual(revealed[0]["match"], SECRET)

    def test_first_per_file_prints_only_the_earliest_hit(self) -> None:
        with tempfile.TemporaryDirectory() as root:
            write(
                os.path.join(root, "a.txt"),
                f"{SECRET}\npassword1\n",
            )
            write(os.path.join(root, "b.txt"), "password1\n")
            common = [sys.executable, "-m", "passwordscanner", root, "--format", "json"]
            cwd = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

            everything = subprocess.run(
                common,
                cwd=cwd,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(everything.returncode, 1, everything.stderr)
            all_hits = json.loads(everything.stdout)
            self.assertEqual(
                [(hit["path"], hit["line"]) for hit in all_hits],
                [("a.txt", 1), ("a.txt", 2), ("b.txt", 1)],
            )
            self.assertIn("3 件", everything.stderr)

            limited = subprocess.run(
                [*common, "--first-per-file"],
                cwd=cwd,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(limited.returncode, 1, limited.stderr)
            kept = json.loads(limited.stdout)
            self.assertEqual(
                [(hit["path"], hit["line"]) for hit in kept],
                [("a.txt", 1), ("b.txt", 1)],
            )
            self.assertIn("2 件", limited.stderr)

    def test_clean_tree_exits_zero(self) -> None:
        with tempfile.TemporaryDirectory() as root:
            write(os.path.join(root, "note.txt"), "ordinary wonderful language\n")
            result = subprocess.run(
                [sys.executable, "-m", "passwordscanner", root],
                cwd=os.path.abspath(os.path.join(os.path.dirname(__file__), "..")),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main()
