import { captureQuery } from './captureLink';
import { validCatalyst, type CatalystRow } from './catalystData';
import type { OpeningNewsData } from './openingNews';
import type { Candle, Cohort, Setup } from './historyData';
import { readFreshness, type Freshness } from './freshness';

export type Method = 'levels' | 'overreaction';
export interface Run {
  cohort: Cohort;
  fingerprint: string;
  recorded_at: string;
  evaluation_start: string;
  evaluation_end: string;
  sources: string[];
  availability: string;
  archive_revision: string;
  rule_versions: Record<Method, string>;
  as_of_times: string[];
  signal_times?: Record<Method, string[]>;
  outlier_times?: string[];
}
export interface SavedRun extends Run {
  cadence?: 'hourly' | 'five_minute';
  scan_count?: number;
}
export interface Catalogue {
  cohorts: (Run & { versions?: SavedRun[] })[];
  missing_cohorts: string[];
}
export interface Score {
  scans: number;
  signals: number;
  scored: number;
  level_visits: number;
  mean_signed_move_pct: number | null;
  median_signed_move_pct: number | null;
  unknown: number;
  distinct_symbol_sessions?: number;
}
export interface Comparison {
  summary: Record<Method, Score>;
  paired_summary: {
    paired_signals: number;
    same_first: number;
    different_first: number;
    paired_scored: number;
    mean_signed_move_pct: Record<Method, number | null>;
  };
}
interface HoldoutMethod {
  paired_scans: number;
  selected_visit_pct: number | null;
  control_visit_pct: number | null;
  signed_move_difference_pp: number | null;
}
interface Holdout {
  study: string;
  evaluation_start: string;
  evaluation_end: string;
  session_count: number;
  symbols: string[];
  price_basis_check: { excluded_symbols: string[] };
  primary: Record<Method, HoldoutMethod>;
  cadence: { overreaction: { distinct_stock_days: number } };
  ranking: { top_one: { changed_scans: number }; top_five: { changed_scans: number } };
}
export const trialMethods = {
  levels: 'Level approach',
  matched: 'Approach at a matched distance',
  hourly: 'One-hour confirmation',
  opening_range: 'Opening-range continuation',
} as const;
export type TrialMethod = keyof typeof trialMethods;
type ComparedMethod = Exclude<TrialMethod, 'levels'>;
interface MethodStats {
  scans: number;
  candidate_scans: number;
  scored_scans: number;
  scored_charts: number;
  contributing_days: number;
  wins: number;
  flats: number;
  losses: number;
  favorable_pct: number | null;
  revisit_pct: number | null;
  gross_pct: number | null;
  net_pct_by_cost_bps: Record<'0' | '5' | '10', number | null>;
}
interface MatchedStats {
  paired_scans: number;
  contributing_days: number;
  gross_difference_pp: number | null;
  revisit_difference_pp?: number | null;
  selected_revisit_pct?: number | null;
  control_revisit_pct?: number | null;
}
interface MethodStudy {
  period: 'january' | 'march';
  evaluation_start: string;
  evaluation_end: string;
  methods: Record<TrialMethod, MethodStats>;
  comparisons: Record<ComparedMethod, MatchedStats>;
}
export interface Timeframe {
  label: string;
  status: 'available' | 'unknown';
  bar_start: string | null;
  bar_end: string | null;
  available_at: string | null;
  return_pct: number | null;
  reason: string;
}
export interface Candidate extends Setup {
  rank: number;
  stock_return_pct: number | null;
  peer_return_pct: number | null;
  relative_move_pp: number | null;
  peer_count: number;
  peer_symbols: string[];
  reasons: string[];
  timeframes: Timeframe[];
}
export interface OutlierPriceChart {
  symbol: string;
  direction: 'support' | 'resistance';
  level: number | null;
  bars: Candle[];
  timeframes: Timeframe[];
}
export interface Outlier extends CatalystRow {
  bars?: Candle[];
  direction?: 'support' | 'resistance';
  level?: number | null;
  timeframes?: Timeframe[];
  symbol: string;
  stock_return_pct: number;
  benchmark_return_pct: number | null;
  excess_pp: number | null;
  sector?: string | null;
  sector_return_pct?: number | null;
  sector_excess_pp?: number | null;
  sector_peer_count?: number | null;
  level_state?: string;
  level_detail?: string;
  quarterly_event?: { status: string; event_date: string; source_url: string } | null;
}
export interface StrategyScan {
  outliers?: Outlier[];
  as_of: string;
  bar_end: string;
  coverage: Record<string, string>;
  ranked: Record<Method, Candidate[]>;
  charts: Record<string, Candle[]>;
}
export interface PickOutcome {
  symbol: string;
  level_visited: boolean | null;
  signed_move_pct: number | null;
  available_at: string | null;
}
export type Outcomes = {
  window_start: string;
  window_end: string;
} & Record<Method, PickOutcome | null>;
export type OpeningPeriod = 'gap' | 'since_open' | 'first_15';
export interface OpeningRow {
  news?: OpeningNewsData | null;
  symbol: string;
  stock_return_pct: number;
  sector: string | null;
  sector_return_pct: number | null;
  sector_excess_pp: number | null;
  sector_peer_count: number;
  start: string | null;
  start_price: number;
  end_price: number;
  available_at: string;
  quote_at?: string;
  last_trade_at?: string;
}
export interface OpeningWindow {
  evidence_at?: string | null;
  status: 'available' | 'waiting' | 'unavailable';
  message: string;
  as_of: string | null;
  start: string | null;
  end: string | null;
  total: number;
  compared: number;
  over_1pp: number;
  sector_top: OpeningRow[];
  stock_top: OpeningRow[];
  sector_as_of: string | null;
  sector_source: string;
  sector_sha256: string | null;
}
export interface OpeningMoves {
  preview?: boolean;
  rule_version: string;
  source: string;
  windows: Record<OpeningPeriod, OpeningWindow>;
}
export interface LiveMoves {
  session_only?: boolean;
  opening?: OpeningMoves | null;
  sector_outliers?: Outlier[];
  sector_coverage?: {
    status: 'available' | 'partial' | 'unavailable';
    compared: number;
    total: number;
    as_of: string | null;
    source_url: string;
    rule_version: string;
    message: string;
  };
  market_outliers?: Outlier[];
  freshness?: Freshness | null;
  state: 'waiting' | 'current' | 'closed' | 'stale' | 'partial';
  as_of: string | null;
  bar_end: string | null;
  rule_version: string;
  benchmark_name: string;
  peer_universe_size: number;
  qualified: number;
  ranked: (CatalystRow & {
    symbol: string;
    direction: string;
    level: number;
    stock_return_pct: number;
    benchmark_return_pct: number;
    excess_pp: number;
    peer_count: number;
    timeframes?: Timeframe[];
  })[];
  message: string;
  market: { status: 'observed' | 'unknown'; name: string; return_pct: number | null };
}

const obj = (v: unknown): v is Record<string, unknown> =>
  typeof v === 'object' && v !== null && !Array.isArray(v);
const text = (v: unknown): v is string => typeof v === 'string';
const strings = (v: unknown): v is string[] => Array.isArray(v) && v.every(text);
const num = (v: unknown): v is number => typeof v === 'number' && Number.isFinite(v);
const count = (v: unknown): v is number => num(v) && Number.isSafeInteger(v) && v >= 0;
const maybeNum = (v: unknown) => num(v) || v === null;
const stamp = (v: unknown): v is string =>
  text(v) && /(?:Z|[+-]\d\d:\d\d)$/.test(v) && Number.isFinite(Date.parse(v));
const day = (v: unknown): v is string =>
  text(v) && /^\d{4}-\d{2}-\d{2}$/.test(v) && Number.isFinite(Date.parse(v));
const methodKeys: Method[] = ['levels', 'overreaction'];
const invalid = () => new Error('The local strategy record is incomplete or inconsistent.');

async function read(path: string, signal: AbortSignal): Promise<unknown> {
  const response = await fetch(path, {
    signal,
    cache: 'no-store',
    headers: { Accept: 'application/json' },
  });
  if (!response.ok) {
    throw new Error(
      response.status === 503
        ? 'The local strategy data is unavailable.'
        : `Could not read the local strategy data (HTTP ${response.status}).`,
    );
  }
  return response.json();
}

export async function getShortlistTests(signal: AbortSignal) {
  const data = await read('/api/research/shortlist-tests', signal);
  if (!obj(data) || !Array.isArray(data.studies) || !strings(data.missing_periods)) throw invalid();
  for (const study of data.studies) {
    if (!obj(study) || !text(study.study) || !day(study.evaluation_start) || !day(study.evaluation_end) ||
        !count(study.session_count) || !strings(study.symbols) || !obj(study.price_basis_check) ||
        !strings(study.price_basis_check.excluded_symbols) || !obj(study.primary) ||
        !obj(study.cadence) || !obj(study.cadence.overreaction) || !count(study.cadence.overreaction.distinct_stock_days) ||
        !obj(study.ranking) || !obj(study.ranking.top_one) || !count(study.ranking.top_one.changed_scans) ||
        !obj(study.ranking.top_five) || !count(study.ranking.top_five.changed_scans)) throw invalid();
    for (const method of methodKeys) {
      const m = study.primary[method];
      if (!obj(m) || !count(m.paired_scans) || !maybeNum(m.selected_visit_pct) ||
          !maybeNum(m.control_visit_pct) || !maybeNum(m.signed_move_difference_pp)) throw invalid();
    }
  }
  return { studies: data.studies as Holdout[], missing: data.missing_periods };
}
export async function getMethodsTests(signal: AbortSignal) {
  const data = await read('/api/research/methods-tests', signal);
  if (!obj(data) || !Array.isArray(data.studies) || !strings(data.missing_periods)) throw invalid();
  const periods = new Set<string>();
  for (const s of data.studies) {
    if (!obj(s) || (s.period !== 'january' && s.period !== 'march') || periods.has(s.period) ||
        !day(s.evaluation_start) || !day(s.evaluation_end) || s.evaluation_start > s.evaluation_end ||
        !obj(s.methods) || !obj(s.comparisons)) throw invalid();
    periods.add(s.period);
    for (const key of Object.keys(trialMethods)) {
      const m = s.methods[key];
      if (!obj(m) || !count(m.scans) || !count(m.candidate_scans) || !count(m.scored_scans) ||
          !count(m.scored_charts) || !count(m.contributing_days) || !count(m.wins) ||
          !count(m.flats) || !count(m.losses) || m.wins + m.flats + m.losses !== m.scored_charts ||
          m.scored_scans > m.candidate_scans || m.candidate_scans > m.scans ||
          !maybeNum(m.favorable_pct) || !maybeNum(m.revisit_pct) || !maybeNum(m.gross_pct) ||
          !obj(m.net_pct_by_cost_bps)) throw invalid();
      const net = m.net_pct_by_cost_bps;
      if (!['0', '5', '10'].every((cost) => maybeNum(net[cost]))) throw invalid();
      if (key !== 'levels') {
        const pair = s.comparisons[key];
        if (!obj(pair) || !count(pair.paired_scans) || !count(pair.contributing_days) ||
            !maybeNum(pair.gross_difference_pp) ||
            (key !== 'opening_range' && ![pair.revisit_difference_pp, pair.selected_revisit_pct,
              pair.control_revisit_pct].every(maybeNum)))
          throw invalid();
      }
    }
  }
  return { studies: data.studies as MethodStudy[], missing: data.missing_periods };
}
function validRun(r: unknown) {
  if (
    !obj(r) ||
    !['october', 'november'].includes(String(r.cohort)) ||
    !text(r.fingerprint) ||
    !stamp(r.recorded_at) ||
    !day(r.evaluation_start) ||
    !day(r.evaluation_end) ||
    !strings(r.sources) ||
    !text(r.availability) ||
    !text(r.archive_revision) ||
    !obj(r.rule_versions) ||
    !text(r.rule_versions.levels) ||
    !text(r.rule_versions.overreaction) ||
    !Array.isArray(r.as_of_times) ||
    !r.as_of_times.length ||
    !r.as_of_times.every(stamp)
  )
    return false;
  const times = new Set(r.as_of_times);
  if (
    r.outlier_times !== undefined &&
    (!strings(r.outlier_times) || !r.outlier_times.every((t) => times.has(t)))
  )
    return false;
  if (r.signal_times === undefined) return true;
  const signals = r.signal_times;
  return (
    obj(signals) &&
    methodKeys.every((k) => {
      const values = signals[k];
      return strings(values) && values.every((t) => times.has(t));
    })
  );
}
export async function getCatalogue(signal: AbortSignal): Promise<Catalogue> {
  const v = await read('/api/strategies', signal);
  if (
    !obj(v) ||
    !strings(v.missing_cohorts) ||
    !Array.isArray(v.cohorts) ||
    !v.cohorts.every(
      (r) =>
        validRun(r) &&
        (r.versions === undefined || (Array.isArray(r.versions) && r.versions.every(validRun))),
    )
  )
    throw invalid();
  return v as unknown as Catalogue;
}
async function runRead(run: Run, endpoint: string, signal: AbortSignal, asOf?: string, symbol?: string) {
  const query = new URLSearchParams({ run_id: run.fingerprint });
  if (asOf) query.set('as_of', asOf);
  if (symbol) query.set('symbol', symbol);
  const v = await read(`/api/strategies/${run.cohort}/${endpoint}?${query}`, signal);
  if (!obj(v) || v.fingerprint !== run.fingerprint || v.cohort !== run.cohort || (asOf && v.as_of !== asOf))
    throw invalid();
  return v;
}
export async function getScores(run: Run, signal: AbortSignal): Promise<Comparison> {
  const { summary, paired_summary: paired } = await runRead(run, 'summary', signal);
  if (
    !obj(summary) ||
    !methodKeys.every((k) => {
      const m = summary[k];
      return (
        obj(m) &&
        count(m.scans) &&
        count(m.signals) &&
        count(m.scored) &&
        count(m.level_visits) &&
        count(m.unknown) &&
        m.scans >= m.signals &&
        m.signals >= m.scored &&
        m.scored >= m.level_visits &&
        maybeNum(m.mean_signed_move_pct) &&
        maybeNum(m.median_signed_move_pct)
      );
    })
  )
    throw invalid();
  if (
    !obj(paired) ||
    !count(paired.paired_signals) ||
    !count(paired.same_first) ||
    !count(paired.different_first) ||
    !count(paired.paired_scored) ||
    paired.same_first + paired.different_first !== paired.paired_signals ||
    !obj(paired.mean_signed_move_pct) ||
    !maybeNum(paired.mean_signed_move_pct.levels) ||
    !maybeNum(paired.mean_signed_move_pct.overreaction)
  )
    throw invalid();
  return { summary, paired_summary: paired } as unknown as Comparison;
}

export function validContext(v: unknown, cutoff: number, asOf: number) {
  if (!obj(v) || !text(v.label) || !text(v.reason)) return false;
  if (v.status === 'unknown') return v.return_pct === null;
  return (
    v.status === 'available' &&
    num(v.return_pct) &&
    stamp(v.bar_start) &&
    stamp(v.bar_end) &&
    stamp(v.available_at) &&
    Date.parse(v.bar_end) <= Date.parse(v.available_at) &&
    Date.parse(v.available_at) <= asOf &&
    Date.parse(v.bar_start) < Date.parse(v.bar_end) &&
    Date.parse(v.bar_end) <= cutoff
  );
}
function validCandidate(v: unknown, cutoff: number, asOf: number) {
  return (
    obj(v) &&
    text(v.symbol) &&
    count(v.rank) &&
    v.rank > 0 &&
    ['support', 'resistance'].includes(String(v.direction)) &&
    num(v.close) &&
    num(v.level) &&
    num(v.distance_fraction) &&
    num(v.rsi) &&
    typeof v.bb_confirmed === 'boolean' &&
    typeof v.rsi_confirmed === 'boolean' &&
    strings(v.reasons) &&
    day(v.previous_session) &&
    stamp(v.last_available_at) &&
    Date.parse(v.last_available_at) <= asOf &&
    text(v.source) &&
    maybeNum(v.stock_return_pct) &&
    maybeNum(v.peer_return_pct) &&
    maybeNum(v.relative_move_pp) &&
    count(v.peer_count) &&
    strings(v.peer_symbols) &&
    Array.isArray(v.timeframes) &&
    v.timeframes.every((f) => validContext(f, cutoff, asOf))
  );
}
export async function getStrategyScan(run: Run, asOf: string, signal: AbortSignal): Promise<StrategyScan> {
  const v = await runRead(run, 'scan', signal, asOf);
  if (
    !obj(v.coverage) ||
    !Object.values(v.coverage).every(text) ||
    !stamp(v.bar_end) ||
    Date.parse(v.bar_end) > Date.parse(asOf) ||
    !obj(v.ranked) ||
    !obj(v.charts)
  )
    throw invalid();
  const rankings = v.ranked,
    charts = v.charts;
  const cutoff = Date.parse(v.bar_end),
    observed = Date.parse(asOf);
  for (const key of methodKeys) {
    const list = rankings[key];
    if (!Array.isArray(list) || list.length > 5 || !list.every((c) => validCandidate(c, cutoff, observed)))
      throw invalid();
    for (const item of list) {
      const bars = charts[item.symbol];
      if (!validBars(bars, cutoff, observed)) throw invalid();
    }
  }
  if (!validOutliers(v.outliers, cutoff, observed) ||
      (Array.isArray(v.outliers) && v.outliers.some(r => !validCatalyst(r.catalyst, r.symbol, observed)))) throw invalid();
  return v as unknown as StrategyScan;
}
export async function getOutcomes(run: Run, asOf: string, signal: AbortSignal): Promise<Outcomes> {
  const v = await runRead(run, 'reveal', signal, asOf);
  if (
    !stamp(v.window_start) ||
    !stamp(v.window_end) ||
    Date.parse(v.window_start) <= Date.parse(asOf) ||
    Date.parse(v.window_end) <= Date.parse(v.window_start) ||
    !methodKeys.every((k) => {
      const m = v[k];
      return (
        m === null ||
        (obj(m) &&
          text(m.symbol) &&
          (m.level_visited === null || typeof m.level_visited === 'boolean') &&
          maybeNum(m.signed_move_pct) &&
          (stamp(m.available_at) || m.available_at === null))
      );
    })
  )
    throw invalid();
  return v as unknown as Outcomes;
}
export async function getLiveMoves(signal: AbortSignal, captureAt?: string | null, reviewAt?: string | null): Promise<LiveMoves> {
  const v = await read('/api/workspace/relative-moves' + captureQuery(captureAt, reviewAt), signal);
  if (
    !obj(v) ||
    (v.session_only !== undefined && typeof v.session_only !== 'boolean') ||
    (captureAt != null && v.session_only === true) ||
    !['waiting', 'current', 'closed', 'stale', 'partial'].includes(String(v.state)) ||
    !(v.as_of === null || stamp(v.as_of)) ||
    (captureAt != null && v.as_of !== null && !(Date.parse(v.as_of) <= Date.parse(captureAt))) ||
    !(v.bar_end === null || stamp(v.bar_end)) ||
    !text(v.rule_version) ||
    !text(v.benchmark_name) ||
    !count(v.peer_universe_size) ||
    !count(v.qualified) ||
    !text(v.message) ||
    !obj(v.market) ||
    !['unknown', 'observed'].includes(String(v.market.status)) ||
    !text(v.market.name) ||
    (v.market.status === 'observed' ? !num(v.market.return_pct) : v.market.return_pct !== null) ||
    (v.state !== 'waiting' &&
      !(stamp(v.as_of) && stamp(v.bar_end) && Date.parse(v.bar_end) <= Date.parse(v.as_of))) ||
    !Array.isArray(v.ranked) ||
    v.ranked.length > 5 ||
    !v.ranked.every(
      (c) =>
        obj(c) &&
        text(c.symbol) &&
        ['support', 'resistance'].includes(String(c.direction)) &&
        [c.level, c.stock_return_pct, c.benchmark_return_pct, c.excess_pp].every(num) &&
        count(c.peer_count) &&
        (c.timeframes === undefined ||
          (Array.isArray(c.timeframes) &&
            stamp(v.bar_end) &&
            c.timeframes.every((f) =>
              validContext(f, Date.parse(v.bar_end as string), Date.parse(String(v.as_of))),
            ))),
    )
  )
    throw invalid();
  const observed = Date.parse(String(v.as_of));
  const cutoff = Date.parse(String(v.bar_end));
  const coverage = v.sector_coverage;
  if ((v.opening != null && !validOpening(v.opening, cutoff, observed, captureAt)) ||
      !validOutliers(v.market_outliers, cutoff, observed) ||
      !validOutliers(v.sector_outliers, cutoff, observed, true) ||
      (coverage !== undefined && (!obj(coverage) || !Array.isArray(v.sector_outliers) ||
        !['available', 'partial', 'unavailable'].includes(String(coverage.status)) ||
        !count(coverage.compared) || !count(coverage.total) || coverage.compared > coverage.total ||
        (coverage.as_of !== null && !stamp(coverage.as_of)) || !text(coverage.source_url) ||
        !text(coverage.rule_version) || !text(coverage.message)))) throw invalid();
  for (const row of [...v.ranked, ...(Array.isArray(v.market_outliers) ? v.market_outliers : []),
    ...(Array.isArray(v.sector_outliers) ? v.sector_outliers : [])]) {
    if (!validCatalyst(row.catalyst, row.symbol, observed, reviewAt)) row.catalyst = null;
  }
  v.freshness = readFreshness(v.freshness);
  return v as unknown as LiveMoves;
}

function validOpening(value: unknown, cutoff: number, observed: number, pin?: string | null) {
  if (!obj(value) || !text(value.rule_version) || !text(value.source) || !obj(value.windows) ||
      !(value.preview === undefined || typeof value.preview === 'boolean')) return false;
  const preview = value.preview === true;
  const limit = preview ? (pin ? Date.parse(pin) : Date.now()) : observed;
  const windows = value.windows;
  return ['gap', 'since_open', 'first_15'].every(key => {
    const w = windows[key];
    if (!obj(w) || !['available', 'waiting', 'unavailable'].includes(String(w.status)) ||
        !text(w.message) || !text(w.sector_source) || !(w.sector_sha256 === null || text(w.sector_sha256)) ||
        !count(w.total) || !count(w.compared) || w.compared > w.total || !count(w.over_1pp) ||
        w.over_1pp > w.compared || !Array.isArray(w.sector_top) || !Array.isArray(w.stock_top) ||
        ![w.as_of, w.start, w.end, w.sector_as_of].every(t => t === null || stamp(t))) return false;
    if (w.status !== 'available') return !w.total && !w.sector_top.length && !w.stock_top.length;
    if (!w.total || !stamp(w.as_of) || !stamp(w.end) || !(Date.parse(w.as_of) <= limit) ||
        !(Date.parse(w.end) <= (preview ? limit : cutoff)) || Date.parse(w.end) > Date.parse(w.as_of) ||
        (preview && (key === 'first_15' || Date.parse(w.end) !== Date.parse(w.as_of))) ||
        (key !== 'gap' && !stamp(w.start)) || (w.compared && !stamp(w.sector_as_of)) ||
        (stamp(w.sector_as_of) && Date.parse(w.sector_as_of) > Date.parse(w.as_of))) return false;
    const end = Date.parse(w.end), asOf = Date.parse(w.as_of);
    if (stamp(w.start) && Date.parse(w.start) > end) return false;
    function validRow(r: unknown, sector: boolean) {
      return obj(r) && text(r.symbol) && num(r.stock_return_pct) &&
        ((preview && key === 'gap' && r.start === null) ||
          (stamp(r.start) && Date.parse(r.start) <= end)) && stamp(r.available_at) &&
        Date.parse(r.available_at) >= end && Date.parse(r.available_at) <= asOf &&
        (!preview || (stamp(r.last_trade_at) && stamp(r.quote_at) &&
          Date.parse(r.last_trade_at) <= Date.parse(r.quote_at) && Date.parse(r.quote_at) <= asOf &&
          asOf - Date.parse(r.last_trade_at) <= 30_000)) &&
        num(r.start_price) && r.start_price > 0 && num(r.end_price) && r.end_price > 0 &&
        count(r.sector_peer_count) && (r.sector === null || text(r.sector)) &&
        (r.sector_peer_count >= 3 ? text(r.sector) && num(r.sector_return_pct) && num(r.sector_excess_pp)
          : !sector && r.sector_return_pct === null && r.sector_excess_pp === null);
    }
    return w.stock_top.length === Math.min(5, w.total) && w.sector_top.length === Math.min(5, w.compared) &&
      w.stock_top.every(r => validRow(r, false)) && w.sector_top.every(r => validRow(r, true));
  });
}

function validOutliers(rows: unknown, cutoff: number, observed: number, sector = false) {
  return (
    rows === undefined ||
    (Array.isArray(rows) &&
      rows.length <= 5 &&
      rows.every(
        (r) =>
          obj(r) &&
          text(r.symbol) &&
          num(r.stock_return_pct) &&
          ((num(r.benchmark_return_pct) && num(r.excess_pp)) ||
           (sector && r.benchmark_return_pct === null && r.excess_pp === null)) &&
          ((!sector && r.sector == null && r.sector_excess_pp == null && r.sector_return_pct == null) ||
            (text(r.sector) && count(r.sector_peer_count) &&
              (r.sector_peer_count >= 3 ? num(r.sector_return_pct) && num(r.sector_excess_pp)
                : !sector && r.sector_return_pct === null && r.sector_excess_pp === null))) &&
          (r.level === undefined || maybeNum(r.level)) &&
          (r.direction === undefined || r.direction === 'support' || r.direction === 'resistance') &&
          (r.level_detail === undefined || text(r.level_detail)) &&
          (r.bars === undefined ||
            (Array.isArray(r.bars) && (!r.bars.length || validBars(r.bars, cutoff, observed)))) &&
          (r.timeframes === undefined ||
            (Array.isArray(r.timeframes) &&
              r.timeframes.every((f) => validContext(f, cutoff, observed)))) &&
          (r.quarterly_event === undefined ||
            r.quarterly_event === null ||
            (obj(r.quarterly_event) &&
              text(r.quarterly_event.status) &&
              day(r.quarterly_event.event_date) &&
              text(r.quarterly_event.source_url))),
      ))
  );
}

function validBars(bars: unknown, cutoff: number, observed: number) {
  return (
    Array.isArray(bars) &&
    bars.length > 0 &&
    bars.every(
      (b) =>
        obj(b) &&
        stamp(b.bar_end) &&
        stamp(b.available_at) &&
        Date.parse(b.bar_end) <= cutoff &&
        Date.parse(b.bar_end) <= Date.parse(b.available_at) &&
        Date.parse(b.available_at) <= observed &&
        [b.open, b.low, b.high, b.close].every(num),
    )
  );
}
export async function getOutlierChart(
  run: Run,
  asOf: string,
  symbol: string,
  signal: AbortSignal,
): Promise<OutlierPriceChart> {
  const v = await runRead(run, 'outlier-chart', signal, asOf, symbol);
  if (
    v.symbol !== symbol ||
    !text(v.source) ||
    !maybeNum(v.level) ||
    !['support', 'resistance'].includes(String(v.direction)) ||
    !stamp(v.bar_end) ||
    Date.parse(v.bar_end) > Date.parse(asOf) ||
    !validBars(v.bars, Date.parse(v.bar_end), Date.parse(asOf)) ||
    !Array.isArray(v.timeframes) ||
    !v.timeframes.every((f) => validContext(f, Date.parse(v.bar_end as string), Date.parse(asOf)))
  )
    throw invalid();
  return v as unknown as OutlierPriceChart;
}
