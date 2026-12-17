import { useSessionOnly } from '../analysis';
import { useCallback, useState } from 'react';
import { dateLabel, number, signed, time } from '../format';
import { readFreshness, type Freshness as Block } from '../freshness';
import AnalysisPanel from './AnalysisPanel';
import { useLocalRequest } from '../useLocalRequest';
import { getStrategyTests } from '../strategyTests';
import StrategyComparison from './StrategyComparison';
import EarningsContext from './EarningsContext';
import desk from './ResearchDesk.module.css';
import research from './StrategyResearch.module.css';
import styles from './PaperTests.module.css';

const methods = {
  momentum: 'Follow the relative move',
  fade: 'Fade the relative move',
  news_fade: 'Fade with routine or no matching news',
  level: 'Bounce at the level',
  opposite_level: 'Opposite level direction',
};
type Method = keyof typeof methods;
interface Metric {
  method: Method;
  news_kind: string | null;
  news_coverage: string | null;
  scored: number;
  active: number;
  positive: number;
  net_positive: number;
  mean_gross_pct: number | null;
  mean_net_5bp_pct: number | null;
  mean_net_10bp_pct: number | null;
}
interface Cohort {
  first_session: string | null;
  last_session: string | null;
  sessions: number;
  signals: number;
  scored: number;
  pending: number;
  missing: number;
  ineligible: number;
  methods: Metric[];
  by_news: Metric[];
}
interface Report {
  protocol_version: string;
  started_at: string | null;
  as_of: string | null;
  cohorts: { prospective: Cohort; retrospective: Cohort };
  freshness: Block | null;
}

const isObject = (v: unknown): v is Record<string, unknown> => typeof v === 'object' && v !== null;
const count = (v: unknown): v is number => typeof v === 'number' && Number.isInteger(v) && v >= 0;
const timestamp = (v: unknown) => v === null ||
  (typeof v === 'string' && /(?:Z|[+-]\d\d:\d\d)$/.test(v) && Number.isFinite(Date.parse(v)));
const day = (v: unknown) => v === null ||
  (typeof v === 'string' && /^\d{4}-\d\d-\d\d$/.test(v) && Number.isFinite(Date.parse(v)));
const optionalText = (v: unknown) => v === null || typeof v === 'string';

function validMetric(v: unknown): v is Metric {
  if (!isObject(v) || typeof v.method !== 'string' || !Object.hasOwn(methods, v.method) ||
      !count(v.scored) || !count(v.active) || !count(v.positive) || !count(v.net_positive) ||
      v.net_positive > v.positive || v.positive > v.active || v.active > v.scored ||
      !optionalText(v.news_kind) || !optionalText(v.news_coverage)) return false;
  return [v.mean_gross_pct, v.mean_net_5bp_pct, v.mean_net_10bp_pct].every((value) =>
    v.scored === 0 ? value === null : typeof value === 'number' && Number.isFinite(value));
}

function validCohort(v: unknown): v is Cohort {
  return isObject(v) && day(v.first_session) && day(v.last_session) &&
    [v.sessions, v.signals, v.scored, v.pending, v.missing, v.ineligible].every(count) &&
    Array.isArray(v.methods) && v.methods.every(validMetric) && Array.isArray(v.by_news) && v.by_news.every(validMetric);
}

async function getReport(signal: AbortSignal): Promise<Report> {
  const response = await fetch('/api/research/paper-tests', { signal });
  if (!response.ok) throw new Error(`The local paper test report could not be loaded (HTTP ${response.status}).`);
  const v: unknown = await response.json();
  if (!isObject(v) || typeof v.protocol_version !== 'string' || !timestamp(v.started_at) || !timestamp(v.as_of) ||
      !isObject(v.cohorts) || !validCohort(v.cohorts.prospective) || !validCohort(v.cohorts.retrospective))
    throw new Error('The local paper test report contains incomplete measurements.');
  return { protocol_version: v.protocol_version, started_at: v.started_at as string | null,
    as_of: v.as_of as string | null, cohorts: { prospective: v.cohorts.prospective, retrospective: v.cohorts.retrospective },
    freshness: readFreshness(v.freshness) };
}

const newsLabels: Record<string, string> = {
  specific: 'Specific company event',
  routine: 'Routine or general news',
  uncertain: 'Uncertain evidence',
  no_match: 'No matching news',
  unchecked: 'News check unavailable',
};

function observedFraction(n: number, total: number) {
  return total ? `${n}/${total} (${number(100 * n / total, 1)}%)` : '—';
}

function Results({ rows, news = false }: { rows: Metric[]; news?: boolean }) {
  return (
    <table className={styles.table}>
      <caption>{news ? 'Outcomes by news known at the signal' : 'Simulated stock returns per scored opportunity, including flat positions'}</caption>
      <thead><tr>
        <th scope="col">{news ? 'News and source coverage' : 'Stock direction'}</th>
        <th scope="col">Active / scored</th><th scope="col">Direction correct among active</th>
        <th scope="col">Positive after 5 bp among active</th>
        <th scope="col">Gross</th><th scope="col">After 5 bp</th><th scope="col">After 10 bp</th>
      </tr></thead>
      <tbody>{rows.map((row) => (
        <tr key={[row.method, row.news_kind, row.news_coverage].join('/')}>
          <th scope="row">{news ? <>
            {newsLabels[row.news_kind ?? ''] || row.news_kind || 'Unknown news'}
            <small>{row.news_coverage ?? 'Unknown'} coverage</small>
          </> : methods[row.method]}</th>
          <td data-label="Active / scored">{row.active} / {row.scored}</td>
          <td data-label="Correct among active">{observedFraction(row.positive, row.active)}</td>
          <td data-label="Positive after 5 bp">{observedFraction(row.net_positive, row.active)}</td>
          <td data-label="Gross">{signed(row.mean_gross_pct, '%', 3)}</td>
          <td data-label="After 5 bp">{signed(row.mean_net_5bp_pct, '%', 3)}</td>
          <td data-label="After 10 bp">{signed(row.mean_net_10bp_pct, '%', 3)}</td>
        </tr>
      ))}</tbody>
    </table>
  );
}

function NewsBreakdown({ rows }: { rows: Metric[] }) {
  const choices = Object.keys(methods).filter((key) => rows.some((row) => row.method === key)) as Method[];
  const [selected, setSelected] = useState<Method>('momentum');
  const method = choices.includes(selected) ? selected : choices[0];
  return (
    <details className={styles.news}>
      <summary>Compare outcomes by news at the signal</summary>
      <label>Direction to compare
        <select value={method} onChange={(e) => setSelected(e.target.value as Method)}>
          {choices.map((key) => <option key={key} value={key}>{methods[key]}</option>)}
        </select>
      </label>
      <Results rows={rows.filter((row) => row.method === method)} news />
      <p>These groups use the news and source coverage recorded for the price observation. A difference between groups can also reflect the stocks and sessions in each sample.</p>
    </details>
  );
}

function Sample({ data, prospective }: { data: Cohort; prospective: boolean }) {
  const name = prospective ? 'Forward paper test' : 'Retrospective replay';
  const start = data.first_session && dateLabel(data.first_session);
  const end = data.last_session && data.first_session !== data.last_session && dateLabel(data.last_session);
  return (
    <section className={research.card} aria-label={name}>
      <h3>{name}</h3>
      <p>{prospective ? 'Signals registered before their modeled entry.' : 'Signals reconstructed from saved scans using only the inputs available at that time.'}</p>
      {start && <p>{start}{end && ' – ' + end} · {data.sessions} trading {data.sessions === 1 ? 'session' : 'sessions'}</p>}
      <div className={styles.counts}>
        <span><strong>{data.signals}</strong> signals</span><span><strong>{data.scored}</strong> scored</span>
        <span><strong>{data.pending}</strong> pending</span><span><strong>{data.missing}</strong> missing data</span>
        {data.ineligible > 0 && <span><strong>{data.ineligible}</strong> ineligible</span>}
      </div>
      {data.scored > 0 ? <Results rows={data.methods} /> :
        <p>{data.signals ? 'No complete 30-minute outcomes to compare yet.' : 'No signals have been recorded in this sample yet.'}</p>}
      {data.scored > 0 && data.sessions === 1 &&
        <p>All scored observations come from one trading session. Consistency across sessions remains unmeasured.</p>}
      {data.by_news.length > 0 && <NewsBreakdown rows={data.by_news} />}
    </section>
  );
}

export default function PaperTests() {
  const sessionOnly = useSessionOnly();
  const { data: result, error, busy, refresh: retry } = useLocalRequest('Paper tests', getReport, true);
  const { data: comparison, error: issue, busy: checking, refresh: reload } =
    useLocalRequest('Strategy comparison', getStrategyTests, true);
  const reloadBoth = useCallback(() => { retry(); reload(); }, [retry, reload]);
  return (
    <section className={styles.panel} aria-label="Paper tests">
      <header className={styles.header}>
        <div><h3>Paper tests</h3><p>Simulated 30-minute trades in the underlying stocks. A flat position returns 0%.</p></div>
        {error && <button className={desk.refresh} onClick={retry} disabled={busy}>Retry connection</button>}
      </header>
      {error && <p role="alert" className={desk.error}>{error}</p>}
      {!result && !error && <p role="status">Loading the local paper test report…</p>}
      {sessionOnly ? <p role="status">Paper tests are paused for this session. Only earlier saved results appear below.</p> :
        <AnalysisPanel job="paper" label="Paper tests" block={result?.freshness} reload={reloadBoth}
          note="Rechecks both the time-of-day comparison and the original Nifty and level tests against saved prices." />}
      <EarningsContext />
      {issue && <div role="alert" className={styles.header}>
        <p className={desk.error}>{issue}</p>
        <button className={desk.refresh} onClick={reload} disabled={checking}>Retry strategy comparison</button>
      </div>}
      {!comparison && !issue && <p role="status">Loading the strategy comparison…</p>}
      {comparison && <StrategyComparison report={comparison} />}
      {result && <>
        <h3>Nifty and level tests</h3>
        <p className={styles.stamp}>{result.as_of ? 'Updated ' + time(result.as_of, true) + ' IST' : 'Awaiting the first saved report'}
          {result.started_at && ' · Protocol started ' + time(result.started_at, true) + ' IST'} · {result.protocol_version}</p>
        <details className={styles.rules}>
          <summary>Entry timing, news rules and trading costs</summary>
          <p>The first qualifying signal per stock, strategy family and session enters the test. For moves relative to Nifty, compare following the move with fading it. At support or resistance, compare a bounce with the opposite direction. Paired methods use the same stock, entry and exit.</p>
          <p>The news-based fade opens a position only with routine news or no matching news and partial or complete source coverage at the signal. Other opportunities stay flat at zero return and zero cost. Average returns include every scored opportunity in that method.</p>
          <p>Allow one minute to review the signal. Model entry at the first eligible five-minute bar open, then exit at the close 30 minutes later. Round-trip cost scenarios subtract 0.05% (5 bp) or 0.10% (10 bp). Option contract prices and fills are outside this study.</p>
        </details>
        <Sample data={result.cohorts.prospective} prospective />
        <Sample data={result.cohorts.retrospective} prospective={false} />
      </>}
    </section>
  );
}
