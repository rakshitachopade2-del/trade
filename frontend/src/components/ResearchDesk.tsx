import { useSessionOnly } from '../analysis';
import { useCallback, useEffect, useId, useState } from 'react';
import type { FormEvent, ReactNode } from 'react';
import { captureLink, pinnedCapture, pinnedReview } from '../captureLink';
import { number, safeSourceUrl, time } from '../format';
import { trackActivity } from '../activity';
import { changeLevel, getAlerts, getCharts, getEarnings, useDeskFeed } from '../workspaceData';
import { CatalystReview } from './CatalystReview';
import type { Charts, Draft, Earnings, LiveCandidate } from '../workspaceData';
import ArchiveChart from './ArchiveChart';
import EarningsHistory from './EarningsHistory';
import AnalysisPanel, { NewsControls, PriceControls } from './AnalysisPanel';
import BriefSchedule from './BriefSchedule';
import panelsStyle from './AnalysisPanel.module.css';
import PlanExplanation from './PlanExplanation';
import StrategyResearch, { MovesAndNews } from './StrategyResearch';
import TimeframeEvidence from './TimeframeEvidence';
import TradeIdeas from './TradeIdeas';
import StockReview from './StockReview';
import { reviewLink } from '../stockReviewData';
import styles from './ResearchDesk.module.css';

const panels = [
  { id: 'charts', label: 'Chart shortlist' },
  { id: 'moves', label: 'Live moves & news' },
  { id: 'review', label: 'Stock review' },
  { id: 'strategies', label: 'Strategy research' },
  { id: 'earnings', label: 'Quarterly results' },
  { id: 'alerts', label: 'Watch levels & alerts' },
  { id: 'ideas', label: 'Trade ideas' },
] as const;
type Panel = (typeof panels)[number]['id'];
const fromHash = (): Panel => panels.find((p) => '#' + p.id === window.location.hash.split('/')[0])?.id ?? 'charts';
const rupees = (n: number) => '₹' + number(n);
const stamp = (s: string | null) => (s ? time(s, true) + ' IST' : 'Awaiting first observation');
const date = (s: string) =>
  new Intl.DateTimeFormat('en-IN', {
    timeZone: 'Asia/Kolkata',
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  }).format(new Date(s.slice(0, 10) + 'T12:00:00+05:30'));
const today = () =>
  new Intl.DateTimeFormat('en-IN', {
    timeZone: 'Asia/Kolkata',
    weekday: 'long',
    day: 'numeric',
    month: 'long',
    year: 'numeric',
  }).format(new Date());

function SourceLink({ url, children }: { url: string; children: ReactNode }) {
  const href = safeSourceUrl(url);
  return href ? (
    <a href={href} target="_blank" rel="noreferrer">
      {children} ↗
    </a>
  ) : (
    <span>{children}</span>
  );
}
function SectionTitle({ title, error, refresh }: { title: string; error: string; refresh: () => void }) {
  return (
    <div className={styles.sectionTitle}>
      <h2>{title}</h2>
      {error && <button className={styles.refresh} onClick={refresh}>Retry connection</button>}
    </div>
  );
}
function LoadState({ error }: { error: string }) {
  return error ? (
    <div role="alert" className={styles.error}>
      <strong>Unable to load this view</strong>
      <p>{error}</p>
    </div>
  ) : (
    <p className={styles.loading} role="status">
      Reading local observations…
    </p>
  );
}
function Status({ text, good }: { text: string; good?: boolean }) {
  return (
    <span className={good ? styles.good : styles.status}>
      <i />
      {text}
    </span>
  );
}
function Metric({ name, value }: { name: string; value: ReactNode }) {
  return (
    <div>
      <dt>{name}</dt>
      <dd>{value}</dd>
    </div>
  );
}
function LaunchScanner() {
  const [pending, setPending] = useState(false);
  const [result, setResult] = useState('');
  const [error, setError] = useState('');
  async function open() {
    setPending(true);
    setResult('');
    setError('');
    try {
      const message = await trackActivity('Scanner launch', async () => {
        const res = await fetch('/api/workspace/start-scanner', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: '{}',
        });
        const payload = await res.json().catch(() => null);
        if (!res.ok || typeof payload?.message !== 'string')
          throw new Error(
            typeof payload?.detail === 'string'
              ? payload.detail
              : 'Unable to open Terminal. Use the collector command below.',
          );
        return payload.message;
      });
      setResult(message);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Unable to open Terminal.');
    } finally {
      setPending(false);
    }
  }
  return (
    <div className={styles.launch}>
      <button type="button" className={styles.primary} disabled={pending} onClick={() => void open()}>
        Open scanner login
      </button>
      {result && <p role="status">{result}</p>}
      {error && <p role="alert">{error}</p>}
    </div>
  );
}
function CollectorHelp({ launch }: { launch: boolean }) {
  return (
    <details className={styles.details}>
      <summary>Start the market scanner</summary>
      <p>
        On a trading weekday, you can sign in from 06:00 IST. Live moves can show provisional quotes
        from 09:15. The first five-minute candle closes at 09:20 IST. Chart ranking needs 20 completed
        candles. Automatic collection stops by 15:30 IST.
      </p>
      {launch && <LaunchScanner />}
      <code>"./scripts/Start Chart Scanner.command"</code>
      <p>
        Enter the API key and secret at the hidden Terminal prompts and sign in through Kite. Leave the Mac
        awake during collection. Prices stay in memory until the scanner stops.
      </p>
    </details>
  );
}
function ChartDetail({ stock, watch }: { stock: LiveCandidate; watch?: (draft: Draft) => void }) {
  return (
    <section className={styles.card} aria-label={stock.symbol + ' chart'}>
      <div className={styles.detailHeader}>
        <div>
          <span className={styles.meta}>NSE cash equity</span>
          <h3>{stock.symbol}</h3>
        </div>
        <div className={styles.quote}>
          <span>Last completed close</span>
          <b>{rupees(stock.close)}</b>
        </div>
      </div>
      <ArchiveChart setup={stock} bars={stock.bars} />
      <div className={styles.pad}>
        <dl className={styles.metrics}>
          <Metric name={'Watched ' + stock.direction} value={rupees(stock.level)} />
          <Metric name="Gap to level" value={rupees(stock.gap_rupees)} />
          <Metric name="RSI (14)" value={number(stock.rsi, 1)} />
          <Metric
            name={stock.direction === 'support' ? 'Lower Bollinger Band' : 'Upper Bollinger Band'}
            value={rupees(stock.direction === 'support' ? stock.lower_band : stock.upper_band)}
          />
        </dl>
        {stock.timeframes && <TimeframeEvidence values={stock.timeframes}/>}
        <h4>Why it qualified</h4>
        <ul className={styles.reasons}>
          {stock.reasons.map((r, i) => (
            <li key={i}>{r}</li>
          ))}
        </ul>
        <p className={styles.detailText}>
          <strong>Invalidation</strong> · {stock.invalidation}
        </p>
        <p className={styles.meta}>
          Level from {date(stock.previous_session)} · Candle received {stamp(stock.available_at)}
        </p>
        {watch && <button
          onClick={() => watch({ symbol: stock.symbol, direction: stock.direction, price: stock.level })}
          className={styles.subButton}
        >
          Watch this level
        </button>}
        {watch && <a className={styles.reviewLink} href={reviewLink(stock.symbol)}>Review {stock.symbol} →</a>}
      </div>
    </section>
  );
}
function Coverage({ data }: { data: Charts }) {
  const groups = new Map<string, string[]>();
  for (const [symbol, reason] of Object.entries(data.coverage)) {
    if (!groups.has(reason)) groups.set(reason, []);
    groups.get(reason)!.push(symbol);
  }
  return (
    <details className={styles.details}>
      <summary>Scan coverage and rules</summary>
      <p>
        Proximity and approach to the previous session’s high or low take priority. Within comparable distance
        bands, Bollinger Band confirmation comes first, followed by RSI and the exact gap.
      </p>
      {groups.size > 0 && (
        <dl className={styles.coverage}>
          {Array.from(groups, ([reason, symbols]) => (
            <div key={reason}>
              <dt>
                {reason.replaceAll('_', ' ')} · {symbols.length}
              </dt>
              <dd>{symbols.join(', ')}</dd>
            </div>
          ))}
        </dl>
      )}
      <p className={styles.meta}>
        {data.source} · {data.rule_version}
      </p>
      <PlanExplanation />
    </details>
  );
}
const chartState = {
  waiting: 'Awaiting capture',
  current: 'Current scan',
  stale: 'Stale scan',
  closed: 'Session closed',
  partial: 'Partial coverage',
};
function EmptyChartMessage({ scan, afterCutoff }: { scan: Charts; afterCutoff: boolean }) {
  if (scan.state === 'waiting') {
    return (
      <>
        <h3>{afterCutoff ? 'No saved market candles' : 'Waiting for market candles'}</h3>
        <p>{afterCutoff ? 'Scanner closed for today at 15:30 IST.' :
          scan.session_only ? 'Complete the Kite sign-in in Terminal if prompted. The first scan will appear automatically.' :
          'The local collector checks stocks with listed options after each five-minute close.'}</p>
      </>
    );
  }
  // Any live state can sit on top of a failed scan, e.g. not started today after yesterday's failure.
  const priced = scan.freshness?.coverage;
  if (priced && scan.bar_end && priced.done < 0.8 * priced.total) {
    return (
      <>
        <h3>Scan failed: {priced.done} of {priced.total} stocks priced at {time(scan.bar_end)}</h3>
        <p>Shortlist unavailable. This is a collection failure, not a scan with no setups.</p>
      </>
    );
  }
  if (scan.screened === 0) {
    const warming = (scan.state === 'current' || scan.state === 'partial') &&
      Object.values(scan.coverage).includes('warming_up');
    return (
      <>
        <h3>{warming ? 'Indicators are warming up' : 'No stocks could be screened'}</h3>
        <p>
          {warming
            ? 'Ranking needs 20 completed five-minute candles from this session. The earliest qualifying candle can close at 10:55 IST.'
            : 'The scanner had insufficient eligible price or reference data to run the ranking.'}
          {' '}Open “Scan coverage and rules” below for each stock’s status.
        </p>
        {warming && scan.session_only && <a className={styles.secondaryLink} href="#moves">
          See opening moves and sector gaps now
        </a>}
      </>
    );
  }
  return (
    <>
      <h3>No qualifying charts in this scan</h3>
      <p>Open “Scan coverage and rules” below to see which stocks were evaluated and which were excluded.</p>
    </>
  );
}
function ChartsPanel({ watch }: { watch: (draft: Draft) => void }) {
  const pin = pinnedCapture();
  const reviewPin = pin !== null ? pinnedReview() : null;
  const sessionActive = useSessionOnly() && pin === null;
  const load = useCallback((signal: AbortSignal) => getCharts(signal, pin, reviewPin), [pin, reviewPin, sessionActive]);
  const feed = useDeskFeed('Chart shortlist', load, pin === null);
  const [selection, setSelection] = useState('');
  const d = feed.data;
  const afterCutoff = time(new Date().toISOString()) >= '15:30';
  const sessionOnly = sessionActive || d?.session_only === true;
  const canLaunch = pin === null && !afterCutoff && !sessionOnly;
  const needsLogin = d?.state === 'waiting' || d?.freshness?.state === 'not_started';
  const reviewedAt = d?.ranked.find((row) => row.catalyst?.later_review)?.catalyst?.later_review?.as_of;
  const ranked = d?.ranked ?? [];
  const stock = ranked.find((x) => x.symbol === selection) ?? ranked[0];
  return (
    <section aria-label="Chart shortlist">
      <SectionTitle title="Intraday shortlist" {...feed} />
      {pin === null && <PriceControls view="charts" sessionOnly={sessionOnly} block={d?.freshness} reload={feed.refresh} />}
      {pin !== null ? (
        <p>
          Requested cutoff {time(pin, true)} IST · <a href="/desk#charts">Return to live</a>
        </p>
      ) : (
        !sessionOnly && d?.as_of && <a href={captureLink(d.as_of, 'charts')}>Link to this scan</a>
      )}
      {reviewPin !== null ? <p>Evidence cutoff {time(reviewPin, true)} IST</p> :
        !sessionOnly && reviewedAt && d?.as_of && <p><a href={captureLink(d.as_of, 'charts', reviewedAt)}>Link to this review</a></p>}
      {canLaunch && needsLogin && <LaunchScanner />}
      {d && feed.error && <p role="alert" className={styles.error}>{feed.error}</p>}
      {!d ? (
        <LoadState error={feed.error} />
      ) : (
        <>
          {(!d.freshness || pin !== null || feed.error) && <div className={styles.strip}>
            <div>
              <Status
                text={feed.error ? 'Last loaded scan' : pin !== null ? 'Pinned capture' : chartState[afterCutoff && d.state === 'waiting' ? 'closed' : d.state]}
                good={!feed.error && pin === null && d.state === 'current'}
              />
              {d.bar_end && <span className={styles.meta}>Candle cutoff {stamp(d.bar_end)}</span>}
            </div>
            <p>{d.message}</p>
          </div>}
          {d.as_of && (
            <dl className={styles.totals}>
              <Metric name="Eligible universe" value={d.universe_size} />
              <Metric name="Screened" value={d.screened} />
              <Metric name="Qualified" value={d.qualified} />
              <Metric name="Price capture" value={stamp(d.as_of)} />
            </dl>
          )}
          {stock ? (
            <div className={styles.chartGrid}>
              <div className={styles.card}>
                <div className={styles.listHeading}>
                  <h3>Priority order</h3>
                  <small>Top {ranked.length}</small>
                </div>
                <ol className={styles.rankList}>
                  {ranked.map((s) => (
                    <li key={s.symbol}>
                      <button
                        aria-pressed={s.symbol === stock.symbol}
                        onClick={() => setSelection(s.symbol)}
                      >
                        <span>{s.rank}</span>
                        <span>
                          <b>{s.symbol}</b>
                          <small>Approaching {s.direction}</small>
                        </span>
                        <strong>
                          {rupees(s.gap_rupees)}
                          <small>gap</small>
                        </strong>
                      </button>
                      <CatalystReview catalyst={s.catalyst} stockReturnPct={s.catalyst?.stock_return_pct} />
                    </li>
                  ))}
                </ol>
              </div>
              <ChartDetail stock={stock} watch={sessionOnly ? undefined : watch} />
            </div>
          ) : (
            <div className={styles.empty}>
              <div>
                <EmptyChartMessage scan={d} afterCutoff={pin === null && afterCutoff} />
              </div>
              <div className={styles.emptyActions}>
                <a className={styles.secondaryLink} href="#moves">Open live moves &amp; news</a>
                <a className={styles.secondaryLink} href="/history">
                  Explore historical charts <span aria-hidden="true">↗</span>
                </a>
              </div>
            </div>
          )}
          <div className={styles.tools}>
            <Coverage data={d} />
            {!sessionOnly && <CollectorHelp launch={canLaunch && !needsLogin} />}
          </div>
        </>
      )}
    </section>
  );
}
const briefState = {
  ready: {
    label: 'Brief ready',
    empty: 'No quarterly notices found for this window',
    detail: 'All configured checks completed. They found no confirmed quarterly meeting or results release for the eligible stocks in this window. Companies may still file later.',
  },
  partial: {
    label: 'Partial coverage',
    empty: 'No confirmed quarterly notices in the sources checked',
    detail: 'Gaps in coverage mean an eligible company could still have results scheduled for this window. See the exchange source checks below.',
  },
  unavailable: {
    label: 'Sources unavailable',
    empty: 'Quarterly results could not be verified',
    detail: 'The desk lacks the source data needed to determine which eligible companies have results in this window.',
  },
  not_run: {
    label: 'Awaiting first brief',
    empty: 'The quarterly results check has yet to run',
    detail: 'Collect the first brief to see which eligible companies have announced results for this window.',
  },
  stale: {
    label: 'Previous brief',
    empty: 'Today’s quarterly results are still unknown',
    detail: 'The saved check covers the earlier window shown above. Collect a new brief for today’s window.',
  },
};

function ExchangeCalendarCheck({ check, confirmedCount }: {
  check: NonNullable<Earnings['calendar_check']>; confirmedCount: number;
}) {
  const checked = check.status === 'checked';
  return (
    <section className={styles.eventGroup} aria-label="NSE equity event calendar">
      <h3>NSE equity event calendar</h3>
      <div className={styles.event}>
        {checked ? (
          <dl className={styles.calendarCounts}>
            <Metric name="All equity entries in this window" value={check.window_rows ?? 'Unknown'} />
            <Metric name="Entries for options-listed stocks" value={check.eligible_rows ?? 'Unknown'} />
          </dl>
        ) : (
          <p>The exchange calendar could not be checked for this window.</p>
        )}
        {checked && (check.eligible_rows ?? 0) > 0 && !check.unresolved.length && !confirmedCount && (
          <p>The listed meeting purposes did not identify quarterly results.</p>
        )}
        {check.unresolved.length > 0 && (
          <>
            <h4>Meetings awaiting quarterly confirmation</h4>
            <ul className={styles.reasons}>
              {check.unresolved.map((row, i) => (
                <li key={i}><strong>{row.symbol}</strong> · {date(row.event_date)} · {row.purpose}</li>
              ))}
            </ul>
          </>
        )}
        <div className={styles.eventFoot}>
          <SourceLink url={check.source_url}>Exchange calendar source</SourceLink>
          {check.observed_at && <span>{checked ? 'Checked' : 'Attempted'} {stamp(check.observed_at)}</span>}
        </div>
      </div>
    </section>
  );
}

function EarningsPanel() {
  const sessionOnly = useSessionOnly();
  const feed = useDeskFeed('Quarterly brief', getEarnings);
  const d = feed.data;
  const dates = [...new Set(d?.events.map((e) => e.event_date))].sort();
  return (
    <section aria-label="Quarterly results">
      <SectionTitle title="Quarterly results brief" {...feed} />
      <div className={panelsStyle.pair}>
        <AnalysisPanel label="Quarterly results" job="earnings" block={d?.freshness} reload={feed.refresh}
          partial={d?.status === 'partial'} note="New filings also appear in later news reviews of live moves." />
        <NewsControls reload={feed.refresh} />
      </div>
      <BriefSchedule onChange={feed.refresh} />
      {d && feed.error && <p role="alert" className={styles.error}>{feed.error}</p>}
      {!d ? (
        <LoadState error={feed.error} />
      ) : (
        <>
          <div className={styles.strip}>
            <div>
              {(feed.error || d.status !== 'partial') &&
                <Status text={feed.error ? 'Last loaded brief' : briefState[d.status].label} good={!feed.error && d.status === 'ready'} />}
              <span className={styles.meta}>
                Window {date(d.window_start)} – {date(d.window_end)}
              </span>
            </div>
            <p>{d.message}</p>
          </div>
          <dl className={styles.totals}>
            <Metric name="Latest saved check" value={d.as_of ? stamp(d.as_of) : 'Unknown'} />
            <Metric name="Options-listed stocks" value={d.universe_count ?? 'Unknown'} />
            <Metric name="Stock list dated" value={d.universe_as_of ? date(d.universe_as_of) : 'Unknown'} />
          </dl>
          {dates.length ? (
            dates.map((day) => (
              <section className={styles.eventGroup} key={day}>
                <h3>{date(day)}</h3>
                {d.events
                  .filter((event) => event.event_date === day)
                  .map((e) => (
                    <article
                      className={styles.event}
                      key={[e.symbol, e.status, e.available_at, e.title].join('|')}
                    >
                      <div className={styles.eventTop}>
                        <h4>{e.symbol}</h4>
                        <Status
                          text={
                            {
                              scheduled: 'Meeting scheduled',
                              rescheduled: 'Meeting rescheduled',
                              published: 'Results published',
                            }[e.status]
                          }
                          good={e.status === 'published'}
                        />
                      </div>
                      <p>{e.title}</p>
                      <div className={styles.eventFoot}>
                        <SourceLink url={e.source_url}>{e.source}</SourceLink>
                        {!sessionOnly && <a href={reviewLink(e.symbol)}>Review {e.symbol} →</a>}
                        <span>First observed {stamp(e.available_at)}</span>
                        {e.published_at && <span>Notice published {stamp(e.published_at)}</span>}
                        {!e.published_at && e.reported_on && <span>Exchange report {date(e.reported_on)}</span>}
                      </div>
                    </article>
                  ))}
              </section>
            ))
          ) : (
            <div className={styles.empty}>
              <div>
                <h3>{briefState[d.status].empty}</h3>
                <p>{briefState[d.status].detail}</p>
              </div>
            </div>
          )}
          {d.calendar_check && <ExchangeCalendarCheck check={d.calendar_check} confirmedCount={d.events.length} />}
          <details className={styles.details} open={d.status === 'partial' || d.status === 'unavailable'}>
            <summary>Exchange source checks</summary>
            <div className={styles.sources}>
              {d.sources.map((s) => (
                <div key={s.name}>
                  <div>
                    <SourceLink url={s.url}>{s.name}</SourceLink>
                    <Status text={s.status === 'ok' ? 'Checked' : 'Unavailable'} good={s.status === 'ok'} />
                  </div>
                  <p>{s.detail}</p>
                  {s.observed_at && <small>{stamp(s.observed_at)}</small>}
                </div>
              ))}
            </div>
            <p className={styles.meta}>
              {d.last_success_at ? 'Last complete check ' + stamp(d.last_success_at) : 'No complete check on record'} · {d.rule_version}
            </p>
          </details>
          <details className={styles.details}>
            <summary>How the morning brief works</summary>
            <p>
              Choose Reanalyze to check now or schedule one run. Each brief covers the day through
              the next weekday. Friday’s brief includes Saturday, Sunday and Monday. Scheduled meetings
              and published results are labelled separately.
            </p>
          </details>
        </>
      )}
      <EarningsHistory />
    </section>
  );
}

type AlertFeed = ReturnType<typeof useDeskFeed<Awaited<ReturnType<typeof getAlerts>>>>;
function AlertsPanel({ feed, draft }: { feed: AlertFeed; draft: Draft | null }) {
  const [symbol, setSymbol] = useState(draft?.symbol ?? '');
  const [direction, setDirection] = useState<Draft['direction']>(draft?.direction ?? 'support');
  const [price, setPrice] = useState(draft ? String(draft.price) : '');
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');
  const formId = useId();
  const d = feed.data;
  async function mutate(payload: Draft | number, success: string) {
    setSaving(true);
    setNotice('');
    setError('');
    try {
      await trackActivity(typeof payload === 'number' ? 'Watch level removal' : 'Watch level save', () => changeLevel(payload));
      if (typeof payload !== 'number') {
        setSymbol('');
        setPrice('');
      }
      setNotice(success);
      feed.refresh();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Unable to save the change.');
    } finally {
      setSaving(false);
    }
  }
  function add(event: FormEvent) {
    event.preventDefault();
    const ticker = symbol.trim().toUpperCase(),
      value = Number(price);
    if (!/^[A-Z0-9][A-Z0-9.&-]{0,31}$/.test(ticker)) {
      setError('Enter the NSE trading symbol, for example INFY or M&M.');
      return;
    }
    if (!Number.isFinite(value) || value <= 0) {
      setError('Enter a price greater than zero.');
      return;
    }
    void mutate({ symbol: ticker, price: value, direction }, 'Saved watch level for ' + ticker + '.');
  }
  return (
    <section aria-label="Watch levels and alerts">
      <SectionTitle title="Watch levels & alerts" {...feed} />
      <PriceControls view="alerts" block={d?.freshness} reload={feed.refresh} />
      {d && feed.error && <p role="alert" className={styles.error}>{feed.error}</p>}
      {!d ? (
        <LoadState error={feed.error} />
      ) : (
        <div className={styles.alertGrid}>
          <section className={styles.card}>
            <div className={styles.pad}>
              <h3>Manual watch levels</h3>
              <p className={styles.detailText}>
                Save a level now. It becomes eligible for alerts when fresh prices arrive for that
                options-listed stock.
              </p>
              <form className={styles.form} onSubmit={add}>
                <label htmlFor={formId + 'symbol'}>
                  NSE symbol
                  <input
                    id={formId + 'symbol'}
                    autoComplete="off"
                    autoCapitalize="characters"
                    value={symbol}
                    placeholder="e.g. INFY"
                    onChange={(e) => setSymbol(e.target.value.toUpperCase())}
                    required
                  />
                </label>
                <label>
                  Level type
                  <select
                    value={direction}
                    onChange={(e) => setDirection(e.target.value as Draft['direction'])}
                  >
                    <option value="support">Support</option>
                    <option value="resistance">Resistance</option>
                  </select>
                </label>
                <label>
                  Price (₹)
                  <input
                    type="number"
                    min="0"
                    step="any"
                    inputMode="decimal"
                    value={price}
                    onChange={(e) => setPrice(e.target.value)}
                    required
                  />
                </label>
                <button className={styles.primary} disabled={saving} type="submit">
                  Save watch level
                </button>
              </form>
              {notice && (
                <p className={styles.success} role="status">
                  {notice}
                </p>
              )}
              {error && (
                <p className={styles.error} role="alert">
                  {error}
                </p>
              )}
              <div className={styles.listHeading}>
                <h4>Saved levels</h4>
                <small>{d.levels.length}</small>
              </div>
              {d.levels.length ? (
                <ul className={styles.levels}>
                  {d.levels.map((l) => (
                    <li key={l.id}>
                      <div>
                        <b><a href={reviewLink(l.symbol)}>{l.symbol}</a></b>
                        <small>
                          {l.direction} · {rupees(l.price)}
                        </small>
                      </div>
                      <button
                        type="button"
                        disabled={saving}
                        aria-label={'Remove ' + l.symbol + ' ' + l.direction + ' at ' + rupees(l.price)}
                        onClick={() => void mutate(l.id, 'Removed the watch level for ' + l.symbol + '.')}
                      >
                        Remove
                      </button>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className={styles.meta}>No manual levels saved.</p>
              )}
            </div>
          </section>
          <section className={styles.card}>
            <div className={styles.pad}>
              <h3>Recent alerts</h3>
              {d.events.length ? (
                <ol className={styles.events}>
                  {d.events.map((e) => (
                    <li key={e.id}>
                      <div>
                        <b>{e.symbol}</b>
                        <span>{e.origin === 'manual' ? 'Manual level' : 'Scanner level'}</span>
                      </div>
                      <p>
                        {e.direction === 'support' ? 'Support' : 'Resistance'} {rupees(e.level)} · Close{' '}
                        {rupees(e.price)}
                      </p>
                      <small>
                        Bar {stamp(e.bar_end)} · Observed {stamp(e.observed_at)}
                      </small>
                    </li>
                  ))}
                </ol>
              ) : (
                <p className={styles.detailText}>
                  Alerts will appear here as completed candles reach manual or scanner levels.
                </p>
              )}
              <details className={styles.details}>
                <summary>Alert rules</summary>
                <p>
                  A completed five-minute close within 0.25% of a manual watch level, or a crossing in its
                  direction, triggers an in-app alert. The level rearms when price moves away on the approach
                  side.
                </p>
                <p>
                  The scanner also records fresh entries into qualifying chart setups. View this feed from the
                  desk to check alerts.
                </p>
                <small>{d.rule_version}</small>
              </details>
            </div>
          </section>
        </div>
      )}
    </section>
  );
}

export default function ResearchDesk() {
  const [panel, setPanel] = useState<Panel>(fromHash);
  const [draft, setDraft] = useState<Draft | null>(null);
  const sessionOnly = useSessionOnly() && pinnedCapture() === null;
  const paused = sessionOnly && (panel === 'review' || panel === 'ideas' || panel === 'alerts');
  // Off-tab alert checks still deliver notifications; the activity strip describes the visible view.
  const feed = useDeskFeed(panel === 'alerts' && !paused ? 'Watch levels and alerts' : null, getAlerts, !sessionOnly);
  const [seen, setSeen] = useState<number | null>(null);
  const [notification, setNotification] = useState('');
  useEffect(() => {
    document.title = 'Research desk · Trade Research Desk';
    const update = () => {
      const next = fromHash();
      setPanel(next);
      if (next === 'review' && window.scrollY > 200) {
        document.getElementById('desk-main')?.focus({ preventScroll: true });
        window.scrollTo({ top: 0, behavior: 'instant' });
      }
    };
    window.addEventListener('hashchange', update);
    return () => window.removeEventListener('hashchange', update);
  }, []);
  useEffect(() => {
    if (!feed.data) return;
    const items = feed.data.events;
    const latest = items.reduce((id, e) => Math.max(id, e.id), 0);
    if (seen !== null && latest > seen) {
      const entry = items.find((e) => e.id === latest)!;
      setNotification(
        entry.symbol +
          ' reached a ' +
          entry.origin +
          ' ' +
          entry.direction +
          ' level at ' +
          rupees(entry.level) +
          '.',
      );
    }
    if (seen !== latest) setSeen(latest);
  }, [feed.data, seen]);
  const watch = (next: Draft) => {
    setDraft(next);
    window.location.hash = 'alerts';
  };
  return (
    <div className={styles.page}>
      <a
        className={styles.skip}
        href="#desk-main"
        onClick={(event) => {
          event.preventDefault();
          document.getElementById('desk-main')?.focus();
        }}
      >
        Skip to workspace
      </a>
      <header className={styles.header}>
        <div className={styles.navInner}>
          <a className={styles.brand} href="/desk">
            <img src="/trade-research-icon.png" alt="" />
            Trade Research Desk
          </a>
          <nav aria-label="Workspace views">
            <a href="/desk" aria-current="page">
              Research desk
            </a>
            <a href="/history">Historical replay</a>
          </nav>
        </div>
      </header>
      <main id="desk-main" tabIndex={-1} className={styles.main}>
        <div className={styles.hero}>
          <div>
            <p className={styles.kicker}>NSE equities · Options-listed stocks</p>
            <h1>Research desk</h1>
          </div>
          <p className={styles.today}>
            {today()}
            <small>India Standard Time</small>
          </p>
        </div>
        <nav className={styles.panels} aria-label="Daily research">
          {panels.map((p) => (
            <a
              key={p.id}
              href={p.id === 'strategies' ? '#strategies/overall' : '#' + p.id}
              onClick={() => {
                setPanel(p.id);
                setDraft(null);
              }}
              aria-current={panel === p.id ? 'page' : undefined}
            >
              {p.label}
            </a>
          ))}
        </nav>
        <div aria-live="polite">
          {!sessionOnly && notification && (
            <div className={styles.notification}>
              <span>{notification}</span> <a href="#alerts">View alerts</a>
              <button
                type="button"
                aria-label="Dismiss alert notification"
                onClick={() => setNotification('')}
              >
                ×
              </button>
            </div>
          )}
        </div>
        {paused ? (
          <section className={styles.empty}>
            <div>
              <h2>{panels.find(item => item.id === panel)?.label}</h2>
              <p>Prices are held for this session only. Saved stock reviews, alerts and trade ideas are paused.</p>
              <a className={styles.secondaryLink} href="#moves">Open live moves &amp; news</a>
            </div>
          </section>
        ) : panel === 'charts' ? (
          <ChartsPanel watch={watch} />
        ) : panel === 'moves' ? (
          <MovesAndNews />
        ) : panel === 'review' ? (
          <StockReview />
        ) : panel === 'strategies' ? (
          <StrategyResearch />
        ) : panel === 'earnings' ? (
          <EarningsPanel />
        ) : panel === 'ideas' ? (
          <TradeIdeas />
        ) : (
          <AlertsPanel feed={feed} draft={draft} />
        )}
      </main>
    </div>
  );
}
