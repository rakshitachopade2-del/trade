import { useState } from 'react';
import { dateLabel, number, safeSourceUrl, signed, time } from '../format';
import { useArchiveRequest } from '../historyData';
import desk from './ResearchDesk.module.css';
import styles from './EarningsHistory.module.css';

type Change = { stock_pct: number | null; benchmark_pct: number | null; excess_pp: number | null };
type Day = Change & { day: number; date: string | null; from_open_pct: number | null };
type Fact = { metric: string; scope: string; unit: string; value: number; prior_year_value: number | null;
  source_page?: number | string; source_url?: string; comparison_caution?: string | null };
type Quarter = {
  symbol: string; period_end: string; released_at: string | null; source_url?: string; fundamentals?: Fact[];
  status: 'complete' | 'partial' | 'unscored'; reason: string | null;
  baseline_date: string | null; session_one: string | null; opening_gap: Change | null;
  days: Day[]; first_passage: { status: 'crossed' | 'not_reached' | 'censored'; day: number | null };
};
type Horizon = { n: number; positive: number; flat: number; negative: number; median_abs_stock_pct: number | null;
  median_excess_pp: number | null };
type Company = { events: number; horizons: Record<string, Horizon>;
  first_passage: { crossed: number; not_reached: number; censored: number; median_day_among_crossers: number | null } };
type ProfitGroup = { quarters: number; measured: number; up: number; down: number; flat: number; median_stock_pct: number | null };
type Report = { as_of: string; rule_version: string; benchmark: string; by_symbol: Record<string, Company>;
  by_profit_change?: Record<string, Partial<Record<'higher' | 'lower' | 'flat' | 'unknown' | 'not_comparable', ProfitGroup>>>;
  first_passage_abs_excess_pp: number; events: Quarter[] };
type ResponseBody = { status: 'ready'; report: Report } | { status: 'not_run'; report: null };

async function getHistory(signal: AbortSignal): Promise<ResponseBody> {
  const response = await fetch('/api/research/earnings-reactions', { signal, headers: { Accept: 'application/json' } });
  if (!response.ok) throw new Error(`Unable to read the local earnings study (HTTP ${response.status}).`);
  const value: ResponseBody = await response.json();
  if (value?.status === 'not_run' && value.report === null) return value;
  if (value?.status === 'ready' && Array.isArray(value.report?.events) &&
    value.report.by_symbol && Object.values(value.report.by_symbol).every(s => s.horizons?.['1'] && s.first_passage) &&
    value.report.events.every(e => e && Array.isArray(e.days) && e.first_passage && e.symbol in value.report.by_symbol)) {
    return value;
  }
  throw new Error('The local earnings study is incomplete.');
}

const reasons: Record<string, string> = {
  missing_release_time: 'A public release time could not be verified.',
  in_session_release: 'The results came out during trading. Daily prices cannot isolate the move after publication.',
  dated_eligibility_not_verified: 'Listed stock options could not be verified for this release.',
  unsupported_baseline_session: 'The preceding session had special or unverified trading hours.',
  unsupported_release_session: 'The release date had special or unverified trading hours.',
  unsupported_session: 'A session with special or unverified hours interrupts this comparison.',
  insufficient_calendar: 'Trading-calendar coverage ends before this comparison can be completed.',
  corporate_action_in_window: 'A corporate action interrupts the price comparison from its ex-date onward.',
  session_unavailable_as_of: 'The session had yet to open at the study cutoff.',
  filing_unavailable_as_of: 'The filing was unavailable at the study cutoff.',
};
function reasonText(reason: string) {
  const price = /^(stock|benchmark)_(open|close)_(missing_price|price_unavailable_as_of)$/.exec(reason);
  if (price) return `The ${price[1]} ${price[2]} ${price[3] === 'missing_price' ? 'is missing.' : 'was unavailable at the study cutoff.'}`;
  return reasons[reason] ?? reason.replaceAll('_', ' ');
}

function Comparison({ report }: { report: Report }) {
  return <section aria-label="Company comparison">
    <h3>First session after results</h3>
    <p>Each company’s first eligible close is measured against the close before the release. The excess is the stock’s return minus the {report.benchmark} return.</p>
    <div className={styles.companies}>
      {Object.entries(report.by_symbol).map(([symbol, s]) => {
        const d = s.horizons['1'];
        return <article key={symbol} aria-label={symbol + ' summary'}>
          <h4>{symbol}</h4>
          <dl className={styles.stats}>
            <div><dt>Quarters scored</dt><dd>{d.n} / {s.events}</dd></div>
            <div><dt>Up / flat / down</dt><dd>{d.positive} / {d.flat} / {d.negative}</dd></div>
            <div><dt>Median absolute stock move</dt><dd>{d.median_abs_stock_pct === null ? 'Unknown' : number(d.median_abs_stock_pct) + '%'}</dd></div>
            <div><dt>Median excess return</dt><dd>{signed(d.median_excess_pp, ' pp')}</dd></div>
          </dl>
        </article>;
      })}
    </div>
  </section>;
}

function QuarterDetail({ quarter: q, benchmark, threshold }: { quarter: Quarter; benchmark: string; threshold: string }) {
  const filing = safeSourceUrl(q.source_url ?? null);
  const passage = q.first_passage;
  const horizons = q.days.filter(d => [1, 2, 5, 10].includes(d.day));
  return <section aria-label="Quarter detail">
    <div className={styles.filing}>
      <p>{q.released_at ? 'Released ' + time(q.released_at, true) + ' IST' : 'Release time unknown'}</p>
      {filing && <a href={filing} target="_blank" rel="noreferrer">Open exchange filing ↗</a>}
    </div>
    {q.reason && <p className={styles.note}>{reasonText(q.reason)}</p>}
    {(q.opening_gap || horizons.length > 0) && <>
      <div className={styles.scroll} role="region" aria-label="Price changes by trading session" tabIndex={0}>
        <table>
          <caption>{q.baseline_date ? 'Changes from the ' + dateLabel(q.baseline_date) + ' close' : 'Price changes'}</caption>
          <thead><tr><th scope="col">Observation</th><th scope="col">Stock</th><th scope="col">{benchmark}</th><th scope="col">Excess</th><th scope="col">Stock from first open</th></tr></thead>
          <tbody>
            <tr><th scope="row">Opening gap</th><td>{signed(q.opening_gap?.stock_pct ?? null)}</td><td>{signed(q.opening_gap?.benchmark_pct ?? null)}</td><td>{signed(q.opening_gap?.excess_pp ?? null, ' pp')}</td><td>—</td></tr>
            {horizons.map(d => <tr key={d.day}>
              <th scope="row">Day {d.day}{d.date && <small>{dateLabel(d.date)}</small>}</th>
              <td>{signed(d.stock_pct)}</td><td>{signed(d.benchmark_pct)}</td><td>{signed(d.excess_pp, ' pp')}</td><td>{signed(d.from_open_pct)}</td>
            </tr>)}
          </tbody>
        </table>
      </div>
      <p>{passage.status === 'crossed' ? `The absolute excess return first reached ${threshold} pp at the close of day ${passage.day}.` :
        passage.status === 'not_reached' ? `The absolute excess return stayed below ${threshold} pp at all ten closes.` :
          'The available closes do not establish a first crossing within ten sessions.'}</p>
    </>}
    <h4>Reported financials</h4>
    {q.fundamentals?.length ? q.fundamentals.map(f => {
      const source = safeSourceUrl(f.source_url ?? null);
      const page = Number(f.source_page);
      const href = source && Number.isInteger(page) && page > 0 ? source.split('#')[0] + '#page=' + page : source;
      return <div className={styles.fact} key={[f.metric, f.scope, f.unit].join('|')}>
        <strong>{f.metric}</strong>
        <span>{f.scope} · {f.unit}</span>
        <span>This quarter <b>{number(f.value)}</b> · Year-ago quarter <b>{number(f.prior_year_value)}</b></span>
        {f.comparison_caution && <p className={styles.note}>{f.comparison_caution}</p>}
        {href && <a href={href} target="_blank" rel="noreferrer">{f.source_page ? `Source page ${f.source_page}` : 'Financial statement'} ↗</a>}
      </div>;
    }) : <p>No verified financial figures are saved for this quarter.</p>}
  </section>;
}

function Study({ report }: { report: Report }) {
  const symbols = Object.keys(report.by_symbol).sort();
  const [choice, setChoice] = useState('');
  const [period, setPeriod] = useState('');
  const company = symbols.includes(choice) ? choice : symbols[0];
  const events = report.events.filter(e => e.symbol === company).sort((a, b) => b.period_end.localeCompare(a.period_end));
  const quarter = events.find(e => e.period_end === period) ?? events[0];
  if (!company || !quarter) return <p>No filing observations are available in this study.</p>;
  const passage = report.by_symbol[company].first_passage;
  const excluded = report.by_profit_change?.[company]?.not_comparable?.quarters ?? 0;
  const threshold = String(report.first_passage_abs_excess_pp);
  return <div className={styles.history}>
    <Comparison report={report} />
    <div className={styles.selectors}>
      <label>Company<select aria-label="Company" value={company} onChange={e => { setChoice(e.target.value); setPeriod(''); }}>
        {symbols.map(s => <option key={s}>{s}</option>)}
      </select></label>
      <label>Quarter ended<select aria-label="Quarter ended" value={quarter.period_end} onChange={e => setPeriod(e.target.value)}>
        {events.map(e => <option key={e.period_end} value={e.period_end}>{dateLabel(e.period_end)}</option>)}
      </select></label>
    </div>
    <h3>How quickly {company} moved</h3>
    <p>{passage.crossed} {passage.crossed === 1 ? 'quarter reached' : 'quarters reached'} an absolute excess return of {threshold} pp within ten closes.
      {' '}{passage.not_reached} finished below the threshold throughout. Timing was unknown in {passage.censored}.
      {passage.median_day_among_crossers !== null && ` Among the ${passage.crossed} that crossed, the median first crossing was day ${passage.median_day_among_crossers}.`}</p>
    {(['higher', 'lower'] as const).map(change => {
      const group = report.by_profit_change?.[company]?.[change];
      if (!group?.quarters) return null;
      return <p key={change}>Quarterly profit attributable to owners was {change} than a year earlier in {group.quarters} {group.quarters === 1 ? 'filing' : 'filings'}.
        {' '}Of {group.measured} first-session returns measured, {group.up} rose, {group.flat} were flat and {group.down} fell.</p>;
    })}
    {excluded > 0 && <p>{company} flagged comparability in {excluded} {excluded === 1 ? 'filing' : 'filings'}. Those quarters are excluded from the profit comparison.</p>}
    {report.by_profit_change?.[company] && <p>Changes in business scope, including mergers, can affect year-on-year comparisons. Analyst expectations are unknown in this study.</p>}
    <QuarterDetail quarter={quarter} benchmark={report.benchmark} threshold={threshold}/>
    <p className={styles.foot}>Underlying stock prices · Other news can affect these moves. Option returns require contract quotes and costs.</p>
    <small className={styles.version}>Study cutoff {time(report.as_of, true)} IST · {report.rule_version}</small>
  </div>;
}

function HistoryRequest() {
  const request = useArchiveRequest('Historical earnings study', getHistory);
  if (request.error) return <div role="alert"><p>{request.error}</p><button className={desk.refresh} onClick={request.retry}>Retry</button></div>;
  if (!request.result) return <p role="status">Reading the saved earnings study…</p>;
  if (!request.result.report) return <p>No historical earnings study has been saved on this computer.</p>;
  return <Study report={request.result.report}/>;
}

export default function EarningsHistory() {
  const [requested, setRequested] = useState(false);
  return <details className={desk.details} onToggle={e => { if (e.currentTarget.open) setRequested(true); }}>
    <summary>Historical reactions to quarterly results</summary>
    {requested && <HistoryRequest/>}
  </details>;
}
