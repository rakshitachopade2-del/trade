import type { Catalyst } from '../src/catalystData';

// Synthetic: invented timestamps and source items for tests only.
export function catalystFixture(symbol: string, observed: string, end: string): Catalyst {
  const offset = (minutes: number) => new Date(Date.parse(end) + minutes * 60_000).toISOString();
  const item = {
    title: 'Synthetic routine notice',
    source_label: 'Fixture exchange',
    url: 'https://example.test/routine',
    published_at: offset(-20),
    first_seen_at: offset(-10),
    classification: 'routine',
    timing: 'during_move',
  };
  const original: Catalyst = {
    symbol,
    observed_at: observed,
    move_start: offset(-30),
    move_end: end,
    rule_version: 'synthetic-rule',
    excess_pp: 2.5,
    threshold_pp: 2,
    status: 'general_only',
    review_flag: 'large_move_general_only',
    reason: 'The checked sources contained only a routine disclosure.',
    coverage_status: 'complete',
    coverage: [
      {
        source_label: 'Fixture exchange',
        status: 'ok',
        detail: 'Synthetic source check.',
        checked_at: observed,
      },
    ],
    evidence: [item],
  };
  return {
    ...original,
    later_review: {
      as_of: offset(30),
      status: 'specific_event',
      review_flag: null,
      coverage_status: 'complete',
      coverage: original.coverage,
      reason: 'A subsequently received filing reports quarterly results.',
      evidence: [
        {
          ...item,
          title: 'Synthetic quarterly release',
          classification: 'earnings_release',
          first_seen_at: offset(15),
          url: 'https://example.test/results',
        },
      ],
    },
  };
}
