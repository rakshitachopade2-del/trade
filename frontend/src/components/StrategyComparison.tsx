import { useState } from 'react';
import { dateLabel, number, signed, time } from '../format';
import { reviewLink } from '../stockReviewData';
import { filters, windows, type LevelFilter, type Period, type StrategyTests } from '../strategyTests';
import { age, useNow } from './Freshness';
import research from './StrategyResearch.module.css';
import s from './StrategyComparison.module.css';

const samples = { prospective: 'Forward', retrospective: 'Replay', archive: 'Historical sample' };
type Sample = keyof typeof samples;
const percent = (value: number | null) => value === null ? '—' : signed(value, '%', 3);

function defaultSample(report: StrategyTests): Sample {
  if (report.cohorts.prospective.some(b => b.methods.some(m => m.scored))) return 'prospective';
  if (report.archive) return 'archive';
  return report.cohorts.retrospective.some(b => b.methods.some(m => m.scored)) ? 'retrospective' : 'prospective';
}

function CostSummary({ methods }: { methods: StrategyTests['cohorts']['prospective'][number]['methods'] }) {
  const scored = methods.filter(m => m.scored > 0);
  if (!scored.length) return null;
  const above = (key: 'mean_gross_pct' | 'mean_net_5bp_pct' | 'mean_net_10bp_pct') =>
    scored.filter(m => (m[key] ?? 0) > 0).length;
  const opposite = scored.filter(m => (m.opposite_net_5bp_pct ?? 0) > 0);
  return (
    <p className={s.takeaway}>
      <strong>{above('mean_net_5bp_pct')} of {scored.length} {scored.length === 1 ? 'method' : 'methods'} averaged above zero after 0.05% costs.</strong>
      {' '}{above('mean_gross_pct')} before costs · {above('mean_net_10bp_pct')} after 0.10%.
      {opposite.length > 0 && <><br />Opposite direction on the same signals · {opposite.length} above zero at 0.05% ·
        {' '}{opposite.filter(m => (m.mean_gross_pct ?? 0) < -0.10).length} at 0.10%.</>}
    </p>
  );
}

function perKept(row: LevelFilter, mean: number | null) {
  return percent(row.active && mean !== null ? mean * row.scored / row.active : null);
}

function MatchedLevels({ rows, rule, selectionRule }: { rows?: LevelFilter[]; rule?: string; selectionRule?: string }) {
  if (!rows?.find(r => r.id === 'all')?.scored) return null;
  return (
    <details>
      <summary>Do indicators improve the same level shortlist?</summary>
      <p>Each filter starts with the same support and resistance signals. <strong>Kept picks</strong> shows the average return on signals where the indicators agree with the bounce. A dash means none were kept.</p>
      {selectionRule && <p>Compare the kept picks with <strong>Random</strong> at 5 bp. This is the expected return per pick if we chose the same number of signals at random each day in this window.</p>}
      <table className={s.results} aria-label="Matched level signals">
        <thead><tr>
          <th scope="col">Confirmation</th>
          <th scope="col">Kept / scored</th>
          <th scope="col">Kept picks <br />5 bp</th>
          {selectionRule && <th scope="col">Random <br />5 bp</th>}
          <th scope="col">Kept picks <br />10 bp</th>
          <th scope="col">All signals <br />5 bp</th>
          <th scope="col">All signals <br />10 bp</th>
          <th scope="col">Change vs all <br />5 bp</th>
        </tr></thead>
        <tbody>{rows.map(row => (
          <tr key={row.id}>
            <th scope="row">{filters[row.id]}</th>
            <td data-label="Kept / scored">{row.active} / {row.scored}</td>
            <td data-label="Kept picks at 5 bp" className={s.focus}>{perKept(row, row.mean_net_5bp_pct)}</td>
            {selectionRule && <td data-label="Random at 5 bp">{percent(row.same_day_random_5bp_pct ?? null)}</td>}
            <td data-label="Kept picks at 10 bp">{perKept(row, row.mean_net_10bp_pct)}</td>
            <td data-label="All signals at 5 bp">{percent(row.mean_net_5bp_pct)}</td>
            <td data-label="All signals at 10 bp">{percent(row.mean_net_10bp_pct)}</td>
            <td data-label="Change vs all at 5 bp">{row.id === 'all' ? 'Baseline' : signed(row.delta_5bp_pct, ' pp', 3)}</td>
          </tr>
        ))}</tbody>
      </table>
      <p><strong>All signals</strong> includes every original opportunity. Skipped signals count as zero and incur no costs. Change compares this average with taking every signal in percentage points (pp). Skipping more signals can make a loss look smaller even when the kept picks did worse.</p>
      {(rule || selectionRule) && <small>{[rule, selectionRule].filter(Boolean).join(' · ')}</small>}
    </details>
  );
}

function Latest({ report }: { report: StrategyTests }) {
  const [selection, setSelection] = useState(report.latest[0]?.method ?? report.methods[0].id);
  const method = report.methods.find(m => m.id === selection) ?? report.methods[0];
  const rows = report.latest.filter(row => row.method === method.id).sort((a, b) => a.rank - b.rank);
  const now = useNow();
  return (
    <details className={s.latest} aria-label="Latest paper screen">
      <summary>Latest paper screen · Up to five per method
        <small>{report.last_scan ? 'Published ' + time(report.last_scan, true) + ' IST · ' +
          age(report.last_scan, now) : 'Awaiting the first scan'}</small>
      </summary>
      <label>Method
        <select value={method.id} onChange={e => setSelection(e.target.value)}>
          {report.methods.map(m => <option key={m.id} value={m.id}>
            {m.label} ({report.latest.filter(r => r.method === m.id).length})
          </option>)}
        </select>
      </label>
      <p>{method.description}</p>
      {rows.length ? <>
        <small>Through {time(rows[0].bar_end)} IST · Paper hypotheses only. Select a stock to review the saved chart and news.</small>
        <ol>{rows.map(row => (
          <li key={row.rank}>
            <span>{row.rank}</span>
            <a href={'/desk?capture_at=' + encodeURIComponent(row.scan_as_of) + reviewLink(row.symbol)}>{row.symbol}</a>
            <strong>{row.direction === 'long' ? 'Test a rise' : 'Test a decline'}</strong>
            <span>{row.reason}</span>
          </li>
        ))}</ol>
      </> : report.last_scan && <small>No observations for this method in the latest scan.</small>}
    </details>
  );
}

export default function StrategyComparison({ report }: { report: StrategyTests }) {
  const [selection, setSample] = useState(() => defaultSample(report));
  const sample = selection === 'archive' && !report.archive ? defaultSample(report) : selection;
  const archive = sample === 'archive' ? report.archive : null;
  const periods = sample === 'archive' ? report.archive!.periods : report.cohorts[sample];
  const [period, setPeriod] = useState<Period>(() =>
    periods.find(b => b.methods.some(m => m.scored))?.period ?? 'opening');
  const bucket = periods.find(b => b.period === period)!;
  const completed = bucket.methods.some(m => m.scored);
  return (
    <section className={research.card + ' ' + s.section} aria-label="Strategy comparison">
      <div className={research.bar}>
        <h3>Strategies by time of day</h3>
        <small>{report.as_of ? 'Scanner tests evaluated ' + time(report.as_of, true) + ' IST' : 'Awaiting scanner evaluation'}</small>
      </div>
      <Latest report={report} />
      <div className={research.bar}>
        <div role="group" aria-label="Test sample" className={research.switcher}>
          {(Object.keys(samples) as Sample[]).filter(key => key !== 'archive' || report.archive).map(key => (
            <button key={key} aria-pressed={sample === key} onClick={() => setSample(key)}>{samples[key]}</button>
          ))}
        </div>
        <div role="group" aria-label="Scan window" className={research.switcher}>
          {(Object.keys(windows) as Period[]).map(key => (
            <button key={key} aria-pressed={period === key} onClick={() => setPeriod(key)}>{windows[key].label}</button>
          ))}
        </div>
      </div>
      {report.archive_error && <p role="alert">{report.archive_error}</p>}
      {archive && <p className={s.archive}>
        <strong>Exploratory</strong> · {dateLabel(archive.from)} – {dateLabel(archive.to)} · {archive.sessions} sessions · Up to {archive.max_stocks} stocks
        <br />Previously studied dates · Assumed 1-minute delay for candle availability · No historical sector data
      </p>}
      <p aria-live="polite">
        {archive ? 'Historical sample' : sample === 'prospective' ? 'Recorded before simulated entry' : 'Replayed from full scanner captures'}
        {' · Candle closes ' + windows[period].range.toLowerCase() + ' IST · ' + bucket.sessions}
        {bucket.sessions === 1 ? ' session' : ' sessions'}. Opening RSI and bands can use the prior session’s verified closes.
      </p>
      <CostSummary methods={bucket.methods} />
      {!completed && <div>
        <p>No scored results in this window yet.</p>
        {bucket.methods.filter(r => r.pending + r.missing + r.ineligible).map(row =>
          <p key={row.method}>{report.methods.find(m => m.id === row.method)!.label} · {row.pending} pending · {row.missing} missing · {row.ineligible} ineligible</p>)}
      </div>}
      {completed && <table className={s.results} aria-label={samples[sample] + ' · ' + windows[period].label + ' · Stock returns'}>
        <thead><tr>
          <th scope="col">Method</th>
          <th scope="col">Gross</th>
          <th scope="col">After 5 bp</th>
          <th scope="col">Positive<br />after 5 bp</th>
          <th scope="col">Opposite<br />after 5 bp</th>
          <th scope="col">After 10 bp</th>
          <th scope="col">Daily mean<br />after 5 bp</th>
          <th scope="col">Worst day<br />after 5 bp</th>
        </tr></thead>
        <tbody>{bucket.methods.map(row => (
          <tr key={row.method}>
            <th scope="row">
              {report.methods.find(m => m.id === row.method)!.label}
              <small>{row.scored} scored · {row.sessions} {row.sessions === 1 ? 'session' : 'sessions'}</small>
              {!!(row.pending + row.missing + row.ineligible) &&
                <small>{row.pending} pending · {row.missing} missing · {row.ineligible} ineligible</small>}
            </th>
            <td data-label="Gross">{percent(row.mean_gross_pct)}</td>
            <td data-label="After 5 bp" className={s.focus}>{percent(row.mean_net_5bp_pct)}</td>
            <td data-label="Positive at 5 bp">{row.scored ? number(100 * row.net_positive / row.scored, 1) + '%' : '—'}</td>
            <td data-label="Opposite at 5 bp">{percent(row.opposite_net_5bp_pct)}</td>
            <td data-label="After 10 bp">{percent(row.mean_net_10bp_pct)}</td>
            <td data-label="Daily at 5 bp">{percent(row.daily_net_5bp_pct)}</td>
            <td data-label="Worst day at 5 bp">{percent(row.worst_day_5bp_pct)}</td>
          </tr>
        ))}</tbody>
      </table>}
      <MatchedLevels rows={bucket.level_filters} rule={bucket.filter_rule} selectionRule={bucket.selection_rule} />
      <p>Methods can select different stocks, and overlapping signals share price moves. A few sessions cannot establish a reliable advantage.</p>
      <details>
        <summary>How to compare these results</summary>
        <p>Each method counts a stock’s first top-five appearance per window and day. Candle end determines the window. Entry uses the first five-minute bar opening at least one minute after publication. Exit is 30 minutes later.</p>
        <p>When today has too few bars, RSI and Bollinger Bands can use verified five-minute closes from the prior session to complete the indicator window. Opening range breaks require a close after 09:30. A dash means no scored result.</p>
        <p>Returns average the scored stock signals. Assumed round-trip costs are 0.05% (5 bp) or 0.10% (10 bp). “Positive” shows the share above zero after costs. “Opposite” tests the reverse direction on the exact same signals. Staying flat returns zero.</p>
        <p>Each day’s average counts equally in the daily mean. The worst day is the lowest of those averages. These simulations exclude options pricing and fills.</p>
        {archive ? <small>Historical sample · {archive.version}</small>
          : <small>{report.source} · {report.protocol_version}{report.started_at && ' · Started ' + time(report.started_at, true) + ' IST'}</small>}
      </details>
    </section>
  );
}
