"""Offline, in-memory sector pullback experiment. No provider, trading or model I/O."""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from math import fsum, isfinite
from random import Random
from statistics import fmean

from .loader import IST
from .models import Bar
from .relative_moves import close_return_pct
from .sector_pullback import Review, STEP, VERSION as SELECTOR, review

VERSION = "opening-sector-pullback-study-v1"
SLOTS = 5
SESSIONS = 60
MIN_COMPLETE = 54
MIN_SELECTIVE = 20
DRAWS = 2000
SEED = 20261216
PRIMARY = ("cash", "random", "all")
CONTROLS = (*PRIMARY, "direction_matched", "continuation")


def _ist(stamp):
    if stamp.utcoffset() is None:
        raise ValueError("A timezone is required.")
    return stamp.astimezone(IST)


def _window(session):
    entry = datetime.combine(session, time(9, 35), IST)
    return entry, entry + 6 * STEP


@dataclass(frozen=True, slots=True)
class DayScore:
    decision: Review
    as_of: datetime
    observed: tuple[Bar, ...]
    missing: tuple[str, ...]
    status: str
    # Gross moves have the reversal sign and follow the original frozen ranks.
    reversals: tuple[Decimal, ...]
    version: str = VERSION

    @property
    def session(self):
        return _ist(self.decision.snapshot.as_of).date()

    def arms(self, cost_bp: int):
        """Daily net percentage per five equal slots including unused cash."""
        if self.status != "complete":
            return None
        if cost_bp not in (5, 10):
            raise ValueError("Unregistered cost scenario.")
        picks = self.decision.shortlist.picks
        keep = [i for i, p in enumerate(picks) if p.symbol in self.decision.confirmed]
        cost = Decimal(cost_bp) / 100
        net = [gross - cost for gross in self.reversals]

        def expected(indices):
            # Expected sum when drawing as many names as were kept in this pool.
            k = sum(i in keep for i in indices)
            return sum(net[i] for i in indices) * k / len(indices) if indices else 0

        matched = sum(expected([i for i, p in enumerate(picks) if (p.gap_pp > 0) == up])
                      for up in (True, False))
        totals = dict(confirmed=sum(net[i] for i in keep), cash=0, all=sum(net),
                      random=expected(range(len(picks))), direction_matched=matched,
                      continuation=sum(-self.reversals[i] - cost for i in keep))
        return {key: float(total / SLOTS) for key, total in totals.items()}


def score_day(decision: Review, bars: Iterable[Bar], *, as_of: datetime) -> DayScore:
    """Pair every frozen candidate on the same window, even if none was confirmed."""
    cutoff = _ist(as_of)
    if decision.snapshot.as_of > cutoff or decision != review(decision.shortlist, decision.snapshot):
        raise ValueError("Unpublished or inconsistent pullback review.")
    entry, exit_at = _window(_ist(decision.snapshot.as_of).date())
    if decision.snapshot.as_of + timedelta(minutes=1) > entry:
        raise ValueError("Insufficient time after confirmation.")
    # One extra five-minute interval for data to arrive. Never repair an old
    # score with late bars. The earliest observed version wins per timestamp.
    deadline = exit_at + STEP
    picks = decision.shortlist.picks
    if not decision.shortlist.comparable_stocks:
        return DayScore(decision, cutoff, (), (), "no_peer_coverage", ())
    sources = {s.instrument.symbol: s.bars[0].source for s in decision.snapshot.stocks if s.bars}
    names = {p.symbol for p in picks}
    versions = defaultdict(list)
    for b in bars:
        if b.symbol not in names or not entry <= _ist(b.bar_start) < exit_at:
            continue
        if _ist(b.available_at) > min(cutoff, deadline) or _ist(b.bar_end) > min(cutoff, deadline):
            continue
        versions[b.symbol, b.bar_start].append(b)
    first = {}
    for key, rows in versions.items():
        b = min(rows, key=lambda r: r.available_at)
        if any(r.available_at == b.available_at and r != b for r in rows):
            raise ValueError("Conflicting versions at the first receipt time.")
        if (b.source != sources[b.symbol] or (b.bar_start - entry) % STEP
                or b.bar_end != b.bar_start + STEP or b.bar_end > b.available_at
                or any(type(v) not in (int, float) or not isfinite(v) or v <= 0
                       for v in (b.open, b.high, b.low, b.close))
                or not b.low <= b.open <= b.high or not b.low <= b.close <= b.high
                or type(b.volume) is not int or b.volume < 0):
            raise ValueError("Invalid outcome candle or source.")
        first[key] = b

    missing, gross = [], []
    for pick in picks:
        candles = [first.get((pick.symbol, entry + i * STEP)) for i in range(6)]
        if any(b is None or b.volume == 0 for b in candles):
            missing.append(pick.symbol)
        else:
            move = close_return_pct(candles[0].open, candles[-1].close)
            gross.append(-move if pick.gap_pp > 0 else move)
    if cutoff < exit_at or (missing and cutoff < deadline):
        status = "pending"
    else:
        status = "missing" if missing else "complete"
    return DayScore(decision, cutoff, tuple(first[k] for k in sorted(first)), tuple(missing),
                    status, tuple(gross) if status == "complete" else ())


def _summarize(days, cost_bp):
    rows = [d.arms(cost_bp) for d in days]
    contrasts = {key: [r["confirmed"] - r[key] for r in rows] for key in CONTROLS}
    paired = {}
    for key, values in contrasts.items():
        best = max(range(len(values)), key=values.__getitem__)
        paired[key] = dict(mean_pp=fmean(values), best_session=days[best].session.isoformat(),
                           without_best_pp=fmean(values[:best] + values[best + 1:]))
    worst = min(range(len(rows)), key=lambda i: rows[i]["confirmed"])
    return dict(mean_pct={k: fmean(r[k] for r in rows) for k in rows[0]},
                worst_session=days[worst].session.isoformat(), worst_pct=rows[worst]["confirmed"],
                paired=paired), contrasts


def _intervals(days, contrasts):
    """Resample whole ISO weeks together across all arms. Weight sessions equally."""
    groups = defaultdict(list)
    for i, day in enumerate(days):
        groups[day.session.isocalendar()[:2]].append(i)
    blocks = [(len(indices), {k: fsum(xs[i] for i in indices) for k, xs in contrasts.items()})
              for indices in groups.values()]
    rng = Random(SEED)
    draws = {k: [] for k in contrasts}
    for _ in range(DRAWS):
        sample = rng.choices(blocks, k=len(blocks))
        n = sum(size for size, _ in sample)
        for k in contrasts:
            draws[k].append(fsum(totals[k] for _, totals in sample) / n)
    intervals = {}
    for k, values in draws.items():
        values.sort()
        intervals[k] = [values[DRAWS // 40 - 1], values[DRAWS * 39 // 40 - 1]]
    return dict(weeks=len(blocks), seed=SEED, draws=DRAWS, paired_95pct_pp=intervals)


def assess(sessions: tuple[date, ...], days: Iterable[DayScore], *, registered_at: datetime,
           as_of: datetime, calendar_source: str) -> dict:
    """Use the complete predeclared calendar. Missing dates cannot be replaced."""
    cutoff, registered = _ist(as_of), _ist(registered_at)
    if (len(sessions) != SESSIONS or any(type(d) is not date for d in sessions)
            or tuple(sorted(set(sessions))) != sessions or not calendar_source.strip()
            or registered >= datetime.combine(sessions[0], time(9, 15), IST) or registered > cutoff):
        raise ValueError("Expected 60 distinct ordered sessions registered before the first open.")
    ledger = {}
    for result in days:
        if _ist(result.as_of) > cutoff:
            continue
        if result.session not in sessions or result.session in ledger:
            raise ValueError("Duplicate or unregistered session.")
        if result != score_day(result.decision, result.observed, as_of=result.as_of):
            raise ValueError("Changed outcome or study version.")
        ledger[result.session] = result

    complete, unavailable, pending = [], [], []
    for session in sessions:
        result = ledger.get(session)
        if result and result.status == "complete":
            complete.append(result)
        elif cutoff < _window(session)[1] + STEP:
            pending.append(session.isoformat())
        else:
            reason = "missed" if not result else "incomplete"
            if result and result.status == "no_peer_coverage":
                reason = result.status
            unavailable.append(dict(session=session.isoformat(), reason=reason,
                                    missing_symbols=list(result.missing) if result else []))

    selective = sum(0 < len(d.decision.confirmed) < len(d.decision.shortlist.picks) for d in complete)
    sources = set()
    for d in ledger.values():
        for snapshot in (d.decision.shortlist.snapshot, d.decision.snapshot):
            sources.add(snapshot.actions_source)
            for stock in snapshot.stocks:
                sources.update((stock.instrument.source, stock.listing.source))
                sources.update(b.source for b in stock.bars)
    report = dict(version=VERSION, selector=SELECTOR, calendar_source=calendar_source,
                  scope="Offline underlying-stock evaluation only", session_count=SESSIONS,
                  registered_at=registered.isoformat(), as_of=cutoff.isoformat(), sources=sorted(sources),
                  sessions=[s.isoformat() for s in sessions], complete=len(complete), selective=selective,
                  unavailable=unavailable, pending=pending, status="in_progress", reasons=[])
    if pending:
        # Keep performance blind until every planned opportunity has elapsed.
        return report
    if len(complete) < MIN_COMPLETE or selective < MIN_SELECTIVE:
        return dict(report, status="inconclusive", reasons=[
            label for label, deficient in (("coverage", len(complete) < MIN_COMPLETE),
                                          ("selection", selective < MIN_SELECTIVE)) if deficient])

    primary, differences = _summarize(complete, 10)
    sensitivity, _ = _summarize(complete, 5)
    uncertainty = _intervals(complete, differences)
    failures, uncertain = [], []
    for key in PRIMARY:
        effect = primary["paired"][key]
        if effect["mean_pp"] <= 1e-12:
            failures.append(key + ":mean")
        if effect["without_best_pp"] <= 1e-12:
            failures.append(key + ":best_day")
        if uncertainty["paired_95pct_pp"][key][0] <= 1e-12:
            uncertain.append(key + ":uncertain")
    status = "failed" if failures else "inconclusive" if uncertain else "replication_required"
    daily = [dict(session=d.session.isoformat(), selected_at=d.decision.shortlist.snapshot.as_of.isoformat(),
                  confirmed_at=d.decision.snapshot.as_of.isoformat(), evaluated_at=d.as_of.isoformat(),
                  comparable_stocks=d.decision.shortlist.comparable_stocks,
                  candidates=len(d.decision.shortlist.picks), kept=len(d.decision.confirmed),
                  paired_10bp_pp={key: xs[i] for key, xs in differences.items()})
             for i, d in enumerate(complete)]
    return dict(report, status=status, reasons=failures + uncertain, daily=daily,
                primary_10bp=primary, sensitivity_5bp=sensitivity, uncertainty=uncertainty)
