import { useEffect, useRef, useState } from 'react';
import data from '../reviewFixtures.json';
import { number, time } from '../format';
import { methodAt, openChart, summarize, vote, type Method, type Trial } from '../reviewTrial';
import { useBlindReview } from '../useBlindReview';
import s from './BlindReview.module.css';

type Chart = (typeof data.rounds)[number]['charts'][number];
const methodName = { desk: 'Desk ranking', distance: 'Distance only' };
const decisions = { useful: 'Worth a look', pass: 'Pass' };
const price = (n: number) => '₹' + number(n);
const side = (c: Chart) => c.direction === 'support' ? 'Support' : 'Resistance';
const duration = (ms: number) => {
  const seconds = Math.floor(ms / 1000);
  return String(Math.floor(seconds / 60)).padStart(2, '0') + ':' + String(seconds % 60).padStart(2, '0');
};

function PricePath({ chart, mini = false }: { chart: Chart; mini?: boolean }) {
  const { closes, level } = chart;
  const low = Math.min(level, ...closes);
  const range = Math.max(level, ...closes) - low;
  const y = (v: number) => 92 - 84 * (v - low) / range;
  const points = closes.map((v, i) => (100 * i / (closes.length - 1)) + ',' + y(v)).join(' ');
  return <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
    {!mini && <>
      {[25, 50, 75].map(n => <line key={n} x1="0" x2="100" y1={n} y2={n} stroke="#293c49" />)}
      <polygon points={'0,100 ' + points + ' 100,100'} fill="#8bbff9" opacity=".06" />
    </>}
    <line x1="0" x2="100" y1={y(level)} y2={y(level)} stroke="#efc078" strokeDasharray={mini ? '3 3' : '5 5'} />
    <polyline points={points} stroke="#9ecfff" strokeWidth={mini ? 1.5 : 2.25}
      strokeLinejoin="round" strokeLinecap="round" fill="none" />
  </svg>;
}

function Evidence({ chart }: { chart: Chart }) {
  const close = chart.closes[chart.closes.length - 1];
  const distance = Math.abs(close - chart.level) / (chart.high - chart.low);
  return <>
    <div className={s.row}>
      <strong>{chart.symbol}</strong><small>20 five-minute closes · IST</small>
    </div>
    <div className={s.legend}>
      <span>Close {price(close)}</span>
      <span>{side(chart)} {price(chart.level)}</span>
    </div>
    <div className={s.plot} role="img"
      aria-label={'Synthetic prices from ' + price(chart.closes[0]) + ' to ' + price(close) +
        ', approaching ' + chart.direction + ' at ' + price(chart.level)}>
      <PricePath chart={chart} />
    </div>
    <div className={s.axis}>{[0, 6, 13, 19].map(i => <span key={i}>{time(data.ends[i])}</span>)}</div>
    <p>Distance to {chart.direction} is <strong>{number(100 * distance, 1)}%</strong> of the previous range
      {' '}({price(chart.low)} – {price(chart.high)}).</p>
    <details><summary>Read the individual closes</summary>
      <dl className={s.prices}>{chart.closes.map((v, i) => <div key={i}>
        <dt>{time(data.ends[i])}</dt><dd>{price(v)}</dd>
      </div>)}</dl>
    </details>
  </>;
}

function Report({ trial, practice }: { trial: Trial; practice: () => void }) {
  const totals = summarize(trial)!;
  const rounds = trial.completed.map((result, i) => {
    const method = methodAt(trial.first, i);
    return { round: i + 1, method, shown: data.rounds[i][method], ...result };
  });
  const report = { mode: data.mode, source: data.source, version: data.version, deskRule: data.rule,
    asOf: data.as_of, attempt: trial.attempt, measure: 'Subjective chart usefulness, visible review time in ms',
    rounds, totals };
  const methods: Method[] = ['desk', 'distance'];
  return <>
    <h3>Your review comparison</h3>
    <p>Each method showed ten fictional charts. “Worth a look” counts your own choices.</p>
    <table className={s.results}>
      <caption>Four rounds · Each chart counts once</caption>
      <thead><tr><th scope="col">Measure</th>{methods.map(m =>
        <th key={m} scope="col">{methodName[m]}</th>)}</tr></thead>
      <tbody>{[
        ['Active time', ...methods.map(m => number(totals[m].ms / 1000, 1) + ' s')],
        ['Charts opened', ...methods.map(m => totals[m].opened)],
        ['Worth a look', ...methods.map(m => totals[m].useful)],
        ['Passed', ...methods.map(m => totals[m].passed)],
        ['Unopened', ...methods.map(m => totals[m].shown - totals[m].opened)],
      ].map(([label, a, b]) => <tr key={label}><th scope="row">{label}</th><td>{a}</td><td>{b}</td></tr>)}</tbody>
    </table>
    <p><strong>Desk ranking</strong> grouped stocks by distance to a prior high or low, then preferred a
      Bollinger Band touch and RSI confirmation. <strong>Distance only</strong> sorted by the exact gap as
      a fraction of the previous range.</p>
    <p>Check whether a quicker review also left more charts unopened. The rounds use different invented
      stocks. This small exercise cannot establish a time saving on real charts or predict returns.</p>
    <details><summary>See each round and your choices</summary>
      {rounds.map(r => <div className={s.audit} key={r.round}>
        <strong>Round {r.round} · {methodName[r.method]} · {number(r.ms / 1000, 1)} s</strong>
        <p>{r.shown.map(symbol => symbol + ' ' + (decisions[r.votes[symbol]] ?? 'Unopened')).join(' · ')}</p>
      </div>)}
      <small>{data.source} · {data.version} · {data.rule} · As of {time(data.as_of, true)} IST</small>
    </details>
    <div className={s.footer}>
      <a className={s.primary} download={'synthetic-review-' + trial.attempt + '.json'}
        href={'data:application/json;charset=utf-8,' + encodeURIComponent(JSON.stringify(report, null, 2))}>
        Save results as JSON
      </a>
      <button onClick={practice}>Practice again</button>
    </div>
    <small>Practice swaps the order and reuses the charts. It stays in memory and leaves your first review untouched.</small>
  </>;
}

export default function BlindReview() {
  const { trial, running, start, stop, update, practice, warning } = useBlindReview(data.rounds);
  const [symbol, setSymbol] = useState('');
  const root = useRef<HTMLElement>(null);
  const index = trial?.completed.length ?? 0;
  const done = index === data.rounds.length;
  const round = data.rounds[index];
  const selection = trial && !done ? round[methodAt(trial.first, index)] : [];
  const charts = selection.map(id => round.charts.find(c => c.symbol === id)!);
  const choice = charts.find(c => c.symbol === symbol);
  const result = trial?.current;
  const voted = Object.keys(result?.votes ?? {}).length;
  const pending = (result?.opened.length ?? 0) - voted;
  const resumed = result && (result.opened.length > 0 || result.ms > 0);
  const isPractice = trial && trial.attempt > 1;

  useEffect(() => {
    if (running || done) {
      root.current?.focus({ preventScroll: true });
      root.current?.scrollIntoView?.({ block: 'start', behavior: 'instant' });
    }
  }, [running, done]);

  return <section className={s.review} ref={root} tabIndex={-1} aria-label="Blind chart review">
    <div className={s.row}>
      <strong className={s.flag}>Synthetic charts · {isPractice ? 'Practice' : 'Blind review'}</strong>
      <div className={s.progress} aria-label="Round progress">
        {data.rounds.map((_, i) => <i key={i} className={i < index ? s.complete : i === index ? s.active : ''} />)}
        <span>{done ? '4 rounds complete' : 'Round ' + (index + 1) + ' of 4'}</span>
      </div>
    </div>
    {warning && <p role="alert">{warning}</p>}
    {done && trial ? <Report trial={trial} practice={practice} /> :
      running && result ? <>
        <div className={s.header}>
          <h3>Which charts deserve another look?</h3>
          <div className={s.row}><span role="timer">{duration(result.ms)}</span>
            <button onClick={() => stop()}>Pause</button></div>
        </div>
        <div className={s.grid}>
          <div className={s.list} role="group" aria-label="Five ranked charts">
            {charts.map((chart, i) => <button key={chart.symbol} aria-pressed={symbol === chart.symbol}
              onClick={() => {
                setSymbol(chart.symbol);
                update(t => openChart(t, chart.symbol));
              }}>
              <span>{i + 1}</span>
              <span><strong>{chart.symbol}</strong><small>{side(chart)}</small></span>
              <span className={s.mini}><PricePath chart={chart} mini /></span>
              <span>{decisions[result.votes[chart.symbol]] ??
                (result.opened.includes(chart.symbol) ? 'Decide' : 'Open')}</span>
            </button>)}
          </div>
          <div className={s.chart}>
            {choice ? <>
              <Evidence key={choice.symbol} chart={choice} />
              <div className={s.votes} role="group" aria-label={'Your decision for ' + symbol}>
                {(['useful', 'pass'] as const).map(value =>
                  <button key={value} aria-pressed={result.votes[symbol] === value}
                    onClick={() => update(t => vote(t, symbol, value))}>{decisions[value]}</button>)}
              </div>
            </> : <div className={s.hint}>
              <strong>Open a chart to inspect it</strong>
              <p>The blue line shows closing prices. The dashed line marks the previous high or low.</p>
              <p>Mark a chart worth a look if you would spend more time studying it. You can leave others unopened.</p>
            </div>}
          </div>
        </div>
        <div className={s.footer}>
          <span role="status">{voted} rated · {5 - result.opened.length} unopened
            {pending > 0 && ' · Rate each open chart to continue'}</span>
          <button className={s.primary} disabled={pending > 0 || !result.opened.length}
            onClick={() => { setSymbol(''); stop(true); }}>
            {index === 3 ? 'Lock and compare' : 'Lock round'}
          </button>
        </div>
      </> : <div className={s.welcome}>
        <div>
          <h3>{resumed ? 'Your review is paused' : index ? 'Round ' + index + ' locked' : 'Which shortlist saves you time?'}</h3>
          <p>{index || resumed ? 'Your choices stay hidden until all four rounds are locked. The timer is paused.' :
            'Try two ways of ranking a watchlist. You’ll see five fictional stocks per round. We’ll reveal the methods at the end.'}</p>
          <button className={s.primary} onClick={start}>
            {resumed ? 'Resume round' : 'Start round ' + (index + 1)} →
          </button>
          <small>{isPractice || warning ? 'This attempt stays in this tab only.' : 'Progress stays in this browser. No Kite or AI calls.'}</small>
        </div>
        <ol>
          <li><strong>Open the charts that catch your eye.</strong><span>Start with at least one per round. Each shows twenty five-minute closes.</span></li>
          <li><strong>Would you study this chart further?</strong><span>Choose “Worth a look” or “Pass” for each chart you open.</span></li>
          <li><strong>Lock your choices.</strong><span>Compare review time and useful finds. This exercise has no trade outcomes.</span></li>
        </ol>
      </div>}
  </section>;
}
