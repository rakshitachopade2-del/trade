import { useSessionOnly } from '../analysis';
import { Fragment, useCallback, useEffect, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import { captureLink, pinnedCapture, pinnedReview } from '../captureLink';
import { dateLabel, number, safeSourceUrl, signed, time } from '../format';
import { useArchiveRequest } from '../historyData';
import {
  getCatalogue,
  getLiveMoves,
  getMethodsTests,
  getOutcomes,
  getScores,
  getShortlistTests,
  getStrategyScan,
  getOutlierChart,
  trialMethods,
} from '../strategyData';
import type {
  Candidate,
  Catalogue,
  Method,
  LiveMoves,
  Outlier,
  OutlierPriceChart,
  Run,
  StrategyScan,
  TrialMethod,
} from '../strategyData';
import { CatalystReview, NewsSummary } from './CatalystReview';
import { useDeskFeed } from '../workspaceData';
import ArchiveChart from './ArchiveChart';
import TimeframeEvidence from './TimeframeEvidence';
import PaperTests from './PaperTests';
import BlindReview from './BlindReview';
import MoveWindows from './MoveWindows';
import { NewsControls, PriceControls } from './AnalysisPanel';
import { reviewLink } from '../stockReviewData';
import { FrozenStudy } from './Freshness';
import desk from './ResearchDesk.module.css';
import styles from './StrategyResearch.module.css';

const views = {
  overall: 'Overall',
  levels: 'Support & resistance',
  relative: 'Relative moves',
  paper: 'Paper tests',
  blind: 'Blind review',
};
type View = keyof typeof views;
const viewFromHash = (): View => {
  const id = window.location.hash.split('/')[1];
  return id === 'levels' || id === 'relative' || id === 'paper' || id === 'blind' ? id : 'overall';
};
const money = (n: number) => '₹' + number(n);
const period = (run: Run) => dateLabel(run.evaluation_start) + ' – ' + dateLabel(run.evaluation_end);
const title = (method: Method) => views[method === 'levels' ? 'levels' : 'relative'];

function Pending({ error, retry }: { error: string; retry: () => void }) {
  if (!error)
    return (
      <p role="status" className={desk.loading}>
        Reading the local strategy record…
      </p>
    );
  return (
    <div role="alert" className={desk.error}>
      <p>{error}</p>
      <button className={desk.refresh} onClick={retry}>
        Retry
      </button>
    </div>
  );
}

function Comparison({ run }: { run: Run }) {
  const load = useCallback((signal: AbortSignal) => getScores(run, signal), [run]);
  const state = useArchiveRequest('Strategy comparison', load);
  if (!state.result) return <Pending {...state} />;
  const { levels, overreaction: relative } = state.result.summary;
  const paired = state.result.paired_summary;
  const revisits = (visited: number, scored: number) =>
    scored ? `${visited} / ${scored}` : 'No scored picks';
  const rows: [string, ReactNode, ReactNode][] = [
    [
      'Scans with a shortlist',
      `${levels.signals} / ${levels.scans}`,
      `${relative.signals} / ${relative.scans}`,
    ],
    ['Scored first picks', levels.scored, relative.scored],
    [
      'First picks revisiting the level',
      revisits(levels.level_visits, levels.scored),
      revisits(relative.level_visits, relative.scored),
    ],
    [
      'Mean signed stock move',
      signed(levels.mean_signed_move_pct, '%', 4),
      signed(relative.mean_signed_move_pct, '%', 4),
    ],
    [
      'Median signed stock move',
      signed(levels.median_signed_move_pct, '%', 4),
      signed(relative.median_signed_move_pct, '%', 4),
    ],
  ];
  if (levels.distinct_symbol_sessions !== undefined && relative.distinct_symbol_sessions !== undefined) {
    rows.push([
      'Distinct first-pick stock / session pairs',
      levels.distinct_symbol_sessions,
      relative.distinct_symbol_sessions,
    ]);
  }
  if (levels.unknown || relative.unknown) rows.push(['Unknown outcomes', levels.unknown, relative.unknown]);
  return (
    <section className={styles.overall} aria-label="Overall strategy comparison">
      <div className={styles.card}>
        <h3>Historical comparison</h3>
        <table className={styles.table}>
          <caption>First-ranked stock · Five-minute review delay, then a 30-minute observation</caption>
          <thead>
            <tr>
              <th scope="col">Observation</th>
              <th scope="col">{views.levels}</th>
              <th scope="col">{views.relative}</th>
            </tr>
          </thead>
          <tbody>
            {rows.map(([label, a, b]) => (
              <tr key={label}>
                <th scope="row">{label}</th>
                <td>{a}</td>
                <td>{b}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p>
          A positive signed move means the stock rose after a support setup or fell after a resistance
          setup. A level revisit means the stock traded at the watched price.
        </p>
      </div>
      <div className={styles.card}>
        <h3>What the comparison shows</h3>
        <p>
          Of {levels.scans} scans, {paired.paired_signals} produced a shortlist under both rules.
          {paired.paired_signals > 0 && (
            <>
              {' '}
              They ranked the same stock first on {paired.same_first} and different stocks first on{' '}
              {paired.different_first}.
            </>
          )}
        </p>
        {paired.paired_scored > 0 && (
          <p>
            Across those {paired.paired_scored} scored pairs, the mean signed stock move was{' '}
            <strong>{signed(paired.mean_signed_move_pct.levels, '%', 4)}</strong> for support and resistance
            and <strong>{signed(paired.mean_signed_move_pct.overreaction, '%', 4)}</strong> for relative
            moves.
          </p>
        )}
        {relative.signals === 0 && (
          <p>
            The relative-move rule produced no qualifying stock in this study period, so its directional
            performance is unknown.
          </p>
        )}
        <p>
          Each rule’s full-period average uses its own signals. Consecutive scans can repeat a stock. These
          exploratory prices leave option performance, trading costs and the cause of any move unknown.
        </p>
      </div>
    </section>
  );
}

function ShortlistTests() {
  const state = useArchiveRequest('Shortlist studies', getShortlistTests);
  const [method, setMethod] = useState<Method>('levels');
  if (!state.result) return <Pending {...state} />;
  const { studies, missing } = state.result;
  if (!studies.length) return <p>No saved shortlist tests on this computer.</p>;
  const fraction = (n: number | null) => (n === null ? 'Unknown' : number(n, 1) + '%');
  const observations = studies.map((study) => study.primary[method]);
  const moreRevisits = studies.length > 1 && observations.every((m) =>
    m.selected_visit_pct !== null && m.control_visit_pct !== null && m.selected_visit_pct > m.control_visit_pct);
  const directionVaried = observations.some((m) => (m.signed_move_difference_pp ?? 0) > 0) &&
    observations.some((m) => (m.signed_move_difference_pp ?? 0) < 0);
  const rows = [
    ['Price-checked stocks', ...studies.map((s) => (s.symbols.length - s.price_basis_check.excluded_symbols.length) + ' / ' + s.symbols.length)],
    ['Trading sessions', ...studies.map((s) => s.session_count)],
    ['Scans with a scored comparison', ...studies.map((s) => s.primary[method].paired_scans)],
    ['Shortlisted charts revisiting their level', ...studies.map((s) => fraction(s.primary[method].selected_visit_pct))],
    ['Other charts revisiting their level', ...studies.map((s) => fraction(s.primary[method].control_visit_pct))],
    ['Reversal-direction stock move above the comparison group', ...studies.map((s) => signed(s.primary[method].signed_move_difference_pp, ' pp', 3))],
    ...(method === 'levels' ? [
      ['Scans where indicators changed the first pick', ...studies.map((s) => s.ranking.top_one.changed_scans)],
      ['Scans where indicators changed the top five stocks', ...studies.map((s) => s.ranking.top_five.changed_scans)],
    ] : [
      ['Stock-days qualifying at any five-minute scan', ...studies.map((s) => s.cadence.overreaction.distinct_stock_days)],
    ]),
  ];
  return (
    <section className={styles.card} aria-label="Shortlist validation">
      <h3>Does the shortlist find charts worth watching?</h3>
      <p>On new dates, each shortlisted chart was compared with the other eligible stocks at the same time.
        Each session has equal weight. A revisit means the price reached its watched level.</p>
      <div className={styles.controls}>
        <label>Rule under test
          <select value={method} onChange={(e) => setMethod(e.target.value as Method)}>
            <option value="levels">Support &amp; resistance</option>
            <option value="overreaction">Relative moves</option>
          </select>
        </label>
      </div>
      <table className={styles.table}>
        <caption>Up to five charts per scan · Nine separate 30-minute windows per session</caption>
        <thead><tr><th scope="col">Measure</th>{studies.map((s) => (
          <th scope="col" key={s.study}>{new Intl.DateTimeFormat('en-IN', {
            month: 'short', year: 'numeric', timeZone: 'Asia/Kolkata',
          }).format(new Date(s.evaluation_start))}</th>
        ))}</tr></thead>
        <tbody>{rows.map(([label, ...values]) => <tr key={label}><th scope="row">{label}</th>
          {values.map((v, i) => <td key={studies[i].study}>{v}</td>)}</tr>)}</tbody>
      </table>
      {moreRevisits && <p><strong>Shortlisted stocks reached their level more often in each period.</strong>
        {' '}The filter starts with stocks already near the level.</p>}
      {directionVaried && <p>The reversal-direction comparison favored the shortlist in one period and
        the other stocks in another.</p>}
      {observations.every((m) => m.paired_scans === 0) && <p>No scored comparison is available for this rule.</p>}
      <p>The reversal comparison uses the same direction for the shortlisted stock and its comparison
        group. It measures the underlying cash price after a five-minute review delay. Option returns are unknown.</p>
      {missing.length > 0 && <small>Missing local reports · {missing.join(', ')}</small>}
    </section>
  );
}

const trialExplanation: Record<TrialMethod, string> = {
  levels: 'Stocks moving toward the previous session’s high or low from within its range. Support setups are scored upward and resistance setups downward.',
  matched: 'Each approaching stock is paired with another stock near the same side of its own prior range. Its comparison stock is flat or moving away and lies within five percentage points of the same normalized distance.',
  hourly: 'The level approach also requires the latest complete one-hour candle to rise for support or fall for resistance. Its comparison group is the original level shortlist at the same time.',
  opening_range: 'The stock closes above the first 15 minutes’ high and rises, or below their low and falls. Its move is compared with the other eligible stocks in the same direction.',
};

function MethodResults() {
  const request = useArchiveRequest('Method studies', getMethodsTests);
  const [method, setMethod] = useState<TrialMethod>('matched');
  if (!request.result) return <Pending {...request} />;
  const { studies, missing } = request.result;
  if (!studies.length) return <p>No January or March method results have been saved on this computer.</p>;
  const stats = studies.map((s) => s.methods[method]);
  const pairs = method === 'levels' ? [] : studies.map((s) => s.comparisons[method]);
  const percentage = (value: number | null | undefined) => value == null ? 'Unknown' : number(value, 1) + '%';
  const rows: [string, (number | string)[]][] = [
    ['Scans with candidates / scheduled', stats.map((s) => s.candidate_scans + ' / ' + s.scans)],
    ['Scored scans', stats.map((s) => s.scored_scans)],
    ['Contributing sessions', stats.map((s) => s.contributing_days)],
    ['Scored chart observations', stats.map((s) => s.scored_charts)],
    ['Favorable / flat / adverse charts', stats.map((s) => [s.wins, s.flats, s.losses].join(' / '))],
    ['Favorable moves', stats.map((s) => percentage(s.favorable_pct))],
  ];
  if (method === 'levels' || method === 'hourly') {
    rows.push(['Charts revisiting the level', stats.map((s) => percentage(s.revisit_pct))]);
  }
  rows.push(
    ['Average signed stock move', stats.map((s) => signed(s.gross_pct, '%', 3))],
    ['After 0.05% round-trip cost', stats.map((s) => signed(s.net_pct_by_cost_bps['5'], '%', 3))],
    ['After 0.10% round-trip cost', stats.map((s) => signed(s.net_pct_by_cost_bps['10'], '%', 3))],
  );
  if (pairs.length) {
    rows.push(['Scans with scored comparisons', pairs.map((p) => p.paired_scans)],
      ['Sessions with scored comparisons', pairs.map((p) => p.contributing_days)]);
    if (method === 'matched') rows.push(
      ['Approaching charts revisiting the level', pairs.map((p) => percentage(p.selected_revisit_pct))],
      ['Equally near comparison charts revisiting', pairs.map((p) => percentage(p.control_revisit_pct))],
      ['Revisit rate above comparison group', pairs.map((p) => signed(p.revisit_difference_pp ?? null, ' pp', 2))],
    );
    rows.push(['Signed move above comparison group', pairs.map((p) => signed(p.gross_difference_pp, ' pp', 3))]);
  }
  return (
    <section aria-label="January and March method results">
      <div className={styles.controls}>
        <label>Method to compare
          <select value={method} onChange={(e) => setMethod(e.target.value as TrialMethod)}>
            {Object.entries(trialMethods).map(([key, name]) => <option key={key} value={key}>{name}</option>)}
          </select>
        </label>
      </div>
      <p>{trialExplanation[method]}</p>
      <table className={styles.table}>
        <caption>Stock outcomes over 30 minutes after one five-minute review candle</caption>
        <thead><tr><th scope="col">Observation</th>
          {studies.map((s) => <th key={s.period} scope="col">{s.period === 'january' ? 'Jan' : 'Mar'} 2026</th>)}
        </tr></thead>
        <tbody>{rows.map(([label, values]) => (
          <tr key={label}><th scope="row">{label}</th>
            {values.map((value, i) => <td key={studies[i].period}>{value}</td>)}
          </tr>
        ))}</tbody>
      </table>
      <p>A favorable stock move is strictly positive in the rule’s direction. The percentages weight charts
        equally within each scan and scan averages equally within each session, then average the sessions.
        Counts include repeated stocks. The cost scenarios subtract 5 or 10 basis points per observation.
        Actual fills and option returns are unknown.</p>
      {missing.length > 0 && <small>Missing local reports · {missing.join(', ')}</small>}
    </section>
  );
}

function MethodTrials() {
  const [open, setOpen] = useState(false);
  return (
    <details className={desk.details} onToggle={(event) => setOpen(event.currentTarget.open)}>
      <summary>Compare January and March methods</summary>
      {open && <MethodResults />}
    </details>
  );
}

function PriceContext({ chart }: { chart: OutlierPriceChart }) {
  return (
    <div className={styles.priceContext}>
      <h4>{chart.symbol} · Large-move chart</h4>
      <p>
        {chart.level === null
          ? 'A verified prior level is unavailable.'
          : 'Previous session ' +
            (chart.direction === 'support' ? 'low' : 'high') +
            ' ' +
            money(chart.level) +
            ' shown for context.'}
      </p>
      <ArchiveChart setup={chart} bars={chart.bars} />
      <TimeframeEvidence values={chart.timeframes} />
    </div>
  );
}
function LoadOutlierChart({ run, asOf, symbol }: { run: Run; asOf: string; symbol: string }) {
  const load = useCallback(
    (signal: AbortSignal) => getOutlierChart(run, asOf, symbol, signal),
    [run, asOf, symbol],
  );
  const state = useArchiveRequest('Archived outlier chart', load);
  return state.result ? <PriceContext chart={state.result} /> : <Pending {...state} />;
}
function LargeMoves({
  rows,
  basis,
  missing = false,
  sessionOnly,
  comparison,
  run,
  asOf,
}: {
  rows?: Outlier[];
  basis: string;
  missing?: boolean;
  sessionOnly?: boolean;
  comparison?: 'sector' | 'market';
  run?: Run;
  asOf?: string;
}) {
  const [symbol, setSymbol] = useState('');
  const [newsSymbol, setNewsSymbol] = useState('');
  const selected = rows?.find((r) => r.symbol === symbol);
  const heading = run ? 'Large moves before the level filter' : comparison === 'sector'
    ? 'Largest moves versus sector' : 'Largest moves versus Nifty';
  return (
    <section className={styles.outliers} aria-label={heading}>
      <h4>{heading}</h4>
      <p>
        Up to five stocks at least 1 percentage point (pp) above or below {basis} over 30 minutes.
      </p>
      {rows === undefined || missing ? (
        <p>The comparison is unavailable for this scan.</p>
      ) : rows.length ? (
        <table className={styles.table + (comparison ? ' ' + styles.movers : '')}>
          <thead>
            <tr>
              <th scope="col">Stock</th>
              <th scope="col">Stock move</th>
              {comparison ? <>
                <th scope="col" className={comparison === 'sector' ? styles.focus : undefined}>Gap vs sector</th>
                <th scope="col" className={comparison === 'market' ? styles.focus : undefined}>Gap vs Nifty</th>
                <th scope="col" className={styles.newsColumn}>News &amp; filings</th>
              </> : <><th scope="col">Reference</th><th scope="col">Difference</th></>}
            </tr>
          </thead>
          <tbody>
            {rows.map((row, index) => (
              <Fragment key={row.symbol}>
                <tr className={comparison ? styles.mover : undefined}>
                  <th scope="row">
                    {comparison && <span className={styles.position} aria-label={'Rank ' + (index + 1)}>{index + 1}</span>}
                    <strong>{comparison && !sessionOnly ? <a href={reviewLink(row.symbol)} title="Open stock review">{row.symbol}<span aria-hidden="true"> ↗</span></a> : row.symbol}</strong>
                    {comparison && <small>{row.sector ?? 'Sector unavailable'}
                      {row.sector_return_pct != null
                        ? ' · ' + row.sector_peer_count + ' peers averaged ' + signed(row.sector_return_pct)
                        : row.sector ? ' · Too few peers' : ''}</small>}
                    {((run && asOf) || (row.bars && row.bars.length > 0)) && (
                      <button
                        type="button"
                        className={styles.inspect}
                        aria-expanded={symbol === row.symbol}
                        onClick={() => setSymbol(symbol === row.symbol ? '' : row.symbol)}
                      >
                        Inspect {row.symbol} chart
                      </button>
                    )}
                    {row.level_state && (
                      <small>
                        {row.level_detail ||
                          (row.level_state === 'qualified' ? 'At watched level' : 'Outside level rule')}
                      </small>
                    )}
                    {row.quarterly_event && (
                      <small>
                        <a
                          href={safeSourceUrl(row.quarterly_event.source_url) ?? '#earnings'}
                          target="_blank"
                          rel="noreferrer"
                        >
                          Quarterly{' '}
                          {row.quarterly_event.status === 'published'
                            ? 'filing published'
                            : 'meeting ' + row.quarterly_event.status}{' '}
                          · {dateLabel(row.quarterly_event.event_date)}
                        </a>
                      </small>
                    )}
                  </th>
                  <td data-heading="Stock move">{signed(row.stock_return_pct)}</td>
                  {comparison ? <>
                    <td data-heading="Gap vs sector" className={comparison === 'sector' ? styles.focus : undefined}>
                      {row.sector_excess_pp == null ? '—' : signed(row.sector_excess_pp, ' pp')}
                    </td>
                    <td data-heading="Gap vs Nifty" className={comparison === 'market' ? styles.focus : undefined}>
                      {row.excess_pp == null ? '—' : signed(row.excess_pp, ' pp')}
                    </td>
                    <td className={styles.newsColumn}>
                      {row.catalyst ? <button type="button" className={styles.newsButton}
                        aria-expanded={newsSymbol === row.symbol}
                        aria-label={'News for ' + row.symbol}
                        onClick={() => setNewsSymbol(newsSymbol === row.symbol ? '' : row.symbol)}>
                        <NewsSummary catalyst={row.catalyst} />
                      </button> : 'News check unavailable'}
                    </td>
                  </> : <><td>{signed(row.benchmark_return_pct)}</td><td>{signed(row.excess_pp, ' pp')}</td></>}
                </tr>
                {!run && (!comparison || newsSymbol === row.symbol || symbol === row.symbol) && (
                  <tr>
                    <td colSpan={comparison ? 5 : 4}>
                      {(!comparison || newsSymbol === row.symbol) &&
                        <CatalystReview catalyst={row.catalyst} stockReturnPct={row.stock_return_pct} />}
                      {row.symbol === symbol && row.bars?.length ? (
                        <PriceContext chart={{
                          symbol: row.symbol,
                          direction: row.direction ?? 'resistance',
                          level: row.level ?? null,
                          bars: row.bars,
                          timeframes: row.timeframes ?? [],
                        }} />
                      ) : null}
                    </td>
                  </tr>
                )}
              </Fragment>
            ))}
          </tbody>
        </table>
      ) : (
        <p>No observed difference reached this threshold.</p>
      )}
      {selected && run && asOf && (
        <LoadOutlierChart key={selected.symbol + asOf} run={run} asOf={asOf} symbol={selected.symbol} />
      )}
    </section>
  );
}
function RankedMoves({ scan }: { scan: LiveMoves }) {
  const [preference, setPreference] = useState<'sector' | 'market'>('sector');
  const coverage = scan.sector_coverage;
  const market = scan.market.status === 'observed';
  if (!coverage) return <LargeMoves rows={scan.market_outliers} basis={scan.market.name} missing={!market} />;
  const sectors = coverage.compared > 0 && coverage.status !== 'unavailable';
  const sectorFirst = sectors && (!market || preference === 'sector');
  const source = safeSourceUrl(coverage.source_url);
  return <>
    <div className={styles.compare}>
      <div role="group" aria-label="Rank large moves by" className={styles.switcher}>
        <button aria-pressed={sectorFirst} disabled={!sectors} onClick={() => setPreference('sector')}>Sector</button>
        <button aria-pressed={!sectorFirst && market} disabled={!market} onClick={() => setPreference('market')}>Nifty 50</button>
      </div>
      <span>{sectors ? coverage.compared + ' of ' + coverage.total + ' stocks compared with peers'
        : coverage.message + (market ? ' Showing Nifty instead.' : '')}</span>
      <details className={styles.help}>
        <summary>How to read the gaps</summary>
        <p>Subtract the average move of other stocks in the same broad sector from the stock’s move.
          Each peer counts equally. A stock up 3% when its peers are up 1% has a gap of +2 pp.
          We need at least three other stocks with complete data. A dash means the comparison is unavailable.</p>
        <p>The biggest gaps in either direction appear first. Switching to Nifty ranks the stocks against the index.
          A large gap alone does not predict a reversal.</p>
        <p>{source && <a href={source} rel="noreferrer" target="_blank">Nifty 500 sector classifications</a>}
          {coverage.as_of && ' · Checked ' + time(coverage.as_of, true) + ' IST'} · {coverage.rule_version}</p>
      </details>
    </div>
    <LargeMoves sessionOnly={scan.session_only} comparison={sectorFirst ? 'sector' : 'market'} missing={!sectors && !market}
      rows={sectorFirst ? scan.sector_outliers : scan.market_outliers}
      basis={sectorFirst ? 'the average of their sector peers' : scan.market.name} />
  </>;
}

function RollingMoves({ d, panel }: { d: LiveMoves; panel: 'relative' | 'moves' }) {
  const pin = pinnedCapture();
  const reviewPin = pin !== null ? pinnedReview() : null;
  const candidates = [...d.ranked, ...(d.sector_outliers ?? []), ...(d.market_outliers ?? [])];
  const reviewedAt = candidates.find((row) => row.catalyst?.later_review)?.catalyst?.later_review?.as_of;
  return (
    <>
      {(pin !== null || !d.freshness || d.state === 'partial') && <p>{d.message}</p>}
      {d.as_of && <div className={styles.scanLine}>
        {d.bar_end && <strong>{time(new Date(Date.parse(d.bar_end) - 30 * 60_000).toISOString())}–{time(d.bar_end)} IST</strong>}
        <span>{d.peer_universe_size} stocks measured</span>
        <span>{d.market.name} 30-minute move <strong>{signed(d.market.return_pct)}</strong></span>
        {pin === null && !d.session_only && <a href={captureLink(d.as_of, panel)}>Link to this scan</a>}
        {reviewPin !== null ? <span>Evidence cutoff {time(reviewPin, true)} IST</span> :
          !d.session_only && reviewedAt && <a href={captureLink(d.as_of, panel, reviewedAt)}>Link to this review</a>}
      </div>}
      <RankedMoves scan={d} />
      {d.ranked.length > 0 && (
        <>
          <h3>Moves near support or resistance</h3>
          <p>{d.benchmark_name} · {d.qualified} qualifying</p>
          <ol className={styles.reasons}>
            {d.ranked.map((c) => (
              <li key={c.symbol}>
                <strong>{c.symbol}</strong> · {c.direction} {money(c.level)} · Stock{' '}
                {signed(c.stock_return_pct)}, peers {signed(c.benchmark_return_pct)} ({c.peer_count}{' '}
                stocks), difference {signed(c.excess_pp, ' pp')}
                <CatalystReview catalyst={c.catalyst} stockReturnPct={c.stock_return_pct} />
                {c.timeframes && <TimeframeEvidence values={c.timeframes} />}
              </li>
            ))}
          </ol>
        </>
      )}
    </>
  );
}

function LiveRelative({ panel = 'relative' }: { panel?: 'relative' | 'moves' }) {
  const rankings = useRef<HTMLDivElement>(null);
  const pin = pinnedCapture();
  const reviewPin = pin !== null ? pinnedReview() : null;
  const sessionActive = useSessionOnly() && pin === null;
  const load = useCallback((signal: AbortSignal) => getLiveMoves(signal, pin, reviewPin), [pin, reviewPin, sessionActive]);
  const feed = useDeskFeed('Live moves and news', load, pin === null);
  const returnLink = <a href={panel === 'moves' ? '/desk#moves' : '/desk#strategies/relative/live'}>Return to live</a>;
  if (!feed.data)
    return (
      <>
        {pin !== null && returnLink}
        <Pending error={feed.error} retry={feed.refresh} />
      </>
    );
  const d = feed.data;
  const preview = d.opening?.preview;
  return (
    <div className={styles.live}>
      {panel === 'moves' && <div className={styles.quick}>
        <span>Compare stocks with their peers, then check the chart and news.</span>
        {pin === null && d.as_of && !preview && <button type="button" onClick={() => {
          rankings.current?.focus({ preventScroll: true });
          rankings.current?.scrollIntoView({ block: 'start' });
        }}>Jump to movers ↓</button>}
      </div>}
      {pin === null && (!preview || d.session_only) &&
        <PriceControls view="moves" sessionOnly={d.session_only} block={d.freshness} reload={feed.refresh} />}
      {feed.error && <p role="alert" className={desk.error}>{feed.error}</p>}
      {pin !== null && <div className={styles.bar}>
        <strong>Pinned capture</strong> <span>Requested cutoff {time(pin, true)} IST · {returnLink}</span>
        <button className={desk.refresh} onClick={feed.refresh} disabled={feed.busy}>
          {reviewPin !== null ? 'Reload saved review' : 'Check later evidence'}
        </button>
      </div>}
      <div ref={rankings} tabIndex={-1} className={styles.rankings}>
        <MoveWindows scan={d} panel={panel}>
          <RollingMoves d={d} panel={panel} />
        </MoveWindows>
      </div>
      {pin === null && preview && !d.session_only && <NewsControls reload={feed.refresh} />}
      {!d.session_only && !preview && d.state === 'waiting' && (
        <p><a href="/desk#charts">Open the chart scanner</a> to collect market data.</p>
      )}
      <p><a href="#earnings">Quarterly results calendar</a></p>
      <small>Local collector · {d.opening?.rule_version}{!preview && (d.opening ? ' · ' : '') + d.rule_version}</small>
    </div>
  );
}
export function MovesAndNews() {
  return (
    <section className={styles.strategy} aria-label="Live moves and news">
      <div className={styles.intro}>
        <h2>Live moves &amp; news</h2>
      </div>
      <LiveRelative panel="moves" />
    </section>
  );
}
function LiveSection({ method }: { method: Method }) {
  const pin = pinnedCapture();
  const [open, setOpen] = useState(
    method === 'overreaction' && (pin !== null || window.location.hash.endsWith('/live')),
  );
  return (
    <details open={open} className={desk.details} onToggle={(e) => setOpen(e.currentTarget.open)}>
      <summary>
        {method === 'levels'
          ? 'Live support and resistance shortlist'
          : pin !== null
            ? 'Saved relative-move shortlist'
            : 'Live relative-move shortlist'}
      </summary>
      {method === 'levels' ? (
        <p>
          <a href="#charts">Open Chart shortlist</a> for the latest Kite capture.
        </p>
      ) : (
        open && <LiveRelative />
      )}
    </details>
  );
}
function Outcome({
  run,
  method,
  asOf,
  symbol,
}: {
  run: Run;
  method: Method;
  asOf: string;
  symbol: string;
}) {
  const load = useCallback((signal: AbortSignal) => getOutcomes(run, asOf, signal), [run, asOf]);
  const state = useArchiveRequest('Strategy outcomes', load);
  if (!state.result) return <Pending {...state} />;
  const { window_start, window_end } = state.result;
  const result = state.result[method];
  if (!result || result.symbol !== symbol)
    return <p role="alert">The saved outcome could not be matched to this first pick.</p>;
  return (
    <div className={styles.outcome} role="status">
      <h4>
        {symbol} · {time(window_start)}–{time(window_end)} IST
      </h4>
      <p>
        Level revisit{' '}
        <strong>{result.level_visited === null ? 'Unknown' : result.level_visited ? 'Yes' : 'No'}</strong> ·
        Signed stock move <strong>{signed(result.signed_move_pct)}</strong>
      </p>
      {result.available_at && <small>Outcome observable at {time(result.available_at)} IST</small>}
    </div>
  );
}
function StockDetails({ stock, scan }: { stock: Candidate; scan: StrategyScan }) {
  return (
    <div className={styles.stock}>
      <div className={styles.bar}>
        <div>
          <h4>{stock.symbol}</h4>
          <small>
            Prior {stock.direction === 'support' ? 'low' : 'high'} · {dateLabel(stock.previous_session)}
          </small>
        </div>
        <div className={styles.price}>
          <small>Close at cutoff</small>
          <strong>{money(stock.close)}</strong>
        </div>
      </div>
      <ArchiveChart setup={stock} bars={scan.charts[stock.symbol]} />
      <h5>Why it qualified</h5>
      <ul className={styles.reasons}>
        {stock.reasons.map((reason) => (
          <li key={reason}>{reason}</li>
        ))}
      </ul>
      {stock.stock_return_pct !== null && (
        <dl className={styles.metrics}>
          <div>
            <dt>Stock · 30 min</dt>
            <dd>{signed(stock.stock_return_pct)}</dd>
          </div>
          <div>
            <dt>Peers · 30 min</dt>
            <dd>{signed(stock.peer_return_pct)}</dd>
          </div>
          <div>
            <dt>Difference</dt>
            <dd>{signed(stock.relative_move_pp, ' pp')}</dd>
          </div>
        </dl>
      )}
      {stock.peer_symbols.length > 0 && (
        <details className={styles.disclosure}>
          <summary>{stock.peer_count} comparison stocks</summary>
          <p>{stock.peer_symbols.join(', ')}</p>
        </details>
      )}
      <TimeframeEvidence values={stock.timeframes} />
      <small>Stock observation {time(stock.last_available_at, true)} IST</small>
    </div>
  );
}

function ScanContents({ scan, method, run }: { scan: StrategyScan; method: Method; run: Run }) {
  const ranked = scan.ranked[method];
  const [symbol, setSymbol] = useState(ranked[0]?.symbol);
  const [reveal, setReveal] = useState(false);
  const stock = ranked.find((c) => c.symbol === symbol);
  return (
    <>
      <div className={styles.card}>
        <div className={styles.bar}>
          <h3>Blind shortlist</h3>
          <small>Candle cutoff {time(scan.bar_end)} IST</small>
        </div>
        {stock ? (
          <div className={styles.grid}>
            <ol className={styles.picks}>
              {ranked.map((c) => (
                <li key={c.symbol}>
                  <button onClick={() => setSymbol(c.symbol)} aria-pressed={c.symbol === symbol}>
                    <span>{c.rank}</span>
                    <span>
                      <strong>{c.symbol}</strong>
                      <small>
                        {c.direction} · {money(c.level)}
                      </small>
                    </span>
                  </button>
                </li>
              ))}
            </ol>
            <StockDetails stock={stock} scan={scan} />
          </div>
        ) : (
          <p>
            {method === 'overreaction'
              ? 'No stock met both the level and relative-move rules with sufficient peer data'
              : 'No stock qualified under the level rule'}{' '}
            at {time(scan.as_of)} IST.
          </p>
        )}
        {method === 'overreaction' && (
          <LargeMoves rows={scan.outliers} basis="the other cohort stocks" run={run} asOf={scan.as_of} />
        )}
        {ranked.length > 0 && (
          <div className={styles.reveal}>
            <span>
              First pick <strong>{ranked[0].symbol}</strong> · 30-minute outcome
            </span>
            <button className={desk.primary} onClick={() => setReveal(!reveal)}>
              {reveal ? 'Hide outcome' : 'Reveal first-pick outcome'}
            </button>
            {reveal && <Outcome run={run} asOf={scan.as_of} method={method} symbol={ranked[0].symbol} />}
          </div>
        )}
      </div>
      <details className={desk.details}>
        <summary>Stock coverage at this scan</summary>
        <dl className={styles.coverage}>
          {Object.entries(scan.coverage).map(([s, value]) => (
            <div key={s}>
              <dt>{s}</dt>
              <dd>{value.replaceAll('_', ' ')}</dd>
            </div>
          ))}
        </dl>
      </details>
    </>
  );
}
function ScanAt({ asOf, run, method }: { asOf: string; run: Run; method: Method }) {
  const fetch = useCallback((signal: AbortSignal) => getStrategyScan(run, asOf, signal), [run, asOf]);
  const state = useArchiveRequest('Archived strategy scan', fetch);
  return state.result ? (
    <ScanContents scan={state.result} run={run} method={method} />
  ) : (
    <Pending {...state} />
  );
}
function Study({ run, view }: { run: Run; view: View }) {
  const [asOf, setAsOf] = useState(() => {
    const query = new URLSearchParams(window.location.search);
    const stop = query.get('as_of');
    return query.get('cohort') === run.cohort && stop && run.as_of_times.includes(stop)
      ? stop
      : run.as_of_times[0];
  });
  const times = run.as_of_times;
  const index = times.indexOf(asOf);
  const day = asOf.slice(0, 10);
  const dates = [...new Set(times.map((s) => s.slice(0, 10)))];
  const method = view === 'relative' ? 'overreaction' : 'levels';
  const nextSignal = run.signal_times?.[method]?.find((t) => t > asOf);
  const nextOutlier = run.outlier_times?.find((t) => t > asOf);
  return (
    <>
      {view === 'overall' ? (
        <Comparison run={run} />
      ) : (
        <>
          <div className={styles.rule}>
            <h3>{title(method)} rule</h3>
            <p>
              {method === 'levels'
                ? 'A stock must approach the previous regular session’s high or low from inside its range. Rank by proximity, then Bollinger Band and RSI confirmation.'
                : 'Start with stocks approaching the previous session’s level. At resistance, the stock must outperform its peers by at least 1 percentage point over 30 minutes. At support, it must underperform by that amount. Rank by the size of the difference.'}
            </p>
            {method === 'overreaction' && (
              <p>
                The archive uses the equal-weight return of at least three other eligible stocks in this
                cohort. Sector returns, news catalysts and fundamentals are unknown for this test.
              </p>
            )}
          </div>
          <div className={styles.controls}>
            <label>
              Session
              <select
                value={day}
                onChange={(e) => setAsOf(times.find((t) => t.startsWith(e.target.value))!)}
              >
                {dates.map((d) => (
                  <option key={d} value={d}>
                    {dateLabel(d)}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Scan time · IST
              <select value={asOf} onChange={(e) => setAsOf(e.target.value)}>
                {times
                  .filter((t) => t.startsWith(day))
                  .map((t) => (
                    <option key={t} value={t}>
                      {time(t)}
                    </option>
                  ))}
              </select>
            </label>
            <div className={styles.stepper}>
              <button
                className={desk.subButton}
                disabled={index < 1}
                onClick={() => setAsOf(times[index - 1])}
              >
                Previous scan
              </button>
              <button
                className={desk.subButton}
                disabled={index >= times.length - 1}
                onClick={() => setAsOf(times[index + 1])}
              >
                Next scan
              </button>
            </div>
            <details className={styles.jump}>
              <summary>Jump to an archived signal</summary>
              <p>
                These shortcuts select later observations by signal. Use Previous scan and Next scan for
                chronological review.
              </p>
              <div className={styles.stepper}>
                {run.signal_times && (
                  <button
                    className={desk.subButton}
                    disabled={!nextSignal}
                    onClick={() => {
                      if (nextSignal) setAsOf(nextSignal);
                    }}
                  >
                    Next qualifying scan
                  </button>
                )}
                {view === 'relative' && run.outlier_times && (
                  <button
                    className={desk.subButton}
                    disabled={!nextOutlier}
                    onClick={() => {
                      if (nextOutlier) setAsOf(nextOutlier);
                    }}
                  >
                    Next large move
                  </button>
                )}
              </div>
            </details>
          </div>
          <ScanAt key={view + asOf} asOf={asOf} run={run} method={method} />
        </>
      )}
      <details className={desk.details}>
        <summary>Archive sources and timing</summary>
        <p>{run.sources.join(' · ')}</p>
        <p>{run.availability}</p>
        <p>
          Rule versions · {run.rule_versions.levels} · {run.rule_versions.overreaction}
        </p>
        <p>Archive revision · {run.archive_revision}</p>
        <p>
          Local run · {run.fingerprint} · Recorded {time(run.recorded_at, true)} IST
        </p>
      </details>
    </>
  );
}
function SavedStudy({ data, view }: { data: Catalogue; view: View }) {
  const [cohort, setCohort] = useState(
    () =>
      data.cohorts.find((r) => r.cohort === new URLSearchParams(window.location.search).get('cohort'))
        ?.cohort ??
      data.cohorts.find((r) => r.cohort === 'november')?.cohort ??
      data.cohorts[0]?.cohort,
  );
  const [fingerprint, setFingerprint] = useState('');
  const selected = data.cohorts.find((c) => c.cohort === cohort);
  const schedules =
    selected?.versions?.filter((r, i, all) => all.findIndex((v) => v.cadence === r.cadence) === i) ?? [];
  const run = schedules.find((r) => r.fingerprint === fingerprint) ?? selected;
  if (!run)
    return (
      <div className={styles.card}>
        <h3>No saved historical comparisons</h3>
        <p>Build the study from the local archives to review its scans here.</p>
        <code>.venv/bin/python -m backend.app.strategy_store</code>
      </div>
    );
  return (
    <>
      <div className={styles.controls}>
        <label>
          Archived study period
          <select
            value={cohort}
            onChange={(e) => {
              setCohort(e.target.value as Run['cohort']);
              setFingerprint('');
            }}
          >
            {data.cohorts.map((r) => (
              <option key={r.cohort} value={r.cohort}>
                {period(r)}
              </option>
            ))}
          </select>
        </label>
        {schedules.length > 1 && (
          <label>
            Scan schedule
            <select value={run.fingerprint} onChange={(e) => setFingerprint(e.target.value)}>
              {schedules.map((version) => (
                <option key={version.fingerprint} value={version.fingerprint}>
                  {version.cadence === 'five_minute' ? 'Every five minutes' : 'Four scans a day'} ·{' '}
                  {version.as_of_times.length} scans
                </option>
              ))}
            </select>
          </label>
        )}
      </div>
      {data.missing_cohorts.length > 0 && (
        <p className={styles.muted}>Missing local studies · {data.missing_cohorts.join(', ')}</p>
      )}
      <Study key={run.fingerprint} run={run} view={view} />
    </>
  );
}
function ArchivedStudies({ view }: { view: Exclude<View, 'paper' | 'blind'> }) {
  const state = useArchiveRequest('Strategy catalogue', getCatalogue);
  return (
    <>
      {view === 'overall' && <><ShortlistTests /><MethodTrials /></>}
      {view !== 'overall' && (
        <LiveSection key={view} method={view === 'levels' ? 'levels' : 'overreaction'} />
      )}
      {state.result ? <SavedStudy data={state.result} view={view} /> : <Pending {...state} />}
    </>
  );
}
export default function StrategyResearch() {
  const [view, setView] = useState<View>(viewFromHash);
  useEffect(() => {
    const change = () => setView(viewFromHash());
    window.addEventListener('hashchange', change);
    return () => window.removeEventListener('hashchange', change);
  }, []);
  return (
    <section className={styles.strategy} aria-label="Strategy research">
      <div className={styles.intro}>
        <h2>Strategy research</h2>
        {view !== 'paper' && view !== 'blind' && <p>
          Compare the same archived stock scans across two rules. Explore a shortlist before revealing what
          happened.
        </p>}
      </div>
      <nav className={styles.methods} aria-label="Strategy methods">
        {Object.entries(views).map(([id, label]) => (
          <a key={id} href={'#strategies/' + id} aria-current={id === view ? 'page' : undefined}>
            {label}
          </a>
        ))}
      </nav>
      {view === 'blind' ? <BlindReview /> :
        view === 'paper' ? <PaperTests /> : <><FrozenStudy /><ArchivedStudies view={view} /></>}
    </section>
  );
}
