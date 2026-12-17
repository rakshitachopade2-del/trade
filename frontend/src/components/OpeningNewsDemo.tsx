import { useState } from 'react';
import { number, signed, time } from '../format';
import type { OpeningRow } from '../strategyData';
import { OpeningNews } from './OpeningNews';
import s from './OpeningNewsDemo.module.css';

type Example = OpeningRow & {
  name: string; mode: 'synthetic'; typical_pct: number | null; unusual: boolean | null;
};

export default function OpeningNewsDemo({ examples }: { examples: Example[] }) {
  const [later, setLater] = useState(false);
  if (!examples.length || examples.some(row => row.mode !== 'synthetic' || !row.news)) {
    return <main className={s.page}>Synthetic examples unavailable.</main>;
  }
  return <main className={s.page}>
    <div className={s.container}>
      <header className={s.mast}>
        <div><span>Trade Research Desk</span><h1>Opening moves &amp; news</h1></div>
        <p><strong>Synthetic exercise</strong>Fictional stocks, prices and news · No live signals</p>
      </header>
      <section aria-labelledby="question">
        <div className={s.heading}>
          <h2 id="question">What was known when the stock moved?</h2>
          <div role="group" aria-label="News cutoff (IST)" className={s.switcher}>
            <button type="button" aria-pressed={!later} onClick={() => setLater(false)}>09:31 · At scan</button>
            <button type="button" aria-pressed={later} onClick={() => setLater(true)}>09:50 · Later review</button>
          </div>
        </div>
        <p className={s.explain} aria-live="polite">
          {later ? 'Compare the 09:50 review with the original assessment. The prices stay fixed.'
            : 'Compare the 3% gains. Check which stocks moved with their sector and which stood out.'}
          {' '}Expand any news label to see the sources and timing.
        </p>
        <div className={s.caption}>
          <span>09:15–09:30 IST · Largest sector differences first</span>
          <span>Original scan {time(examples[0].news!.observed_at, true)} IST</span>
        </div>
        <ol className={s.rows}>
          {examples.map(row => {
            const news = row.news!;
            const gap = row.sector_excess_pp;
            return <li key={row.symbol}>
              <div>
                <h3>{row.name}</h3>
                <span className={s.meta}>{row.symbol} · {row.sector ?? 'Sector unknown'}</span>
                <span className={s.meta}>{row.unusual === null ? 'Too little history' :
                  row.unusual ? 'Above the 90th percentile' : 'At or below the 90th percentile'}</span>
              </div>
              <dl>
                <div><dt>Stock</dt><dd>{signed(row.stock_return_pct)}</dd></div>
                <div><dt>Typical size</dt><dd>{row.typical_pct === null ? '—' : number(row.typical_pct) + '%'}</dd></div>
                <div><dt>Peers</dt><dd>{row.sector_return_pct === null ? '—' : signed(row.sector_return_pct)}</dd></div>
                <div><dt>Sector gap</dt><dd className={gap === null ? undefined : gap < 0 ? s.down : s.up}>
                  {gap === null ? '—' : signed(gap, ' pp')}
                </dd></div>
              </dl>
              <OpeningNews row={row} windowEnd={news.move_end} capturedAt={news.observed_at}
                reviewAt={later ? news.later?.as_of : news.observed_at} />
            </li>;
          })}
        </ol>
      </section>
      <footer className={s.explain}>
        <p>Typical size is the median absolute move during the same 15 minutes over the prior 60 sessions.
          A stock needs at least 20 observations for a comparison.</p>
        <p>The sector gap in percentage points (pp) subtracts the average of at least three peers from the stock’s move.
          A headline alone cannot explain the size of a move or predict a reversal.</p>
      </footer>
    </div>
  </main>;
}
