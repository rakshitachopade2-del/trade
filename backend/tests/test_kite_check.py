"""Offline contract checks using invented credentials and fictional candles."""

import hashlib
import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta
from unittest.mock import patch
from urllib.parse import parse_qs, urlencode, urlsplit

from backend.app import kite_check
from backend.app.loader import IST


KEY, SECRET = "test-api-key", "test-api-secret"
TICKET, ACCESS = "test-request-token", "test-access-token"
STATE = "test-callback-state"
FIRST = datetime(2025, 10, 10, 9, 15, tzinfo=IST)


def fictional_candles():
    return [[(FIRST + timedelta(minutes=5 * i)).isoformat(), 100.0, 101.0, 99.0, 100.5, 1000]
            for i in range(75)]


class KiteCheckTests(unittest.TestCase):
    def test_interactive_login_returns_only_the_in_memory_header(self):
        output = io.StringIO()
        with (
            patch.object(kite_check.sys.stdin, "isatty", return_value=True),
            redirect_stdout(output), redirect_stderr(output),
            patch.object(output, "isatty", return_value=True),
            patch.object(kite_check.getpass, "getpass", side_effect=[KEY, SECRET]),
            patch.object(kite_check, "browser_sign_in", return_value=TICKET) as login,
            patch.object(kite_check, "request_data", return_value={"access_token": ACCESS}) as request,
        ):
            self.assertEqual(kite_check.interactive_authorization(), f"token {KEY}:{ACCESS}")
        login.assert_called_once_with(KEY)
        self.assertEqual(request.call_count, 1)
        self.assertEqual(request.call_args.args, ("POST", "/session/token"))
        for sensitive in (KEY, SECRET, TICKET, ACCESS):
            self.assertNotIn(sensitive, output.getvalue())

    def test_interactive_login_rejects_piped_input_before_secret_prompt(self):
        with patch.object(kite_check.sys.stdin, "isatty", return_value=False), patch.object(kite_check.getpass, "getpass") as prompt:
            with self.assertRaisesRegex(kite_check.CheckError, "private interactive terminal"):
                kite_check.interactive_authorization()
            prompt.assert_not_called()

    def test_login_url_and_callback_belong_to_the_same_attempt(self):
        redirect = urlsplit(kite_check.REDIRECT_URL)
        self.assertEqual((redirect.scheme, redirect.netloc, redirect.path),
                         ("http", "127.0.0.1:8765", "/kite/callback"))
        login = urlsplit(kite_check.login_url(KEY, STATE))
        self.assertEqual((login.scheme, login.netloc, login.path),
                         ("https", "kite.zerodha.com", "/connect/login"))
        params = parse_qs(login.query)
        self.assertEqual(params["api_key"], [KEY])
        self.assertEqual(params["v"], ["3"])
        self.assertEqual(parse_qs(params["redirect_params"][0]), {"state": [STATE]})
        callback = redirect.path + "?" + urlencode({"state": STATE, "status": "success", "request_token": TICKET})
        self.assertEqual(kite_check.callback_token(redirect.netloc, callback, STATE), TICKET)
        for host, target, state in [
            ("example.invalid:8765", callback, STATE),
            (redirect.netloc, callback.replace(redirect.path, "/wrong"), STATE),
            (redirect.netloc, callback, "another-login"),
            (redirect.netloc, callback.replace("state=" + STATE, "state="), STATE),
            (redirect.netloc, callback + "&state=another-login", STATE),
            (redirect.netloc, callback + "&request_token=another-ticket", STATE),
            (redirect.netloc, callback.replace("request_token=" + TICKET, "request_token="), STATE),
        ]:
            with self.subTest(host=host, target=target, state=state), self.assertRaises(ValueError):
                kite_check.callback_token(host, target, state)
        with self.assertRaises(kite_check.CheckError):
            kite_check.callback_token(redirect.netloc, redirect.path + "?state=" + STATE + "&status=error", STATE)

    def test_exchange_and_only_two_market_reads(self):
        responses = [{"access_token": ACCESS}, {"NSE:INFY": {"instrument_token": 12345, "last_price": 100.5}},
                     {"candles": fictional_candles()}]
        output = io.StringIO()
        with patch.object(kite_check, "request_data", side_effect=responses) as send:
            with redirect_stdout(output), redirect_stderr(output):
                self.assertEqual(kite_check.check_market_data(KEY, SECRET, TICKET), 75)
        first, second, third = send.call_args_list
        self.assertEqual(first.args, ("POST", "/session/token"))
        checksum = hashlib.sha256((KEY + TICKET + SECRET).encode()).hexdigest()
        self.assertEqual(first.kwargs["fields"], {"api_key": KEY, "request_token": TICKET, "checksum": checksum})
        self.assertIsNone(first.kwargs.get("authorization"))
        for call in (second, third):
            self.assertEqual(call.args[0], "GET")
            self.assertEqual(call.kwargs["authorization"], "token " + KEY + ":" + ACCESS)
        quote, history = urlsplit(second.args[1]), urlsplit(third.args[1])
        self.assertEqual((quote.path, parse_qs(quote.query)), ("/quote/ltp", {"i": ["NSE:INFY"]}))
        self.assertEqual(history.path, "/instruments/historical/12345/5minute")
        self.assertEqual(parse_qs(history.query)["from"], ["2025-10-10 09:15:00"])
        self.assertEqual(parse_qs(history.query)["to"], ["2025-10-10 15:29:59"])
        for sensitive in (KEY, SECRET, TICKET, ACCESS, checksum):
            self.assertNotIn(sensitive, output.getvalue())

    def test_empty_partial_misdated_and_invalid_candles_cannot_pass(self):
        original = fictional_candles()
        cases = {"empty": [], "missing": original[:-1], "duplicate": [original[0], *original[:-1]],
                 "wrong session": [[r[0].replace("2025-10-10", "2025-10-09"), *r[1:]] for r in original]}
        for name, column, value in (("broken high", 2, 98), ("nonfinite close", 4, float("nan")),
                                    ("negative volume", 5, -1), ("naive timestamp", 0, "2025-10-10T09:15:00")):
            rows = [r.copy() for r in original]
            rows[0][column] = value
            cases[name] = rows
        for name, candles in cases.items():
            responses = [{"access_token": ACCESS}, {"NSE:INFY": {"instrument_token": 12345, "last_price": 100.5}},
                         {"candles": candles}]
            with self.subTest(name=name), patch.object(kite_check, "request_data", side_effect=responses):
                with self.assertRaises(kite_check.CheckError):
                    kite_check.check_market_data(KEY, SECRET, TICKET)

    def test_missing_access_or_quote_stops_before_historical_request(self):
        for responses in ([{}], [{"access_token": ACCESS}, {}]):
            with self.subTest(responses=responses), patch.object(kite_check, "request_data", side_effect=responses) as send:
                with self.assertRaises(kite_check.CheckError):
                    kite_check.check_market_data(KEY, SECRET, TICKET)
                self.assertEqual(send.call_count, len(responses))

    def test_broker_error_body_and_redirect_are_kept_private(self):
        for status in (302, 403, 200):
            with self.subTest(status=status), patch.object(kite_check, "HTTPSConnection") as connect:
                response = connect.return_value.getresponse.return_value
                response.status = status
                response.read.return_value = ('{"status":"error","message":"' + SECRET + '"}').encode()
                with self.assertRaises(kite_check.CheckError) as failure:
                    kite_check.request_data("GET", "/quote/ltp?i=NSE%3AINFY", authorization="token " + KEY + ":" + ACCESS)
                self.assertEqual(connect.call_count, 1)
                self.assertEqual(connect.call_args.args[0], "api.kite.trade")
                self.assertEqual(connect.return_value.request.call_count, 1)
                connect.return_value.close.assert_called_once_with()
                for sensitive in (KEY, SECRET, ACCESS):
                    self.assertNotIn(sensitive, str(failure.exception))
