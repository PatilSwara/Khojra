import json
import socket
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def deny_network(*args, **kwargs):
    raise AssertionError("Network disabled in offline tests")


class FoundationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.guard = patch.object(socket.socket, "connect", deny_network)
        cls.guard.start()
        cls.addClassCleanup(cls.guard.stop)
        cls.jobs = json.loads((ROOT / "data/synthetic_jobs.json").read_text())

    def test_unique_synthetic_records(self):
        self.assertEqual(len(self.jobs), len({j["id"] for j in self.jobs}))
        for j in self.jobs:
            self.assertTrue(j["synthetic"])
            self.assertTrue(j["url"].startswith("https://example.invalid/"))

    def test_edge_cases(self):
        self.assertTrue(
            {
                "compatible",
                "duration_conflict",
                "country_conflict",
                "missing_fields",
                "graduation_conflict",
                "closed",
                "java",
                "javascript",
                "training_ad",
            }.issubset({j["case"] for j in self.jobs})
        )

    def test_unknown_is_preserved(self):
        j = next(j for j in self.jobs if j["case"] == "missing_fields")
        self.assertIsNone(j["duration_months"])
        self.assertIsNone(j["stipend_monthly_inr"])

    def test_network_guard(self):
        with socket.socket() as s:
            with self.assertRaisesRegex(AssertionError, "disabled"):
                s.connect(("127.0.0.1", 9))


if __name__ == "__main__":
    unittest.main()
