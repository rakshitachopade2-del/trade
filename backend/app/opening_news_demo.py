"""Synthetic-only walkthrough of published vs first-seen information at two checkpoints."""

from datetime import timedelta
import json

from . import behaviour_demo, catalyst_sources as feeds, opening_news
from .loader import parse_timestamp


def _item(symbol, feed, title, published, seen, **extra):
    # The same parsing rules run against fictional feed metadata. No URLs leave this example.
    host = "nsearchives.nseindia.com" if feed.kind == "company_filing" else "www.ndtvprofit.com"
    return dict(id=title, symbol=symbol, scope="company", source=feed.key, source_kind=feed.kind,
                source_label="Synthetic " + ("filing" if feed.kind == "company_filing" else "news"),
                url=f"https://{host}/corporate/SYNTHETIC.xml", title=title, summary="",
                published_at=published.isoformat(), first_seen_at=seen.isoformat(), **extra)


def _checks(clock):
    return [dict(feeds.check(feed), status="ok", checked_at=clock.isoformat(),
                 oldest_published_at=(clock - timedelta(hours=18)).isoformat(),
                 latest_published_at=(clock - timedelta(minutes=1)).isoformat()) for feed in feeds.FEEDS]


def examples():
    profiles = behaviour_demo.examples()
    at = parse_timestamp(profiles[0]["as_of"])
    start, end, later = at.replace(minute=15), at.replace(minute=30), at.replace(minute=50)
    initial_check, next_check = at.replace(minute=26), at.replace(minute=43)
    filings, results, news = feeds.FEEDS[:3]
    previous = at - timedelta(days=1) + timedelta(hours=7, minutes=-1)
    initial = {
        "DEMO_STEADY": [_item("DEMO_STEADY", filings, "Board meeting to consider quarterly results",
                              previous, previous + timedelta(minutes=1))],
        "DEMO_SWIFT": [_item("DEMO_SWIFT", results, "Swift Circuits · quarterly financial results",
                             previous, previous + timedelta(minutes=1),
                             attachment=dict(quarterly_verified=True, symbol="DEMO_SWIFT", reporting_period="Quarterly",
                                             period_end="2026-09-30", observed_at=(previous + timedelta(minutes=1)).isoformat()))],
        "DEMO_FALL": [_item("DEMO_FALL", news, "Falling Star shares slide in early trading",
                            at.replace(minute=20), initial_check)],
    }
    review = {**initial, "DEMO_STEADY": [*initial["DEMO_STEADY"], _item(
        "DEMO_STEADY", filings, "Steady Works wins a supply contract", at.replace(minute=22), next_check)],
        "DEMO_NEW": [_item("DEMO_NEW", news, "New Leaf signs a contract", at.replace(minute=35), next_check)]}
    versions = {at: (initial, _checks(initial_check)), later: (review, _checks(next_check))}
    rows = []
    for p in profiles:
        c, h = p["current"], p["history"]
        row = dict(symbol=p["symbol"], name=p["name"], mode=p["mode"], typical_pct=h["median_abs_pct"],
                   unusual=h["unusual"], start=start.isoformat(), available_at=c["received_at"],
                   start_price=100, end_price=100 + c["move_pct"], stock_return_pct=c["move_pct"],
                   sector=p["sector"], sector_excess_pp=c["gap_pp"], sector_return_pct=c["peer_move_pct"],
                   sector_peer_count=c["peer_count"])
        row["news"] = opening_news.review_row(row, end, at, later, versions)
        for note in (row["news"]["original"], row["news"]["later"]):
            if note:
                if note["lead"]:
                    note["lead"]["url"] = None
                for i, check in enumerate(note["checks"], 1):
                    check.update(source=f"demo_{i}", source_label=f"Synthetic feed {i}")
        rows.append(row)
    return sorted(rows, key=lambda r: -abs(r["sector_excess_pp"]))


if __name__ == "__main__":
    print(json.dumps(examples(), allow_nan=False, ensure_ascii=False))
