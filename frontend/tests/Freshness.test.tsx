import { act, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import Freshness, { FrozenStudy } from '../src/components/Freshness';
import ResearchDesk from '../src/components/ResearchDesk';
import { readFreshness, type Freshness as Block } from '../src/freshness';
import { jsonResponse } from './fixtures';

// Fictional timings for UI checks only.
const t = (hm: string, day = '04') => `2026-12-${day}T${hm}:00+05:30`;
const fresh: Block = {
  state: 'fresh', data_cutoff: t('10:00'), analysis_started: null, analysis_finished: t('10:02'),
  next_expected: t('10:07'), coverage: { done: 218, total: 218 }, reason: null, rule_version: 'freshness-v1',
};
const block = () => screen.getByRole('status', { name: /Data freshness/ });

beforeEach(() => {
  vi.useFakeTimers();
  vi.setSystemTime(new Date(t('10:03')));
});
afterEach(() => vi.useRealTimers());

describe('freshness block', () => {
  it('leads with the market-data cutoff, then analysis, next update and age', () => {
    render(<Freshness block={fresh} staleAfterMinutes={12} />);
    expect(block()).toHaveAccessibleName('Data freshness: Current');
    expect(block()).toHaveTextContent('Based on data up to 10:00');
    expect(block()).toHaveTextContent('analysed 10:02 · next update ≈ 10:07 · 3 min old · 218 of 218 priced');
  });

  it('ticks the age every 30 seconds and turns stale when it crosses the threshold', () => {
    render(<Freshness block={fresh} staleAfterMinutes={12} />);
    act(() => { vi.advanceTimersByTime(9 * 60_000); });  // 10:12, exactly 12 minutes
    expect(block()).toHaveTextContent('12 min old');
    expect(block()).toHaveAccessibleName('Data freshness: Current');
    act(() => { vi.advanceTimersByTime(30_000); });
    expect(block()).toHaveAccessibleName('Data freshness: Stale');
    expect(block()).toHaveTextContent('Data is 12 min old. The next update is overdue.');
  });

  it('shows updating with the previous cutoff', () => {
    render(<Freshness block={{ ...fresh, state: 'updating', analysis_started: t('10:06') }} />);
    expect(block()).toHaveTextContent('Updating… (started 10:06). Showing results from 10:00.');
  });

  it.each([
    ['stale', 'Stale', 'Data is 14 min old. Expected a new chart scan every 5 minutes.'],
    ['failed', 'Failed', 'Scan failed: 0 of 218 stocks priced at 13:05. Results unavailable.'],
    ['market_closed', 'Market closed', 'Market closed. Last data 15:10 on Tue 1 Dec.'],
    ['not_started', 'Not started', 'Chart scan not started today. Open scanner login.'],
  ] as const)('labels %s and gives its reason', (state, label, reason) => {
    const { container } = render(<Freshness block={{ ...fresh, state, reason }} />);
    expect(block()).toHaveAccessibleName('Data freshness: ' + label);
    expect(block()).toHaveTextContent(reason);
    expect(container.firstElementChild!.className).toContain(state);
  });

  it('dates times from another day and does not turn a closed market stale', () => {
    const closed = { ...fresh, state: 'market_closed' as const, data_cutoff: t('15:10', '01'), next_expected: t('09:20', '07') };
    render(<Freshness block={closed} staleAfterMinutes={12} />);
    expect(block()).toHaveAccessibleName('Data freshness: Market closed');
    expect(block()).toHaveTextContent('Based on data up to 01 Dec 2026, 15:10');
    expect(block()).toHaveTextContent('next update ≈ 07 Dec 2026, 09:20');
    expect(block()).toHaveTextContent('2 days old');
  });

  it('marks historical studies as frozen', () => {
    render(<FrozenStudy />);
    expect(screen.getByRole('note')).toHaveTextContent('Historical study · frozen dataset');
  });

  it('accepts a missing block and rejects a malformed one', () => {
    expect(readFreshness(undefined)).toBeNull();
    expect(readFreshness(fresh)).toEqual(fresh);
    expect(() => readFreshness({ ...fresh, state: 'ok' })).toThrow();
    expect(() => readFreshness({ ...fresh, coverage: { done: 5, total: 2 } })).toThrow();
    expect(() => readFreshness({ ...fresh, data_cutoff: '2026-12-04T10:00:00' })).toThrow();
  });
});

describe('chart shortlist with freshness', () => {
  const stock = {
    rank: 1, symbol: 'TESTCO', direction: 'support', level: 98, close: 99, previous_session: '2026-12-03',
    bar_end: t('10:00'), available_at: t('10:01'), gap_rupees: 1, distance_fraction: 0.05, rsi: 26,
    bb_confirmed: true, rsi_confirmed: true, lower_band: 99.5, upper_band: 105, reasons: ['Fictional setup.'],
    invalidation: 'Gap widens.', bars: [{ bar_end: t('10:00'), available_at: t('10:01'), open: 100, low: 98.5, high: 101, close: 99 }],
  };
  const scan = {
    state: 'current', as_of: t('10:02'), bar_end: t('10:00'), session_date: '2026-12-04', source: 'Fictional test',
    rule_version: 'test', universe_size: 2, screened: 2, qualified: 1, ranked: [stock],
    coverage: { TESTCO: 'qualified', OTHER: 'outside_rule' }, message: 'Fictional scan.',
  };
  function serve(chart: unknown) {
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
      if (String(input).endsWith('/charts')) return jsonResponse(chart);
      if (String(input).endsWith('/alerts')) return jsonResponse({ rule_version: 'test', events: [], levels: [] });
      return new Response(null, { status: 404 });
    }));
  }

  it('keeps the previous shortlist visible while a new scan runs', async () => {
    vi.setSystemTime(new Date(t('10:06')));
    serve({ ...scan, freshness: { ...fresh, state: 'updating', analysis_started: t('10:05') } });
    window.history.replaceState({}, '', '/desk#charts');
    await act(async () => { render(<ResearchDesk />); });
    expect(block()).toHaveTextContent('Updating… (started 10:05). Showing results from 10:00.');
    expect(screen.getByRole('heading', { name: 'TESTCO' })).toBeVisible();
  });

  it('reports a failed scan instead of an empty shortlist (1 Dec 13:05)', async () => {
    vi.setSystemTime(new Date(t('13:25', '01')));
    const failed = {
      ...scan, state: 'partial', as_of: '2026-12-01T13:24:58+05:30', bar_end: t('13:05', '01'), session_date: '2026-12-01',
      universe_size: 218, screened: 0, qualified: 0, ranked: [], coverage: { A: 'cycle_deadline' },
      freshness: { ...fresh, state: 'failed', data_cutoff: t('13:05', '01'), coverage: { done: 0, total: 218 },
        reason: 'Scan failed: 0 of 218 stocks priced at 13:05. Results unavailable.' },
    };
    serve(failed);
    window.history.replaceState({}, '', '/desk#charts');
    await act(async () => { render(<ResearchDesk />); });
    expect(block()).toHaveAccessibleName('Data freshness: Failed');
    expect(screen.getByRole('heading', { name: 'Scan failed: 0 of 218 stocks priced at 13:05' })).toBeVisible();
    expect(screen.queryByText('No stocks could be screened')).not.toBeInTheDocument();
  });

  it('still reports the failed scan the next day, when the scanner has not started (3 Dec)', async () => {
    vi.setSystemTime(new Date(t('10:00', '03')));
    serve({
      ...scan, state: 'stale', as_of: '2026-12-01T15:26:11+05:30', bar_end: t('15:10', '01'), session_date: '2026-12-01',
      universe_size: 218, screened: 0, qualified: 0, ranked: [], coverage: { A: 'cycle_deadline' },
      freshness: { ...fresh, state: 'not_started', data_cutoff: t('15:10', '01'), next_expected: null,
        coverage: { done: 0, total: 218 }, reason: 'Chart scan not started today. Open scanner login.' },
    });
    window.history.replaceState({}, '', '/desk#charts');
    await act(async () => { render(<ResearchDesk />); });
    expect(block()).toHaveAccessibleName('Data freshness: Not started');
    expect(screen.getByRole('button', { name: 'Open scanner login' })).toBeVisible();
    expect(screen.getByRole('heading', { name: 'Scan failed: 0 of 218 stocks priced at 15:10' })).toBeVisible();
  });
});
