import type { OpeningRow } from './strategyData';

const kinds = ['specific', 'routine', 'recap', 'uncertain', 'after_move', 'no_match', 'incomplete', 'unavailable'] as const;
export interface OpeningNewsNote {
  as_of: string;
  kind: typeof kinds[number];
  label: string;
  impact: string;
  reason: string;
  attention: string | null;
  coverage: 'complete' | 'partial' | 'unavailable';
  checks: { source_label: string; status: string; checked_at: string | null }[];
  lead: {
    title: string;
    summary: string;
    source_label: string;
    url: string | null;
    published_at: string | null;
    first_seen_at: string;
    timing: 'before_move' | 'during_move' | 'after_move' | 'unknown';
    classification: string;
  } | null;
}
export interface OpeningNewsData {
  symbol: string;
  rule_version: string;
  classifier_version: string;
  move_start: string;
  move_end: string;
  observed_at: string;
  original: OpeningNewsNote;
  later: OpeningNewsNote | null;
}

const record = (v: unknown): v is Record<string, unknown> =>
  v !== null && typeof v === 'object' && !Array.isArray(v);
const text = (v: unknown): v is string => typeof v === 'string' && !!v.trim();

// Preserve the server's microsecond ordering for receipts within the same millisecond.
function instant(value: unknown) {
  if (typeof value !== 'string') return NaN;
  const match = /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.(\d{1,6}))?(?:Z|[+-]\d\d:\d\d)$/.exec(value);
  if (!match) return NaN;
  return Date.parse(value) * 1000 + Number((match[1] ?? '').padEnd(6, '0').slice(3));
}

function validNote(v: unknown, start: number, end: number): v is OpeningNewsNote {
  if (!record(v) || !kinds.some(k => k === v.kind) || !text(v.label) || !text(v.impact) || !text(v.reason)
      || !(v.attention === null || text(v.attention)) || !text(v.coverage)
      || !['complete', 'partial', 'unavailable'].includes(v.coverage)) return false;
  const at = instant(v.as_of);
  if (!(end <= at) || !Array.isArray(v.checks) || !v.checks.every(check =>
    record(check) && text(check.source_label) && text(check.status)
    && (check.checked_at === null || instant(check.checked_at) <= at))) return false;
  const item = v.lead;
  if (v.kind === 'no_match') return item === null && v.coverage === 'complete' && v.checks.length > 0
    && v.checks.every(check => check.status === 'complete' && instant(check.checked_at) >= end);
  if (v.kind === 'unavailable' || v.kind === 'incomplete') {
    return item === null && v.coverage === (v.kind === 'unavailable' ? 'unavailable' : 'partial');
  }
  if (!record(item) || !text(item.title) || typeof item.summary !== 'string' || !text(item.source_label)
      || !text(item.classification) || !(item.url === null || text(item.url))
      || !(instant(item.first_seen_at) <= at)) return false;
  if (item.published_at === null) return item.timing === 'unknown' && v.kind === 'uncertain';
  const published = instant(item.published_at);
  return published <= instant(item.first_seen_at)
    && (v.kind === 'after_move' || (v.kind === 'uncertain' && item.classification === 'late_conflict')) === (published >= end)
    && item.timing === (published <= start ? 'before_move' : published < end ? 'during_move' : 'after_move');
}

// Optional news can fail independently of the price table. Later reviews never replace the original.
export function readOpeningNews(row: OpeningRow, windowEnd: string, capturedAt: string,
                                evidenceAt?: string | null, reviewAt?: string | null): OpeningNewsData | null {
  const news = row.news;
  if (!record(news) || news.symbol !== row.symbol || !text(news.rule_version) || !text(news.classifier_version)) {
    return null;
  }
  const start = instant(row.start), end = instant(windowEnd), observed = instant(news.observed_at);
  if (!(start < end && end <= instant(row.available_at) && instant(row.available_at) <= observed
        && observed <= instant(capturedAt)) || instant(news.move_start) !== start || instant(news.move_end) !== end
      || (evidenceAt != null && instant(evidenceAt) !== observed)
      || !validNote(news.original, start, end) || instant(news.original.as_of) !== observed) return null;
  const later = news.later;
  return { ...news, later: validNote(later, start, end) && instant(later.as_of) > observed
    && (reviewAt == null || instant(later.as_of) <= instant(reviewAt)) ? later : null };
}
