export type FreshnessState = 'fresh' | 'updating' | 'stale' | 'failed' | 'market_closed' | 'not_started';
export interface Freshness {
  state: FreshnessState;
  data_cutoff: string | null;
  analysis_started: string | null;
  analysis_finished: string | null;
  next_expected: string | null;
  coverage: { done: number; total: number } | null;
  reason: string | null;
  rule_version: string;
}

const states: FreshnessState[] = ['fresh', 'updating', 'stale', 'failed', 'market_closed', 'not_started'];
const stamp = (x: unknown) =>
  x === null || (typeof x === 'string' && /(?:Z|[+-]\d\d:\d\d)$/.test(x) && Number.isFinite(Date.parse(x)));
const count = (x: unknown) => Number.isInteger(x) && (x as number) >= 0;

/** Undefined (an older server, a pinned capture) reads as no live freshness. Malformed throws. */
export function readFreshness(x: unknown): Freshness | null {
  if (x === undefined || x === null) return null;
  if (typeof x !== 'object' || Array.isArray(x)) throw new Error('The local server returned an invalid freshness record.');
  const v = x as Record<string, unknown>;
  const coverage = v.coverage as Record<string, unknown> | null;
  if (
    !states.includes(v.state as FreshnessState) ||
    ![v.data_cutoff, v.analysis_started, v.analysis_finished, v.next_expected].every(stamp) ||
    !(coverage === null || (typeof coverage === 'object' && count(coverage.done) && count(coverage.total) &&
      (coverage.done as number) <= (coverage.total as number))) ||
    !(v.reason === null || typeof v.reason === 'string') ||
    typeof v.rule_version !== 'string'
  )
    throw new Error('The local server returned an invalid freshness record.');
  return v as unknown as Freshness;
}
