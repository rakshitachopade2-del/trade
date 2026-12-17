// Synthetic UI fixtures only. None of these signals are market evidence.
import type { StrategyTests } from '../src/strategyTests';

export const strategyRoute = '/api/research/strategy-tests';
const capture = '2026-12-14T09:42:00.000000+05:30';
const none = { method: 'levels', scored: 0, positive: 0, net_positive: 0, sessions: 0,
  pending: 0, missing: 0, ineligible: 0, mean_gross_pct: null, mean_net_5bp_pct: null, mean_net_10bp_pct: null,
  daily_net_5bp_pct: null, worst_day_5bp_pct: null, opposite_net_5bp_pct: null };
const scored = { ...none, scored: 4, positive: 3, net_positive: 2, sessions: 2,
  mean_gross_pct: 0.09, mean_net_5bp_pct: 0.04, mean_net_10bp_pct: -0.01,
  daily_net_5bp_pct: 0.02, worst_day_5bp_pct: -0.02, opposite_net_5bp_pct: -0.14 };
const empty = { sessions: 0, methods: [none, { ...none, method: 'rsi' }] };
export const syntheticStrategies: StrategyTests = {
  source: 'Synthetic stock comparison', protocol_version: 'synthetic-paper-v1',
  started_at: '2026-12-14T09:00:00+05:30', as_of: '2026-12-14T09:43:30+05:30', last_scan: capture,
  methods: [
    { id: 'levels', label: 'Support and resistance', description: 'Check for a bounce at support.' },
    { id: 'rsi', label: 'RSI alone', description: 'Check for a reversal.' },
  ],
  cohorts: {
    prospective: [
      { ...empty, period: 'opening' },
      { sessions: 1, period: 'next', methods: [{ ...none, pending: 1 }, { ...none, method: 'rsi' }] },
      { ...empty, period: 'later' },
    ],
    retrospective: [
      { sessions: 2, period: 'opening', methods: [scored, { ...none, method: 'rsi', missing: 1 }] },
      { ...empty, period: 'next' }, { ...empty, period: 'later' },
    ],
  },
  latest: [{ method: 'levels', symbol: 'DEMO_ALPHA', rank: 1, reason: 'Synthetic level approaching.',
    direction: 'long', bar_end: '2026-12-14T09:40:00+05:30', scan_as_of: capture }],
};
