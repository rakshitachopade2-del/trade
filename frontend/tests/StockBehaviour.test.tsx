import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it } from 'vitest';
import StockBehaviour, { type Profile } from '../src/components/StockBehaviour';

const steady: Profile = {
  mode: 'synthetic', symbol: 'DEMO_STEADY', name: 'Steady', sector: 'Utilities', rule: 'opening-v1',
  as_of: '2026-12-16T09:31:00+05:30',
  current: { move_pct: 3, peer_move_pct: 0.2, gap_pp: 2.8, peer_count: 3, earnings: 'released' },
  history: {
    planned: 60, observed: 20, median_abs_pct: 0.5, p90_abs_pct: 0.5, std_pct: 0.98,
    at_least_current: 1, unusual: true, abs_moves_pct: [...Array(18).fill(0.5), 2.6, 3],
    paired: 20, correlation: 0.26,
  },
  similar: { matched: 2, measured: 1, reversed: 1, continued: 0, flat: 0, from_pct: 2.25, to_pct: 3.75 },
  earnings: { released: 1, none_found: 15, unknown: 4, release_median_abs_pct: 2.6, other_median_abs_pct: 0.5 },
};
const swift: Profile = {
  ...steady, symbol: 'DEMO_SWIFT', name: 'Swift', sector: 'Technology',
  current: { move_pct: 3, peer_move_pct: 2.6, gap_pp: 0.4, peer_count: 4, earnings: 'none_found' },
  history: {
    ...steady.history, median_abs_pct: 2, p90_abs_pct: 3, std_pct: 2.62, at_least_current: 8,
    unusual: false, abs_moves_pct: [...Array(12).fill(2), ...Array(8).fill(3)], correlation: 0.91,
  },
  similar: { ...steady.similar, matched: 8, measured: 8, reversed: 3, continued: 3, flat: 2 },
  earnings: { released: 0, none_found: 20, unknown: 0, release_median_abs_pct: null, other_median_abs_pct: 2 },
};
const fall: Profile = {
  ...steady, symbol: 'DEMO_FALL', name: 'Fall',
  current: { ...steady.current, move_pct: -3, peer_move_pct: -0.5, gap_pp: -2.5 },
};
const sparse: Profile = {
  ...steady, symbol: 'DEMO_NEW', name: 'New',
  current: { ...steady.current, peer_move_pct: null, gap_pp: null, peer_count: 2, earnings: 'unknown' },
  history: {
    planned: 60, observed: 2, median_abs_pct: null, p90_abs_pct: null, std_pct: null, at_least_current: 0,
    unusual: null, abs_moves_pct: [0, 0.4], paired: 1, correlation: null,
  },
  similar: { ...steady.similar, matched: 0, measured: 0, reversed: 0 },
  earnings: { released: 0, none_found: 0, unknown: 2, release_median_abs_pct: null, other_median_abs_pct: null },
};
const profiles = [steady, swift, fall, sparse];

it('shows how equal moves differ by history and peer group, counting equal sizes only once', () => {
  render(<StockBehaviour profiles={profiles} />);
  expect(screen.getByText('Synthetic exercise')).toBeVisible();
  expect(screen.getByText(/09:31 IST/)).toBeVisible();
  expect(screen.getAllByText('+3.00%')).toHaveLength(2);
  const a = within(screen.getByRole('article', { name: steady.symbol }));
  const b = within(screen.getByRole('article', { name: swift.symbol }));
  expect(a.getByText('Above the 90th percentile')).toBeVisible();
  expect(b.getByText('At or below the 90th percentile')).toBeVisible();
  expect(a.getByText('1 of 20')).toBeVisible();
  expect(b.getByText('8 of 20')).toBeVisible();
  expect(a.getByText('+2.80 pp vs sector peers')).toBeVisible();
  expect(b.getByText('+0.40 pp vs sector peers')).toBeVisible();
  expect(b.getByText('2.80% to under 3.20% · 8')).toBeInTheDocument();
  expect(a.getByText('2.80% to under 3.20% · 1')).toBeInTheDocument();
  const peers = within(screen.getByRole('table', { name: 'Sector context' }));
  expect(peers.getByText('0.91')).toBeVisible();
  expect(peers.getByText('+2.80 pp')).toBeVisible();
});

it('keeps declines signed, measures their magnitude and counts only available follow-ups', async () => {
  const user = userEvent.setup();
  render(<StockBehaviour profiles={profiles} />);
  await user.selectOptions(screen.getByRole('combobox', { name: 'Stock A' }), '2');
  const a = within(screen.getByRole('article', { name: fall.symbol }));
  expect(a.getByText('-3.00%')).toBeVisible();
  expect(a.getByText('Current size 3.00%')).toBeVisible();
  expect(a.getByText('-2.50 pp vs sector peers')).toBeVisible();
  await user.click(screen.getByRole('button', { name: 'After similar moves' }));
  const history = within(screen.getByRole('table', { name: 'After similar moves' }));
  expect(history.getByText('Down')).toBeVisible();
  expect(history.getByText('1 of 2 matches')).toBeVisible();
  expect(history.getByText('1 of 1')).toBeVisible();
  expect(history.getAllByText('0 of 1')).toHaveLength(2);
});

it('preserves missing evidence when switching between follow-ups, earnings and sector context', async () => {
  const user = userEvent.setup();
  render(<StockBehaviour profiles={profiles} />);
  await user.selectOptions(screen.getByRole('combobox', { name: 'Stock B' }), '3');
  const b = within(screen.getByRole('article', { name: sparse.symbol }));
  expect(b.getByText('Need 20 earlier openings')).toBeVisible();
  expect(b.getByText('Sector comparison unavailable')).toBeVisible();
  expect(b.getAllByText('Unavailable')).toHaveLength(3);
  expect(b.getByText('0.00% to under 0.40% · 1')).toBeInTheDocument();
  expect(b.getByText('0.40% to under 0.80% · 1')).toBeInTheDocument();
  const details = within(screen.getByRole('table'));
  expect(details.getAllByText('Unavailable')).toHaveLength(3);
  await user.click(screen.getByRole('button', { name: 'After similar moves' }));
  expect(details.getByText('No matches')).toBeVisible();
  expect(details.getAllByText('Unavailable')).toHaveLength(3);
  await user.click(screen.getByRole('button', { name: 'Quarterly results' }));
  expect(details.getByRole('cell', { name: 'Coverage unknown' })).toBeVisible();
  expect(details.getByText('Median size 2.60%')).toBeVisible();
  expect(details.getByText('4 openings')).toBeVisible();
  expect(details.getByText('2 openings')).toBeVisible();
});

it('hides the walkthrough when a synthetic pair is unavailable', () => {
  render(<StockBehaviour profiles={[]} />);
  expect(screen.getByText('Synthetic comparison unavailable.')).toBeVisible();
});
