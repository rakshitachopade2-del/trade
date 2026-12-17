import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import StrategyResearch from '../src/components/StrategyResearch';
import { jsonResponse } from './fixtures';
import { syntheticStrategies, strategyRoute } from './strategyFixtures';

// Fictional signals for the presentation tests. No external service is contacted.
const empty = { first_session: null, last_session: null, sessions: 0, signals: 0, scored: 0,
  pending: 0, missing: 0, ineligible: 0, methods: [], by_news: [] };
const metric = { method: 'momentum', news_kind: null, news_coverage: null, scored: 3, active: 3, positive: 2,
  net_positive: 1, mean_gross_pct: 0.02, mean_net_5bp_pct: -0.03, mean_net_10bp_pct: -0.08 };
const fade = { ...metric, method: 'fade', positive: 1, net_positive: 1,
  mean_gross_pct: -0.02, mean_net_5bp_pct: -0.07, mean_net_10bp_pct: -0.12 };
const report = { protocol_version: 'synthetic-test', started_at: '2026-11-30T12:50:00+05:30',
  as_of: '2026-11-30T13:05:00+05:30', cohorts: {
    prospective: { ...empty, first_session: '2026-11-30', last_session: '2026-11-30', sessions: 1, signals: 1, pending: 1 },
    retrospective: { ...empty, first_session: '2026-11-30', last_session: '2026-11-30', sessions: 1, signals: 3,
      scored: 3, methods: [metric, fade, { ...fade, method: 'news_fade', active: 2 }], by_news: [metric, fade].map(row => ({ ...row, news_kind: 'no_match', news_coverage: 'partial' })) },
  } };
const open = () => {
  window.history.replaceState({}, '', '/desk#strategies/paper');
  render(<StrategyResearch />);
};
afterEach(() => {
  vi.unstubAllGlobals();
  vi.useRealTimers();
  window.history.replaceState({}, '', '/desk');
});

describe('paper stock tests', () => {
  it('opens the report directly, separates forward and replay evidence, and reanalyzes on request', async () => {
    const user = userEvent.setup();
    vi.setSystemTime(new Date('2026-12-14T11:01:00+05:30'));
    const fetch = vi.fn(async (url: string) => jsonResponse(url === '/api/workspace/reanalyze/paper'
      ? { job: 'paper', state: 'complete', finished_at: new Date().toISOString(), message: 'Paper outcomes checked.' }
      : url === strategyRoute ? syntheticStrategies : report));
    vi.stubGlobal('fetch', fetch);
    open();
    const replay = await screen.findByRole('region', { name: 'Retrospective replay' });
    const forward = screen.getByRole('region', { name: 'Forward paper test' });
    expect(within(forward).getByText(/no complete 30-minute outcomes/i)).toBeVisible();
    expect(within(forward).queryByRole('table')).not.toBeInTheDocument();
    const outcomes = within(replay).getByRole('table', { name: 'Simulated stock returns per scored opportunity, including flat positions' });
    expect(within(outcomes).getByRole('cell', { name: '-0.030%' })).toBeVisible();
    expect(within(outcomes).getByRole('cell', { name: '2/3 (66.7%)' })).toBeVisible();
    expect(within(outcomes).getByRole('cell', { name: '2 / 3' })).toBeVisible();
    expect(screen.getByRole('link', { name: 'Paper tests' })).toHaveAttribute('aria-current', 'page');
    expect(fetch).toHaveBeenCalledTimes(2);
    expect(fetch).toHaveBeenCalledWith(strategyRoute, expect.anything());
    expect(fetch).toHaveBeenCalledWith('/api/research/paper-tests', expect.anything());
    await user.click(screen.getByText('Entry timing, news rules and trading costs'));
    expect(screen.getByText(/Allow one minute to review the signal/)).toBeVisible();
    await user.click(within(replay).getByText('Compare outcomes by news at the signal'));
    await user.selectOptions(within(replay).getByLabelText('Direction to compare'), 'fade');
    const news = within(replay).getByRole('table', { name: 'Outcomes by news known at the signal' });
    expect(within(news).getByRole('rowheader', { name: /No matching news.*partial coverage/i })).toBeVisible();
    expect(within(news).getByRole('cell', { name: '-0.070%' })).toBeVisible();
    expect(fetch).toHaveBeenCalledTimes(2);
    await user.click(screen.getByRole('button', { name: 'Reanalyze paper tests' }));
    expect(await screen.findByRole('region', { name: 'Retrospective replay' })).toBeVisible();
    expect(within(replay).getByLabelText('Direction to compare')).toHaveValue('fade');
    expect(news).toBeVisible();
    expect(fetch).toHaveBeenCalledWith('/api/workspace/reanalyze/paper', expect.objectContaining({ method: 'POST' }));
    expect(fetch).toHaveBeenCalledTimes(5);
    expect(fetch.mock.calls.filter(([url]) => url === strategyRoute)).toHaveLength(2);
    expect(fetch.mock.calls.filter(([url]) => url === '/api/research/paper-tests')).toHaveLength(2);
  });

  it('handles a malformed report and recovers to an empty local ledger', async () => {
    const user = userEvent.setup();
    const getOriginal = vi.fn()
      .mockResolvedValueOnce(jsonResponse({}))
      .mockResolvedValueOnce(jsonResponse({ ...report, as_of: null, started_at: null,
        cohorts: { prospective: empty, retrospective: empty } }));
    vi.stubGlobal('fetch', vi.fn(async (url: string) => url === strategyRoute ? jsonResponse(syntheticStrategies) : getOriginal()));
    open();
    expect(await screen.findByRole('alert')).toHaveTextContent('incomplete measurements');
    expect(await screen.findByRole('region', { name: 'Strategy comparison' })).toBeVisible();
    await user.click(screen.getByRole('button', { name: 'Retry connection' }));
    expect(await screen.findByText(/Awaiting the first saved report/)).toBeVisible();
    expect(screen.getAllByText('No signals have been recorded in this sample yet.')).toHaveLength(2);
  });

  it('retries the comparison alone and preserves the original results', async () => {
    const user = userEvent.setup();
    const compare = vi.fn().mockResolvedValueOnce(jsonResponse({}, 503))
      .mockResolvedValueOnce(jsonResponse(syntheticStrategies));
    const fetch = vi.fn(async (url: string) => url === strategyRoute ? compare() : jsonResponse(report));
    vi.stubGlobal('fetch', fetch);
    open();
    expect(await screen.findByRole('alert')).toHaveTextContent('HTTP 503');
    const original = await screen.findByRole('region', { name: 'Retrospective replay' });
    await user.click(screen.getByRole('button', { name: 'Retry strategy comparison' }));
    expect(await screen.findByRole('region', { name: 'Strategy comparison' })).toBeVisible();
    expect(original).toBeVisible();
    expect(fetch.mock.calls.map(([url]) => url)).toEqual(['/api/research/paper-tests', strategyRoute, strategyRoute]);
  });
});
