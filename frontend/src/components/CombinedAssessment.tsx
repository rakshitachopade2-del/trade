import { useState } from 'react';
import { number, signed, time } from '../format';
import type { OpeningNewsNote } from '../openingNews';
import s from './CombinedAssessment.module.css';

const verdicts = {
  reversal: 'Investigate a reversal',
  continuation: 'Investigate continuation',
  wait: 'Wait for more evidence',
};
const directions = {
  uptrend: 'Uptrend', downtrend: 'Downtrend', sideways: 'Sideways',
  choppy: 'Choppy', mixed: 'Mixed', unknown: 'Unavailable',
};
const levelStates = {
  rejected: 'The 09:25 close was beyond the level. By 09:30 the stock had closed back inside the prior range.',
  held: 'The stock closed beyond the level at 09:25 and moved further past it by 09:30.',
  unresolved: 'The two closes leave the reaction to this level unclear.',
};
const times = ['09:15', '09:20', '09:25', '09:30'];
type Path = (number | null)[];
export type AssessmentExample = {
  id: string; title: string; mode: 'synthetic'; symbol: string; name: string; sector: string;
  rule: string; as_of: string; selected_at: string; sources: string[]; rules: string[];
  verdict: keyof typeof verdicts; reasons: string[]; next_check: string;
  stock: {
    close: number; path_pct: number[]; peer_path_pct: Path; gap_pp: number | null; initial_gap_pp: number | null;
    peer_count: number; peers_aligned: number | null;
  };
  market: { direction: keyof typeof directions; path_pct: Path };
  history: {
    observed: number; planned: number; unusual: boolean | null; median_abs_pct: number | null;
    p90_abs_pct: number | null;
  };
  level: null | {
    side: 'support' | 'resistance'; price: number; move_pct: number; state: keyof typeof levelStates;
    end: string; available_at: string; source: string;
  };
  news: Pick<OpeningNewsNote, 'label' | 'impact' | 'coverage' | 'reason' | 'checks'> & {
    lead: Pick<NonNullable<OpeningNewsNote['lead']>, 'title' | 'source_label' | 'published_at' | 'first_seen_at'> | null;
  };
  later: {
    as_of: string; received_at: string | null; source: string | null; rule: string;
    indicators: null | { close: number; rsi: number; lower_band: number; upper_band: number };
  };
};

function OpeningChart({ row }: { row: AssessmentExample }) {
  const [point, setPoint] = useState(3);
  const lines = [
    { label: 'Stock', tone: s.stock, path: row.stock.path_pct },
    { label: 'Sector peers', tone: s.peers, path: row.stock.peer_path_pct },
    { label: 'Market', tone: s.market, path: row.market.path_pct },
  ];
  const values = lines.flatMap(line => line.path).filter((v): v is number => v !== null);
  if (row.level) values.push(row.level.move_pct);
  const low = Math.min(0, ...values), high = Math.max(0, ...values);
  const step = [0.1, 0.25, 0.5, 1, 2, 5].find(n => (high - low) <= n * 4) ?? Math.ceil((high - low) / 4);
  const bottom = low === high ? -2 : Math.floor(low / step);
  const top = low === high ? 2 : Math.ceil(high / step);
  const y = (v: number) => (top - v / step) / (top - bottom) * 100;
  const x = (i: number) => i * 100 / 3 + '%';
  return <section className={s.chart} aria-label="Opening chart">
    <header className={s.row}>
      <h2>Move since open</h2>
      <small>Choose a time to compare</small>
    </header>
    <div className={s.plot} aria-hidden="true">
      {Array.from({ length: top - bottom + 1 }, (_, i) => (top - i) * step).map(tick =>
        <div key={tick} className={s.tick} style={{ top: y(tick) + '%' }}><span>{number(tick)}%</span></div>)}
      {row.level && <div className={s.reference} style={{ top: y(row.level.move_pct) + '%' }} />}
      <div className={s.cursor} style={{ left: x(point) }} />
      <svg width="100%" height="100%" viewBox="0 0 300 100" preserveAspectRatio="none">
        {lines.map(line => <path key={line.label} className={line.tone}
          vectorEffect="non-scaling-stroke" fill="none" stroke="currentColor"
          d={line.path.map((v, i, path) => v === null ? '' :
            (path[i - 1] == null ? 'M' : 'L') + i * 100 + ',' + y(v)).join(' ')} />)}
      </svg>
      {lines.map(line => line.path[point] !== null &&
        <span key={line.label} className={s.dot + ' ' + line.tone}
          style={{ left: x(point), top: y(line.path[point]) + '%' }} />)}
    </div>
    <div className={s.times} role="group" aria-label="Chart time in IST">
      {times.map((t, i) => <button type="button" key={t} style={{ left: x(i) }}
        aria-pressed={point === i} onClick={() => setPoint(i)}>{t}</button>)}
    </div>
    <dl className={s.legend} aria-live="polite" aria-atomic="true">
      {lines.map(line => <div className={line.tone} key={line.label}>
        <dt>{line.label}</dt><dd>{signed(line.path[point])}</dd>
      </div>)}
      {row.level && <div className={s.level}>
        <dt>{row.level.side === 'support' ? 'Prior low' : 'Prior high'}</dt><dd>{signed(row.level.move_pct)}</dd>
      </div>}
    </dl>
  </section>;
}

function Evidence({ row }: { row: AssessmentExample }) {
  const { stock, market, level, history, news } = row;
  return <section className={s.evidence} aria-label="Opening evidence">
    <div>
      <h2>Previous session</h2>
      {level ? <>
        <strong>{level.side === 'support' ? 'Support' : 'Resistance'} at {number(level.price)}</strong>
        <p>{levelStates[level.state]}</p>
      </> : <strong>Level unavailable</strong>}
    </div>
    <div>
      <h2>Sector gap</h2>
      <strong>{signed(stock.initial_gap_pp, ' pp')} at 09:25 · {signed(stock.gap_pp, ' pp')} at 09:30</strong>
      <p>Subtract the peer average from the stock move to get the gap in percentage points (pp).</p>
      <small>Market at 09:30 · {directions[market.direction]} · {signed(market.path_pct[3])}</small>
    </div>
    <div>
      <h2>Stock history</h2>
      <strong>{history.unusual === null ? 'Too little history' : history.unusual ?
        'Above the 90th percentile' : 'At or below the 90th percentile'}</strong>
      <p>{history.unusual === null ? 'This comparison needs at least 20 previous openings.' :
        <>The median opening move was {number(history.median_abs_pct)}% in size.
          The 90th percentile was {number(history.p90_abs_pct)}%.</>}</p>
      <small>{history.observed} of {history.planned} prior openings · 09:15–09:30</small>
    </div>
    <div>
      <h2>Company news · {news.coverage} coverage</h2>
      <strong>{news.label}</strong>
      <p>{news.reason}</p>
      {news.lead && <details>
        <summary>View item and timing</summary>
        <p>{news.lead.title}</p>
        <small>{news.lead.source_label} · {news.impact}</small>
        <small>Published {time(news.lead.published_at, true)} · First seen {time(news.lead.first_seen_at, true)} IST</small>
      </details>}
    </div>
  </section>;
}

function LaterCheck({ row }: { row: AssessmentExample }) {
  const [shown, setShown] = useState(false);
  const { later, level } = row;
  const { indicators } = later;
  const relation = (price: number, reference: number) =>
    price === reference ? 'at' : price > reference ? 'above' : 'below';
  return <section className={s.later} aria-label="Later technical check">
    <div className={s.row}>
      <div>
        <h2>Bollinger Bands and RSI</h2>
        <p>Only 3 of 20 five-minute candles were ready at 09:31. The later check leaves the opening assessment unchanged.</p>
      </div>
      <button type="button" aria-expanded={shown} onClick={() => setShown(!shown)}>
        {shown ? 'Hide' : 'Reveal'} {time(later.as_of)} check
      </button>
    </div>
    {shown && <div className={s.result}>
      {indicators ? <>
        <dl>
          <div><dt>10:55 close</dt><dd>{number(indicators.close)}</dd></div>
          <div><dt>Lower band</dt><dd>{number(indicators.lower_band)}</dd></div>
          <div><dt>Upper band</dt><dd>{number(indicators.upper_band)}</dd></div>
          <div><dt>Cutler RSI</dt><dd>{number(indicators.rsi)}</dd></div>
        </dl>
        {level && <p>At 09:30 the stock closed at {number(row.stock.close)}, {relation(row.stock.close, level.price)}
          {' '}the prior {level.side === 'support' ? 'low' : 'high'} of {number(level.price)}.
          {' '}At 10:55 it closed {relation(indicators.close, level.price)} that level.</p>}
        <p>The close was {indicators.close > indicators.upper_band ? 'above the upper band' :
          indicators.close < indicators.lower_band ? 'below the lower band' : 'within the bands'}.
          {' '}RSI was {indicators.rsi <= 30 ? 'at or below 30' : indicators.rsi >= 70 ? 'at or above 70' :
            'between 30 and 70'}. These readings describe past prices only.</p>
        <p>The bands sit two standard deviations around the average of 20 closes.
          RSI compares gains with total movement over the last 14 changes.</p>
        <small>Received {time(later.received_at, true)} IST · {later.source} · {later.rule}</small>
      </> : <p>Indicators unavailable. The desk needs 20 consecutive verified closes by {time(later.as_of)} IST.</p>}
    </div>}
  </section>;
}

export default function CombinedAssessment({ examples }: { examples: AssessmentExample[] }) {
  const [index, setIndex] = useState(0);
  const row = examples[index];
  if (!row || examples.some(item => item.mode !== 'synthetic')) {
    return <main className={s.page}>Synthetic assessment unavailable.</main>;
  }
  return <main className={s.page}>
    <div className={s.container}>
      <header className={s.mast}>
        <div><span>Trade Research Desk</span><h1>Combined assessment</h1></div>
        <p><strong>Synthetic exercise</strong> Fictional stocks, prices and news · No live signals</p>
      </header>
      <div className={s.controls}>
        <label htmlFor="scenario">Scenario</label>
        <select id="scenario" value={index} onChange={e => setIndex(Number(e.target.value))}>
          {examples.map((item, i) => <option value={i} key={item.id}>{i + 1} · {item.title}</option>)}
        </select>
        <button type="button" aria-label="Previous scenario" disabled={!index} onClick={() => setIndex(index - 1)}>←</button>
        <button type="button" aria-label="Next scenario" disabled={index + 1 === examples.length}
          onClick={() => setIndex(index + 1)}>→</button>
        <small>Reviewed {time(row.as_of, true)} IST</small>
      </div>
      <article key={row.id} aria-label={row.name}>
        <div className={s.top}>
          <section className={s.decision} aria-live="polite" aria-atomic="true">
            <div className={s.row}><strong>{row.name} · {signed(row.stock.path_pct[3])}</strong><small>{row.sector} · 09:30</small></div>
            <h2 className={s[row.verdict]}>{verdicts[row.verdict]}</h2>
            <ul>{row.reasons.map(reason => <li key={reason}>{reason}</li>)}</ul>
            <div className={s.next}><h3>What to check next</h3><p>{row.next_check}</p></div>
          </section>
          <OpeningChart row={row} />
        </div>
        <Evidence row={row} />
        <LaterCheck row={row} />
        <details className={s.sources}>
          <summary>Method, sources and timing</summary>
          <p>After the first two candles, keep up to five stocks with a gap of at least 1 percentage point
            in the direction of the move. Keep one per sector and use those same peers for the third candle.</p>
          <p><strong>Both hypotheses</strong> require an opening move larger in size than the stock’s own 90th percentile,
            complete feed checks and no potentially material or disputed company report. These experimental rules
            identify charts for review. Their predictive value is unknown.</p>
          <p><strong>Reversal.</strong> The stock returns inside the previous range as the sector gap shrinks
            without changing sign. Peers move less than 0.50% on average in either direction and the index moves sideways.</p>
          <p><strong>Continuation.</strong> The stock extends beyond the level and the sector gap widens.
            The index trends in the same direction, peers average at least 0.50% that way and at least two thirds align.</p>
          <p>{row.symbol} · Initial review {time(row.selected_at, true)} IST · Updated with the 09:30 close at {time(row.as_of)} IST.</p>
          <p>The sector average weights at least three other stocks equally.
            Aligned peers moved at least 0.25% in the direction of that average.
            {' '}{row.stock.peers_aligned === null ? 'Peer alignment unavailable.' :
              row.stock.peers_aligned + ' of ' + row.stock.peer_count + ' peers aligned at 09:30.'}</p>
          {row.level && <p>Prior session ended {time(row.level.end, true)} IST · Level received {time(row.level.available_at, true)} IST · {row.level.source}</p>}
          {row.news.checks.map(check => <p key={check.source_label}>
            {check.source_label} · {check.status} · {time(check.checked_at, true)} IST
          </p>)}
          <p>{row.sources.join(' · ')}</p>
          <p>{[row.rule, ...row.rules].join(' · ')}</p>
        </details>
      </article>
    </div>
  </main>;
}
