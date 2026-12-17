# Set up Zerodha for the stock-chart pilot

Use a desktop browser on the same Mac that will run the check. One paid Kite Connect app covers live prices and historical candles for the pilot. You can complete the first two steps before paying.

1. **Check your Kite login.** Sign in to Kite with your existing trading account and note your Client ID from the profile menu. Kite Connect requires two-factor TOTP. If you need to enable it, open your Client ID menu → **My profile / Settings → Password & Security → Enable External TOTP** and follow Zerodha's prompts. [Kite web](https://kite.zerodha.com/) · [Connect prerequisites](https://kite.trade/docs/connect/v3/#trading-account-requirements) · [TOTP setup](https://support.zerodha.com/category/trading-and-markets/general-kite/login-credentials-of-trading-platforms/articles/time-based-otp-setup)
2. **Register for the developer portal.** Enter your name, email (preferably your Zerodha email), a developer password, phone and state. If you already have a developer login, use it. Your ordinary internet connection works for market data. The static IP requirement applies to API order placement. [Developer signup](https://developers.kite.trade/signup) · [Developer login](https://developers.kite.trade/login) · [Static IP guidance](https://support.zerodha.com/category/trading-and-markets/general-kite/kite-api/articles/static-ip)
3. **Choose one month of paid Kite Connect when you are ready to test.** The charge is ₹500 per app per month and includes both historical candles and live streaming. The free Personal plan excludes both. In **Billing**, choose manual payment via Razorpay (UPI is supported) for a one-month trial. Linking the trading account for billing enables automatic renewal. [Kite billing](https://developers.kite.trade/billing) · [Plans and payment methods](https://support.zerodha.com/category/trading-and-markets/general-kite/kite-api/articles/kite-connect-api-faqs)
4. **Open My Apps → Create New App.** Enter the settings below. Save the issued **API Key** and **API Secret** in your personal password manager. [Zerodha's app creation guide](https://support.zerodha.com/category/trading-and-markets/general-kite/kite-api/articles/how-do-i-sign-up-for-kite-connect) · [Desktop callback support](https://kite.trade/docs/connect/v3/apps/)

| Form field | Entry |
| --- | --- |
| App Name | `Trade Research Desk` |
| Zerodha Client ID | Your existing Kite trading Client ID |
| Redirect URL | `http://127.0.0.1:8765/kite/callback` |
| Postback URL | Leave blank |
| Description | `Private research dashboard for NSE stock prices and historical charts.` |

5. **Run the connection check.** In Terminal on your Mac, change to the repository folder and run the command below. Paste the API Key and API Secret into their hidden prompts. Complete the login and two-factor prompt in the Kite browser window it opens. The local Python process receives the callback and exchanges the token. Keep credentials, OTPs and callback URLs out of chat. [Kite login flow](https://kite.trade/docs/connect/v3/user/)

```sh
# Run from the root of your local trade checkout.
python3 -m backend.app.kite_check
```

6. **Look for PASS in Terminal.** The check looks up the NSE cash stock INFY and verifies 75 five-minute candles for Friday, 10 October 2025. The first candle starts at 09:15 IST and the last starts at 15:25. Using a completed session lets you test on a weekend. A pass verifies your credentials and historical data access. The full chart scanner below uses the same historical candle entitlement for intraday updates. [Kite quotes](https://kite.trade/docs/connect/v3/market-quotes/) · [Kite historical data](https://kite.trade/docs/connect/v3/historical/)

If the browser cannot return to the app, check that the command is still running on the same Mac and compare the registered URL with the output of `python3 -m backend.app.kite_check --show-redirect`. For a market-data permissions error, check that your paid app is active and you used that app's key. To report a problem, share the short Terminal error message. The helper keeps credentials in memory for this run.

For future live sessions, complete the broker login after 06:00 IST and before the scan. A normal Kite access token expires at 06:00 the following morning and can be invalidated earlier. The optional earnings brief uses exchange notices independently. [Kite token lifetime](https://kite.trade/docs/connect/v3/user/)

## What the 500 credits cover

Creating one Connect app uses 500 developer credits (₹500) for 30 days. Opening more charts or downloading additional history leaves the expiry date unchanged. Idle days count toward the same 30 days. Check **My apps** for the app's expiry and **Billing** for automatic renewal. The historical replay in this repo reads local files and uses zero Kite requests. [Zerodha's billing clarification](https://kite.trade/forum/discussion/15611/purchased-500-credits-where-can-i-see-remaining-api-credits-daily-rate-limit) · [Payment methods](https://support.zerodha.com/category/trading-and-markets/general-kite/kite-api/articles/kite-connect-api-faqs)

| Data request | Limit for the chart project |
| --- | --- |
| Five-minute historical candles | 3 requests per second. Each request takes one instrument and up to 100 calendar days. Longer histories require additional date ranges. [Historical data limits](https://kite.trade/forum/discussion/16416/historical-data) |
| Quote snapshots | 1 request per second. A full quote request can include 500 instruments. Last-price or OHLC snapshots can include 1,000. [Rate limits](https://kite.trade/docs/connect/v3/exceptions/#api-rate-limit) · [Batch sizes](https://kite.trade/docs/connect/v3/market-quotes/#limits) |
| Live WebSocket | 3,000 instruments per connection, up to 3 connections per API key. A single connection can cover the proposed 250 stock underlyings. [Kite streaming limits](https://kite.trade/docs/connect/v3/websocket/) |

Zerodha staff report that market-data endpoints have no separate daily or per-minute call quota. Requests sent too quickly can return HTTP 429. [Daily limits](https://kite.trade/forum/discussion/13397/rate-limits) · [Throttling](https://kite.trade/forum/discussion/15980/ratelimits-on-apis)

## Daily full-universe chart scanner

Open the **Research desk** and select **Open scanner login**. Sign in on this Mac using the hidden Terminal prompts and Kite's browser login. The login window opens at 06:00 IST on trading weekdays and closes at 15:30 IST. Premarket sign-in waits for the first completed candle at 09:20 IST. Use the following standalone command from the repository if you prefer Terminal.

```sh
.venv/bin/python -m backend.app.session_scanner
```

The collector joins the day's NSE equity instruments and unexpired NFO stock options. Each round requests the same five-minute cutoff for every matching stock. It checks the previous regular Nifty session, stock OHLC completeness and NSE corporate-action ex-dates. A rate-limited pool spaces historical requests by at least 0.37 seconds. At 250 stocks, request starts alone span about 92 seconds per round. Late or failed responses affect coverage and freshness in the UI. The older five-stock diagnostic can save candles. Use the session viewer for daily chart checks.

The full-universe scanner uses continuous cash trading hours for the stock levels. On regular dates from 3 August through 4 December 2026, stocks in NSE's initial closing-auction regime had 72 five-minute continuous bars ending at 15:15 IST. Nifty's regular-session reference uses 75 bars. The dated cash security master establishes the prior day's stock-specific auction flag. Unknown evidence withholds the prior level. From 7 December the revised regular continuous session ends at 15:30. The collector fetches a separate previous-session request when it needs a reference and reuses the verified levels within the running session. The first collection can therefore take longer than subsequent rounds. [NSE closing-auction FAQ](https://nsearchives.nseindia.com/web/mediaattachment/2026-10/FAQs_on_Closing_Auction_Session_CAS_in_the_CM_and_changes_in_FO_Segment_ver3_20261023220345.pdf) · [Revised timetable](https://nsearchives.nseindia.com/web/mediaattachment/2026-11/FAQs_for_CM_and_FO_FOR_CAS_2.0_20261109152618.pdf)

Use [Live moves & news](http://127.0.0.1:8000/desk#moves) first. On early sign-in, quotes from 09:15 are provisional. Completed candles start with the 09:20 cutoff. First 15 min needs the 09:30 close. The rolling comparison uses two closes 30 minutes apart, so the earliest endpoints are 09:20 and 09:50. [Chart shortlist](http://127.0.0.1:8000/desk#charts) can rank from the 10:55 cutoff. Each publication follows the cutoff by the time needed to complete that round.

The foreground process holds the current cash prices, prior references and first-15-minute comparison in memory. The desk reads a local socket. It stores operational status and separately sourced sector and news data. It skips new broker price archives, saved watch checks and simulated trades. [Kite usage guidance and draft support request](../strategies/KITE_ACCESS.md)

Leave the Mac awake. Press **Control+C** in **Start Chart Scanner.command** to stop early. Collection stops by 15:30 IST even if a request is blocked. The dashboard can stay open. On restart, enter the credentials at the hidden Terminal prompts again. An earlier saved report can reappear after shutdown. Check the date and price cutoff before interpreting it.
