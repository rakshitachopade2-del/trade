import { useEffect, useRef } from 'react';
import { reanalyze, useAnalysis, type JobId } from '../analysis';
import type { Freshness as Block } from '../freshness';
import { time } from '../format';
import { age, useNow, when } from './Freshness';
import styles from './AnalysisPanel.module.css';

interface Props {
  job: JobId;
  label: string;
  block?: Block | null;
  reload: () => void;
  note?: string;
  partial?: boolean;
  useAI?: boolean;
  readOnly?: boolean;
}

const states = {
  fresh: 'Current', updating: 'Analyzing', stale: 'Stale', failed: 'Failed',
  market_closed: 'Market closed', not_started: 'Not started',
};

export default function AnalysisPanel({ job, label, block, reload, note, partial, useAI, readOnly }: Props) {
  const now = useNow();
  const { worker, action, unavailable } = useAnalysis(job, reload);
  const last = useRef(worker?.finished_at);
  // A completed automatic run should reach the open tab before its next 30-second read.
  useEffect(() => {
    if (worker?.finished_at && last.current !== undefined && worker.finished_at !== last.current) reload();
    last.current = worker?.finished_at;
  }, [worker?.finished_at, reload]);

  const isNews = job === 'news';
  const cutoff = isNews ? worker?.finished_at : block?.data_cutoff;
  const stamp = block?.analysis_finished ?? worker?.finished_at;
  const finished = action?.finished && (!stamp || Date.parse(action.finished) > Date.parse(stamp))
    ? action.finished : stamp;
  const minutes = cutoff ? (now - Date.parse(cutoff)) / 60_000 : 0;
  const overdue = job === 'charts' ? minutes >= 5 : isNews ? minutes > 45 : minutes > 12;
  const running = action?.running || worker?.state === 'running' || (!worker && !unavailable && block?.state === 'updating');
  const failure = worker?.state === 'error' || worker?.state === 'interrupted';
  const aging = !block || block.state === 'fresh' || block.state === 'updating';
  const stale = block?.state === 'stale' || (aging && (worker?.state === 'stale' ||
    (job !== 'earnings' && overdue)));
  const limited = partial || (aging && worker?.state === 'partial');
  const state = failure || block?.state === 'failed' ? 'Failed'
    : running && !stale ? (cutoff ? 'Last available' : 'Awaiting data')
    : stale ? 'Stale' : limited ? 'Partial coverage' : block && block.state !== 'updating' ? states[block.state]
    : cutoff ? 'Current' : 'No data';
  const next = worker ? worker.next_at : block?.next_expected;
  const noteVisible = action?.message && (!stamp || (action.finished
    ? Date.parse(action.finished) >= Date.parse(stamp)
    : action.requested >= Date.parse(stamp)));
  const status = running ? 'Analyzing' : unavailable ? 'Status unavailable' : 'Idle';
  const dataLabel = cutoff ? (isNews ? 'Sources checked at ' : 'Based on data up to ') + when(cutoff, now)
    : unavailable && isNews ? 'Check time unknown' : 'No data yet';
  const started = worker?.state === 'running' ? worker.started_at : block?.analysis_started;
  const warning = state === 'Failed' || stale || limited;
  const closed = time(new Date(now).toISOString()) >= '15:30';
  return (
    <section className={styles.panel} aria-label={label}>
      <div className={styles.top}>
        <div className={styles.name}>
          <strong>{label}</strong>
          <span className={running ? styles.progress : styles.idle} aria-live="polite">
            <i className={running ? styles.spinner : styles.dot} aria-hidden="true" />{status}
          </span>
        </div>
        {!readOnly && <button className={styles.action} type="button" disabled={!!running || closed}
          aria-label={'Reanalyze ' + label.toLowerCase()} onClick={() => void reanalyze(job, label, useAI)}>
          {running ? 'Analyzing…' : 'Reanalyze'}
        </button>}
      </div>
      <div role="status" aria-label={(isNews ? 'News freshness: ' : 'Data freshness: ') + (running ? 'Updating' : state)} className={styles.timing}>
        <div className={styles.line}>
          <span className={warning ? styles.warning : state === 'Current' ? styles.current : styles.quiet}>{state}</span>
          <span>{dataLabel}{cutoff && ' · ' + age(cutoff, now)}</span>
          {block?.coverage && <span>{block.coverage.done} of {block.coverage.total} priced</span>}
        </div>
        <div className={styles.meta}>
          <span>Last analysis {finished ? when(finished, now) + ' IST' : '—'}</span>
          {!running && next && Date.parse(next) > now && <span>Next {isNews ? 'review ' : ''}{when(next, now)} IST</span>}
          {closed && !running && <span>Checks stop at 15:30 IST</span>}
        </div>
        {running && <span className={styles.progress}>Updating…{started ? ' (started ' + time(started) + ').' : ''}
          {cutoff ? ' Showing results from ' + when(cutoff, now) + '.' : ''}</span>}
        {!running && block?.reason && !failure && block.state !== 'updating' &&
          <span className={warning ? styles.warning : styles.quiet}>{block.reason}</span>}
        {!running && failure && <span className={styles.warning}>{worker.detail}</span>}
      </div>
      {note && <div className={styles.note}>{note}</div>}
      {!readOnly && !running && noteVisible && <div role={action?.outcome === 'error' ? 'alert' : 'status'}
        className={action?.outcome === 'complete' ? styles.success : styles.warning}>{action?.message}</div>}
    </section>
  );
}

export function PriceControls({ block, reload, view, sessionOnly }: {
  block?: Block | null;
  reload: () => void;
  view: 'charts' | 'moves' | 'alerts';
  sessionOnly?: boolean;
}) {
  const linked = { charts: 'Live moves and alerts', moves: 'Chart shortlist and alerts', alerts: 'Chart shortlist and Live moves' };
  return (
    <div className={styles.pair}>
      <AnalysisPanel job="charts" label={view === 'alerts' ? 'Watch levels' : 'Price analysis'} block={block} reload={reload}
        readOnly={sessionOnly}
        note={sessionOnly
          ? 'Prices update automatically and stay in memory for this session only. Paper tests and alerts are paused. Press Control+C in the scanner Terminal to stop.'
          : 'Uses the latest saved candles. Also checks ' + linked[view] + '.'} />
      {view !== 'alerts' && <NewsControls reload={reload} />}
    </div>
  );
}

export function NewsControls({ reload }: { reload: () => void }) {
  return <AnalysisPanel job="news" label="News & filings" reload={reload}
    note="Updates Live moves and Chart shortlist. While the scanner runs, feeds are checked every 15 minutes." />;
}
