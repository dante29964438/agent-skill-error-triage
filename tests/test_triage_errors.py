#!/usr/bin/env python3
"""Tests for scripts/triage_errors.py. Run: python3 -m unittest discover -s tests -v"""

import json
import os
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import triage_errors as te  # noqa: E402

SCRIPT = os.path.join(os.path.dirname(__file__), "..", "scripts", "triage_errors.py")

SAMPLE = [
    "2026-01-05T10:00:01Z INFO server started on port 8080",
    "2026-01-05T10:01:00Z ERROR request 42 failed: connection refused to 10.0.0.5:5432",
    "2026-01-05T10:02:00Z ERROR request 43 failed: connection refused to 10.0.0.5:5432",
    "2026-01-05T10:03:00Z ERROR request 99 failed: connection refused to 10.0.0.9:5432",
    "2026-01-05T10:04:00Z WARN cache is 90% full",
    "2026-01-05T10:05:00Z CRITICAL disk write failed: No space left on device",
    "2026-01-05T10:06:00Z ERROR upstream returned 429 rate limit exceeded for user a@example.com",
    "a plain line with no level at all",
]


class NormalizeTests(unittest.TestCase):
    def test_volatile_tokens_collapse(self):
        a = te.normalize("request 42 failed for user a@example.com")
        b = te.normalize("request 99 failed for user b@example.com")
        self.assertEqual(a, b)

    def test_uuid_and_path(self):
        out = te.normalize("job 550e8400-e29b-41d4-a716-446655440000 wrote /var/log/app.log")
        self.assertIn("<uuid>", out)
        self.assertIn("<path>", out)


class TriageTests(unittest.TestCase):
    def test_repeats_group_and_warnings_excluded_by_default(self):
        groups = te.triage(SAMPLE)
        self.assertEqual(len(groups), 3)
        refused = [g for g in groups if "connection refused" in g.title][0]
        self.assertEqual(refused.count, 3)
        self.assertEqual(refused.first_seen, "2026-01-05T10:01:00Z")
        self.assertEqual(refused.last_seen, "2026-01-05T10:03:00Z")

    def test_critical_sorts_first(self):
        groups = te.triage(SAMPLE)
        self.assertEqual(groups[0].level, "CRITICAL")
        self.assertIn("Disk", groups[0].likely_cause)

    def test_include_warnings(self):
        groups = te.triage(SAMPLE, include_warnings=True)
        self.assertEqual(len(groups), 4)

    def test_rate_limit_classification(self):
        cause, fix = te.classify("upstream returned 429 rate limit exceeded")
        self.assertIn("rate limit", cause)
        self.assertTrue(fix)

    def test_exception_without_level_is_error(self):
        groups = te.triage(["ValueError: invalid literal for int()"])
        self.assertEqual(len(groups), 1)
        self.assertEqual(groups[0].level, "ERROR")

    def test_empty_input(self):
        self.assertEqual(te.triage([]), [])
        self.assertIn("No error lines found", te.to_markdown([], 0))


class CliTests(unittest.TestCase):
    def run_cli(self, args, stdin_text):
        return subprocess.run([sys.executable, SCRIPT, *args],
                              input=stdin_text, capture_output=True, text=True)

    def test_json_output(self):
        proc = self.run_cli(["--format", "json"], "\n".join(SAMPLE))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data["error_groups"], 3)
        self.assertEqual(data["error_occurrences"], 5)

    def test_max_groups(self):
        proc = self.run_cli(["--format", "json", "--max-groups", "1"],
                            "\n".join(SAMPLE))
        data = json.loads(proc.stdout)
        self.assertEqual(len(data["groups"]), 1)

    def test_missing_file_exits_2(self):
        proc = self.run_cli(["/nonexistent/definitely-missing.log"], "")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("cannot read", proc.stderr)


if __name__ == "__main__":
    unittest.main()
