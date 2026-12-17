import { useEffect, useId, useState } from 'react';
import { trackActivity } from '../activity';
import { time } from '../format';
import styles from './EarningsContext.module.css';

const outcomes = {
  extended: ['Extended', 'Moved at least 0.25% farther in the gap direction from the open.'],
  partial_retracement: ['Partly retraced', 'Moved at least 0.25% back toward the previous close without reaching it at the finish.'],
  fully_retraced: ['Fully retraced', 'Finished at or across the previous close. This takes priority over other labels.'],
  little_change: ['Quiet', 'Finished less than 0.25% from the open without fully retracing.'],
};
type Outcome = keyof typeof outcomes;
const keys = Object.keys(outcomes) as Outcome[];
type Direction = 'up' | 'down';
const exclusions: Record<string, string> = {
  short_calendar: 'Insufficient earlier trading sessions',
  corporate_action: 'Corporate action during the comparison window',
  unmeasured_first_session: 'No comparable first session after the filing',
  missing_or_unavailable_close: 'Missing or late closing price',
  irregular_or_missing_session: 'Irregular or missing trading session',
  action_coverage_unknown: 'Corporate action checks incomplete',
};
type Group = Record<Outcome | 'small_gap' | 'total', number> & {
  prior: Direction | 'flat';
  gap: Direction | 'small';
};
interface Report {
  rule: string; gap_rule: string; study: string; study_id: string; source: string;
  study_as_of: string; saved_at: string; cutoff: string;
  prior_close_intervals: number; threshold_pct: number;
  filings: number; paired: number; unknown: Record<string, number>; groups: Group[];
}

const count = (n: number) => Number.isSafeInteger(n) && n >= 0;
const timestamp = (s: string) => typeof s === 'string' && /(?:Z|[+-]\d\d:\d\d)$/.test(s) && Number.isFinite(Date.parse(s));

function valid(r: Report) {
  if (!r || r.rule !== 'earnings-prior-20-sessions-v1' || r.gap_rule !== 'earnings-gap-at-first-close-v1' ||
      r.threshold_pct !== 0.25 || r.prior_close_intervals !== 20 ||
      ![r.study, r.study_id, r.source].every(s => typeof s === 'string' && s.trim()) ||
      ![r.study_as_of, r.saved_at, r.cutoff].every(timestamp) ||
      Date.parse(r.study_as_of) > Date.parse(r.saved_at) || Date.parse(r.saved_at) > Date.parse(r.cutoff) ||
      !count(r.filings) || !count(r.paired) || !Array.isArray(r.groups) ||
      !r.unknown || typeof r.unknown !== 'object' || Array.isArray(r.unknown)) return false;
  const missing = Object.values(r.unknown);
  const seen = new Set<string>();
  for (const row of r.groups) {
    if (!row || !['up', 'down', 'flat'].includes(row.prior) || !['up', 'down', 'small'].includes(row.gap) ||
        ![row.total, row.small_gap, ...keys.map(key => row[key])].every(count) ||
        row.small_gap !== (row.gap === 'small' ? row.total : 0) ||
        keys.reduce((n, key) => n + row[key], row.small_gap) !== row.total) return false;
    const pair = row.prior + '/' + row.gap;
    if (seen.has(pair)) return false;
    seen.add(pair);
  }
  return r.groups.reduce((n, row) => n + row.total, 0) === r.paired &&
    missing.every(count) && missing.reduce((n, value) => n + value, r.paired) === r.filings;
}

async function read(signal: AbortSignal) {
  const response = await fetch('/api/workspace/earnings-context', { signal, cache: 'no-store' });
  if (!response.ok) throw Error('Study unavailable');
  const report: Report = await response.json();
  if (!valid(report)) throw Error('Invalid study counts');
  return report;
}

function Comparison({ report }: { report: Report }) {
  const [gap, setGap] = useState<Direction>('up');
  const selected = report.groups.filter(row => row.gap === gap);
  const columns = ['up', 'down'].map(direction => selected.find(row => row.prior === direction));
  const small = report.groups.reduce((n, row) => n + row.small_gap, 0);
  const flat = report.groups.reduce((n, row) => n + (row.prior === 'flat' && row.gap !== 'small' ? row.total : 0), 0);
  return <div className={styles.content}>
    <p><strong>{report.paired} of {report.filings} filings</strong> had both a prior price history and a measured first session.
      {' '}This study covers HDFC Bank, Infosys and TCS. The gaps describe price changes and cannot establish earnings quality.</p>
    <p>Rising and falling compare the previous close with the close 20 trading sessions earlier.
      {' '}The first eligible open after results had to be at least 0.25% above or below the previous close.</p>
    <div className={styles.switcher} role="group" aria-label="Opening gap">
      {(['up', 'down'] as const).map(side => <button key={side} type="button"
        aria-pressed={gap === side} onClick={() => setGap(side)}>Gap {side}</button>)}
    </div>
    <table>
      <caption aria-live="polite">First session close after a gap {gap} · filing counts</caption>
      <thead><tr><th scope="col">Closing outcome</th>
        {columns.map((row, i) => <th scope="col" key={i}>{i ? 'Falling' : 'Rising'}{' '}
          <small>{row?.total ?? 0} {row?.total === 1 ? 'case' : 'cases'}</small></th>)}
      </tr></thead>
      <tbody>{keys.map(key => <tr key={key}>
        <th scope="row">{outcomes[key][0]} <small>{outcomes[key][1]}</small></th>
        {columns.map((row, i) => <td key={i}>{row?.total ? row[key] : '—'}</td>)}
      </tr>)}</tbody>
    </table>
    <p>Outside the comparison · <strong>{small}</strong> small {small === 1 ? 'gap' : 'gaps'} under 0.25%
      {' '}· <strong>{flat}</strong> flat {flat === 1 ? 'history' : 'histories'} with larger gaps
      {' '}· <strong>{report.filings - report.paired}</strong> unknown</p>
    <div className={styles.source}>
      <span>{report.source} · Study cutoff {time(report.study_as_of, true)} IST</span>
      <details>
        <summary>Missing evidence and study details</summary>
        {Object.entries(report.unknown).map(([reason, n]) =>
          <p key={reason}>{exclusions[reason] ?? reason.replaceAll('_', ' ')} · {n}</p>)}
        <p>Prior closes are treated as available at 23:59:59 IST before the eligible open.
          {' '}Saved {time(report.saved_at, true)} IST · Checked through {time(report.cutoff, true)} IST.</p>
        <p>{report.study} · {report.rule} · {report.gap_rule}</p>
        <p>Study ID · {report.study_id}</p>
      </details>
    </div>
  </div>;
}

export default function EarningsContext() {
  const id = useId();
  const [open, setOpen] = useState(false);
  const [report, setReport] = useState<Report | 'failed' | null>(null);
  useEffect(() => {
    if (!open || report !== null) return;
    const controller = new AbortController();
    const { signal } = controller;
    void trackActivity('Historical earnings study', () => read(signal), signal).then(
      data => { if (!signal.aborted) setReport(data); },
      () => { if (!signal.aborted) setReport('failed'); },
    );
    return () => controller.abort();
  }, [open, report]);

  return <div className={styles.panel}>
    <div className={styles.header}>
      <button type="button" aria-expanded={open} aria-controls={id} onClick={() => setOpen(!open)}>
        <span aria-hidden="true">{open ? '−' : '+'}</span> Earnings gaps after a rise or fall
      </button>
      <small>Historical study · No Kite request</small>
    </div>
    <div id={id} hidden={!open}>
      {report === 'failed' ? <div role="alert" className={styles.error}>
        The local earnings study could not be verified.
        <button type="button" onClick={() => setReport(null)}>Retry study</button>
      </div> : report ? <Comparison report={report} /> : <p role="status">Reading historical earnings counts…</p>}
    </div>
  </div>;
}
