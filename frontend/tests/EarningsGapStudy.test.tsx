import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it } from 'vitest';
import EarningsGapStudy, { type EarningsGapReport } from '../src/components/EarningsGapStudy';

// Synthetic fixtures only. No company or price here comes from the private study.
const twoQuarters = {
  releases: 2, measured: 2, small_gap: 0, extended: 0, little_change: 0,
  partial_retracement: 0, fully_retraced: 0, unmeasured: 0,
};
const first = {
  period_end: '2025-03-31', released_at: '2025-04-10T17:15:00+05:30', session_one: '2025-04-11', reason: null,
};
const second = {
  period_end: '2025-06-30', released_at: '2025-07-14T17:15:00+05:30', session_one: '2025-07-15', reason: null,
};
const synthetic: EarningsGapReport = {
  study: 'Synthetic test study', study_rule: 'synthetic-daily', rule: 'synthetic-gap', threshold_pct: 0.25,
  study_as_of: '2025-07-31T23:59:00+05:30', saved_at: '2025-08-01T08:00:00+05:30',
  cutoff: '2025-08-02T19:00:00+05:30',
  by_symbol: {
    DEMO_A: { ...twoQuarters, extended: 1, partial_retracement: 1 },
    DEMO_B: { ...twoQuarters, measured: 1, fully_retraced: 1, unmeasured: 1 },
    DEMO_C: { ...twoQuarters, small_gap: 1, little_change: 1 },
  },
  events: [
    { ...first, symbol: 'DEMO_A', gap_pct: 1, from_open_pct: 1, close_pct: 2.01, label: 'extended' },
    { ...second, symbol: 'DEMO_A', gap_pct: -2, from_open_pct: 1, close_pct: -1.02, label: 'partial_retracement' },
    { ...first, symbol: 'DEMO_B', gap_pct: -1, from_open_pct: 2, close_pct: 0.98, label: 'fully_retraced' },
    { ...second, symbol: 'DEMO_B', released_at: null, session_one: null, reason: 'missing_release_time',
      gap_pct: null, from_open_pct: null, close_pct: null, label: 'unmeasured' },
    { ...first, symbol: 'DEMO_C', gap_pct: 0.2, from_open_pct: 1, close_pct: 1.202, label: 'small_gap' },
    { ...second, symbol: 'DEMO_C', gap_pct: -1, from_open_pct: 0, close_pct: -1, label: 'little_change' },
  ],
};

it('shows the daily cutoff separately from the archive cutoff and lists signed changes newest first', () => {
  render(<EarningsGapStudy report={synthetic} />);
  expect(screen.getByText(/Daily study cutoff .*23:59 IST/)).toBeVisible();
  expect(screen.getByText(/Across 5 measured releases, 4 opened at least 0.25%/)).toHaveTextContent(
    'Of those, 1 extended the gap and 1 closed back at or through the previous close.');
  expect(screen.getByText(/Archive cutoff .*19:00 IST/)).toBeVisible();
  const summary = within(screen.getByRole('table'));
  expect(summary.getAllByRole('button')).toHaveLength(3);
  expect(summary.getByText('1 of 2')).toBeVisible();
  const [latest, older] = screen.getAllByRole('listitem');
  expect(within(latest).getByText('Partly retraced')).toBeVisible();
  expect(within(latest).getByText('-2.00%')).toBeVisible();
  expect(within(latest).getByText('+1.00%')).toBeVisible();
  expect(within(latest).getByText('-1.02%')).toBeVisible();
  expect(within(older).getByText('Extended')).toBeVisible();
});

it('preserves unmeasured quarters, distinguishes zero and explains the threshold', async () => {
  const user = userEvent.setup();
  render(<EarningsGapStudy report={synthetic} />);
  const button = screen.getByRole('button', { name: 'DEMO_B' });
  await user.click(button);
  expect(button).toHaveAttribute('aria-pressed', 'true');
  const history = within(screen.getByRole('region', { name: 'Quarterly history' }));
  expect(history.getByText('DEMO_B · 2 quarters')).toBeVisible();
  expect(history.getByText('Fully retraced')).toBeVisible();
  expect(history.getByText('Unmeasured')).toBeVisible();
  expect(history.getByText('missing release time')).toBeVisible();
  expect(history.getAllByText('Unknown')).toHaveLength(3);
  await user.click(screen.getByRole('button', { name: 'DEMO_C' }));
  expect(history.getByText('0.00%')).toBeVisible();
  expect(history.getByText('Little change')).toBeVisible();
  expect(history.getByText('Small gap')).toBeVisible();
  await user.click(screen.getByText('How the 0.25% thresholds work'));
  expect(screen.getByText(/including exactly 0.25%/)).toBeVisible();
});
