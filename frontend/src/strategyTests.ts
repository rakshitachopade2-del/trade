export const windows = {
  opening: { label: 'First 15 min', range: '09:20–09:30' },
  next: { label: 'Next 30 min', range: '09:35–10:00' },
  later: { label: 'After 10:00', range: 'After 10:00' },
};
export type Period = keyof typeof windows;

interface Metric {
  method: string;
  sessions: number;
  scored: number;
  pending: number;
  missing: number;
  ineligible: number;
  positive: number;
  net_positive: number;
  mean_gross_pct: number | null;
  mean_net_5bp_pct: number | null;
  mean_net_10bp_pct: number | null;
  daily_net_5bp_pct: number | null;
  worst_day_5bp_pct: number | null;
  opposite_net_5bp_pct: number | null;
}

export const filters = {
  all: 'Take all level signals',
  rsi: 'Require RSI',
  bands: 'Require Bollinger Bands',
  both: 'Require both',
};

export interface LevelFilter {
  id: keyof typeof filters;
  scored: number;
  active: number;
  mean_net_5bp_pct: number | null;
  mean_net_10bp_pct: number | null;
  delta_5bp_pct: number | null;
  same_day_random_5bp_pct?: number | null;
}

interface Bucket {
  period: Period;
  sessions: number;
  methods: Metric[];
  level_filters?: LevelFilter[];
  filter_rule?: string;
  selection_rule?: string;
}

interface Archive {
  version: string;
  from: string;
  to: string;
  sessions: number;
  max_stocks: number;
  periods: Bucket[];
}

interface Observation {
  symbol: string;
  method: string;
  rank: number;
  direction: 'long' | 'short';
  reason: string;
  scan_as_of: string;
  bar_end: string;
}

export interface StrategyTests {
  protocol_version: string;
  source: string;
  started_at: string | null;
  as_of: string | null;
  last_scan: string | null;
  methods: { id: string; label: string; description: string }[];
  cohorts: { prospective: Bucket[]; retrospective: Bucket[] };
  latest: Observation[];
  archive?: Archive | null;
  archive_error?: string | null;
}

const object = (v: unknown): v is Record<string, unknown> => v !== null && typeof v === 'object';
const text = (v: unknown): v is string => typeof v === 'string' && !!v.trim();
const count = (v: unknown): v is number => typeof v === 'number' && Number.isSafeInteger(v) && v >= 0;
const timestamp = (v: unknown): v is string => text(v) &&
  /(?:Z|[+-]\d\d:\d\d)$/.test(v) && Number.isFinite(Date.parse(v));
const date = (v: unknown): v is string => text(v) && /^\d{4}-\d\d-\d\d$/.test(v) &&
  Number.isFinite(Date.parse(v)) && new Date(v).toISOString().slice(0, 10) === v;

function validMetric(row: unknown, ids: Set<string>): row is Metric {
  if (!object(row) || !text(row.method) || !ids.has(row.method) ||
    !count(row.scored) || !count(row.positive) || !count(row.net_positive) || row.net_positive > row.positive ||
    row.positive > row.scored || ![row.sessions, row.pending, row.missing, row.ineligible].every(count)) return false;
  return [row.mean_gross_pct, row.mean_net_5bp_pct, row.mean_net_10bp_pct, row.daily_net_5bp_pct,
    row.worst_day_5bp_pct, row.opposite_net_5bp_pct].every(v => row.scored === 0 ? v === null : Number.isFinite(v));
}

function validFilters(rows: unknown, methods: Metric[], selectionRule: unknown) {
  if (rows === undefined) return selectionRule === undefined;
  if (selectionRule !== undefined && !text(selectionRule)) return false;
  const scored = methods.find(m => m.method === 'levels')?.scored;
  return Array.isArray(rows) && rows.length === Object.keys(filters).length && scored !== undefined &&
    rows.every(r => object(r) && text(r.id) && Object.hasOwn(filters, r.id) &&
      r.scored === scored && count(r.active) && r.active <= scored && (r.id !== 'all' || r.active === scored) &&
      (selectionRule === undefined ? r.same_day_random_5bp_pct === undefined :
        r.active ? Number.isFinite(r.same_day_random_5bp_pct) : r.same_day_random_5bp_pct === null) &&
      (!scored || r.active || (r.mean_net_5bp_pct === 0 && r.mean_net_10bp_pct === 0)) &&
      [r.mean_net_5bp_pct, r.mean_net_10bp_pct, r.delta_5bp_pct].every(x => scored ? Number.isFinite(x) : x === null)) &&
    new Set(rows.map(r => r.id)).size === rows.length;
}

function validCohort(value: unknown, ids: Set<string>) {
  return Array.isArray(value) && value.length === Object.keys(windows).length && value.every(b =>
    object(b) && text(b.period) && Object.hasOwn(windows, b.period) && count(b.sessions) &&
    Array.isArray(b.methods) && b.methods.length === ids.size && b.methods.every(m => validMetric(m, ids)) &&
    new Set(b.methods.map(m => m.method)).size === ids.size && validFilters(b.level_filters, b.methods, b.selection_rule) &&
    (b.filter_rule === undefined || text(b.filter_rule))) &&
    new Set(value.map(b => b.period)).size === value.length;
}

function validReport(v: unknown): v is StrategyTests {
  if (!object(v) || !text(v.protocol_version) || !text(v.source) ||
    ![v.started_at, v.as_of, v.last_scan].every(s => s === null || timestamp(s)) ||
    !Array.isArray(v.methods) || !v.methods.length || !v.methods.every(m =>
      object(m) && text(m.id) && text(m.label) && text(m.description))) return false;
  const ids = new Set<string>(v.methods.map(m => m.id));
  const { last_scan: last, as_of: asOf } = v;
  if (last !== null && (!timestamp(last) || !timestamp(asOf) || Date.parse(last) > Date.parse(asOf))) return false;
  return ids.size === v.methods.length && object(v.cohorts) &&
    validCohort(v.cohorts.prospective, ids) && validCohort(v.cohorts.retrospective, ids) &&
    Array.isArray(v.latest) && v.latest.every(r => object(r) && text(r.symbol) && text(r.method) && ids.has(r.method) &&
      count(r.rank) && r.rank >= 1 && r.rank <= 5 && (r.direction === 'long' || r.direction === 'short') &&
      text(r.reason) && timestamp(r.scan_as_of) && r.scan_as_of === last && timestamp(r.bar_end) &&
      Date.parse(r.bar_end) <= Date.parse(r.scan_as_of));
}

function validArchive(report: StrategyTests) {
  const a = report.archive;
  const ids = new Set(report.methods.map(m => m.id).filter(id => !id.startsWith('sector_')));
  return object(a) && text(a.version) && date(a.from) && date(a.to) && a.from <= a.to &&
    count(a.sessions) && a.sessions > 0 && count(a.max_stocks) && a.max_stocks > 0 && ids.size > 0 &&
    validCohort(a.periods, ids) && a.periods.every(bucket => bucket.sessions <= a.sessions);
}

export async function getStrategyTests(signal: AbortSignal): Promise<StrategyTests> {
  const response = await fetch('/api/research/strategy-tests', { signal });
  if (!response.ok) throw Error('The local strategy comparison is unavailable (HTTP ' + response.status + ').');
  const report: unknown = await response.json();
  if (!validReport(report)) throw Error('The strategy comparison contains incomplete or inconsistent measurements.');
  if (report.archive_error || (report.archive != null && !validArchive(report))) {
    return { ...report, archive: null, archive_error: text(report.archive_error) ? report.archive_error :
      'The historical sample could not be verified.' };
  }
  return report;
}
