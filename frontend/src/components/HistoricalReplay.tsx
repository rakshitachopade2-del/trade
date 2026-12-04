import { useCallback, useEffect, useState } from 'react';
import { getArchive, getReveal, getScan, useArchiveRequest } from '../historyData';
import type { Archive, Cohort, Reveal, Scan, Setup } from '../historyData';
import { number, safeSourceUrl, time } from '../format';
import ArchiveChart from './ArchiveChart';
import styles from './HistoricalReplay.module.css';
import { FrozenStudy } from './Freshness';

const displayDay = (s: string) => new Intl.DateTimeFormat('en-IN', {
  timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: 'numeric',
}).format(new Date(s.slice(0, 10) + 'T12:00:00+05:30'));
const price = (v: number) => '₹' + number(v);

function Pending({ error, retry, label }: { error: string; retry: () => void; label: string }) {
  if (error) return <div className={styles.pending} role="alert"><p>{error}</p><button onClick={retry}>Retry</button></div>;
  return <p className={styles.pending} role="status">{label}…</p>;
}

function Outcome({ data }: { data: Reveal }) {
  const methods = data.summary.by_method;
  const label = data.level_visited === null ? 'Insufficient candles to score' : data.level_visited ? 'Price revisited the level' : 'No revisit in the scoring window';
  return <div className={styles.outcome}>
    <strong>{label}</strong>
    <p>The test skips the first five minutes, then checks whether the level traded between {time(data.window_start)} and {time(data.window_end)} IST.</p>
    <details className={styles.study}><summary>Compare ranking methods for the full period</summary>
      <p>{data.summary.scans_with_candidates} of {data.summary.scan_count} scans produced a shortlist. The following counts track whether the first stock revisited its level.</p>
      <dl><div><dt>Levels, Bollinger Bands and RSI</dt><dd>{methods.indicators.visited} / {methods.indicators.reviewed}</dd></div>
        <div><dt>Distance to level alone</dt><dd>{methods.distance_only.visited} / {methods.distance_only.reviewed}</dd></div></dl>
      {(methods.indicators.unknown > 0 || methods.distance_only.unknown > 0) && <p>Unscored outcomes: {methods.indicators.unknown} with indicators, {methods.distance_only.unknown} by distance alone.</p>}
    </details>
  </div>;
}

function Revealed({ scan, setup }: { scan: Scan; setup: Setup }) {
  const load = useCallback((signal: AbortSignal) => getReveal(scan.cohort, scan.as_of, setup.symbol, signal), [scan.cohort, scan.as_of, setup.symbol]);
  const state = useArchiveRequest('Historical chart outcome', load);
  return <>
    <ArchiveChart setup={setup} bars={scan.charts[setup.symbol]} future={state.result?.future_bars}/>
    {state.result ? <Outcome data={state.result}/> : <Pending {...state} label="Loading subsequent candles"/>}
  </>;
}

function StockChart({ scan, setup }: { scan: Scan; setup: Setup }) {
  const [showOutcome, setShowOutcome] = useState(false);
  return <section className={styles.panel} aria-label={setup.symbol + ' chart'}>
    <div className={styles.cardHeading}>
      <div><div className={styles.eyebrow}>NSE cash equity</div><h2 className={styles.symbol}>{setup.symbol}</h2></div>
      <div className={styles.last}><span>Close at cutoff</span><strong>{price(setup.close)}</strong></div>
    </div>
    {showOutcome ? <Revealed scan={scan} setup={setup}/> : <ArchiveChart setup={setup} bars={scan.charts[setup.symbol]}/>}
    <div className={styles.revealRow}>
      <span>{showOutcome ? 'Outcome review' : 'Blind replay'}<small>Cutoff {time(scan.bar_end)} IST</small></span>
      <button className={styles.action} onClick={() => setShowOutcome(!showOutcome)}>{showOutcome ? 'Hide outcome' : 'Reveal next 30 minutes'}</button>
    </div>
    <div className={styles.evidence}>
      <h3>Why this chart qualified</h3>
      <p>The latest close moved closer to the {setup.direction} level from {displayDay(setup.previous_session)}. The gap was {number(setup.distance_fraction * 100, 1)}% of that session’s high–low range.</p>
      <dl className={styles.values}>
        <div><dt>Watched {setup.direction}</dt><dd>{price(setup.level)}<small>Previous session {setup.direction === 'support' ? 'low' : 'high'}</small></dd></div>
        <div><dt>{setup.direction === 'support' ? 'Lower' : 'Upper'} Bollinger Band</dt><dd>{price(setup.direction === 'support' ? setup.lower_band : setup.upper_band)}<small>{setup.bb_confirmed ? 'Close reached the band' : setup.direction === 'support' ? 'Close above the lower band' : 'Close below the upper band'}</small></dd></div>
        <div><dt>14-period RSI</dt><dd>{number(setup.rsi, 1)}<small>{setup.rsi_confirmed ? 'Threshold met' : 'Outside confirmation zone'}</small></dd></div>
      </dl>
    </div>
  </section>;
}

const coverageLabels: Record<string, string> = {
  qualified: 'Qualified', outside_rule: 'Outside the setup', unverified_price_basis: 'Price basis unverified',
  known_ex_date: 'Corporate action ex-date', ineligible: 'Ineligible', incomplete: 'Missing candles',
};

function Research({ scan }: { scan: Scan }) {
  const [symbol, setSymbol] = useState(scan.ranked[0]?.symbol);
  const setup = scan.ranked.find((s) => s.symbol === symbol);
  return <div className={styles.grid}>
    {setup ? <StockChart key={symbol} scan={scan} setup={setup}/> : <section className={styles.empty}><h2>No stocks qualified</h2><p>None of the stocks met this setup at {time(scan.as_of)} IST. Select another scan to continue.</p></section>}
    <aside className={styles.panel} aria-label="Shortlist and coverage">
      <div className={styles.listHeading}><h2>Ranked shortlist</h2><span>{scan.ranked.length} / {Object.keys(scan.coverage).length} stocks</span></div>
      <ol className={styles.list}>{scan.ranked.map((item, i) => <li key={item.symbol}>
        <button onClick={() => setSymbol(item.symbol)} aria-pressed={symbol === item.symbol}>
          <span className={styles.rank}>{i + 1}</span><span className={styles.stockName}><strong>{item.symbol}</strong><small>Approaching {item.direction}</small></span>
          <span className={styles.gap}>{number(item.distance_fraction * 100, 1)}%<small>range gap</small></span>
        </button></li>)}</ol>
      <div className={styles.listNote}>
        <h3>Ranking rule</h3><p>Group stocks by proximity to the previous high or low. Within each group, prefer an outer-band touch, then RSI confirmation, then the smaller gap.</p>
        {scan.distance_order.length > 0 && <p>Closest by distance alone <strong>{scan.distance_order[0]}</strong></p>}
      </div>
      <details className={styles.coverage}><summary>Coverage by stock</summary>
        <dl>{Object.entries(scan.coverage).map(([name, v]) => <div key={name}><dt>{name}</dt><dd>{coverageLabels[v] ?? v.replaceAll('_', ' ')}</dd></div>)}</dl>
      </details>
      {setup && safeSourceUrl(setup.eligibility_source) && <a className={styles.sourceLink} href={safeSourceUrl(setup.eligibility_source)!} target="_blank" rel="noreferrer">NSE options eligibility record ↗</a>}
    </aside>
  </div>;
}

function ScanAt({ cohort, asOf }: { cohort: Cohort; asOf: string }) {
  const load = useCallback((signal: AbortSignal) => getScan(cohort, asOf, signal), [cohort, asOf]);
  const state = useArchiveRequest('Historical scan', load);
  return state.result ? <Research scan={state.result}/> : <Pending {...state} label="Loading scan"/>;
}

function Session({ archive }: { archive: Archive }) {
  const times = archive.as_of_times;
  const [asOf, setAsOf] = useState(times[0]);
  const selectedDay = asOf.slice(0, 10);
  const dates = [...new Set(times.map((t) => t.slice(0, 10)))];
  const index = times.indexOf(asOf);
  const source = archive.sources[0] ?? '';
  const pinned = /^([\w-]+\/[\w.-]+)@([a-f0-9]{40})$/.exec(source);
  return <>
    <section className={styles.toolbar} aria-label="Historical replay controls">
      <div className={styles.fields}>
        <label>Session<select value={selectedDay} onChange={(e) => setAsOf(times.find((t) => t.startsWith(e.target.value))!)}>
          {dates.map((date) => <option key={date} value={date}>{displayDay(date)}</option>)}</select></label>
        <label>Scan time<select value={asOf} onChange={(e) => setAsOf(e.target.value)}>{times.filter((t) => t.startsWith(selectedDay)).map((t) => <option key={t} value={t}>{time(t)} IST</option>)}</select></label>
      </div>
      <div className={styles.steps}><button disabled={!index} onClick={() => setAsOf(times[index - 1])} aria-label="Previous scan">←</button>
        <span>Scan {index + 1} / {times.length}</span><button disabled={index === times.length - 1} onClick={() => setAsOf(times[index + 1])} aria-label="Next scan">→</button></div>
    </section>
    <ScanAt key={asOf} cohort={archive.cohort} asOf={asOf}/>
    <footer className={styles.footer}>
      <div><h3>Data and timing</h3><p>Archived NSE equity prices were aggregated into five-minute candles. Historical receipt times are unknown. This replay assumes each completed candle was available one minute later.</p></div>
      <div className={styles.sources}>
        {pinned ? <a href={`https://huggingface.co/datasets/${pinned[1]}/tree/${pinned[2]}`} target="_blank" rel="noreferrer">Minute archive ↗</a> : <span>{source}</span>}
        {safeSourceUrl(archive.price_basis_check.source) && <a href={safeSourceUrl(archive.price_basis_check.source)!} target="_blank" rel="noreferrer">NSE price reference ↗</a>}
        <span>{archive.rule_version}</span></div>
    </footer>
  </>;
}

function Period({ cohort }: { cohort: Cohort }) {
  const load = useCallback((signal: AbortSignal) => getArchive(cohort, signal), [cohort]);
  const state = useArchiveRequest('Historical archive', load);
  return state.result ? <Session archive={state.result}/> : <Pending {...state} label="Opening the local archive"/>;
}

export default function HistoricalReplay() {
  const [cohort, setCohort] = useState<Cohort>('november');
  useEffect(() => { document.title = 'Historical replay · Trade Research Desk'; }, []);
  return <div className={styles.page}>
    <a className={styles.skip} href="#history-main">Skip to historical replay</a>
    <header className={styles.top}><div className={styles.inner}>
      <a href="/desk" className={styles.brand}><img alt="" src="/trade-research-icon.png"/>Trade Research Desk</a>
      <nav aria-label="Workspace views"><a href="/desk">Research desk</a><a href="/">Synthetic demo</a><a href="/history" aria-current="page">Historical replay</a></nav>
    </div></header>
    <main className={styles.main} id="history-main">
      <div className={styles.heading}><div><p className={styles.eyebrow}>NSE stock charts · Archive</p><h1>Historical replay</h1><p>Review the shortlist before revealing the next 30 minutes. These archived stock prices replay locally without a Kite API request.</p></div>
        <label className={styles.period}>Study period<select value={cohort} onChange={(e) => setCohort(e.target.value as Cohort)}>
          <option value="november">3–21 November 2025</option><option value="october">13–24 October 2025</option></select></label>
      </div>
      <FrozenStudy />
      <Period key={cohort} cohort={cohort}/>
    </main>
  </div>;
}
