import { useCallback, useEffect, useState } from 'react';
import { captureQuery } from './captureLink';
import { validCatalyst, type CatalystRow } from './catalystData';
import type { Candle } from './historyData';
import { validContext, type Timeframe } from './strategyData';

export type Direction = 'support' | 'resistance';
export interface LiveCandidate extends CatalystRow {
  rank: number;
  symbol: string;
  direction: Direction;
  level: number;
  close: number;
  previous_session: string;
  bar_end: string;
  available_at: string;
  gap_rupees: number;
  distance_fraction: number;
  rsi: number;
  bb_confirmed: boolean;
  rsi_confirmed: boolean;
  lower_band: number;
  upper_band: number;
  reasons: string[];
  invalidation: string;
  bars: Candle[];
  timeframes?: Timeframe[];
}
export interface Charts {
  state: 'waiting' | 'current' | 'stale' | 'closed' | 'partial';
  as_of: string | null;
  bar_end: string | null;
  session_date: string | null;
  source: string;
  rule_version: string;
  universe_size: number;
  screened: number;
  qualified: number;
  coverage: Record<string, string>;
  ranked: LiveCandidate[];
  message: string;
}
export interface Earnings {
  status: 'ready' | 'partial' | 'unavailable' | 'not_run' | 'stale';
  as_of: string | null;
  window_start: string;
  window_end: string;
  last_success_at: string | null;
  rule_version: string;
  universe_count: number | null;
  universe_as_of: string | null;
  message: string;
  calendar_check?: {
    status: 'checked' | 'unavailable';
    source_url: string;
    observed_at: string | null;
    window_rows: number | null;
    eligible_rows: number | null;
    unresolved: { symbol: string; event_date: string; purpose: string }[];
  } | null;
  sources: {
    name: string;
    url: string;
    status: 'ok' | 'error';
    observed_at: string | null;
    detail: string;
  }[];
  events: {
    symbol: string;
    event_date: string;
    status: 'scheduled' | 'rescheduled' | 'published';
    title: string;
    source: string;
    source_url: string;
    published_at: string | null;
    reported_on?: string;
    available_at: string;
  }[];
}
export interface Level {
  id: number;
  symbol: string;
  price: number;
  direction: Direction;
  created_at: string;
}
export interface Alerts {
  levels: Level[];
  rule_version: string;
  events: {
    id: number;
    symbol: string;
    price: number;
    level: number;
    direction: Direction;
    origin: 'manual' | 'scanner';
    observed_at: string;
    bar_end: string;
  }[];
}
export type Draft = Pick<Level, 'symbol' | 'direction' | 'price'>;

type Obj = Record<string, unknown>;
const obj = (x: unknown): x is Obj => x !== null && typeof x === 'object' && !Array.isArray(x);
const str = (x: unknown): x is string => typeof x === 'string';
const num = (x: unknown): x is number => typeof x === 'number' && Number.isFinite(x);
const stamp = (x: unknown): x is string =>
  str(x) && /(?:Z|[+-]\d\d:\d\d)$/.test(x) && Number.isFinite(Date.parse(x));
const day = (x: unknown): x is string =>
  str(x) && /^\d{4}-\d{2}-\d{2}$/.test(x) && Number.isFinite(Date.parse(x));
const nullableStamp = (x: unknown) => x === null || stamp(x);
const side = (x: unknown): x is Direction => x === 'support' || x === 'resistance';
const invalid = () => new Error('The local server returned an incomplete research record.');

async function read(name: string, signal: AbortSignal): Promise<unknown> {
  const res = await fetch('/api/workspace/' + name, {
    signal,
    cache: 'no-store',
    headers: { Accept: 'application/json' },
  });
  if (!res.ok) throw new Error(`The local server could not load ${name} (HTTP ${res.status}).`);
  return res.json();
}
export async function getCharts(signal: AbortSignal, captureAt?: string | null, reviewAt?: string | null): Promise<Charts> {
  const v = await read('charts' + captureQuery(captureAt, reviewAt), signal);
  if (
    !obj(v) ||
    !['waiting', 'current', 'stale', 'partial', 'closed'].includes(String(v.state)) ||
    !nullableStamp(v.as_of) ||
    !nullableStamp(v.bar_end) ||
    !(v.session_date === null || day(v.session_date)) ||
    !str(v.source) ||
    !str(v.rule_version) ||
    !str(v.message) ||
    ![v.universe_size, v.screened, v.qualified].every(num) ||
    !obj(v.coverage) ||
    !Object.values(v.coverage).every(str) ||
    !Array.isArray(v.ranked) ||
    v.ranked.length > 5
  )
    throw invalid();
  const asOf = str(v.as_of) ? Date.parse(v.as_of) : NaN;
  const cutoff = str(v.bar_end) ? Date.parse(v.bar_end) : NaN;
  if (v.state !== 'waiting' && (!(cutoff <= asOf) || (captureAt != null && !(asOf <= Date.parse(captureAt))))) throw invalid();
  for (const item of v.ranked) {
    if (
      !obj(item) ||
      !str(item.symbol) ||
      !side(item.direction) ||
      !str(item.invalidation) ||
      !day(item.previous_session) ||
      !stamp(item.available_at) ||
      !(Date.parse(item.available_at) <= asOf) ||
      !stamp(item.bar_end) ||
      !(Date.parse(item.bar_end) <= cutoff) ||
      !['rank', 'level', 'close', 'gap_rupees', 'distance_fraction', 'rsi', 'lower_band', 'upper_band'].every(
        (k) => num(item[k]),
      ) ||
      !Array.isArray(item.reasons) ||
      !item.reasons.every(str) ||
      typeof item.bb_confirmed !== 'boolean' ||
      typeof item.rsi_confirmed !== 'boolean' ||
      (item.timeframes !== undefined && (!Array.isArray(item.timeframes) || !item.timeframes.every(f => validContext(f, cutoff, asOf)))) ||
      !Array.isArray(item.bars) ||
      !item.bars.length ||
      !item.bars.every(
        (b) =>
          obj(b) &&
          stamp(b.bar_end) &&
          stamp(b.available_at) &&
          Date.parse(b.bar_end) <= cutoff &&
          Date.parse(b.bar_end) <= Date.parse(b.available_at) &&
          Date.parse(b.available_at) <= asOf &&
          [b.open, b.high, b.low, b.close].every(num),
      )
    )
      throw invalid();
    if (!validCatalyst(item.catalyst, item.symbol, asOf, reviewAt)) item.catalyst = null;
  }
  return v as unknown as Charts;
}
export async function getEarnings(signal: AbortSignal): Promise<Earnings> {
  const v = await read('earnings', signal);
  if (
    !obj(v) ||
    !['ready', 'partial', 'unavailable', 'not_run', 'stale'].includes(String(v.status)) ||
    !nullableStamp(v.as_of) ||
    !day(v.window_start) ||
    !day(v.window_end) ||
    !nullableStamp(v.last_success_at) ||
    !str(v.rule_version) ||
    !str(v.message) ||
    !(v.universe_count === null || num(v.universe_count)) ||
    !(v.universe_as_of === null || stamp(v.universe_as_of) || day(v.universe_as_of)) ||
    !Array.isArray(v.sources) ||
    !v.sources.every(
      (s) =>
        obj(s) &&
        str(s.name) &&
        str(s.url) &&
        ['ok', 'error'].includes(String(s.status)) &&
        nullableStamp(s.observed_at) &&
        str(s.detail),
    ) ||
    !Array.isArray(v.events) ||
    !v.events.every(
      (e) =>
        obj(e) &&
        str(e.symbol) &&
        day(e.event_date) &&
        ['scheduled', 'rescheduled', 'published'].includes(String(e.status)) &&
        str(e.title) &&
        str(e.source) &&
        str(e.source_url) &&
        nullableStamp(e.published_at) &&
        (e.reported_on === undefined || day(e.reported_on)) &&
        stamp(e.available_at),
    )
  )
    throw invalid();
  const asOf = str(v.as_of) ? Date.parse(v.as_of) : NaN;
  const calendar = v.calendar_check;
  if (calendar != null) {
    const { window_start, window_end } = v;
    const count = (n: unknown) => n === null || (num(n) && Number.isInteger(n) && n >= 0);
    if (
      !obj(calendar) ||
      !['checked', 'unavailable'].includes(String(calendar.status)) ||
      !str(calendar.source_url) ||
      !nullableStamp(calendar.observed_at) ||
      (str(calendar.observed_at) && !(Date.parse(calendar.observed_at) <= asOf)) ||
      (calendar.status === 'checked' && !stamp(calendar.observed_at)) ||
      !count(calendar.window_rows) ||
      !count(calendar.eligible_rows) ||
      (num(calendar.eligible_rows) && num(calendar.window_rows) && calendar.eligible_rows > calendar.window_rows) ||
      !Array.isArray(calendar.unresolved) ||
      !calendar.unresolved.every(row => obj(row) && str(row.symbol) && str(row.purpose) &&
        day(row.event_date) && row.event_date >= window_start && row.event_date <= window_end)
    )
      throw invalid();
  }
  for (const event of v.events) {
    if (
      !(Date.parse(event.available_at) <= asOf) ||
      (event.published_at && Date.parse(event.published_at) > Date.parse(event.available_at)) ||
      event.event_date < v.window_start ||
      event.event_date > v.window_end
    )
      throw invalid();
  }
  return v as unknown as Earnings;
}
export async function getAlerts(signal: AbortSignal): Promise<Alerts> {
  const v = await read('alerts', signal);
  if (
    !obj(v) ||
    !str(v.rule_version) ||
    !Array.isArray(v.levels) ||
    !Array.isArray(v.events) ||
    !v.levels.every(
      (l) => obj(l) && num(l.id) && str(l.symbol) && side(l.direction) && num(l.price) && stamp(l.created_at),
    ) ||
    !v.events.every(
      (e) =>
        obj(e) &&
        num(e.id) &&
        str(e.symbol) &&
        side(e.direction) &&
        num(e.price) &&
        num(e.level) &&
        ['manual', 'scanner'].includes(String(e.origin)) &&
        stamp(e.observed_at) &&
        stamp(e.bar_end),
    )
  )
    throw invalid();
  return v as unknown as Alerts;
}
export async function changeLevel(level: Draft | number) {
  const adding = typeof level !== 'number';
  const res = await fetch('/api/workspace/levels' + (adding ? '' : '/' + level), {
    method: adding ? 'POST' : 'DELETE',
    headers: { 'Content-Type': 'application/json' },
    ...(adding ? { body: JSON.stringify(level) } : {}),
  });
  if (!res.ok) {
    let message = `Could not ${adding ? 'save' : 'remove'} the watch level (HTTP ${res.status}).`;
    const data = await res.json().catch(() => null);
    if (obj(data) && str(data.detail)) message = data.detail;
    throw new Error(message);
  }
}

/** Poll local observations. A failed refresh clears results so an old feed never appears current. */
export function useDeskFeed<T>(load: (signal: AbortSignal) => Promise<T>, poll = true) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(true);
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    const get = async () => {
      setBusy(true);
      try {
        const result = await load(controller.signal);
        if (!controller.signal.aborted) {
          setData(result);
          setError('');
        }
      } catch (e: unknown) {
        if (!controller.signal.aborted) {
          setData(null);
          setError(e instanceof Error ? e.message : 'Unable to reach the local API.');
        }
      } finally {
        if (!controller.signal.aborted) {
          setBusy(false);
          if (poll) timer = setTimeout(get, 30_000);
        }
      }
    };
    void get();
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [load, revision, poll]);
  const refresh = useCallback(() => {
    setRevision((n) => n + 1);
  }, []);
  return { data, error, busy, refresh };
}
