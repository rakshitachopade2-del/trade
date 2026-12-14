import { useEffect, useState } from 'react';
import { number, time } from '../format';
import { trackActivity } from '../activity';
import { useLocalRequest } from '../useLocalRequest';
import {
  getIdeas, getLedger, setAiEnabled, setupNames, sortAnalyses, watchReason,
  type Analysis, type IdeasToday, type LedgerIdea, type Scorecard,
} from '../ideasData';
import AnalysisPanel from './AnalysisPanel';
import { settingsChanged } from '../analysis';
import { reviewLink } from '../stockReviewData';
import styles from './TradeIdeas.module.css';

const engines: Record<string, string> = { 'claude-code': 'Claude', codex: 'ChatGPT' };
const rupees = (n: number | null | undefined) => (n == null ? '—' : '₹' + number(n));
const pct = (n: number | null) => (n == null ? '—' : number(100 * n, 0) + '%');
const signed = (n: number | null, unit: string) => (n == null ? '—' : (n > 0 ? '+' : '') + number(n) + unit);
const setupName = (id: string) => setupNames[id] ?? id;

function AiSwitch({ data }: { data: IdeasToday }) {
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  async function toggle() {
    if (saving) return;  // Stay enabled while saving: a disabled button drops keyboard focus.
    setSaving(true);
    setError('');
    try {
      await trackActivity('AI setting', () => setAiEnabled(!data.ai_enabled));
      window.dispatchEvent(new Event(settingsChanged));
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'The AI setting could not be saved.');
    } finally {
      setSaving(false);
    }
  }
  const engine = (engines[data.engine] ?? data.engine) + ' · ' + (data.model ?? 'default model');
  return (
    <div className={styles.ai}>
      <button type="button" role="switch" aria-checked={data.ai_enabled} aria-busy={saving} onClick={() => void toggle()}
              className={styles.switch}>
        <span aria-hidden="true" className={styles.knob} />AI analysis {data.ai_enabled ? 'on' : 'off'}
      </button>
      <span className={styles.engine}>Engine: {engine}</span>
      {error && <p role="alert" className={styles.error}>{error}</p>}
    </div>
  );
}

function ScoreStrip({ card }: { card: Scorecard }) {
  const c = card.comparison;
  const items: [string, string][] = [
    ['Graded ideas', String(card.ideas)],
    ['Fill rate', pct(card.fill_rate)],
    ['Win rate', pct(card.win_rate)],
    ['Average R', signed(card.average_r, ' R')],
    ['Expectancy', `${signed(card.expectancy_r, ' R')} · ${signed(card.expectancy_net_5bp_pct, '%')} net`],
    ['AI vs rule only', c.count ? `${signed(c.ai_net_5bp_pct, '%')} vs ${signed(c.rule_net_5bp_pct, '%')}` : '—'],
  ];
  return (
    <section className={styles.score} aria-label="Scorecard">
      <dl>
        {items.map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}
      </dl>
      {card.warning && <p className={styles.warning}>{card.warning}{card.ideas < 30 ? ` (${card.ideas} of 30 graded).` : '.'}</p>}
    </section>
  );
}

function Entry({ a }: { a: Analysis }) {
  const entry = a.output!.entry;
  const zone = entry?.zone?.length === 2 ? `${rupees(entry.zone[0])} – ${rupees(entry.zone[1])}` : null;
  return <>{zone ?? 'On trigger'}{entry?.trigger && <small>{entry.trigger}</small>}</>;
}

function IdeaCard({ a }: { a: Analysis }) {
  const o = a.output!;
  const move = o.expected_move_pct?.length === 2 ? `${number(o.expected_move_pct[0], 1)}–${number(o.expected_move_pct[1], 1)}%` : '—';
  const checks = [...new Set([...a.tool_calls.map(c => c.tool), ...o.checks_run])];
  return (
    <article className={styles.card} aria-labelledby={`idea-${a.id}`}>
      <header className={styles.cardHead}>
        <h3 id={`idea-${a.id}`}>{a.symbol}</h3>
        <span className={o.verdict === 'long' ? styles.long : styles.short}>{o.verdict === 'long' ? 'Long' : 'Short'}</span>
        <span className={styles.setup}>{setupName(a.setup)}</span>
        <span className={styles.confidence}>Confidence: {o.confidence}</span>
        {!o.actionable && <span className={styles.watchTag}>Watch only</span>}
      </header>
      {!o.actionable && o.rule_notes?.length ? <p className={styles.note}>{o.rule_notes[o.rule_notes.length - 1]}</p> : null}
      <dl className={styles.levels}>
        <div><dt>Entry</dt><dd><Entry a={a} /></dd></div>
        <div><dt>Stop</dt><dd>{rupees(o.stop)}</dd></div>
        <div><dt>Targets</dt><dd>{o.targets?.length ? o.targets.map(rupees).join(' · ') : '—'}</dd></div>
        <div><dt>Reward to risk</dt><dd>{o.reward_risk == null ? '—' : number(o.reward_risk) + ' : 1'}</dd></div>
        <div><dt>Expected move</dt><dd>{move}</dd></div>
        <div><dt>Timing</dt><dd>{o.expected_time ?? '—'}{o.time_stop && <small>Time stop: {o.time_stop}</small>}</dd></div>
      </dl>
      <div className={styles.reasons}>
        <div><h4>For</h4><ul>{o.reasons_for.slice(0, 3).map(r => <li key={r}>{r}</li>)}</ul></div>
        <div><h4>Against</h4><ul>{o.reasons_against.slice(0, 2).map(r => <li key={r}>{r}</li>)}</ul></div>
      </div>
      {o.invalidated_if && <p className={styles.note}>Invalidated if: {o.invalidated_if}</p>}
      <details className={styles.details}>
        <summary>Checks the AI ran ({checks.length})</summary>
        {checks.length ? <ul>{checks.map(c => <li key={c}>{c}</li>)}</ul> : <p>The AI answered from the evidence pack without extra checks.</p>}
        {o.rule_notes?.length ? <><h4>Rule notes</h4><ul>{o.rule_notes.map(n => <li key={n}>{n}</li>)}</ul></> : null}
        <p>Data up to {time(a.data_cutoff, true)} IST · analysed {time(a.finished_at)} IST by {engines[a.engine] ?? a.engine}</p>
      </details>
      <footer className={styles.links}>
        {a.sources.length
          ? a.sources.map(s => <a key={s.url} href={s.url} target="_blank" rel="noreferrer">{s.label}</a>)
          : <span>No linked sources in the evidence</span>}
        <a href={reviewLink(a.symbol)} className={styles.chart}>Review {a.symbol}</a>
      </footer>
    </article>
  );
}

function emptyMessage(data: IdeasToday, cards: number) {
  if (cards) return null;
  if (!data.run) return 'The ideas worker has not run yet, so no candidates have been checked today.';
  if (data.run.status === 'scanner_failed') return 'Scanner failed. The latest chart scan priced too few stocks to look for ideas.';
  if (data.run.status === 'error') return 'The last ideas cycle stopped with an error. No ideas are shown from it.';
  if (data.run.status.startsWith('no_scan')) return 'No chart scan has been saved today, so no candidates could be checked.';
  if (!data.today.candidates) return 'No candidates passed the filters since 09:45.' + (data.ai_enabled ? '' : ' AI off.');
  if (!data.ai_enabled) return `AI off. ${data.today.candidates} candidates passed the filters, but none are analysed until you switch AI analysis on.`;
  return 'No actionable ideas today. Every analysed candidate is listed under Watch / no trade.';
}

function LedgerView() {
  const { data, error, busy } = useLocalRequest(null, getLedger);
  return (
    <section className={styles.ledger} aria-labelledby="ideas-ledger">
      <h3 id="ideas-ledger">Ledger of past ideas</h3>
      {error && <p role="alert" className={styles.error}>The ledger could not be loaded. {error}</p>}
      {!data && busy && !error && <p className={styles.muted}>Reading the ledger…</p>}
      {data && !data.length && <p className={styles.empty}>No ideas have been recorded yet.</p>}
      {data && data.length > 0 && (
        <div className={styles.tableWrap} tabIndex={0} role="region" aria-label="Past ideas">
          <table>
            <thead><tr><th scope="col">Recorded</th><th scope="col">Stock</th><th scope="col">Side</th><th scope="col">Setup</th>
              <th scope="col">Entry · stop · target</th><th scope="col">Outcome</th><th scope="col">R</th><th scope="col">Net (5 bp)</th></tr></thead>
            <tbody>{data.map(i => <LedgerRow key={i.id} i={i} />)}</tbody>
          </table>
        </div>
      )}
    </section>
  );
}

const exits: Record<string, string> = { target: 'Target hit', stop: 'Stopped out', time: 'Time stop', not_filled: 'Not filled' };

function LedgerRow({ i }: { i: LedgerIdea }) {
  const zone = i.idea.entry?.zone;
  const o = i.outcome;
  return (
    <tr>
      <td>{time(i.recorded_at, true)}</td>
      <th scope="row">{i.symbol}</th>
      <td>{i.direction === 'long' ? 'Long' : 'Short'}</td>
      <td>{setupName(i.setup)}</td>
      <td>{zone?.length === 2 ? `${rupees(zone[0])}–${rupees(zone[1])}` : 'Trigger'} · {rupees(i.idea.stop)} · {rupees(i.idea.targets?.[0])}</td>
      <td>{o ? exits[o.exit_reason] ?? o.exit_reason : 'Open · shown after the time stop'}</td>
      <td>{o ? signed(o.r_multiple, '') : '—'}</td>
      <td>{o ? signed(o.net_5bp_pct, '%') : '—'}</td>
    </tr>
  );
}

export default function TradeIdeas() {
  const { data, error, busy, refresh } = useLocalRequest('Trade ideas', getIdeas, true);
  useEffect(() => {
    window.addEventListener(settingsChanged, refresh);
    return () => window.removeEventListener(settingsChanged, refresh);
  }, [refresh]);
  const { cards, watch } = data ? sortAnalyses(data.analyses) : { cards: [], watch: [] };
  const empty = data && emptyMessage(data, cards.length);
  return (
    <section className={styles.tab} aria-labelledby="ideas-title">
      <div className={styles.head}>
        <div>
          <h2 id="ideas-title">Trade ideas</h2>
          <p className={styles.muted}>Research only. Every trade is placed by you, manually, in the broker terminal.</p>
        </div>
        {data && <AiSwitch data={data} />}
      </div>
      {error && <p role="alert" className={styles.error}>Trade ideas could not be loaded. {error}</p>}
      {!data && busy && !error && <p className={styles.muted}>Reading today's ideas…</p>}
      {data && <>
        <AnalysisPanel job="ideas" label="Trade ideas" block={data.freshness} reload={refresh}
          useAI={data.ai_enabled} note={data.ai_enabled
            ? 'On demand. Reanalyze can use your selected AI subscription for qualifying setups.'
            : 'On demand. AI is off. Reanalyze checks the filters locally.'} />
        <p className={styles.today}>
          Today: {data.today.candidates} candidates · {data.today.analysed} analysed · {data.today.reused} reused from cache · {data.today.ideas} ideas
        </p>
        <ScoreStrip card={data.scorecard} />
        {empty && <p className={styles.empty} role="status">{empty}</p>}
        {cards.length > 0 && <div className={styles.cards}>{cards.map(a => <IdeaCard key={a.id} a={a} />)}</div>}
        <details className={styles.watch}>
          <summary>Watch / no trade ({watch.length})</summary>
          {watch.length
            ? <ul>{watch.map(a => <li key={a.id}><strong>{a.symbol}</strong> <span>{setupName(a.setup)}</span> {watchReason(a)}</li>)}</ul>
            : <p>No candidates were set aside today.</p>}
        </details>
      </>}
      <LedgerView key={data?.freshness?.analysis_finished} />
    </section>
  );
}
