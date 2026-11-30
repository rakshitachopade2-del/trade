"""Offline regression tests for the quarterly filing source archive."""

import csv
import hashlib
import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from backend.app import earnings_release_sources as source


class FilingCacheTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.url = "https://www.nseindia.in/synthetic-source"

    def test_parallel_initial_reads_and_refresh_preserve_original_bytes(self):
        original = b'[{"synthetic": 1}]'
        revised = b'[{"synthetic": 2}]'
        cache = source.FilingCache(self.root, fetch=lambda _: original)
        with ThreadPoolExecutor(2) as pool:
            responses = list(pool.map(lambda _: cache.get(self.url, "json"), range(2)))
        self.assertEqual(1, cache.requests)
        self.assertEqual(responses[0], responses[1])
        newer, _ = source.FilingCache(self.root, refresh=True, fetch=lambda _: revised).get(self.url, "json")
        old, _ = responses[0]
        self.assertNotEqual(old["sha256"], newer["sha256"])
        self.assertEqual(original, (self.root / old["path"]).read_bytes())
        index = next((self.root / "requests").glob("*.json"))
        self.assertEqual([old, newer], json.loads(index.read_text()))
        (self.root / newer["path"]).write_bytes(original)
        with self.assertRaisesRegex(ValueError, "Corrupt"):
            cache.get(self.url, "json")

    def test_changed_timestamp_and_pdf_are_withheld_and_old_manifests_preserved(self):
        doc = b"%PDF-SYNTHETIC"
        catalog = self.root / "catalog.csv"
        recorded = {"symbol": "SYNTHETIC", "period_end": "2024-03-31", "filing_id": "42",
                    "released_at": "2024-04-12T15:36:49+05:30", "source_sha256": hashlib.sha256(doc).hexdigest()}
        fact = {"symbol": "SYNTHETIC", "period_end": recorded["period_end"], "value": 0, "prior_year_value": 1,
                "source_line": "Synthetic test row", "source_page": 1, "comparison_caution": None,
                "caution_source_page": None}
        encoded = json.dumps(fact, sort_keys=True, separators=(",", ":")).encode()
        recorded["fact_sha256"] = hashlib.sha256(encoded).hexdigest()
        with catalog.open("w") as output:
            writer = csv.DictWriter(output, fieldnames=recorded)
            writer.writeheader()
            writer.writerow(recorded)
        row = {"seq_id": "42", "an_dt": "12-Apr-2024 15:36:45", "exchdisstime": "12-Apr-2024 15:36:49",
               "attchmntFile": self.url + ".pdf", "symbol": "SYNTHETIC", "desc": "Synthetic financial result"}
        raw = source.FilingCache
        def reader(url):
            return doc if url.endswith(".pdf") else json.dumps([row]).encode()

        with patch.object(source, "CATALOG", catalog), patch.object(
            source, "FilingCache", side_effect=lambda path, refresh: raw(path, refresh=refresh, fetch=reader)
        ):
            first, calls = source.capture(self.root)
            self.assertEqual(2, calls)
            self.assertEqual(first["events"][0]["released_at"], recorded["released_at"])
            self.assertEqual(first["events"][0]["fundamentals"], [])
            self.assertEqual(source.capture(self.root), (first, 0))

            review_file = self.root / "reviewed-fundamentals.json"
            source.save_json(review_file, {recorded["source_sha256"]: fact})
            enriched, calls = source.capture(self.root)
            self.assertEqual(0, calls)
            self.assertEqual(enriched["events"][0]["fundamentals"][0]["value"], 0)
            fact["value"] = 2
            source.save_json(review_file, {recorded["source_sha256"]: fact})
            with self.assertRaisesRegex(ValueError, "Reviewed fundamental record changed"):
                source.capture(self.root)

            row["exchdisstime"] = "12-Apr-2024 15:36:50"
            changed, _ = source.capture(self.root, refresh=True)
            self.assertEqual(len(changed["excluded"]), 1)
            self.assertEqual(changed["events"], [])
            self.assertIn(first, [json.loads(p.read_text()) for p in (self.root / "release-manifests").glob("*.json")])

            row["exchdisstime"] = "12-Apr-2024 15:36:49"
            doc += b"-revised"
            changed_pdf, _ = source.capture(self.root, refresh=True)
            self.assertEqual(changed_pdf["events"], [])
            self.assertEqual(len(changed_pdf["excluded"]), 1)


if __name__ == "__main__":
    unittest.main()
