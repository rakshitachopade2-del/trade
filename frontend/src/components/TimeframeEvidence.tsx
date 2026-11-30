import { signed, time } from '../format';
import type { Timeframe } from '../strategyData';
import styles from './StrategyResearch.module.css';

export default function TimeframeEvidence({ values }: { values: Timeframe[] }) {
  return (
    <details className={styles.disclosure}>
      <summary>Completed candles across timeframes</summary>
      <p>Each change is the open-to-close move of the latest complete candle available by the scan.</p>
      {values.length === 0 ? (
        <p>Higher-timeframe history is unavailable.</p>
      ) : (
        <dl className={styles.frames}>
          {values.map((f) => (
            <div key={f.label}>
              <dt>{f.label}</dt>
              <dd>
                <strong>{signed(f.return_pct)}</strong>{' '}
                <small>
                  {f.status === 'available' && f.bar_end
                    ? 'Ended ' + time(f.bar_end, true) + ' IST'
                    : f.reason}
                </small>
              </dd>
            </div>
          ))}
        </dl>
      )}
    </details>
  );
}
