"""Read-only tools the agent may call (plan section 4). No network, no writes, no order tools.

make_tools binds them to inputs already loaded for this cycle and to the ideas store, read-only.
"""

import json

from . import ledger
from .candidates import NO_SECTOR
from .evidence import market_context, wilder_atr

MAX_DAILY_ROWS = 60


def make_tools(*, scan, daily_bars, notices, store=None, cutoff):
    """Every result carries a source. Inputs are those available at the cycle's data cutoff."""

    def filing_text(symbol, id=None):
        rows = [n for n in notices if n["symbol"] == symbol and (id is None or n.get("key") == id)]
        return {"source": "NSE quarterly brief notices (saved locally)",
                "note": "Only notice metadata is stored locally; the filing document is at the link.",
                "notices": [{k: n.get(k) for k in ("key", "event_date", "status", "title", "period", "source_url",
                                                   "available_at")} for n in rows[-5:]]}

    def peers(symbol):
        relative = scan.get("relative_moves") or {}
        rows = [r for r in [*(relative.get("ranked") or []), *(relative.get("market_outliers") or [])]
                if r["symbol"] != symbol]
        return {"source": relative.get("benchmark_name"), "note": NO_SECTOR,
                "window": [(relative.get("market") or {}).get("period_start"), scan.get("bar_end")],
                "moves": [{"symbol": r["symbol"], "stock_return_pct": r.get("stock_return_pct"),
                           "excess_pp": r.get("excess_pp")} for r in rows]}

    def daily_history(symbol, days=20):
        # In Python [-0:] returns the entire history.
        if type(days) is not int or not 1 <= days <= MAX_DAILY_ROWS:
            raise ValueError("Invalid daily history length.")
        rows = daily_bars.get(symbol, [])[-days:]
        return {"source": "Daily bars used for this evidence pack",
                "bars": [{**b, "date": b["date"].isoformat()} for b in rows]}

    def past_similar_moves(symbol, min_atr=2.0, follow_sessions=3):
        if type(follow_sessions) is not int or follow_sessions < 1:
            raise ValueError("Expected a positive follow-up interval.")
        bars = daily_bars.get(symbol, [])
        found = []
        for i in range(15, len(bars) - follow_sessions):
            atr = wilder_atr(bars[:i])  # Only bars before the move day.
            move = bars[i]["close"] - bars[i - 1]["close"]
            if atr and abs(move) >= float(min_atr) * atr:
                after = bars[i + follow_sessions]["close"]
                found.append({"date": bars[i]["date"].isoformat(), "move_atr": move / atr,
                              "next_return_pct": 100 * (after - bars[i]["close"]) / bars[i]["close"]})
        return {"source": "Daily bars used for this evidence pack", "follow_sessions": follow_sessions,
                "moves": found[-10:]}

    def nifty_context():
        return {"source": "Desk chart scan", "market": market_context(scan)}

    def idea_history(symbol):
        with ledger.read_only(store) as db:
            if db is None:
                return {"source": "Ideas ledger", "analyses": []}
            rows = db.execute("""SELECT a.session, a.setup, a.status, a.output, o.outcome FROM analyses a
                LEFT JOIN ideas i ON i.analysis_id=a.id LEFT JOIN outcomes o ON o.idea_id=i.id
                WHERE a.symbol=? AND a.data_cutoff < ? ORDER BY a.finished_at DESC LIMIT 10""",
                              (symbol, cutoff.isoformat())).fetchall()
        return {"source": "Ideas ledger", "analyses": [
            {"session": r["session"], "setup": r["setup"], "status": r["status"],
             "verdict": (json.loads(r["output"]) or {}).get("verdict") if r["output"] else None,
             "outcome": json.loads(r["outcome"]) if r["outcome"] else None} for r in rows]}

    return {f.__name__: f for f in (filing_text, peers, daily_history, past_similar_moves, nifty_context,
                                    idea_history)}
