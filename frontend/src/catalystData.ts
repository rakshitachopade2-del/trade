const statuses = [
  'specific_event',
  'general_only',
  'no_match',
  'insufficient_coverage',
  'uncertain',
] as const;
type Status = (typeof statuses)[number];
type CoverageStatus = 'complete' | 'partial' | 'unavailable';
const newsKinds = ['specific', 'routine', 'no_match', 'unchecked', 'uncertain'] as const;
export interface NewsContext {
  kind: (typeof newsKinds)[number];
  label: string;
  impact: string;
  explanation: string;
  lead: {
    title: string;
    summary?: string;
    url: string | null;
    source_label: string;
    timing: string;
    published_at: string | null;
    first_seen_at: string;
  } | null;
}
export interface CatalystItem {
  title: string;
  summary?: string;
  source_label: string;
  url?: string | null;
  published_at?: string | null;
  publication_precision?: string;
  publication_time_source?: string;
  first_seen_at: string;
  classification: string;
  timing: string;
}
interface Coverage {
  source_label: string;
  status: string;
  checked_at: string | null;
  detail: string;
}
interface Assessment {
  status: Status;
  reason: string;
  review_flag: 'large_move_general_only' | 'large_move_partial_general' | null;
  coverage_status: CoverageStatus;
  coverage: Coverage[];
  evidence: CatalystItem[];
  news_context?: NewsContext;
}
export interface Catalyst extends Assessment {
  symbol: string;
  rule_version: string;
  move_start: string;
  move_end: string;
  observed_at: string;
  excess_pp: number | null;
  stock_return_pct?: number | null;
  threshold_pp: number;
  later_review?: (Assessment & { as_of: string }) | null;
}
const object = (v: unknown): v is Record<string, unknown> =>
  typeof v === 'object' && v !== null && !Array.isArray(v);
const timestamp = (v: unknown): v is string =>
  typeof v === 'string' && /(?:Z|[+-]\d\d:\d\d)$/.test(v) && Number.isFinite(Date.parse(v));
const finite = (v: unknown): v is number => typeof v === 'number' && Number.isFinite(v);

// A malformed optional news summary leaves the underlying price observation usable.
export function validNewsContext(value: unknown, cutoff: string): value is NewsContext {
  if (!object(value) || !newsKinds.some((kind) => kind === value.kind) ||
      typeof value.label !== 'string' || typeof value.impact !== 'string' ||
      typeof value.explanation !== 'string') return false;
  const lead = value.lead;
  if (lead !== null) {
    const asOf = Date.parse(cutoff);
    if (!object(lead) || typeof lead.title !== 'string' || typeof lead.source_label !== 'string' ||
        !(lead.summary == null || typeof lead.summary === 'string') ||
        typeof lead.timing !== 'string' || !(lead.url === null || typeof lead.url === 'string') ||
        !timestamp(lead.first_seen_at) || Date.parse(lead.first_seen_at) > asOf ||
        !(lead.published_at === null || (timestamp(lead.published_at) && Date.parse(lead.published_at) <= asOf))) {
      return false;
    }
  }
  return true;
}

function validAssessment(v: Record<string, unknown>, asOf: number, since?: number) {
  return (
    statuses.some((status) => status === v.status) &&
    typeof v.reason === 'string' &&
    (v.review_flag === null ||
      v.review_flag === 'large_move_general_only' ||
      v.review_flag === 'large_move_partial_general') &&
    ['complete', 'partial', 'unavailable'].includes(String(v.coverage_status)) &&
    Array.isArray(v.coverage) &&
    v.coverage.every(
      (source) =>
        object(source) &&
        typeof source.source_label === 'string' &&
        typeof source.status === 'string' &&
        typeof source.detail === 'string' &&
        (source.checked_at === null ||
          (timestamp(source.checked_at) && Date.parse(source.checked_at) <= asOf)),
    ) &&
    Array.isArray(v.evidence) &&
    v.evidence.every((item) => {
      if (
        !object(item) ||
        typeof item.title !== 'string' ||
        typeof item.source_label !== 'string' ||
        (item.summary !== undefined && typeof item.summary !== 'string') ||
        typeof item.classification !== 'string' ||
        typeof item.timing !== 'string' ||
        !(item.url == null || typeof item.url === 'string') ||
        !timestamp(item.first_seen_at) ||
        !(item.published_at == null || timestamp(item.published_at)) ||
        !(item.publication_time_source == null || typeof item.publication_time_source === 'string')
      )
        return false;
      const available = Math.max(
        Date.parse(item.first_seen_at),
        item.published_at ? Date.parse(item.published_at) : -Infinity,
      );
      return available <= asOf && (since === undefined || since < available);
    })
  );
}
export function validCatalyst(v: unknown, symbol: unknown, scanTime: number, reviewAt?: string | null) {
  if (v == null) return true;
  if (
    !object(v) ||
    v.symbol !== symbol ||
    typeof v.rule_version !== 'string' ||
    !timestamp(v.move_start) ||
    !timestamp(v.move_end) ||
    !timestamp(v.observed_at) ||
    !(v.excess_pp === null || finite(v.excess_pp)) ||
    !(v.stock_return_pct == null || finite(v.stock_return_pct)) ||
    !finite(v.threshold_pp)
  )
    return false;
  const original = Date.parse(v.observed_at);
  if (!(
    Date.parse(v.move_start) < Date.parse(v.move_end) &&
    Date.parse(v.move_end) <= original &&
    original <= scanTime &&
    validAssessment(v, original)
  ))
    return false;
  const later = v.later_review;
  return (
    later == null ||
    (object(later) &&
      timestamp(later.as_of) &&
      Date.parse(later.as_of) > original &&
      (reviewAt == null || Date.parse(later.as_of) <= Date.parse(reviewAt)) &&
      validAssessment(later, Date.parse(later.as_of), original))
  );
}

export interface CatalystRow {
  catalyst?: Catalyst | null;
}
