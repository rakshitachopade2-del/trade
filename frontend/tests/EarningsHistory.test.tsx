import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it, vi } from 'vitest';
import EarningsHistory from '../src/components/EarningsHistory';
import { jsonResponse } from './fixtures';

// Fictional quarters and prices for disclosure, selection, missing coverage and retry.
const title = 'Historical reactions to quarterly results';
const horizon = { n: 1, positive: 1, flat: 0, negative: 0, median_abs_stock_pct: 2, median_excess_pp: 1.5 };
const summary = { events: 1, horizons: { '1': horizon }, first_passage: { crossed: 1, not_reached: 0, censored: 0, median_day_among_crossers: 1 } };
const change = { stock_pct: 2, benchmark_pct: 0.5, excess_pp: 1.5 };
const quarter = {
  symbol: 'DEMO_A', period_end: '2025-03-31', released_at: '2025-04-04T16:00:00+05:30', status: 'complete', reason: null,
  baseline_date: '2025-04-04', session_one: '2025-04-07', opening_gap: change,
  days: [1, 2, 5, 10].map(day => ({ ...change, day, date: null, from_open_pct: 0 })),
  source_url: 'https://example.test/fictional', first_passage: { status: 'crossed', day: 1 },
  fundamentals: [{ metric: 'Demo profit', unit: 'INR crore', scope: 'Consolidated', value: 12, prior_year_value: 13,
    source_url: 'https://example.test/fictional.pdf', source_page: 4, comparison_caution: 'Fictional reporting scope changed.' }],
};
const report = {
  as_of: '2025-04-30T23:59:59+05:30', benchmark: 'DEMO INDEX', rule_version: 'synthetic-rule',
  first_passage_abs_excess_pp: 1, by_symbol: { DEMO_A: summary, DEMO_B: summary },
  by_profit_change: { DEMO_A: { not_comparable: { quarters: 1 } } },
  events: [
    quarter, { ...quarter, symbol: 'DEMO_B', fundamentals: [], status: 'unscored', opening_gap: null,
      days: [], reason: 'in_session_release', first_passage: { status: 'censored', day: null } },
    { ...quarter, symbol: 'DEMO_B', period_end: '2024-12-31', source_url: 'javascript:void(0)' },
  ],
};

it('reads local results on demand and switches company and quarter without another request', async () => {
  const user = userEvent.setup();
  const fetch = vi.fn(async () => jsonResponse({ status: 'ready', report }));
  vi.stubGlobal('fetch', fetch);
  render(<EarningsHistory />);
  expect(fetch).not.toHaveBeenCalled();
  await user.click(screen.getByText(title));
  expect(await screen.findByRole('heading', { name: 'How quickly DEMO_A moved' })).toBeVisible();
  expect(screen.getByRole('table')).toHaveAccessibleName('Changes from the 4 April 2025 close');
  expect(screen.getByText('Demo profit')).toBeVisible();
  expect(screen.getByText('Fictional reporting scope changed.')).toBeVisible();
  expect(screen.getByText(/DEMO_A flagged comparability in 1 filing/)).toBeVisible();
  expect(screen.getByRole('link', { name: /Source page 4/ })).toHaveAttribute('href', 'https://example.test/fictional.pdf#page=4');
  expect(screen.getByRole('link', { name: /Open exchange filing/ })).toHaveAttribute('href', quarter.source_url);
  await user.selectOptions(screen.getByLabelText('Company'), 'DEMO_B');
  expect(screen.getByText(/Daily prices cannot isolate/)).toBeVisible();
  expect(screen.getByText(/No verified financial figures/)).toBeVisible();
  expect(screen.queryByRole('table')).toBeNull();
  await user.selectOptions(screen.getByLabelText('Quarter ended'), '2024-12-31');
  expect(screen.queryByRole('link', { name: /Open exchange filing/ })).toBeNull();
  expect(within(screen.getByRole('table')).getByText('Day 10')).toBeVisible();
  await user.click(screen.getByText(title));
  await user.click(screen.getByText(title));
  expect(fetch).toHaveBeenCalledTimes(1);
});

it('allows retry and describes a missing saved study', async () => {
  const user = userEvent.setup();
  vi.stubGlobal('fetch', vi.fn().mockResolvedValueOnce(jsonResponse({}, 503))
    .mockResolvedValueOnce(jsonResponse({ status: 'not_run', report: null })));
  render(<EarningsHistory />);
  await user.click(screen.getByText(title));
  expect(await screen.findByRole('alert')).toHaveTextContent('HTTP 503');
  await user.click(screen.getByRole('button', { name: 'Retry' }));
  expect(await screen.findByText(/No historical earnings study has been saved/)).toBeVisible();
});
