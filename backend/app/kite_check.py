"""Check one historical NSE cash session using a private Kite Connect app."""

import argparse
import getpass
import hashlib
import json
import math
import secrets
import sys
import time
import warnings
import webbrowser
from datetime import datetime, timedelta
from http.client import HTTPException, HTTPSConnection
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlencode, urlsplit

from .loader import IST, parse_timestamp

HOST, PORT = "127.0.0.1", 8765
CALLBACK_PATH = "/kite/callback"
REDIRECT_URL = f"http://{HOST}:{PORT}{CALLBACK_PATH}"
SYMBOL = "NSE:INFY"
SESSION_START = datetime(2025, 10, 10, 9, 15, tzinfo=IST)


class CheckError(Exception):
    """A user-facing error safe to show without request or account details."""


class KiteHTTPError(CheckError):
    def __init__(self, status):
        self.status = status
        super().__init__(f"Kite returned HTTP {status}. Check the paid app, credentials and login.")


def login_url(api_key, state):
    query = urlencode({"v": 3, "api_key": api_key, "redirect_params": urlencode({"state": state})})
    return "https://kite.zerodha.com/connect/login?" + query


def callback_token(host, target, state):
    url = urlsplit(target)
    if host != f"{HOST}:{PORT}" or url.scheme or url.netloc or url.fragment or url.path != CALLBACK_PATH:
        raise ValueError("Unexpected callback address.")
    params = parse_qs(url.query, keep_blank_values=True, max_num_fields=16)
    if params.get("state") != [state]:
        raise ValueError("Unrecognised sign-in attempt.")
    if params.get("status") != ["success"]:
        raise CheckError("Kite sign-in was cancelled or unsuccessful.")
    tokens = params.get("request_token", [])
    if len(tokens) != 1 or not tokens[0] or not tokens[0].isascii() or not tokens[0].isprintable() or " " in tokens[0]:
        raise ValueError("Missing or invalid sign-in response.")
    return tokens[0]


def browser_sign_in(api_key):
    state = secrets.token_urlsafe(32)
    result = None

    class Callback(BaseHTTPRequestHandler):
        timeout = 3

        def log_message(self, format, *args):
            # Default access logs would include the one-time request token.
            pass

        def do_GET(self):
            nonlocal result
            try:
                result = callback_token(self.headers.get("Host"), self.path, state)
                code, message = 200, "Kite sign-in received. Close this tab and return to Terminal."
            except ValueError:
                code, message = 400, "Use the sign-in window opened by this check."
            except CheckError as exc:
                result = exc
                code, message = 400, "Sign-in did not complete. Return to Terminal."
            self.send_response(code)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            self.wfile.write(message.encode())

    try:
        server = HTTPServer((HOST, PORT), Callback)
    except OSError:
        raise CheckError(f"Could not start the callback on port {PORT}. Close the other listener and retry.") from None
    with server:
        server.timeout = 1
        try:
            opened = webbrowser.open(login_url(api_key, state))
        except (OSError, webbrowser.Error):
            opened = False
        if not opened:
            raise CheckError("Could not open your default browser. Check your Mac's browser settings and retry.")
        deadline = time.monotonic() + 300
        while result is None and time.monotonic() < deadline:
            server.handle_request()
    if result is None:
        raise CheckError("The five-minute sign-in window expired. Check the registered redirect URL and retry.")
    if isinstance(result, CheckError):
        raise result
    return result


def request_data(method, path, *, fields=None, authorization=None):
    # A fixed HTTPS host and http.client keep redirects from forwarding credentials.
    connection = HTTPSConnection("api.kite.trade", timeout=15)
    headers = {"X-Kite-Version": "3", "Accept": "application/json"}
    if authorization:
        headers["Authorization"] = authorization
    body = None
    if fields:
        headers["Content-Type"] = "application/x-www-form-urlencoded"
        body = urlencode(fields)
    try:
        connection.request(method, path, body=body, headers=headers)
        response = connection.getresponse()
        if response.status != 200:
            raise KiteHTTPError(response.status)
        payload = json.loads(response.read())
        if not isinstance(payload, dict) or payload.get("status") != "success" or not isinstance(payload.get("data"), dict):
            raise CheckError("Kite returned an unexpected response.")
        return payload["data"]
    except (OSError, HTTPException, ValueError):
        raise CheckError("Could not read a valid secure response from Kite. Check your connection and retry.") from None
    finally:
        connection.close()


def exchange_token(api_key, api_secret, request_token):
    checksum = hashlib.sha256((api_key + request_token + api_secret).encode()).hexdigest()
    session = request_data("POST", "/session/token", fields={"api_key": api_key, "request_token": request_token,
                                                            "checksum": checksum})
    access = session.get("access_token")
    if not isinstance(access, str) or not access or not access.isascii() or not access.isprintable() or " " in access:
        raise CheckError("Kite did not issue a valid access token.")
    return f"token {api_key}:{access}"


def interactive_authorization():
    """Obtain an in-memory authorization header from the account owner's terminal."""
    if not sys.stdin.isatty() or not sys.stderr.isatty():
        raise CheckError("Run this check in a private interactive terminal.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            key = getpass.getpass("Kite API key (hidden): ").strip()
            secret = getpass.getpass("Kite API secret (hidden): ").strip()
    except (EOFError, getpass.GetPassWarning):
        raise CheckError("Connection check stopped.") from None
    if not key or not secret or not key.isascii() or not key.isprintable() or " " in key:
        raise CheckError("Enter the API key and secret from the same Kite Connect app.")
    print("Complete sign-in in your browser, then return to this terminal.")
    return exchange_token(key, secret, browser_sign_in(key))


def check_market_data(api_key, api_secret, request_token):
    return check_infy_session(exchange_token(api_key, api_secret, request_token))


def check_infy_session(authorization):
    quotes = request_data("GET", "/quote/ltp?" + urlencode({"i": SYMBOL}), authorization=authorization)
    quote = quotes.get(SYMBOL)
    instrument = quote.get("instrument_token") if isinstance(quote, dict) else None
    if type(instrument) is not int or instrument <= 0:
        raise CheckError("The NSE cash instrument was missing from the Kite quote response.")
    date_range = urlencode({"from": "2025-10-10 09:15:00", "to": "2025-10-10 15:29:59"})
    history = request_data("GET", f"/instruments/historical/{instrument}/5minute?{date_range}",
                           authorization=authorization)
    candles = history.get("candles")
    if not isinstance(candles, list) or len(candles) != 75:
        raise CheckError("Kite did not return the 75 expected five-minute candles.")
    for index, row in enumerate(candles):
        if not isinstance(row, list) or len(row) != 6:
            raise CheckError("The historical candle format was unexpected.")
        timestamp, opening, high, low, close, volume = row
        try:
            start = parse_timestamp(timestamp)
            valid_prices = all(type(p) in (int, float) and math.isfinite(p) and p > 0 for p in (opening, high, low, close))
        except (ValueError, OverflowError):
            raise CheckError("A candle contains an invalid timestamp or price.") from None
        if start != SESSION_START + timedelta(minutes=5 * index):
            raise CheckError("The historical candles did not cover the expected session in chronological order.")
        if not valid_prices or not low <= opening <= high or not low <= close <= high or type(volume) is not int or volume < 0:
            raise CheckError("A candle contains invalid price or volume data.")
    return len(candles)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--show-redirect", action="store_true", help="Print the local redirect URL and exit.")
    if parser.parse_args().show_redirect:
        print(REDIRECT_URL)
        return 0
    try:
        count = check_infy_session(interactive_authorization())
        print(f"PASS · Kite Connect returned {count} five-minute NSE:INFY candles for 10 October 2025.")
    except KeyboardInterrupt:
        print("Connection check stopped.", file=sys.stderr)
        return 1
    except CheckError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
