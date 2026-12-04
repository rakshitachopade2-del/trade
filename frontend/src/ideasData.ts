import { readFreshness, type Freshness } from './freshness';

export type Verdict = 'long' | 'short' | 'no_trade';
export type Confidence = 'low' | 'medium' | 'high';

export interface IdeaOutput {
  symbol: string;
  setup: string;
  data_cutoff: string;
  verdict: Verdict;
  no_trade_reason?: string;
  entry?: { type?: string; zone?: number[]; trigger?: string } | null;
  stop?: number | null;
  targets?: number[];
  reward_risk?: number | null;
  expected_move_pct?: number[] | null;
  expected_time?: string | null;
  time_stop?: string | null;
  confidence: Confidence;
  reasons_for: string[];
  reasons_against: string[];
  invalidated_if?: string | null;
  checks_run: string[];
  evidence_refs: string[];
  actionable?: boolean;
  rule_notes?: string[];
}

export interface SourceLink { label: string; url: string; as_of: string | null }
export interface ToolCall { tool: string; args?: Record<string, unknown>; error?: string }

export interface Analysis {
  id: number;
  symbol: string;
  setup: string;
  status: 'ok' | 'analysis_failed';
  engine: string;
  finished_at: string;
  data_cutoff: string;
  output: IdeaOutput | null;
  tool_calls: ToolCall[];
  error: string | null;
  sources: SourceLink[];
}

export interface Scorecard {
  ideas: number;
  filled: number;
  fill_rate: number | null;
  win_rate: number | null;
  average_r: number | null;
  expectancy_r: number | null;
  expectancy_net_5bp_pct: number | null;
  comparison: { count: number; ai_net_5bp_pct: number | null; rule_net_5bp_pct: number | null };
  warning: string | null;
}

export interface Run { status: string; started_at: string; finished_at: string | null; candidates: number }

export interface IdeasToday {
  session: string;
  ai_enabled: boolean;
  engine: string;
  model: string | null;
  playbook_version: string;
  today: { candidates: number; analysed: number; reused: number; ideas: number };
  freshness: Freshness | null;
  run: Run | null;
  analyses: Analysis[];
  scorecard: Scorecard;
}

export interface Outcome {
  filled: boolean;
  exit_reason: string;
  r_multiple: number | null;
  net_5bp_pct: number;
}

export interface LedgerIdea {
  id: number;
  symbol: string;
  session: string;
  setup: string;
  direction: 'long' | 'short';
  recorded_at: string;
  data_cutoff: string;
  idea: IdeaOutput;
  status: 'open' | 'graded';
  outcome: Outcome | null;
}

const invalid = () => new Error('The local server returned an invalid trade ideas record.');
const obj = (v: unknown): v is Record<string, unknown> => typeof v === 'object' && v !== null && !Array.isArray(v);
const str = (v: unknown): v is string => typeof v === 'string';
const count = (v: unknown) => Number.isInteger(v) && (v as number) >= 0;
const num = (v: unknown) => typeof v === 'number' && Number.isFinite(v);
const numOrNull = (v: unknown) => v === null || v === undefined || num(v);
const strings = (v: unknown): v is string[] => Array.isArray(v) && v.every(str);
const numbers = (v: unknown) => Array.isArray(v) && v.every(num);

export function validOutput(v: unknown): v is IdeaOutput {
  return obj(v) && str(v.symbol) && str(v.setup) && str(v.data_cutoff)
    && ['long', 'short', 'no_trade'].includes(v.verdict as string)
    && ['low', 'medium', 'high'].includes(v.confidence as string)
    && strings(v.reasons_for) && strings(v.reasons_against) && strings(v.checks_run) && strings(v.evidence_refs)
    && numOrNull(v.stop) && numOrNull(v.reward_risk)
    && (v.targets === undefined || numbers(v.targets))
    && (v.entry == null || (obj(v.entry) && (v.entry.zone === undefined || numbers(v.entry.zone))))
    && (v.expected_move_pct == null || numbers(v.expected_move_pct))
    && (v.rule_notes === undefined || strings(v.rule_notes));
}

const safeUrl = (u: unknown) => str(u) && /^https?:\/\//.test(u);

function readAnalysis(v: unknown): Analysis {
  if (!obj(v) || !count(v.id) || !str(v.symbol) || !str(v.setup) || !['ok', 'analysis_failed'].includes(v.status as string)
    || !str(v.engine) || !str(v.finished_at) || !str(v.data_cutoff) || !Array.isArray(v.tool_calls)
    || !(v.output === null || validOutput(v.output)) || !(v.error === null || str(v.error)) || !Array.isArray(v.sources))
    throw invalid();
  const sources = v.sources.filter((s): s is SourceLink => obj(s) && str(s.label) && safeUrl(s.url));
  const tool_calls = v.tool_calls.filter((c): c is ToolCall => obj(c) && str(c.tool));
  return { ...(v as unknown as Analysis), sources, tool_calls };
}

function readScorecard(v: unknown): Scorecard {
  if (!obj(v) || !count(v.ideas) || !count(v.filled) || !obj(v.comparison) || !count(v.comparison.count)
    || !['fill_rate', 'win_rate', 'average_r', 'expectancy_r', 'expectancy_net_5bp_pct'].every(k => numOrNull(v[k]))
    || !(v.warning === null || str(v.warning)))
    throw invalid();
  return v as unknown as Scorecard;
}

async function read(path: string, init: RequestInit = {}): Promise<unknown> {
  const res = await fetch(path, { ...init, headers: { Accept: 'application/json', 'Content-Type': 'application/json' } });
  const payload = await res.json().catch(() => null);
  if (!res.ok) throw new Error(obj(payload) && str(payload.detail) ? payload.detail : `Trade ideas returned HTTP ${res.status}.`);
  return payload;
}

export async function getIdeas(signal: AbortSignal): Promise<IdeasToday> {
  const v = await read('/api/ideas', { signal });
  const t = obj(v) ? v.today : null;
  if (!obj(v) || !str(v.session) || typeof v.ai_enabled !== 'boolean' || !str(v.engine) || !(v.model === null || str(v.model))
    || !str(v.playbook_version) || !obj(t) || !['candidates', 'analysed', 'reused', 'ideas'].every(k => count(t[k]))
    || !Array.isArray(v.analyses) || !(v.run === null || (obj(v.run) && str(v.run.status))))
    throw invalid();
  return { ...(v as unknown as IdeasToday), freshness: readFreshness(v.freshness), analyses: v.analyses.map(readAnalysis),
    scorecard: readScorecard(v.scorecard) };
}

export async function getLedger(signal: AbortSignal): Promise<LedgerIdea[]> {
  const v = await read('/api/ideas/ledger?limit=100', { signal });
  if (!obj(v) || !Array.isArray(v.ideas)) throw invalid();
  return v.ideas.map(i => {
    if (!obj(i) || !count(i.id) || !str(i.symbol) || !str(i.session) || !['long', 'short'].includes(i.direction as string)
      || !str(i.recorded_at) || !validOutput(i.idea) || !['open', 'graded'].includes(i.status as string)
      || !(i.outcome === null || (obj(i.outcome) && typeof i.outcome.filled === 'boolean' && numOrNull(i.outcome.r_multiple))))
      throw invalid();
    return i as unknown as LedgerIdea;
  });
}

export async function setAiEnabled(enabled: boolean): Promise<boolean> {
  const v = await read('/api/ideas/settings', { method: 'POST', body: JSON.stringify({ ai_enabled: enabled }) });
  if (!obj(v) || typeof v.ai_enabled !== 'boolean') throw invalid();
  return v.ai_enabled;
}

/** Actionable ideas first, then watch-only directional calls; the rest go to the collapsed list. */
export function sortAnalyses(analyses: Analysis[]) {
  const directional = (a: Analysis) => a.status === 'ok' && a.output !== null && a.output.verdict !== 'no_trade';
  const rank = { high: 0, medium: 1, low: 2 };
  const cards = analyses.filter(directional).sort((a, b) =>
    Number(!a.output!.actionable) - Number(!b.output!.actionable)
    || rank[a.output!.confidence] - rank[b.output!.confidence]
    || (b.output!.reward_risk ?? 0) - (a.output!.reward_risk ?? 0));
  return { cards, watch: analyses.filter(a => !directional(a)) };
}

export function watchReason(a: Analysis) {
  if (a.status === 'analysis_failed') return 'Analysis failed: ' + (a.error || 'no valid answer after one retry.');
  return a.output?.no_trade_reason || 'No trade.';
}

export const setupNames: Record<string, string> = {
  A_no_news_fade: 'A · Fade a no-news move',
  B_results_drift: 'B · Results drift',
  C_trend_pullback: 'C · Trend pullback',
};
