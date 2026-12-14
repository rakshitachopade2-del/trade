import { useCallback, useContext, useState, useSyncExternalStore } from 'react';
import { CollectorContext } from '../analysis';
import { pinnedCapture } from '../captureLink';
import { dateLabel, number, safeSourceUrl, time } from '../format';
import { getStockReport, getStocks, reviewLink, type StockReport } from '../stockReviewData';
import { useLocalRequest } from '../useLocalRequest';
import { age, useNow, when } from './Freshness';
import ArchiveChart from './ArchiveChart';
import StockSearch from './StockSearch';
import c from './StockReview.module.css';

type Value = number | null;
const cost = (n: Value) => n === null ? '—' : '₹' + number(n);
const change = (n: Value, unit = '%') => n === null ? '—' : (n > 0 ? '+' : '') + number(n) + unit;
const tone = (n: Value) => n ? n > 0 ? c.green : c.red : undefined;
const sessionTime = (t: string | null) => t ? time(t, true) + ' IST' : 'Unknown';
const date = (d: string | null) => d ? dateLabel(d) : 'Unknown';
function watchHash(fn: () => void) {
  window.addEventListener('hashchange', fn);
  return () => window.removeEventListener('hashchange', fn);
}
function selectedSymbol() {
  try { return decodeURIComponent(window.location.hash.split('/')[1] ?? '').toUpperCase(); }
  catch { return ''; }
}
const pinnedLink = (at: string, symbol: string) =>
  '/desk?capture_at=' + encodeURIComponent(at) + (symbol ? reviewLink(symbol) : '#review');

function Facts({ report }: { report: StockReport }) {
  const s = report.data;
  return <div className={c.numbers}>
    <div><span>Last candle</span><strong>{cost(s.last)}</strong><small>{s.last === null ? 'Price unavailable' : time(report.end) + ' IST · ' + s.candles.length + ' bars'}</small></div>
    <div><span>Since prior session</span><strong className={tone(s.returns[0])}>{change(s.returns[0])}</strong>
      <small>{s.prior === null ? 'Reference unavailable' : cost(s.prior) + ' on ' + date(report.previousSession)}</small></div>
    <div><span>Last 30 minutes</span><strong className={tone(s.returns[1])}>{change(s.returns[1])}</strong>
      <small>{s.start === null ? 'Window unavailable' : 'From ' + cost(s.start) + ' at ' +
        time(new Date(Date.parse(report.end) - 1_800_000).toISOString())}</small></div>
    <div><span>30-minute sector gap</span><strong className={tone(s.gap)}>{change(s.gap, ' pp')}</strong>
      <small>{s.gap === null ? 'Comparison unavailable' : 'Mean of ' + s.peers.length + ' other stocks'}</small></div>
  </div>;
}

function Prices({ report }: { report: StockReport }) {
  const s = report.data;
  const nearLow = s.last !== null && s.low !== null && s.high !== null &&
    Math.abs(s.last - s.low) <= Math.abs(s.last - s.high);
  return <section className={c.box}>
    <div className={c.flex}><h3>Price action</h3><small>Underlying stock · INR</small></div>
    {s.candles.length ? <ArchiveChart setup={{symbol:s.symbol, direction:nearLow ? 'support' : 'resistance',
      level:nearLow ? s.low : s.high}} bars={s.candles} /> : <p>Completed candles unavailable for this stock.</p>}
    <div className={c.levels}>
      <div><small>Previous range</small><b>{cost(s.low)} – {cost(s.high)}</b></div>
      <div><small>Session through {time(report.end)}</small><b>{cost(s.min)} – {cost(s.max)}</b></div>
      <div><small>RSI · 14 changes</small><b>{number(s.rsi, 1)}</b></div>
    </div>
    <details><summary>Completed timeframes and Bollinger Bands</summary>
      <p>{s.bb ? 'Five-minute bands over 20 closes at two standard deviations. Lower ' + cost(s.bb.lower) +
        ', middle ' + cost(s.bb.middle) + ', upper ' + cost(s.bb.upper) + '.' : 'Bands unavailable.'} RSI uses Cutler’s formula.</p>
      {s.tf.map(f => <div key={f.label} className={c.row}>
        <b>{f.label}</b><span>{f.end ? sessionTime(f.end) : f.reason || 'Insufficient history'}</span><b>{change(f.pct)}</b>
      </div>)}
      <p>Each return uses the open and close of the dated candle. The last completed 30-minute candle can end earlier than the rolling window above.</p>
    </details>
  </section>;
}

function Screens({ report }: { report: StockReport }) {
  const s = report.data;
  const url = safeSourceUrl(s.url);
  const chartReady = s.low !== null && s.last !== null && s.candles.length >= 20;
  return <section className={c.box}>
    <h3>At the original scan</h3>
    <div className={c.check}><b>{s.chart ? 'Chart shortlist · #' + s.chart :
      chartReady ? 'Outside chart shortlist' : 'Chart comparison unavailable'}</b>
      <p>{s.chartReason}</p></div>
    <div className={c.check}><b>{s.large ? 'Sector list · #' + s.large :
      s.gap === null ? 'Sector comparison unavailable' : 'Outside sector list'}</b>
      <p>{s.sectorReason}</p></div>
    <div className={c.check}><b className={c.gold}>{s.news || 'News unavailable'} · {s.coverage} coverage</b>
      <p>{s.explanation}</p>
      {s.title && <p>{url ? <a href={url} target="_blank" rel="noreferrer">{s.title}</a> : s.title}
        {s.newsAt && ' · First seen ' + sessionTime(s.newsAt)}</p>}
      <p>Potential impact · {s.impact || 'Unknown'}. Company matches can miss sector-wide events.</p>
    </div>
  </section>;
}

function Compare({ report }: { report: StockReport }) {
  const [method, setMethod] = useState(0);
  const s = report.data;
  return <section className={c.box}>
    <div className={c.flex}><h3>Is the move unusual?</h3>
      <div role="group" aria-label="Peer calculation" className={c.toggle}>
        {['Mean', 'Median'].map((item, i) => <button key={item} aria-pressed={i === method} onClick={() => setMethod(i)}>{item}</button>)}
      </div>
    </div>
    <p>{s.sector ?? 'No sector assigned'} · {method ? 'Median is for this comparison only.' : 'The sector list ranks by the mean.'}</p>
    <table aria-label="Stock and peer returns">
      <thead><tr><th>Window</th><th>Stock</th><th>Peers</th><th>Gap</th></tr></thead>
      <tbody>{['Since prior session', 'Last 30 min'].map((label, i) => {
        const stock = s.returns[i], group = s.group[i][method];
        const gap = stock !== null && group !== null ? stock - group : null;
        return <tr key={i}><th scope="row">{label}</th><td>{change(stock)}</td><td>{change(group)}</td>
          <td className={tone(gap)}>{change(gap, ' pp')}</td></tr>;
      })}</tbody>
    </table>
    <p>{report.nifty === null ? 'Nifty 50 comparison unavailable.' : 'Nifty 50 moved ' + change(report.nifty) + ' over the last 30 minutes.'}
      {' '}Gap means the stock return minus the peer return in percentage points (pp), before rounding.</p>
    <details><summary>Peer list and measurement limits</summary>
      <p>The longer window starts at the previous session’s final saved five-minute close. This can differ from the official daily close.
        Both comparisons require three other priced stocks. A broad sector can include businesses with very different risks.</p>
      <p>Since previous session · {s.sessionPeers.length} peers</p>
      <p>Last 30 minutes · {s.peers.length} peers</p>
      {s.sessionPeers.join() !== s.peers.join() && <p>Previous session group · {s.sessionPeers.join(' · ') || 'Unavailable'}</p>}
      <p>{s.peers.join(' · ') || 'No verified group.'}</p>
    </details>
  </section>;
}

function Challenge({ report }: { report: StockReport }) {
  const [continuation, setContinuation] = useState(false);
  const s = report.data;
  const [session, recent] = s.returns;
  const down = session !== null && session < 0;
  const level = down ? s.low : s.high;
  const outside = level !== null && s.last !== null && (down ? s.last < level : s.last > level);
  const extreme = down ? 'low of ' + cost(s.min) : 'high of ' + cost(s.max);
  const retest = outside ? 'A close back inside the prior range through ' + cost(level) :
    'A move back toward the prior reference of ' + cost(s.prior);
  const prompt = 'Review NSE ' + s.symbol + ' (' + s.name + ') for a possible ' +
    (continuation ? 'continuation' : 'reversal') + ' as of ' + report.evidenceAt +
    '. My saved cash-stock scan through ' + sessionTime(report.end) +
    (session === null ? ' has no verified prior-session comparison.' : ' shows ' + change(session) +
      ' from the previous session’s last saved five-minute close.') +
    (recent === null ? '' : ' Last 30 minutes ' + change(recent) + '.') +
    ' Investigate company filings, ' + (s.sector || 'industry') +
    ' developments, regulators and court announcements since the previous close, including intervening non-trading days.' +
    ' Compare peers with similar businesses and ownership separately from the broad sector.' +
    ' Link primary sources and separate what was knowable then from later reports. Distinguish company exposure from sector totals.' +
    ' Give the strongest counterargument, missing evidence and what would invalidate the thesis. Leave unsupported conclusions unknown.';
  return <section className={c.box}>
    <div className={c.flex}><h3>Challenge the idea</h3>
      <div role="group" aria-label="Hypothesis" className={c.toggle}>
        <button aria-pressed={!continuation} onClick={() => setContinuation(false)}>Reversal</button>
        <button aria-pressed={continuation} onClick={() => setContinuation(true)}>Continuation</button>
      </div>
    </div>
    {session !== null && session !== 0 && recent !== null && s.min !== null && s.max !== null && level !== null && report.exDate === false ? <>
      <p>{session * recent > 0 ? 'The stock moved in the same direction over both windows.' :
        recent === 0 ? 'The stock was flat over the latest 30 minutes.' : 'The last 30 minutes moved against the longer move.'}
        {outside && ' The close was already outside the previous range.'}</p>
      <b>What would support it?</b>
      <p>{continuation ? 'A completed close beyond the current session ' + extreme + '.' : retest + '.'}
        {s.gap !== null && ' Check for ' + (continuation === down ? 'weakness' : 'strength') + ' against peers at the same time.'}</p>
      <b>What would weaken it?</b>
      <p>{continuation ? 'A failed break followed by a close back inside the prior range.' :
        'A completed close ' + (down ? 'below' : 'above') + ' the current session ' + extreme + '.'}</p>
      {s.gap === null && <p>Peer confirmation is unavailable.</p>}
    </> : <p>A clear, comparable directional move is missing. Check price history and corporate actions before testing either idea.</p>}
    <small>These are hypotheses. No option contract, entry or probability of profit was assessed.</small>
    <details><summary>Question for deeper research</summary>
      <p>Copy this into your research chat to investigate sources beyond the saved feeds. Nothing is sent here.</p>
      <textarea aria-label="Research question" readOnly value={prompt} rows={6} onFocus={e => e.currentTarget.select()}/>
    </details>
  </section>;
}

function Evidence({ report }: { report: StockReport }) {
  const link = safeSourceUrl(report.reference);
  const hasBrief = ['ready','partial'].includes(report.earningsStatus) && !!report.earningsAt;
  return <details className={c.sources}><summary>Sources, quarterly results and open questions</summary>
    <p>{report.source}. Eligibility observed {sessionTime(report.active)}. Receipt for this stock {sessionTime(report.data.received)}.
      {' '}Sector classification {link ? <a href={link} target="_blank" rel="noreferrer">Nifty 500</a> : 'Nifty 500'} · {sessionTime(report.classification)}.</p>
    <p>Corporate actions · {report.actionsStatus} · {sessionTime(report.actionsAt)}. Ex-date {report.exDate === null ? 'unknown' : report.exDate ? 'flagged' : 'not flagged'}.</p>
    <p>Quarterly brief · {report.earningsStatus.replaceAll('_', ' ')} · {sessionTime(report.earningsAt)}<br/>
      {hasBrief ? 'Checks for ' + date(report.earningsWindow[0]) + ' through ' + date(report.earningsWindow[1]) + '.' :
        'No usable quarterly brief for this scan. Announcements are unknown.'}</p>
    {report.events.map((event,i) => {
      const url = safeSourceUrl(event.source_url);
      const text = date(event.event_date) + ' · ' + event.status;
      return <p key={i}>{url ? <a href={url} target="_blank" rel="noreferrer">{text}</a> : text}</p>;
    })}
    {hasBrief && !report.events.length && <p>No matching notice in the saved brief. Incomplete checks cannot rule out announcements.</p>}
    {report.sourceChecks.map(source => <div key={source.name} className={c.row}>
      <span>{source.name}</span><b>{source.state}</b><span>{sessionTime(source.at)}</span>
    </div>)}
    <p>Company searches alone cannot establish a cause. Sector events, regulatory decisions, financial exposure and contract liquidity require separate verification.</p>
    <small>{[report.reviewRule, report.rule, report.groupRule, report.newsRule, report.earningsRule].filter(Boolean).join(' · ')}</small>
  </details>;
}

function SelectedReview({ symbol, pin }: { symbol: string; pin: string | null }) {
  const load = useCallback((signal: AbortSignal) => getStockReport(symbol, signal, pin), [symbol, pin]);
  const { data, busy, error, refresh } = useLocalRequest('Stock review', load);
  const now = useNow();
  const worker = useContext(CollectorContext)?.data?.jobs.find(job => job.id === 'charts');
  const stale = data && !pin && (data.state === 'stale' || now - Date.parse(data.end) >= 300_000);
  const newer = !pin && data && worker?.finished_at && ['complete','partial'].includes(worker.state) &&
    Date.parse(worker.finished_at) > Date.parse(data.analyzedAt);
  return <>
    <div className={c.bar}>
      <div role="status" aria-live="polite">
        <b>{busy ? 'Analyzing ' + symbol + '…' : error ? 'Review unavailable' : pin ? 'Pinned scan' : 'Idle'}</b>
        {data && <>
          <span className={stale || data.data.last === null ? c.gold : undefined}>{data.data.last === null ? 'Price unavailable' : pin ? 'Frozen' : stale ? 'Stale' : data.state === 'current' ? 'Current' : data.state}
            {' · '}Data through {when(data.end, now)} IST · {age(data.end, now)}</span>
          <span>Evidence cutoff {when(data.evidenceAt, now)} IST</span>
          <span>Last analysis {when(data.analyzedAt, now)} IST</span>
          {newer && <span className={c.gold}>Charts updated. Reanalyze to check for newer data.</span>}
        </>}
      </div>
      {pin ? <a href={'/desk' + reviewLink(symbol)}>Return to live review</a> :
        <button type="button" disabled={busy} onClick={refresh}>{busy ? 'Analyzing…' : 'Reanalyze'}</button>}
    </div>
    {error && <p role="alert" className={c.gold}>{error}</p>}
    {data && <>
      <div className={c.identity}><div>
        <strong>{data.data.name}</strong> <span>NSE · {symbol} · {data.data.sector ?? 'Sector unknown'}</span>
      </div>{!pin && <a href={pinnedLink(data.at, symbol)}>Link to this scan</a>}</div>
      {data.exDate !== false && <p className={c.gold}>Check corporate actions before comparing sessions. Ex-date status is {data.exDate ? 'flagged' : 'unknown'}.</p>}
      <Facts report={data} />
      <div className={c.grid}>
        <Prices report={data} />
        <Screens report={data} />
        <Compare report={data} />
        <Challenge report={data} />
      </div>
      <Evidence report={data}/>
    </>}
  </>;
}

export default function StockReview() {
  const pin = pinnedCapture();
  const symbol = useSyncExternalStore(watchHash, selectedSymbol);
  const load = useCallback((signal: AbortSignal) => getStocks(signal, pin), [pin]);
  const {data, error, busy, refresh} = useLocalRequest('Stock list', load);
  return <section className={c.review} aria-label="Stock review">
    <div className={c.hero}>
      <div><h2>Stock review</h2><p>{pin ? 'Using prices and news known at this saved scan.' :
        'Reanalyze uses prices and news known at the latest saved scan.'} No AI or new Kite requests.</p></div>
      <div><StockSearch stocks={data?.data ?? []} disabled={!data?.data.length}
        onSelect={value => { window.location.hash = reviewLink(value); }} />
        {data && <small>{data.data.length} eligible stocks · {pin ? 'Pinned scan' : 'On demand'}</small>}</div>
    </div>
    {error && <p role="alert">{error}</p>}
    {busy && <p>Reading the saved stock list…</p>}
    {!busy && !data?.data.length && <div className={c.box}>
      <p>{pin ? 'No saved stock list for this capture.' : 'No verified stock list from today’s scanner.'}{' '}
        {pin ? <a href="/desk#review">Return to live</a> : <a href="#charts">Check the scanner</a>}</p>
      {!pin && data?.previousCapture && <p><a href={pinnedLink(data.previousCapture, symbol)}>
        Replay the last saved scan · {sessionTime(data.previousCapture)}</a></p>}
      <button className={c.retry} onClick={refresh}>Check again</button>
    </div>}
    {symbol && !!data?.data.length ? <SelectedReview key={symbol} symbol={symbol} pin={pin}/> : !!data?.data.length &&
      <div className={c.empty}>
        <h3>Which stock caught your eye?</h3>
        <p>Type a company name or ticker above. You can investigate a move even if the stock missed both shortlists.</p>
        <div>{['UNIONBANK', 'INFY', 'RELIANCE'].filter(id => data.data.some(item => item.symbol === id)).map(id =>
          <a key={id} href={reviewLink(id)}>{id} ↗</a>)}</div>
        <small>Examples from this scan. These are search shortcuts.</small>
      </div>}
  </section>;
}
