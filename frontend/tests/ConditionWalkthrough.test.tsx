import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it } from 'vitest';
import ConditionWalkthrough, { type ConditionExample } from '../src/components/ConditionWalkthrough';

const synthetic: ConditionExample = {
  id: 'reversal', title: 'Partial reversal', explanation: 'Fictional example.', as_of: '2026-01-05T09:31:00+05:30',
  market: {
    direction: 'sideways', move_pct: 0, range_pct: 0, high_range: false,
    opening_gap_pct: 0, path_pct: [0, 0, 0, 0],
  },
  stocks: [{
    symbol: 'DEMO_A0', sector: 'A', move_pct: 2, peer_move_pct: 0, peer_count: 3, gap_pp: 2,
    initial_gap_pp: 3, opening_gap_pct: 0, gap_state: 'small', driver: 'stock_outlier',
    peers_aligned: 0, selected: true, confirmed: true, path_pct: [0, 1, 3, 2], peer_path_pct: [0, 0, 0, 0],
  }],
};
const unknown: ConditionExample = {
  ...synthetic, id: 'missing', title: 'Missing references',
  market: { direction: 'unknown', move_pct: null, range_pct: null, high_range: null,
    opening_gap_pct: null, path_pct: [null, null, null, null] },
  stocks: [{ ...synthetic.stocks[0], opening_gap_pct: null, gap_state: 'unknown' }],
};

it('labels synthetic observations, distinguishes opening and sector gaps and resets the time when changing scenarios', async () => {
  const user = userEvent.setup();
  render(<ConditionWalkthrough cases={[synthetic, unknown]} />);
  expect(screen.getByText('Synthetic exercise')).toBeVisible();
  const chart = within(screen.getByRole('region', { name: 'Movement since open' }));
  expect(chart.getByText('+2.00%')).toBeVisible();
  expect(chart.getByText(/lines overlap/)).toBeVisible();
  await user.click(chart.getByRole('button', { name: '09:25' }));
  expect(chart.getByText('+3.00%')).toBeVisible();
  const table = within(screen.getByRole('table'));
  expect(table.getByText('+2.00 pp')).toBeVisible();
  expect(table.getByText('0.00%')).toBeVisible();
  expect(table.getByText('Partial reversal')).toBeVisible();
  await user.click(screen.getByRole('button', { name: /Missing references/ }));
  const next = within(screen.getByRole('region', { name: 'Movement since open' }));
  expect(next.getByRole('button', { name: '09:30' })).toHaveAttribute('aria-pressed', 'true');
  expect(next.getByText('Unavailable')).toBeVisible();
  expect(next.getByText('+2.00%')).toBeVisible();
  expect(table.getByText('Unavailable')).toBeVisible();
  expect(table.getByText('+2.00 pp')).toBeVisible();
  await user.selectOptions(screen.getByRole('combobox'), '0');
  expect(screen.getByRole('heading', { name: 'Partial reversal' })).toBeVisible();
});
