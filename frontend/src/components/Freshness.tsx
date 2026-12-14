import { useEffect, useState } from 'react';
import { time } from '../format';
import type { Freshness as Block } from '../freshness';
import styles from './Freshness.module.css';

const TICK_MS = 30_000;
const labels = {
  fresh: 'Current', updating: 'Updating', stale: 'Stale', failed: 'Failed',
  market_closed: 'Market closed', not_started: 'Not started',
} as const;

export function age(cutoff: string, now: number) {
  const minutes = Math.max(0, Math.floor((now - Date.parse(cutoff)) / 60_000));
  if (minutes < 60) return `${minutes} min old`;
  const hours = Math.floor(minutes / 60);
  return hours < 48 ? `${hours} h old` : `${Math.floor(hours / 24)} days old`;
}

const istDay = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Kolkata' });
// Times on another IST day carry their date.
export const when = (value: string, now: number) => time(value, istDay.format(new Date(value)) !== istDay.format(now));

export function useNow() {
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), TICK_MS);
    return () => clearInterval(id);
  }, []);
  return now;
}

/**
 * The headline is the market-data cutoff the results are based on. `staleAfterMinutes`
 * lets an intraday tab turn amber between polls; the server state stays authoritative otherwise.
 */
export default function Freshness({ block, staleAfterMinutes }: { block: Block | null; staleAfterMinutes?: number }) {
  const now = useNow();
  if (!block) return null;
  const cutoff = block.data_cutoff;
  const overdue = staleAfterMinutes !== undefined && cutoff !== null &&
    (block.state === 'fresh' || block.state === 'updating') && now - Date.parse(cutoff) > staleAfterMinutes * 60_000;
  const state = overdue ? 'stale' : block.state;
  const reason = overdue ? `Data is ${age(cutoff, now)}. The next update is overdue.` : block.reason;
  const started = block.analysis_started, finished = block.analysis_finished;
  const analysed = started && finished && started <= finished
    ? `analysed ${time(started)}–${time(finished)}` : finished ? `analysed ${time(finished)}` : null;
  const headline = cutoff ? `Based on data up to ${when(cutoff, now)}`
    : 'No data yet';
  return (
    <div className={`${styles.block} ${styles[state]}`} role="status" aria-label={'Data freshness: ' + labels[state]}>
      <p className={styles.headline}>
        <i aria-hidden="true" className={state === 'updating' ? styles.spinner : styles.dot} />
        <strong>{labels[state]}</strong>
        <span>{headline}</span>
      </p>
      {state === 'updating' && (
        <p className={styles.progress}>
          Updating…{started ? ` (started ${time(started)}).` : ''}{cutoff ? ` Showing results from ${time(cutoff)}.` : ''}
        </p>
      )}
      <p className={styles.meta}>
        {[analysed,
          block.next_expected && `next update ≈ ${when(block.next_expected, now)}`,
          cutoff && age(cutoff, now),
          block.coverage && `${block.coverage.done} of ${block.coverage.total} priced`,
        ].filter(Boolean).join(' · ')}
      </p>
      {reason && state !== 'updating' && <p className={styles.reason}>{reason}</p>}
    </div>
  );
}

export function FrozenStudy() {
  return (
    <div className={`${styles.block} ${styles.market_closed}`} role="note">
      <p className={styles.headline}><i aria-hidden="true" className={styles.dot} /><strong>Historical study · frozen dataset</strong></p>
      <p className={styles.meta}>Saved archives. Results do not change during the session.</p>
    </div>
  );
}
