import { useState } from 'react';
import { number, signed, time } from '../format';
import s from './EarningsGapStudy.module.css';

const labels = {
  small_gap: 'Small gap',
  extended: 'Extended',
  little_change: 'Little change',
  partial_retracement: 'Partly retraced',
  fully_retraced: 'Fully retraced',
  unmeasured: 'Unmeasured',
};
type Label = keyof typeof labels;
type Event = {
  symbol: string; period_end: string; released_at: string | null; session_one: string | null;
  gap_pct: number | null; from_open_pct: number | null; close_pct: number | null;
  label: Label; reason: string | null;
};
export type EarningsGapReport = {
  rule: string; study: string; study_rule: string; saved_at: string; study_as_of: string; cutoff: string;
  threshold_pct: number; by_symbol: Record<string, Record<Label | 'releases' | 'measured', number>>;
  events: Event[];
};

const dayFormat = new Intl.DateTimeFormat('en-IN', {
  timeZone: 'Asia/Kolkata', day: '2-digit', month: 'short', year: 'numeric',
});
const date = (day: string | null) => day ? dayFormat.format(new Date(day)) : 'Unknown';

function Move({ label, value }: { label: string; value: number | null }) {
  const color = value && value > 0 ? s.up : value && value < 0 ? s.down : undefined;
  return <div><dt>{label}</dt><dd className={color}>{signed(value)}</dd></div>;
}

function Quarter({ event }: { event: Event }) {
  return <li>
    <div className={s.heading}>
      <h3>Quarter ended {date(event.period_end)}</h3>
      <strong>{labels[event.label]}</strong>
    </div>
    <p>{event.released_at ? 'Released ' + time(event.released_at, true) + ' IST' : 'Release time unknown'}</p>
    <p>First session · {date(event.session_one)}</p>
    <dl>
      <Move label="Opening gap" value={event.gap_pct} />
      <Move label="Open to close" value={event.from_open_pct} />
      <Move label="Close vs prior" value={event.close_pct} />
    </dl>
    {event.label === 'unmeasured' && <p className={s.reason}>
      {event.reason === 'in_session_release'
        ? 'Released during trading. Daily prices cannot isolate the move after the announcement.'
        : event.reason?.replaceAll('_', ' ') || 'Incomplete first session data'}
    </p>}
  </li>;
}

export default function EarningsGapStudy({ report }: { report: EarningsGapReport }) {
  const symbols = Object.keys(report.by_symbol);
  const [selected, setSelected] = useState(symbols[0]);
  const events = report.events.filter(e => e.symbol === selected)
    .sort((a, b) => b.period_end.localeCompare(a.period_end));
  const threshold = number(report.threshold_pct) + '%';
  const measured = report.events.filter(e => e.label !== 'unmeasured');
  const larger = measured.filter(e => e.label !== 'small_gap');
  return <main className={s.page}>
    <div className={s.container}>
      <header className={s.mast}>
        <div><span>Trade Research Desk · Private archive</span>
          <h1>Opening gaps after quarterly results</h1></div>
        <p><strong>Historical sample</strong>Daily study cutoff {time(report.study_as_of, true)} IST</p>
      </header>
      <section className={s.summary} aria-label="First session counts">
        <h2>Where did the first session close?</h2>
        <p>Across {measured.length} measured releases, {larger.length} opened at least {threshold} away from the previous close.
          {' '}Of those, {larger.filter(e => e.label === 'extended').length} extended the gap
          and {larger.filter(e => e.label === 'fully_retraced').length} closed back at or through the previous close.</p>
        <p>Choose a company to inspect each quarter. This small sample cannot establish the cause or predict the next move.</p>
        <table aria-label="First session outcomes by company">
          <thead><tr><th scope="col">Company</th>
            {symbols.map(symbol => <th key={symbol} scope="col">
              <button type="button" aria-pressed={symbol === selected} onClick={() => setSelected(symbol)}>{symbol}</button>
            </th>)}
          </tr></thead>
          <tbody>
            <tr><th scope="row">Measured</th>{symbols.map(symbol => {
              const counts = report.by_symbol[symbol];
              return <td key={symbol}>{counts.measured} of {counts.releases}</td>;
            })}</tr>
            {(Object.keys(labels) as Label[]).map(key => <tr key={key}>
              <th scope="row">{labels[key]}</th>
              {symbols.map(symbol => <td key={symbol}>{report.by_symbol[symbol][key]}</td>)}
            </tr>)}
          </tbody>
        </table>
        <details>
          <summary>How the {threshold} thresholds work</summary>
          <p>The opening gap compares the first open after the release with the previous close. A move smaller than {threshold} in either direction is a small gap.</p>
          <p>For larger gaps, including exactly {threshold}, a finish at or across the previous close is a full retracement. Otherwise, a move of less than {threshold} from open to close counts as little change.</p>
          <p>For the remaining sessions, moving farther in the gap’s direction extended it. Moving back toward the previous close partly retraced it. Only the first session counts. Missing evidence stays unmeasured.</p>
        </details>
      </section>
      <section className={s.events} aria-label="Quarterly history">
        <h2 aria-live="polite">{selected} · {events.length} {events.length === 1 ? 'quarter' : 'quarters'}</h2>
        <p>The gap and final close both use the previous close as the starting point. The middle figure starts at the open.</p>
        <ol>{events.map(event => <Quarter key={event.period_end} event={event} />)}</ol>
      </section>
      <footer>
        <p>Study saved {time(report.saved_at, true)} IST · Archive cutoff {time(report.cutoff, true)} IST</p>
        <p>{report.study} · {report.study_rule} · {report.rule}</p>
      </footer>
    </div>
  </main>;
}
