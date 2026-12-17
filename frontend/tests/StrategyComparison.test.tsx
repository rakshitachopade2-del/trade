import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it, vi } from 'vitest';
import StrategyComparison from '../src/components/StrategyComparison';
import { getStrategyTests } from '../src/strategyTests';
import { syntheticStrategies as study } from './strategyFixtures';
import { jsonResponse } from './fixtures';

it('keeps the original period, cohort and latest screen distinct and pins chart links to publication', async () => {
  const user = userEvent.setup();
  render(<StrategyComparison report={study} />);
  const replay = screen.getByRole('table', { name: /Replay · First 15 min/ });
  expect(screen.getByText(/1 of 1 method averaged above zero/)).toHaveTextContent('0.05% costs');
  expect(within(replay).getByRole('cell', { name: '+0.040%' })).toBeVisible();
  expect(within(replay).getByRole('cell', { name: '-0.140%' })).toBeVisible();
  expect(within(replay).getByRole('cell', { name: '50.0%' })).toBeVisible();
  expect(screen.getByText(/09:20–09:30 IST · 2 sessions/)).toBeVisible();
  await user.click(screen.getByRole('button', { name: 'Forward' }));
  await user.click(screen.getByRole('button', { name: 'Next 30 min' }));
  expect(screen.getByText(/09:35–10:00 IST · 1 session/)).toBeVisible();
  expect(screen.getByText(/No scored results/)).toBeVisible();
  expect(screen.getByText(/1 pending/)).toBeVisible();
  expect(screen.queryByText('+0.040%')).not.toBeInTheDocument();
  await user.click(screen.getByRole('button', { name: 'After 10:00' }));
  expect(screen.queryByText(/1 pending/)).not.toBeInTheDocument();
  expect(screen.getByText(/prior session’s verified closes/)).toBeVisible();
  await user.click(screen.getByText(/Latest paper screen/));
  const latest = within(screen.getByRole('group', { name: 'Latest paper screen' }));
  expect(latest.getByText('Synthetic level approaching.')).toBeVisible();
  expect(latest.getByRole('link', { name: 'DEMO_ALPHA' })).toHaveAttribute('href',
    '/desk?capture_at=' + encodeURIComponent(study.last_scan!) + '#review/DEMO_ALPHA');
  await user.selectOptions(latest.getByRole('combobox', { name: 'Method' }), 'rsi');
  expect(latest.getByText(/No observations/)).toBeVisible();
  expect(latest.queryByRole('link')).not.toBeInTheDocument();
});

it('accepts an empty local study and rejects impossible timestamps, mismatched scans or missing methods', async () => {
  const request = (data: unknown) => {
    vi.stubGlobal('fetch', async () => jsonResponse(data));
    return getStrategyTests(new AbortController().signal);
  };
  await expect(request(study)).resolves.toEqual(study);
  const empty = { ...study, as_of: null, last_scan: null, started_at: null, latest: [],
    cohorts: { ...study.cohorts, retrospective: study.cohorts.prospective } };
  await expect(request(empty)).resolves.toEqual(empty);
  await expect(request({ ...study, latest: [{ ...study.latest[0], bar_end: study.as_of }] })).rejects.toThrow(/inconsistent/);
  await expect(request({ ...study, last_scan: study.as_of })).rejects.toThrow(/inconsistent/);
  await expect(request({ ...study, methods: study.methods.slice(1) })).rejects.toThrow(/inconsistent/);
});

it('keeps the historical sample distinct from scanner replays and omits sector methods', async () => {
  const user = userEvent.setup();
  const archive = { version: 'synthetic-archive', from: '2026-01-02', to: '2026-01-20',
    sessions: 9, max_stocks: 5, periods: study.cohorts.retrospective };
  const methods = [...study.methods, { id: 'sector_fade', label: 'Sector reversal', description: 'Synthetic peer gap.' }];
  const addSector = (periods: typeof archive.periods) => periods.map(b => ({
    ...b, methods: [...b.methods, { ...b.methods[0], method: 'sector_fade' }],
  }));
  const full = { ...study, methods, archive, cohorts: {
    prospective: addSector(study.cohorts.prospective), retrospective: addSector(study.cohorts.retrospective),
  } };
  vi.stubGlobal('fetch', async () => jsonResponse(full));
  const report = await getStrategyTests(new AbortController().signal);
  const { rerender } = render(<StrategyComparison report={report} />);
  expect(screen.getByRole('button', { name: 'Historical sample' })).toHaveAttribute('aria-pressed', 'true');
  expect(screen.getByText(/Assumed 1-minute delay/)).toHaveTextContent('Up to 5 stocks');
  expect(screen.queryByRole('rowheader', { name: /Sector reversal/ })).not.toBeInTheDocument();
  await user.click(screen.getByRole('button', { name: 'Replay' }));
  expect(screen.getByRole('rowheader', { name: /Sector reversal/ })).toBeVisible();
  expect(screen.getByText(/Replayed from full scanner captures/)).toBeVisible();
  await user.click(screen.getByRole('button', { name: 'Historical sample' }));
  vi.stubGlobal('fetch', async () => jsonResponse({ ...full, archive: { ...archive, periods: full.cohorts.retrospective } }));
  rerender(<StrategyComparison report={await getStrategyTests(new AbortController().signal)} />);
  expect(screen.queryByRole('button', { name: 'Historical sample' })).not.toBeInTheDocument();
  expect(screen.getByRole('alert')).toHaveTextContent('historical sample could not be verified');
  expect(screen.getByRole('button', { name: 'Replay' })).toHaveAttribute('aria-pressed', 'true');
});

it('prefers scored forward evidence over the archive', () => {
  render(<StrategyComparison report={{
    ...study, cohorts: { ...study.cohorts, prospective: study.cohorts.retrospective },
    archive: { version: 'synthetic-archive', from: '2026-01-02', to: '2026-01-20',
      sessions: 9, max_stocks: 5, periods: study.cohorts.retrospective },
  }} />);
  expect(screen.getByRole('button', { name: 'Forward' })).toHaveAttribute('aria-pressed', 'true');
  expect(screen.getByRole('table', { name: /Forward · First 15 min/ })).toBeVisible();
});

it('compares filters on the same level signals and hides the disclosure in an empty period', async () => {
  const user = userEvent.setup();
  const filters = [
    { id: 'all', scored: 4, active: 4, mean_net_5bp_pct: 0.04, mean_net_10bp_pct: -0.01, delta_5bp_pct: 0 },
    { id: 'rsi', scored: 4, active: 2, mean_net_5bp_pct: 0.01, mean_net_10bp_pct: -0.015, delta_5bp_pct: -0.03 },
    { id: 'bands', scored: 4, active: 3, mean_net_5bp_pct: 0.06, mean_net_10bp_pct: 0.0225, delta_5bp_pct: 0.02 },
    { id: 'both', scored: 4, active: 1, mean_net_5bp_pct: 0.03, mean_net_10bp_pct: 0.0175, delta_5bp_pct: -0.01 },
  ];
  const empty = filters.map(({ id }) => ({ id, scored: 0, active: 0,
    mean_net_5bp_pct: null, mean_net_10bp_pct: null, delta_5bp_pct: null }));
  const sample = { ...study, cohorts: { ...study.cohorts, retrospective:
    study.cohorts.retrospective.map(b => ({ ...b, level_filters: b.period === 'opening' ? filters : empty })) } };
  vi.stubGlobal('fetch', async () => jsonResponse(sample));
  render(<StrategyComparison report={await getStrategyTests(new AbortController().signal)} />);
  await user.click(screen.getByText('Do indicators improve the same level shortlist?'));
  const table = within(screen.getByRole('table', { name: 'Matched level signals' }));
  expect(table.queryByRole('columnheader', { name: /Random/ })).not.toBeInTheDocument();
  expect(table.getByRole('row', { name: /Take all level signals.*4 \/ 4.*Baseline/ })).toBeVisible();
  expect(table.getByRole('row', { name: /Require RSI.*2 \/ 4.*-0.030 pp/ })).toBeVisible();
  expect(table.getByRole('row', { name: /Require Bollinger Bands.*3 \/ 4.*\+0.020 pp/ })).toBeVisible();
  expect(table.getByRole('row', { name: /Require both.*1 \/ 4.*-0.010 pp/ })).toBeVisible();
  expect(screen.getByText(/Skipped signals count as zero/)).toBeVisible();
  await user.click(screen.getByRole('button', { name: 'Next 30 min' }));
  expect(screen.queryByText(/Do indicators improve/)).not.toBeInTheDocument();
  filters[1].scored = 3;
  await expect(getStrategyTests(new AbortController().signal)).rejects.toThrow(/inconsistent/);
});

it('separates returns per kept signal from skipped zeros and the expected same-day random selection', async () => {
  const user = userEvent.setup();
  // Synthetic two-day example. RSI keeps two of three signals on day one. Bands keeps the only signal on day two.
  const filters = [
    { id: 'all', scored: 4, active: 4, mean_net_5bp_pct: 0.04, mean_net_10bp_pct: -0.01, delta_5bp_pct: 0, same_day_random_5bp_pct: 0.04 },
    { id: 'rsi', scored: 4, active: 2, mean_net_5bp_pct: 0.01, mean_net_10bp_pct: -0.015, delta_5bp_pct: -0.03, same_day_random_5bp_pct: 0.06 },
    { id: 'bands', scored: 4, active: 1, mean_net_5bp_pct: -0.005, mean_net_10bp_pct: -0.0175, delta_5bp_pct: -0.045, same_day_random_5bp_pct: -0.02 },
    { id: 'both', scored: 4, active: 0, mean_net_5bp_pct: 0, mean_net_10bp_pct: 0, delta_5bp_pct: -0.04, same_day_random_5bp_pct: null },
  ];
  const request = (rows: unknown, rule = 'same-day-random-levels-v1') => {
    const periods = study.cohorts.retrospective.map(b => b.period === 'opening'
      ? { ...b, level_filters: rows, selection_rule: rule } : b);
    vi.stubGlobal('fetch', async () => jsonResponse({ ...study, cohorts: { ...study.cohorts, retrospective: periods } }));
    return getStrategyTests(new AbortController().signal);
  };
  render(<StrategyComparison report={await request(filters)} />);
  await user.click(screen.getByText('Do indicators improve the same level shortlist?'));
  const table = within(screen.getByRole('table', { name: 'Matched level signals' }));
  expect(table.getByRole('columnheader', { name: /Random 5 bp/ })).toBeVisible();
  expect(screen.getByText(/same number of signals at random each day/)).toBeVisible();
  expect(screen.getByText(/same-day-random-levels-v1/)).toBeVisible();
  const cells = (name: RegExp) => within(table.getByRole('row', { name })).getAllByRole('cell').map(c => c.textContent);
  expect(cells(/Require RSI/)).toEqual(['2 / 4', '+0.020%', '+0.060%', '-0.030%', '+0.010%', '-0.015%', '-0.030 pp']);
  expect(cells(/Require both/)).toEqual(['0 / 4', '—', '—', '—', '0.000%', '0.000%', '-0.040 pp']);
  await expect(request(filters, ' ')).rejects.toThrow(/inconsistent/);
  await expect(request(undefined)).rejects.toThrow(/inconsistent/);
  for (const [index, value] of [[0, undefined], [1, null], [2, '0.5'], [3, 0]]) {
    const invalid = filters.map((r, i) => i === index ? { ...r, same_day_random_5bp_pct: value } : r);
    await expect(request(invalid)).rejects.toThrow(/inconsistent/);
  }
});
