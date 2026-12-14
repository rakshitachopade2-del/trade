import type { Candle } from './historyData';
import { readFreshness, type Freshness } from './freshness';

export type ListedStock = { symbol: string; name: string };
type Pair = [number | null, number | null];
export interface Stock extends ListedStock {
  last: number | null;
  low: number | null;
  high: number | null;
  min: number | null;
  max: number | null;
  prior: number | null;
  priorAt: string | null;
  received: string | null;
  start: number | null;
  sector: string | null;
  peers: string[];
  sessionPeers: string[];
  returns: Pair;
  group: [Pair, Pair];
  gap: number | null;
  candles: Candle[];
  rsi: number | null;
  bb: { middle: number; lower: number; upper: number } | null;
  tf: { label: string; end: string | null; pct: number | null; availableAt: string | null; reason: string }[];
  chart: number | null;
  large: number | null;
  chartReason: string;
  sectorReason: string;
  news: string | null;
  explanation: string | null;
  impact: string | null;
  coverage: string;
  title: string | null;
  url: string | null;
  newsAt: string | null;
}
interface Capture {
  at: string | null;
  end: string | null;
  state: string;
  freshness: Freshness | null;
}
export interface StockList extends Capture { data: ListedStock[]; previousCapture?: string | null }
export interface StockReport extends Capture {
  data: Stock;
  at: string;
  end: string;
  analyzedAt: string;
  evidenceAt: string;
  active: string;
  source: string;
  previousSession: string | null;
  classification: string | null;
  reference: string;
  nifty: number | null;
  rule: string;
  reviewRule: string;
  groupRule: string;
  newsRule: string;
  earningsRule: string;
  actionsStatus: string;
  actionsAt: string;
  niftyAt: string | null;
  exDate: boolean | null;
  sourceChecks: { name: string; state: string; at: string | null }[];
  earningsAt: string | null;
  earningsStatus: string;
  earningsWindow: [string | null, string | null];
  events: { status: string; event_date: string; source_url: string; available_at: string }[];
}

export const reviewLink = (symbol: string) => '#review/' + encodeURIComponent(symbol);
const ticker = /^[A-Z0-9][A-Z0-9.&-]{0,31}$/;
const stamp = (x: unknown): x is string => typeof x === 'string' &&
  /(?:Z|[+-]\d\d:\d\d)$/.test(x) && Number.isFinite(Date.parse(x));
const finite = (x: unknown) => x === null || (typeof x === 'number' && Number.isFinite(x));
const day = (x: unknown) => typeof x === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(x) && Number.isFinite(Date.parse(x));
const pair = (x: unknown) => Array.isArray(x) && x.length === 2 && x.every(finite);
const invalid = () => new Error('The saved stock review could not be verified. Check the scanner and try again.');

async function read<T extends Capture>(path: string, signal: AbortSignal, pin: string | null): Promise<T> {
  const query = pin ? '?' + new URLSearchParams({ as_of: pin }) : '';
  const response = await fetch('/api/workspace/stock-review' + path + query, { signal, cache: 'no-store' });
  const body = await response.json().catch(() => null);
  if (!response.ok) throw Error(typeof body?.detail === 'string' ? body.detail : 'Could not read the saved scan.');
  if (!body || (body.at !== null && (!stamp(body.at) || !stamp(body.end) ||
      Date.parse(body.end) > Date.parse(body.at) || (pin && Date.parse(body.at) > Date.parse(pin))))) throw invalid();
  body.freshness = readFreshness(body.freshness);
  return body;
}

export async function getStocks(signal: AbortSignal, pin: string | null) {
  const list = await read<StockList>('', signal, pin);
  if ((list.previousCapture != null && !stamp(list.previousCapture)) ||
      !Array.isArray(list.data) || !list.data.every(row => typeof row?.name === 'string' &&
    typeof row.symbol === 'string' && ticker.test(row.symbol))) throw invalid();
  return list;
}

export async function getStockReport(symbol: string, signal: AbortSignal, pin: string | null) {
  if (!ticker.test(symbol)) throw Error('Choose a listed symbol from the search results.');
  const report = await read<StockReport>('/' + encodeURIComponent(symbol), signal, pin);
  const s = report.data;
  if (!s || s.symbol !== symbol || !stamp(report.at) || !stamp(report.analyzedAt) || !stamp(report.end) ||
      !stamp(report.active) || !stamp(report.actionsAt) || !Array.isArray(report.earningsWindow) ||
      report.earningsWindow.length !== 2 || !report.earningsWindow.every(d => d === null || day(d)) ||
      (report.previousSession !== null && !day(report.previousSession)) ||
      !pair(s.returns) || !Array.isArray(s.group) || s.group.length !== 2 || !s.group.every(pair) ||
      !Array.isArray(s.peers) || !Array.isArray(s.sessionPeers) || s.peers.includes(symbol) ||
      s.sessionPeers.includes(symbol) || !Array.isArray(report.sourceChecks) || !Array.isArray(report.events) ||
      !Array.isArray(s.tf) || !Array.isArray(s.candles) ||
      ![s.last, s.low, s.high, s.min, s.max, s.prior, s.start, s.gap, s.rsi, report.nifty].every(finite)) throw invalid();
  const observed = Date.parse(report.evidenceAt);
  const through = Date.parse(report.end);
  if (!stamp(report.evidenceAt) || observed > Date.parse(report.at) || observed < through) throw invalid();
  const known = (value: unknown) => value === null || (stamp(value) && Date.parse(value) <= observed);
  if (![s.received, s.priorAt, s.newsAt, report.active, report.actionsAt, report.niftyAt, report.classification, report.earningsAt,
        ...report.sourceChecks.map(source => source.at)].every(known) ||
      !report.events.every(e => day(e.event_date) && stamp(e.available_at) && stamp(report.earningsAt) &&
        Date.parse(e.available_at) <= Date.parse(report.earningsAt)) ||
      (s.bb !== null && ![s.bb.lower, s.bb.middle, s.bb.upper].every(Number.isFinite)) ||
      !s.tf.every(f => finite(f.pct) && (f.end === null ? f.pct === null :
        stamp(f.end) && stamp(f.availableAt) && Date.parse(f.end) <= through &&
        Date.parse(f.end) <= Date.parse(f.availableAt) && known(f.availableAt))) ||
      !s.candles.every((bar, i) => stamp(bar.bar_end) && stamp(bar.available_at) &&
        Date.parse(bar.bar_end) === through - (s.candles.length - 1 - i) * 300_000 &&
        Date.parse(bar.available_at) >= Date.parse(bar.bar_end) && known(bar.available_at) &&
        [bar.open, bar.low, bar.high, bar.close].every(n => Number.isFinite(n) && n > 0) &&
        bar.low <= Math.min(bar.open, bar.close) && bar.high >= Math.max(bar.open, bar.close)) ||
      (s.candles.at(-1)?.close ?? null) !== s.last) throw invalid();
  return report;
}
