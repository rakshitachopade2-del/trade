// Fictional fixtures for the trade ideas tab. Not market data.
import type { Analysis, IdeaOutput } from '../src/ideasData';

export const cutoff = '2026-12-04T11:00:00+05:30';

export function output(extra: Partial<IdeaOutput> = {}): IdeaOutput {
  return {
    symbol: 'AAA', setup: 'C_trend_pullback', data_cutoff: cutoff, verdict: 'long',
    entry: { type: 'limit', zone: [100, 101], trigger: 'Holds the level.' }, stop: 98, targets: [106.5, 108],
    reward_risk: 2.4, expected_move_pct: [1, 2], expected_time: '1-2 sessions', time_stop: 'close of day 2',
    confidence: 'medium', reasons_for: ['Trend up', 'Held level', 'Volume dried', 'Fourth reason'],
    reasons_against: ['Sector unknown', 'Nifty weak', 'Third against'], invalidated_if: 'Closes below 98.',
    checks_run: ['peers'], evidence_refs: [], actionable: true, rule_notes: [], ...extra,
  };
}

export function analysis(id: number, symbol: string, extra: Partial<Analysis> = {}, out: Partial<IdeaOutput> = {}): Analysis {
  return {
    id, symbol, setup: 'C_trend_pullback', status: 'ok', engine: 'claude-code', finished_at: '2026-12-04T11:02:00+05:30',
    data_cutoff: cutoff, output: output({ symbol, ...out }), tool_calls: [{ tool: 'daily_history', args: { symbol } }],
    error: null, sources: [{ label: 'Q2 results', url: 'https://nse.example/q2.pdf', as_of: cutoff }], ...extra,
  };
}

export const scorecard = {
  ideas: 3, filled: 2, fill_rate: 2 / 3, win_rate: 0.5, average_r: 0.4, expectancy_r: 0.4, expectancy_net_5bp_pct: 0.3,
  expectancy_net_10bp_pct: 0.25, grading_version: 'g1',
  comparison: { count: 3, ai_net_5bp_pct: 0.3, rule_net_5bp_pct: -0.1, opposite_net_5bp_pct: 0, no_trade_pct: 0 },
  warning: 'Too few graded ideas to judge',
};

export const freshness = {
  state: 'fresh', data_cutoff: cutoff, analysis_started: null, analysis_finished: '2026-12-04T11:02:00+05:30',
  next_expected: null, coverage: null, reason: null, rule_version: 'freshness-v1',
};

export function today(extra: Record<string, unknown> = {}) {
  return {
    session: '2026-12-04', ai_enabled: true, engine: 'claude-code', model: 'claude-opus-5-5', playbook_version: 'playbook-v1',
    today: { candidates: 4, analysed: 3, reused: 5, ideas: 1 }, freshness,
    run: { status: 'ok', started_at: '2026-12-04T11:01:00+05:30', finished_at: '2026-12-04T11:02:00+05:30', candidates: 4 },
    analyses: [
      analysis(1, 'LOWC', {}, { confidence: 'low', actionable: false, rule_notes: ['Low confidence: watch only.'] }),
      analysis(2, 'BEST', {}, { verdict: 'short', entry: { type: 'on_confirmation', zone: [100, 101] }, stop: 103, targets: [95] }),
      analysis(3, 'SKIP', {}, { verdict: 'no_trade', no_trade_reason: 'Trend unclear.' }),
      analysis(4, 'FAIL', { status: 'analysis_failed', output: null, error: 'Claude Code reported an error: Not logged in' }),
    ],
    scorecard, ...extra,
  };
}

export const ledger = {
  ideas: [
    { id: 1, symbol: 'OPEN', session: '2026-12-04', setup: 'C_trend_pullback', direction: 'long', recorded_at: '2026-12-04T11:02:00+05:30',
      data_cutoff: cutoff, idea: output({ symbol: 'OPEN' }), status: 'open', outcome: null },
    { id: 2, symbol: 'DONE', session: '2026-12-01', setup: 'A_no_news_fade', direction: 'short', recorded_at: '2026-12-01T11:02:00+05:30',
      data_cutoff: cutoff, idea: output({ symbol: 'DONE', verdict: 'short' }), status: 'graded',
      outcome: { filled: true, exit_reason: 'target', r_multiple: 1.67, net_5bp_pct: 4.9 } },
  ],
  scorecard,
};
