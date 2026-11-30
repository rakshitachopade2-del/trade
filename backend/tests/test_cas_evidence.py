"""Synthetic cash-master fixtures for the offline CAS evidence gate."""

import gzip
import json
from datetime import date, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock

from backend.app import cas_evidence as cas
from backend.app.loader import IST


class DatedCashMasterTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.day = date(2026, 11, 27)
        self.seen = datetime(2026, 11, 30, 9, 43, tzinfo=IST)
        self.content = ("SctySrs,DelFlg,ElgbltyNrmlMkt,TckrSymb,ElgbltyClsgAuctnSsn\n"
                        "EQ,N,1,ON,1\nEQ,N,1,OFF,0\nEQ,N,1,UNKNOWN,\nBE,N,1,WRONG_SERIES,1\n"
                        "EQ,Y,1,DELETED,1\nEQ,N,0,INACTIVE,1\n")

    def test_explicit_flags_preserve_unknowns_and_use_receipt_time(self):
        fetch = Mock(return_value=gzip.compress(self.content.encode()))
        first = cas.capture_cas_master(self.day, root=self.root, fetch=fetch, clock=lambda: self.seen)
        self.assertEqual(first["members"], {"ON"})
        self.assertEqual(first["ineligible_members"], {"OFF"})
        self.assertIsNone(cas.prior_cas_evidence(self.day, self.seen-timedelta(microseconds=1), root=self.root))
        self.assertIsNone(cas.prior_cas_evidence(self.day+timedelta(days=1), self.seen, root=self.root))
        self.assertEqual(first, cas.prior_cas_evidence(self.day, self.seen, root=self.root))
        self.assertEqual(first, cas.capture_cas_master(self.day, root=self.root, fetch=fetch, clock=lambda: self.seen))
        fetch.assert_called_once_with(cas.SOURCE.format(self.day))
        for path in (self.root/self.day.isoformat()).iterdir():
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_corrupt_or_misdated_cache_fails_closed(self):
        fetch = Mock(return_value=gzip.compress(self.content.encode()))
        cas.capture_cas_master(self.day, root=self.root, fetch=fetch, clock=lambda: self.seen)
        receipt = next(self.root.rglob("*.receipt.json"))
        record = json.loads(receipt.read_bytes())
        record["date"] = "2026-11-26"
        receipt.write_text(json.dumps(record))
        self.assertIsNone(cas.prior_cas_evidence(self.day, self.seen, root=self.root))
        record["date"] = str(self.day)
        receipt.write_text(json.dumps(record))
        next(self.root.rglob("*.gz")).write_bytes(b"corrupt")
        self.assertIsNone(cas.prior_cas_evidence(self.day, self.seen, root=self.root))
        with self.assertRaisesRegex(ValueError, "digest"):
            cas.capture_cas_master(self.day, root=self.root, fetch=fetch, clock=lambda: self.seen)
        fetch.assert_called_once()

    def test_rejects_conflicting_symbol_and_missing_schema(self):
        for text in ["Symbol,Series\nX,EQ\n",self.content+"EQ,N,1,ON,0\n"]:
            with self.subTest(text=text), self.assertRaises(ValueError):
                cas.capture_cas_master(self.day, root=self.root, fetch=lambda _: gzip.compress(text.encode()),
                                       clock=lambda: self.seen)
        self.assertFalse(list(self.root.rglob("*.receipt.json")))
