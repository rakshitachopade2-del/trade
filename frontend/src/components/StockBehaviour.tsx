import { useState, type ReactNode } from 'react';
import { number, signed, time } from '../format';
import s from './StockBehaviour.module.css';

type Metric = number | null;
export type Profile = {
  mode: 'synthetic';
  symbol: string;
  name: string;
  sector: string;
  rule: string;
  as_of: string;
  current: {
    move_pct: number; peer_move_pct: Metric; gap_pp: Metric; peer_count: number;
    earnings: 'released' | 'none_found' | 'unknown';
  };
  history: {
    planned: number; observed: number; median_abs_pct: Metric; p90_abs_pct: Metric; std_pct: Metric;
    at_least_current: number; unusual: boolean | null; abs_moves_pct: number[]; correlation: Metric; paired: number;
  };
  similar: {
    matched: number; measured: number; reversed: number; continued: number; flat: number;
    from_pct: number; to_pct: number;
  };
  earnings: {
    released: number; none_found: number; unknown: number; release_median_abs_pct: Metric; other_median_abs_pct: Metric;
  };
};

const pct = (v: Metric, unit = '%') => v === null ? 'Unavailable' : number(v) + unit;
const signedPct = (v: Metric, unit = '%') => v === null ? 'Unavailable' : signed(v, unit);
const earnings = { released: 'Release verified', none_found: 'Checked, none found', unknown: 'Coverage unknown' };
const panels = ['Sector context', 'After similar moves', 'Quarterly results'] as const;
type Panel = typeof panels[number];

const bins = 10;
function distribution(pair: Profile[]) {
  const largest = Math.max(...pair.flatMap(p => [Math.abs(p.current.move_pct), ...p.history.abs_moves_pct]));
  const width = [0.1, 0.2, 0.25, 0.4, 0.5, 0.6, 0.75, 1, 1.5, 2, 3, 5].find(w => w * bins > largest)
    ?? Math.floor(largest / bins) + 1;
  const edges = Array.from({ length: bins + 1 }, (_, i) => Number((i * width).toFixed(2)));
  const counts = pair.map(({ history }) => edges.slice(1).map((edge, i) =>
    history.abs_moves_pct.filter(v => v >= edges[i] && v < edge).length));
  return { edges, counts, peak: Math.max(1, ...counts.flat()) };
}

function Histogram({ profile, index, data }: {
  profile: Profile; index: number; data: ReturnType<typeof distribution>;
}) {
  const { edges, counts, peak } = data;
  const move = Math.abs(profile.current.move_pct);
  const magnitude = profile.history.at_least_current;
  const days = profile.history.observed;
  return <figure className={s.histogram}>
    <figcaption><span>Earlier openings</span><span>Current size {pct(move)}</span></figcaption>
    <div className={s.plot} aria-hidden="true">
      {counts[index].map((count, i) =>
        <div key={i} className={s.bin} title={pct(edges[i]) + ' to under ' + pct(edges[i + 1])}>
          <div className={s.bar} style={{ height: 100 * count / peak + '%' }}>
            {count > 0 && <span>{count}</span>}
          </div>
        </div>)}
      <div className={s.marker} style={{ left: 100 * move / edges[bins] + '%' }} />
    </div>
    <div className={s.axis} aria-hidden="true">
      {edges.filter((_, i) => i % 2 === 0).map(x => <span key={x}>{x}%</span>)}
    </div>
    <ul className={s.sr} aria-label="Earlier openings grouped by absolute move">
      {counts[index].map((count, i) => <li key={i}>{pct(edges[i])} to under {pct(edges[i + 1])} · {count}</li>)}
    </ul>
    <p>{days > 0 ? <><strong>{magnitude} of {days}</strong> earlier moves reached this size or more.</>
      : 'No earlier openings were available.'}</p>
  </figure>;
}

type ComparisonRow = [string, (profile: Profile) => ReactNode];
function detailRows(panel: Panel): { intro: string; rows: ComparisonRow[]; note: string } {
  if (panel === 'Sector context') return {
    intro: 'Compare each stock with the average of at least three other stocks in its sector.',
    rows: [
      ['Sector', p => p.sector],
      ['Peer move since open', p => <>{signedPct(p.current.peer_move_pct)}<small>{p.current.peer_count} peers</small></>],
      ['Stock minus peers', p => signedPct(p.current.gap_pp, ' pp')],
      ['Historical correlation', p => <>{p.history.correlation === null ? 'Unavailable' : number(p.history.correlation)}
        <small>{p.history.paired} paired openings</small></>],
    ],
    note: 'If a stock rose 3% and its peers averaged +0.2%, the gap was +2.8 percentage points (pp). Correlation near +1 means the opening moves often tracked each other. Near −1, they tended to move oppositely. A score needs 20 or more paired openings and variation in both series.',
  };
  if (panel === 'After similar moves') return {
    intro: 'Look back at moves in the same direction, between 75% and 125% of the current size. Then measure each stock from 09:35 to 10:05.',
    rows: [
      ['Opening move size', p => <>{pct(p.similar.from_pct)} to {pct(p.similar.to_pct)}
        <small>{p.current.move_pct > 0 ? 'Up' : p.current.move_pct < 0 ? 'Down' : 'Flat'}</small></>],
      ['Later moves measured', p => p.similar.matched ? p.similar.measured + ' of ' + p.similar.matched + ' matches' : 'No matches'],
      ['Reversed by at least 0.25%', p => tally(p.similar.reversed, p.similar.measured)],
      ['Continued by at least 0.25%', p => tally(p.similar.continued, p.similar.measured)],
      ['Moved less than 0.25%', p => tally(p.similar.flat, p.similar.measured)],
    ],
    note: 'Reversal here means movement against the initial direction. It can be partial. Missing price windows stay out of all three counts. These historical counts cannot predict the next move.',
  };
  return {
    intro: 'Check for quarterly results from the previous close through 09:30 IST. The counts below cover earlier openings only.',
    rows: [
      ['Current opening', p => earnings[p.current.earnings]],
      ['Release verified', p => <>{sessions(p.earnings.released)}<small>Median size {pct(p.earnings.release_median_abs_pct)}</small></>],
      ['Checked, none found', p => <>{sessions(p.earnings.none_found)}<small>Median size {pct(p.earnings.other_median_abs_pct)}</small></>],
      ['Coverage unknown', p => sessions(p.earnings.unknown)],
    ],
    note: 'Both medians exclude openings with unknown coverage. A release and a move can coincide without one explaining the other.',
  };
}

const sessions = (count: number) => count + (count === 1 ? ' opening' : ' openings');
const tally = (count: number, total: number) => total > 0 ? count + ' of ' + total : 'Unavailable';

function Details({ pair }: { pair: Profile[] }) {
  const [panel, setPanel] = useState<Panel>('Sector context');
  const { intro, rows, note } = detailRows(panel);
  return <section className={s.details} aria-label="Comparison details">
    <div className={s.switcher} role="group" aria-label="Compare stocks by">
      {panels.map(item => <button key={item} type="button" aria-pressed={panel === item}
        onClick={() => setPanel(item)}>{item}</button>)}
    </div>
    <p>{intro}</p>
    <table aria-label={panel}>
      <thead><tr><th scope="col">Measure</th>{pair.map(p => <th key={p.symbol} scope="col">{p.symbol}</th>)}</tr></thead>
      <tbody>{rows.map(([label, render]) => <tr key={label}>
        <th scope="row">{label}</th>{pair.map(p => <td key={p.symbol}>{render(p)}</td>)}
      </tr>)}</tbody>
    </table>
    <small>{note}</small>
  </section>;
}

export default function StockBehaviour({ profiles }: { profiles: Profile[] }) {
  const [choices, setChoices] = useState([0, 1]);
  const pair = choices.map(i => profiles[i]);
  if (pair.some(p => p?.mode !== 'synthetic')) return <main className={s.page}>Synthetic comparison unavailable.</main>;
  const data = distribution(pair);
  return <main className={s.page}>
    <div className={s.container}>
      <header className={s.mast}>
        <div><span>Trade Research Desk</span><h1>Stock behaviour</h1></div>
        <p><strong>Synthetic exercise</strong> Fictional stocks and prices · No live signals</p>
      </header>
      <section className={s.summary} aria-label="Opening moves">
        <div className={s.heading}>
          <h2>How unusual is the first 15-minute move?</h2>
          <small>Reviewed {time(pair[0].as_of, true)} IST</small>
        </div>
        <p>Choose two stocks. The charts count earlier 09:15–09:30 moves by size, whether up or down, on the same scale.</p>
        <div className={s.pair}>
          {pair.map((profile, i) => {
            const { current, history: h } = profile;
            return <article key={i} aria-label={profile.symbol}>
              <label>
                <span>Stock {i === 0 ? 'A' : 'B'}</span>
                <select value={choices[i]} onChange={e =>
                  setChoices(choices.map((choice, j) => i === j ? Number(e.target.value) : choice))}>
                  {profiles.map((p, j) => <option value={j} key={p.symbol} disabled={j === choices[1 - i]}>{p.symbol} · {p.name}</option>)}
                </select>
              </label>
              <div className={s.current} aria-live="polite">
                <strong>{signedPct(current.move_pct)}</strong>
                <div>
                  <span>{h.unusual === null ? 'Need 20 earlier openings' : h.unusual ? 'Above the 90th percentile' : 'At or below the 90th percentile'}</span>
                  <small>{current.gap_pp === null ? 'Sector comparison unavailable' : signedPct(current.gap_pp, ' pp') + ' vs sector peers'}</small>
                </div>
              </div>
              <Histogram profile={profile} index={i} data={data} />
              <dl className={s.metrics}>
                <div><dt>Median size</dt><dd>{pct(h.median_abs_pct)}</dd></div>
                <div><dt>90th percentile</dt><dd>{pct(h.p90_abs_pct)}</dd></div>
                <div><dt>Volatility</dt><dd>{pct(h.std_pct, ' pp')}</dd></div>
              </dl>
              <small>History covers {h.observed} of {h.planned} earlier openings.</small>
            </article>;
          })}
        </div>
      </section>
      <Details pair={pair}/>
      <details className={s.method}>
        <summary>How to read the numbers</summary>
        <p>Median size is the middle absolute move. At least 90% of earlier moves were at or below the 90th percentile.
          A move must exceed this level to be flagged. The dashed line shows the size of the current move.</p>
        <p>Volatility measures how spread out the earlier signed moves were, using their sample standard deviation
          in percentage points. These estimates require at least 20 earlier observations. The current opening is excluded.</p>
        <small>{Array.from(new Set(pair.map(p => p.rule))).join(' · ')}</small>
      </details>
    </div>
  </main>;
}
