import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, expect, it, vi } from 'vitest';
import EarningsContext from '../src/components/EarningsContext';

// Synthetic aggregate counts for UI tests only, no company observations.
const counts = { small_gap: 0, extended: 0, little_change: 0, partial_retracement: 0, fully_retraced: 0, total: 1 };
const report = {
  rule: 'earnings-prior-20-sessions-v1', gap_rule: 'earnings-gap-at-first-close-v1',
  study: 'fictional', study_id: 'test-id', source: 'Synthetic historical counts',
  study_as_of: '2026-01-01T23:59:59+05:30', saved_at: '2026-01-02T12:00:00+05:30',
  cutoff: '2026-01-03T09:00:00+05:30', prior_close_intervals: 20, threshold_pct: 0.25,
  filings: 9, paired: 7, unknown: { corporate_action: 2 },
  groups: [
    { ...counts, prior: 'up', gap: 'up', total: 3, extended: 2, little_change: 1 },
    { ...counts, prior: 'down', gap: 'up', partial_retracement: 1 },
    { ...counts, prior: 'down', gap: 'down', fully_retraced: 1 },
    { ...counts, prior: 'flat', gap: 'up', extended: 1 },
    { ...counts, prior: 'up', gap: 'small', small_gap: 1 },
  ],
};
const title = 'Earnings gaps after a rise or fall';
afterEach(() => vi.unstubAllGlobals());

it('loads the historical comparison only on demand and preserves it across toggles', async () => {
  const user = userEvent.setup();
  const get = vi.fn(async () => Response.json(report));
  vi.stubGlobal('fetch', get);
  render(<EarningsContext />);
  const toggle = screen.getByRole('button', { name: title, expanded: false });
  expect(get).not.toHaveBeenCalled();
  await user.click(toggle);
  const up = await screen.findByRole('table', { name: /after a gap up/ });
  expect(get).toHaveBeenCalledWith('/api/workspace/earnings-context', expect.anything());
  expect(within(up).getByRole('columnheader', { name: 'Rising 3 cases' })).toBeVisible();
  expect(within(up).getByRole('columnheader', { name: 'Falling 1 case' })).toBeVisible();
  expect(within(up).getByRole('row', { name: /^Extended/ })).toHaveAccessibleName(/2 0$/);
  expect(screen.getByText(/Outside the comparison/)).toHaveTextContent(/1 small gap.*1 flat history.*2 unknown/);
  await user.click(screen.getByRole('button', { name: 'Gap down' }));
  const down = screen.getByRole('table', { name: /after a gap down/ });
  expect(within(down).getByRole('row', { name: /^Fully retraced/ })).toHaveAccessibleName(/— 1$/);
  await user.click(screen.getByText('Missing evidence and study details'));
  expect(screen.getByText('Corporate action during the comparison window · 2')).toBeVisible();
  expect(screen.getByText(/earnings-prior-20-sessions-v1/)).toBeVisible();
  await user.click(toggle);
  expect(screen.queryByRole('table')).toBeNull();
  await user.click(toggle);
  expect(screen.getByRole('button', { name: 'Gap down', pressed: true })).toBeVisible();
  expect(get).toHaveBeenCalledTimes(1);
});

it('isolates missing, contradictory or unverifiable historical counts and supports retry', async () => {
  const user = userEvent.setup();
  const get = vi.fn().mockResolvedValueOnce(Response.json({}, { status: 503 }))
    .mockResolvedValueOnce(Response.json({ ...report, paired: 8 }))
    .mockResolvedValueOnce(Response.json({ ...report, groups: [...report.groups, report.groups[1]] }))
    .mockResolvedValueOnce(Response.json(report));
  vi.stubGlobal('fetch', get);
  render(<EarningsContext />);
  await user.click(screen.getByRole('button', { name: title }));
  for (let i = 0; i < 3; i++) {
    expect(await screen.findByRole('alert')).toHaveTextContent('could not be verified');
    expect(screen.queryByRole('table')).toBeNull();
    await user.click(screen.getByRole('button', { name: 'Retry study' }));
  }
  expect(await screen.findByRole('table')).toBeVisible();
});
