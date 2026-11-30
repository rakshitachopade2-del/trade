import { useEffect, useState } from 'react';

export type Cohort = 'november' | 'october';
export interface Archive {
  cohort: Cohort;
  mode: 'retrospective_archive_replay';
  rule_version: string;
  sources: string[];
  as_of_times: string[];
  symbols: string[];
  evaluation_start: string;
  evaluation_end: string;
  price_basis_check: { date: string; source: string; excluded_symbols: string[] };
}
export interface Candle {
  bar_end: string;
  available_at: string;
  open: number;
  high: number;
  low: number;
  close: number;
}
export interface Setup {
  symbol: string;
  direction: 'support' | 'resistance';
  close: number;
  level: number;
  distance_fraction: number;
  bb_confirmed: boolean;
  rsi_confirmed: boolean;
  lower_band: number;
  upper_band: number;
  rsi: number;
  previous_session: string;
  eligibility_source: string;
  last_available_at: string;
}
export interface Scan {
  cohort: Cohort;
  as_of: string;
  bar_end: string;
  coverage: Record<string, string>;
  ranked: Setup[];
  distance_order: string[];
  charts: Record<string, Candle[]>;
}
interface Method { reviewed: number; visited: number; unknown: number }
export interface Reveal {
  cohort: Cohort;
  as_of: string;
  symbol: string;
  window_start: string;
  window_end: string;
  level_visited: boolean | null;
  future_bars: Candle[];
  summary: { scan_count: number; scans_with_candidates: number; by_method: { indicators: Method; distance_only: Method } };
}
type Json = Record<string, unknown>;
const obj = (v: unknown): v is Json => typeof v === 'object' && v !== null && !Array.isArray(v);
const strings = (v: unknown): v is string[] => Array.isArray(v) && v.every((s) => typeof s === 'string');
const finite = (v: unknown): v is number => typeof v === 'number' && Number.isFinite(v);
const stamp = (v: unknown): v is string => typeof v === 'string' && /(?:Z|[+-]\d\d:\d\d)$/.test(v) && Number.isFinite(Date.parse(v));
const day = (v: unknown): v is string => typeof v === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(v);
const invalid = () => new Error('The archive returned incomplete or inconsistent replay data.');

async function request(path: string, signal: AbortSignal): Promise<unknown> {
  const response = await fetch(path, {signal, headers: {Accept: 'application/json'}});
  if (!response.ok) {
    throw new Error(response.status === 503 ? 'This historical archive is unavailable on the local server.'
      : `Historical replay request failed (HTTP ${response.status}).`);
  }
  return response.json();
}

export async function getArchive(cohort: Cohort, signal: AbortSignal): Promise<Archive> {
  const v = await request(`/api/history/${cohort}`, signal);
  if (!obj(v) || v.mode !== 'retrospective_archive_replay' || v.cohort !== cohort || typeof v.rule_version !== 'string'
    || !strings(v.as_of_times) || !v.as_of_times.length || !v.as_of_times.every(stamp) || !strings(v.sources)
    || !strings(v.symbols) || !day(v.evaluation_start) || !day(v.evaluation_end) || !obj(v.price_basis_check)
    || !strings(v.price_basis_check.excluded_symbols) || !day(v.price_basis_check.date)
    || typeof v.price_basis_check.source !== 'string') throw invalid();
  return v as unknown as Archive;
}

function candle(v: unknown): v is Candle {
  return obj(v) && stamp(v.bar_end) && stamp(v.available_at) && Date.parse(v.bar_end) <= Date.parse(v.available_at)
    && ['open','high','low','close'].every((key) => finite(v[key]));
}
function setup(v: unknown): v is Setup {
  return obj(v) && typeof v.symbol === 'string' && (v.direction === 'support' || v.direction === 'resistance')
    && ['close','level','distance_fraction','rsi','lower_band','upper_band'].every((key) => finite(v[key]))
    && typeof v.bb_confirmed === 'boolean' && typeof v.rsi_confirmed === 'boolean' && day(v.previous_session)
    && typeof v.eligibility_source === 'string' && stamp(v.last_available_at);
}
export async function getScan(cohort: Cohort, asOf: string, signal: AbortSignal): Promise<Scan> {
  const v = await request(`/api/history/${cohort}/scan?${new URLSearchParams({as_of: asOf})}`, signal);
  if (!obj(v) || v.cohort !== cohort || v.as_of !== asOf || !stamp(v.bar_end) || Date.parse(v.bar_end) > Date.parse(asOf)
    || !obj(v.coverage) || !Object.values(v.coverage).every((s) => typeof s === 'string') || !strings(v.distance_order)
    || !Array.isArray(v.ranked) || !obj(v.charts)) throw invalid();
  const charts = v.charts;
  const cutoff = Date.parse(v.bar_end);
  const available = Date.parse(asOf);
  if (!v.ranked.every((s) => setup(s) && Date.parse(s.last_available_at) <= available
    && Array.isArray(charts[s.symbol]) && (charts[s.symbol] as unknown[]).length > 0
    && (charts[s.symbol] as unknown[]).every((b) => candle(b) && Date.parse(b.bar_end) <= cutoff && Date.parse(b.available_at) <= available))) throw invalid();
  return v as unknown as Scan;
}

function method(v: unknown): boolean {
  return obj(v) && ['visited','reviewed','unknown'].every((k) => finite(v[k]));
}
export async function getReveal(cohort: Cohort, asOf: string, symbol: string, signal: AbortSignal): Promise<Reveal> {
  const query = new URLSearchParams({as_of: asOf, symbol});
  const v = await request(`/api/history/${cohort}/reveal?${query}`, signal);
  if (!obj(v) || v.cohort !== cohort || v.as_of !== asOf || v.symbol !== symbol || !stamp(v.window_start)
    || !stamp(v.window_end) || !(typeof v.level_visited === 'boolean' || v.level_visited === null)
    || !Array.isArray(v.future_bars) || !v.future_bars.every(candle) || !obj(v.summary)
    || !finite(v.summary.scan_count) || !finite(v.summary.scans_with_candidates) || !obj(v.summary.by_method)
    || !method(v.summary.by_method.indicators) || !method(v.summary.by_method.distance_only)) throw invalid();
  return v as unknown as Reveal;
}

export function useArchiveRequest<T>(load: (signal: AbortSignal) => Promise<T>) {
  const [result, setResult] = useState<T | null>(null);
  const [error, setError] = useState('');
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    load(controller.signal).then((value) => {
      if (!controller.signal.aborted) setResult(value);
    }).catch((failure: unknown) => {
      if (!controller.signal.aborted) setError(failure instanceof Error ? failure.message : 'Unable to reach the research API.');
    });
    return () => controller.abort();
  }, [load, attempt]);
  return { result, error, retry: () => { setError(''); setResult(null); setAttempt(n => n + 1); } };
}
