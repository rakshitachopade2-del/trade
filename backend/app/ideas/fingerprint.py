"""Section 6: when a stored verdict can be reused instead of re-running the AI."""

import hashlib
import json
from datetime import timedelta

from ..loader import parse_timestamp

REVIEW_AGE = timedelta(minutes=60)
BUCKET_ATR = 0.5


def price_bucket(price, atr):
    return None if price is None or not atr else round(price / (BUCKET_ATR * atr))


def zone_state(price, verdict):
    """Where price sits relative to the previous actionable verdict's plan."""
    if not verdict or verdict.get("verdict") not in {"long", "short"} or price is None:
        return None
    low, high = sorted(verdict["entry"]["zone"])
    stop, target = verdict["stop"], verdict["targets"][0]
    long = verdict["verdict"] == "long"
    if (price <= stop) if long else (price >= stop):
        return "past_stop"
    if (price >= target) if long else (price <= target):
        return "past_target"
    return "inside_entry" if low <= price <= high else "outside_entry"


def fingerprint(pack, *, playbook_version, previous=None):
    """sha256 over the inputs that should change the AI's answer (plan section 6)."""
    price, atr = pack["today"]["last_price"]["value"], pack["indicators"]["atr14_daily"]["value"]
    results = pack["results"]["value"] or {}
    news = pack["news"]["value"] or {}
    level = pack["levels"]["scanner_level"]
    key = {
        "setup": pack["setup"], "session": pack["data_cutoff"][:10], "playbook": playbook_version,
        "filing": results.get("id") or results.get("url"),
        "news": [news.get("kind"), (news.get("item") or {}).get("published_at"), (news.get("item") or {}).get("title")],
        "level": [level, pack["candidate_checks"].get("level_side")],
        "price_bucket": price_bucket(price, atr),
        "zone": zone_state(price, previous),
    }
    return hashlib.sha256(json.dumps(key, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def near_entry(price, atr, verdict):
    if not verdict or verdict.get("verdict") not in {"long", "short"} or price is None or not atr:
        return False
    low, high = sorted(verdict["entry"]["zone"])
    return low - BUCKET_ATR * atr <= price <= high + BUCKET_ATR * atr


def should_rerun(previous, fp, now, *, price=None, atr=None, recheck=False):
    """previous: the latest analysis row for this stock and session, or None. Returns (run, reason)."""
    if recheck:
        return True, "Re-check requested."
    if previous is None:
        return True, "No analysis for this stock today."
    if previous["fingerprint"] != fp:
        return True, "Inputs changed."
    output = previous.get("output") or {}
    finished = parse_timestamp(previous["finished_at"])
    if previous.get("status") != "ok":
        if now - finished > REVIEW_AGE:
            return True, "The last analysis failed more than 60 minutes ago."
        return False, "The last analysis failed; retrying after 60 minutes or on new inputs."
    if output.get("verdict") == "no_trade":
        return False, "No trade, inputs unchanged."
    if now - finished > REVIEW_AGE and near_entry(price, atr, output):
        return True, "Verdict older than 60 minutes and price is within 0.5 ATR of the entry zone."
    return False, "Inputs unchanged."
