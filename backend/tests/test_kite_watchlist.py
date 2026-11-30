"""Synthetic instrument masters. Every token and contract used below is invented."""

import csv
import gzip
import io
import unittest
from datetime import date, datetime, timedelta
from unittest.mock import patch

from backend.app import kite_watchlist as watchlist
from backend.app.kite_check import CheckError
from backend.app.loader import IST

DAY = date(2026, 11, 30)
COLUMNS = "instrument_token,exchange_token,tradingsymbol,name,last_price,expiry,strike,tick_size,lot_size,instrument_type,segment,exchange".split(",")


def master(*rows):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, COLUMNS)
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode("utf-8-sig")


def cash(symbol, token, **overrides):
    return {"instrument_token": token, "tradingsymbol": symbol, "name": "Synthetic, Example",
            "instrument_type": "EQ", "exchange": "NSE", "segment": "NSE", **overrides}


def option(symbol, token, **overrides):
    return {"instrument_token": token, "tradingsymbol": symbol + "26NOV100CE", "name": symbol,
            "instrument_type": "CE", "exchange": "NFO", "segment": "NFO-OPT",
            "expiry": DAY.isoformat(), "strike": "100", **overrides}


class WatchlistTests(unittest.TestCase):
    def test_join_uses_cash_tokens_and_accepts_plain_or_compressed_masters(self):
        nse = master(cash("TCS", 1), cash("INFY", 2), cash("RELIANCE", 3), cash("NIFTY", 4))
        nfo = gzip.compress(master(option("NIFTY", 20), option("INFY", 21),
                                   option("TCS", 22, instrument_type="PE", tradingsymbol="TCS26DEC99PE")))
        with patch.object(watchlist, "datetime") as clock, patch.object(watchlist, "HTTPSConnection") as connect:
            clock.now.return_value = datetime.combine(DAY, datetime.min.time(), IST)
            response = connect.return_value.getresponse.return_value
            response.status = 200
            response.read.side_effect = [nse, nfo]
            result = watchlist.load_watchlist(DAY, "token fake:fictional")
        self.assertEqual(result, {"INFY": 2, "TCS": 1})
        self.assertEqual([call.args for call in connect.return_value.request.call_args_list],
                         [("GET", "/instruments/NSE"), ("GET", "/instruments/NFO")])
        self.assertTrue(all(call.args == ("api.kite.trade",) for call in connect.call_args_list))

    def test_expired_future_wrong_segment_type_and_malformed_contracts_do_not_count(self):
        cases = ({"instrument_type": "FUT"}, {"expiry": "2026-11-29"}, {"expiry": ""}, {"exchange": "BFO"},
                 {"segment": "NFO-FUT"}, {"strike": "nan"}, {"strike": "0"}, {"instrument_token": "-1"},
                 {"name": ""}, {"tradingsymbol": "NIFTY26NOV100CE"}, {"tradingsymbol": "INFY26NOV100PE"})
        for overrides in cases:
            with self.subTest(overrides=overrides):
                self.assertEqual(watchlist._members(master(option("INFY", 16, **overrides)), "NFO", DAY), {})
        self.assertEqual(watchlist._members(master(cash("INFY", 2, segment="INDICES"),
                                                   cash("INFY-BE", 3), cash("INFY", 4, exchange="BSE")),
                                            "NSE", DAY), {})

    def test_conflicting_identities_do_not_qualify_even_if_one_row_looks_valid(self):
        collisions = [(cash("TCS", 1), cash("INFY", 1)),
                      (cash("INFY", 1), cash("INFY", 2)),
                      (cash("INFY", 1), cash("OTHER", 1))]
        for pair in collisions:
            for rows in (pair, tuple(reversed(pair))):
                with self.subTest(rows=rows):
                    self.assertEqual(watchlist._members(master(*rows), "NSE", DAY), {})
        conflict = [option("INFY", 11), option("INFY", 11, expiry="2026-11-29")]
        self.assertEqual(watchlist._members(master(*conflict), "NFO", DAY), {})
        self.assertEqual(watchlist._members(master(option("INFY", 11), option("INFY", 11)), "NFO", DAY),
                         {"INFY": {11}})

    def test_backdating_and_fetch_spanning_midnight_are_rejected(self):
        now = datetime.combine(DAY, datetime.min.time(), IST)
        with patch.object(watchlist, "datetime") as clock, patch.object(watchlist, "_download") as download:
            clock.now.return_value = now
            with self.assertRaisesRegex(CheckError, "only establish membership for today"):
                watchlist.load_watchlist(DAY - timedelta(days=1), "fake")
            download.assert_not_called()
            download.return_value = master()
            clock.now.side_effect = [now, now + timedelta(days=1)]
            with self.assertRaisesRegex(CheckError, "date changed"):
                watchlist.load_watchlist(DAY, "fake")

    def test_corrupt_files_and_http_errors_are_safe_to_report(self):
        for content in (b"<html>fake-secret</html>", gzip.compress(master())[:-5]):
            with self.subTest(content=content), self.assertRaises(CheckError):
                watchlist._members(content, "NSE", DAY)
        with patch.object(watchlist, "HTTPSConnection") as connect:
            response = connect.return_value.getresponse.return_value
            response.status = 403
            with self.assertRaisesRegex(CheckError, "^Kite returned HTTP 403 for the NSE instrument list.$"):
                watchlist._download("NSE", "fake-secret")
            response.read.assert_not_called()
            connect.return_value.close.assert_called_once_with()
