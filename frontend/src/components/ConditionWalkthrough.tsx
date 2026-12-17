import { useState } from 'react';
import { number, signed, time } from '../format';
import s from './ConditionWalkthrough.module.css';

const directions = {
  uptrend: 'Uptrend', downtrend: 'Downtrend', sideways: 'Sideways',
  choppy: 'Choppy', mixed: 'Mixed', unknown: 'Unavailable',
};
const patterns = {
  stock_outlier: 'Stock stands out', sector: 'Sector moving together',
  market: 'Moving with the market', mixed: 'Mixed moves', unknown: 'Unavailable',
};
const opening = {
  unknown: 'Unavailable', small: 'Small gap', extended: 'Extended', partial_fade: 'Partly closed',
  filled: 'Closed', unchanged: 'Unchanged',
};
type Path = (number | null)[];
type StockContext = {
  symbol: string; sector: string; move_pct: number; peer_move_pct: number | null; peer_count: number;
  gap_pp: number | null; initial_gap_pp: number | null; opening_gap_pct: number | null;
  gap_state: keyof typeof opening; driver: keyof typeof patterns; peers_aligned: number | null;
  selected: boolean; confirmed: boolean; path_pct: number[]; peer_path_pct: Path;
};
export type ConditionExample = {
  id: string; title: string; explanation: string; as_of: string; stocks: StockContext[];
  rule?: string; selector?: string;
  market: {
    direction: keyof typeof directions; move_pct: number | null; range_pct: number | null;
    high_range: boolean | null; opening_gap_pct: number | null; path_pct: Path;
  };
};

const times = ['09:15', '09:20', '09:25', '09:30'];
const pct = (n: number | null, unit = '%') => n == null ? 'Unavailable' : signed(n, unit);
const sequence = (index: number) => String(index + 1).padStart(2, '0');

function scale(paths: Path[]) {
  const values = paths.flat().filter((v): v is number => v !== null && Number.isFinite(v));
  const lo = Math.min(0, ...values);
  const hi = Math.max(0, ...values);
  const step = [0.1, 0.2, 0.25, 0.5, 1, 2, 2.5, 5, 10].find(n => (hi - lo) <= n * 4)
    ?? Math.ceil((hi - lo) / 4);
  const bottom = lo === hi ? -2 : Math.floor(lo / step);
  const top = lo === hi ? 2 : Math.ceil(hi / step);
  const ticks = Array.from({ length: top - bottom + 1 }, (_, i) => (top - i) * step);
  return { ticks, y: (v: number) => (top - v / step) / (top - bottom) * 100 };
}

function Movement({ data }: { data: ConditionExample }) {
  const [point, setPoint] = useState(3);
  const stock = data.stocks[0];
  const lines = [
    { label: stock.symbol, path: stock.path_pct as Path, tone: s.stock },
    { label: 'Peer average', path: stock.peer_path_pct, tone: s.peers },
    { label: 'Market', path: data.market.path_pct, tone: s.market },
  ];
  const { ticks, y } = scale(lines.map(line => line.path));
  const overlaps = (a: Path, b: Path) => a.every((v, i) => v != null && v === b[i]);
  const sameMarket = overlaps(stock.peer_path_pct, data.market.path_pct);
  const sameStock = overlaps(stock.peer_path_pct, stock.path_pct);
  return <section className={s.chart} aria-label="Movement since open">
    <header className={s.heading}>
      <h2>Move since open</h2>
      <span>Choose a time to compare</span>
    </header>
    <div className={s.plot} aria-hidden="true">
      {ticks.map(tick => <div key={tick} className={tick === 0 ? s.zero : s.tick} style={{ top: y(tick) + '%' }}>
        <span>{number(tick)}%</span>
      </div>)}
      <div className={s.cursor} style={{ left: (point / 3 * 100) + '%' }} />
      <svg width="100%" height="100%" viewBox="0 0 300 100" preserveAspectRatio="none">
        {lines.slice().reverse().map(line =>
          <path key={line.label} className={line.tone} vectorEffect="non-scaling-stroke" fill="none" stroke="currentColor"
            d={line.path.map((v, i, path) => v == null ? '' :
              `${path[i - 1] == null ? 'M' : 'L'}${100 * i},${y(v)}`).join(' ')} />)}
      </svg>
      {lines.slice().reverse().map(line => line.path[point] != null &&
        <span key={line.label} className={s.dot + ' ' + line.tone}
          style={{ top: y(line.path[point]) + '%', left: (point / 3 * 100) + '%' }} />)}
    </div>
    <div className={s.times} role="group" aria-label="Observation time in IST">
      {times.map((at, i) => <button key={at} type="button" aria-pressed={point === i}
        style={{ left: (i / 3 * 100) + '%' }} onClick={() => setPoint(i)}>{at}</button>)}
    </div>
    <div className={s.legend} aria-live="polite" aria-atomic="true">
      <span className={s.sr}>{times[point]} IST</span>
      {lines.map(line => <div key={line.label} className={line.tone}>
        <span>{line.label}</span>
        <strong>{pct(line.path[point])}</strong>
      </div>)}
    </div>
    {(sameMarket || sameStock) && <p className={s.overlap}>{sameMarket && sameStock
      ? 'All three lines overlap.' : `The peer average and ${sameMarket ? 'market' : 'stock'} lines overlap.`}</p>}
  </section>;
}

function Comparison({ data }: { data: ConditionExample }) {
  return <section className={s.comparison} aria-label="Stocks and their peers">
    <h2>Stocks and their peers</h2>
    <p>The sector gap is the stock’s move since open minus its peers’ average, in percentage points (pp).</p>
    <table>
      <thead><tr>
        <th scope="col">Stock</th><th scope="col">Opening gap</th><th scope="col">Sector gap<br />09:25</th>
        <th scope="col">Sector gap<br />09:30</th><th scope="col">Peers aligned</th><th scope="col">09:30 review</th>
      </tr></thead>
      <tbody>{data.stocks.map(stock => <tr key={stock.symbol}>
        <th scope="row">{stock.symbol}<small>Sector {stock.sector} · {pct(stock.move_pct)}</small></th>
        <td data-label="Opening gap">{pct(stock.opening_gap_pct)}
          {stock.opening_gap_pct != null && <small>{opening[stock.gap_state]}</small>}</td>
        <td data-label="Sector gap at 09:25">{pct(stock.initial_gap_pp, ' pp')}</td>
        <td data-label="Sector gap at 09:30">{pct(stock.gap_pp, ' pp')}</td>
        <td data-label="Peers aligned">{stock.peers_aligned == null ? 'Unavailable'
          : stock.peers_aligned + ' of ' + stock.peer_count}
          <small>Mean {pct(stock.peer_move_pct)}</small></td>
        <td data-label="09:30 review">{patterns[stock.driver]}
          <small>{stock.confirmed ? 'Partial reversal' : stock.selected ? 'No partial reversal' : 'Outside the 09:25 shortlist'}</small>
        </td>
      </tr>)}</tbody>
    </table>
    <details>
      <summary>How to read this comparison</summary>
      <p>The opening gap compares the previous close with today’s open. Intraday moves start at 09:15 and exclude that gap. The table uses the 09:30 close unless marked 09:25.</p>
      <p>Each sector average uses at least three other stocks. Aligned peers moved at least 0.25% in the direction of that average.</p>
      <p>A partial reversal requires the shortlisted stock itself to turn and the gap to narrow without crossing zero. Prices alone cannot explain the cause or predict the next move.</p>
      {data.rule && <p>{data.rule}{data.selector && ' · ' + data.selector}</p>}
    </details>
  </section>;
}

export default function ConditionWalkthrough({ cases }: { cases: ConditionExample[] }) {
  const [index, setIndex] = useState(0);
  const data = cases[index];
  if (!data?.stocks.length) return <main className={s.page}>Synthetic walkthrough unavailable.</main>;
  const { market } = data;
  return <main className={s.page}>
    <div className={s.container}>
      <header className={s.mast}>
        <div><span>Trade Research Desk</span><h1>Opening conditions</h1></div>
        <p><strong>Synthetic exercise</strong> Fictional stocks and prices · No live signals</p>
      </header>
      <div className={s.layout}>
        <nav className={s.choices} aria-label="Fictional scenarios">
          <h2>Explore scenarios</h2>
          {cases.map((item, i) => <button type="button" key={item.id} aria-pressed={i === index} onClick={() => setIndex(i)}>
            <span aria-hidden="true">{sequence(i)}</span>{item.title}
          </button>)}
        </nav>
        <label className={s.picker}>Explore scenarios
          <select value={index} onChange={e => setIndex(Number(e.target.value))}>
            {cases.map((item, i) => <option value={i} key={item.id}>{sequence(i)} · {item.title}</option>)}
          </select>
        </label>
        <article>
          <div className={s.intro} aria-live="polite" aria-atomic="true">
            <div className={s.heading}>
              <h2>{data.title}</h2>
              <span>Reviewed {time(data.as_of, true)} IST</span>
            </div>
            <p>{data.explanation}</p>
          </div>
          <div className={s.panels}>
            <Movement key={data.id} data={data} />
            <section className={s.context} aria-label="Market context at 09:30">
              <h2>Market at 09:30</h2>
              <dl>
                <div><dt>Direction</dt><dd>{directions[market.direction]}</dd>
                  {market.move_pct != null && <dd>{pct(market.move_pct)} since open</dd>}
                </div>
                <div><dt>High–low range</dt>
                  <dd>{market.range_pct == null ? 'Unavailable' : number(market.range_pct) + '%'}</dd>
                  {market.high_range != null && <dd>{market.high_range ? 'Wide · 1% or more' : 'Below 1%'}</dd>}
                </div>
                <div><dt>Market opening gap</dt><dd>{pct(market.opening_gap_pct)}</dd>
                  <dd>Previous close to open</dd>
                </div>
              </dl>
            </section>
          </div>
          <Comparison data={data} />
        </article>
      </div>
    </div>
  </main>;
}
