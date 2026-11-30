import { act, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import HistoricalReplay from '../src/components/HistoricalReplay';
import { jsonResponse } from './fixtures';

// All test candles and values below are invented.
const iso = (hm: string) => `2025-11-03T${hm}:00+05:30`;
const times = [iso('11:01'), iso('12:01')];
const metadata = { mode: 'retrospective_archive_replay', cohort: 'november', rule_version: 'fictional-test',
  sources: ['fictional test'], as_of_times: times, evaluation_start: '2025-11-03', evaluation_end: '2025-11-04',
  symbols: ['EXAMPLE'], price_basis_check: {date: '2025-10-31', source: '', excluded_symbols: []} };
const candle = {bar_end: iso('11:00'), available_at: times[0], open: 10, high: 11, low: 9, close: 9.5};
const candidate = { symbol: 'EXAMPLE', close: 9.5, direction: 'support', level: 9, distance_fraction: .1,
  bb_confirmed: false, rsi_confirmed: false, lower_band: 8, upper_band: 12, rsi: 41, previous_session: '2025-10-31',
  eligibility_source: '', last_available_at: times[0] };
const scan = { cohort: 'november', as_of: times[0], bar_end: iso('11:00'), coverage: {EXAMPLE:'qualified'},
  ranked: [candidate], distance_order: ['EXAMPLE'], charts: {EXAMPLE: [candle]} };
const emptyScan = { ...scan, as_of: times[1], bar_end: iso('12:00'), coverage: {EXAMPLE: 'outside_rule'}, ranked: [], distance_order: [], charts: {} };
const method = { visited: 0, reviewed: 1, unknown: 0 };
const outcome = { cohort: 'november', as_of: times[0], symbol: 'EXAMPLE', window_start: iso('11:05'), window_end: iso('11:35'),
  level_visited: false, future_bars: [], summary: {by_method: {indicators: method, distance_only: method}, scan_count: 2, scans_with_candidates: 1} };

describe('historical replay', () => {
  it('loads a blind scan and drops a pending reveal when the user advances', async () => {
    let resolveReveal: ((value: Response) => void) | undefined;
    const mock = vi.fn(async (input: RequestInfo | URL) => {
      const url = new URL(String(input), 'http://localhost');
      if (url.pathname.endsWith('/reveal')) return new Promise<Response>(r => { resolveReveal = r; });
      if (url.pathname.endsWith('/scan')) return jsonResponse(url.searchParams.get('as_of') === times[0] ? scan : emptyScan);
      return jsonResponse(metadata);
    });
    vi.stubGlobal('fetch', mock);
    const user = userEvent.setup();
    render(<HistoricalReplay/>);
    expect(await screen.findByRole('heading', {name:'EXAMPLE'})).toBeInTheDocument();
    expect(mock.mock.calls.some(([url]) => String(url).includes('/reveal'))).toBe(false);
    await user.click(screen.getByRole('button', {name:'Reveal next 30 minutes'}));
    await waitFor(() => expect(resolveReveal).toBeDefined());
    await user.click(screen.getByRole('button', {name:'Next scan'}));
    expect(await screen.findByRole('heading', {name:'No stocks qualified'})).toBeInTheDocument();
    await act(async () => { resolveReveal!(jsonResponse(outcome)); });
    expect(screen.queryByText('No revisit in the scoring window')).not.toBeInTheDocument();
    await user.click(screen.getByRole('button', {name:'Previous scan'}));
    expect(await screen.findByRole('button', {name:'Reveal next 30 minutes'})).toBeInTheDocument();
  });

  it('reveals, compares and then hides outcomes only on user request', async () => {
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => jsonResponse(
      String(input).includes('/reveal') ? outcome : String(input).includes('/scan') ? scan : metadata
    )));
    const user = userEvent.setup();
    render(<HistoricalReplay/>);
    await user.click(await screen.findByRole('button', {name:'Reveal next 30 minutes'}));
    expect(await screen.findByText('No revisit in the scoring window')).toBeInTheDocument();
    await user.click(screen.getByText('Compare ranking methods for the full period'));
    expect(screen.getByText('Distance to level alone')).toBeVisible();
    await user.click(screen.getByRole('button', {name:'Hide outcome'}));
    expect(screen.queryByText('No revisit in the scoring window')).not.toBeInTheDocument();
    expect(screen.queryByText('Distance to level alone')).not.toBeInTheDocument();
  });

  it('rejects candles unavailable at the scan and shows a recoverable error', async () => {
    const bad = {...scan, charts:{EXAMPLE:[{...candle, available_at: iso('11:04')}]}};
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => jsonResponse(String(input).includes('/scan') ? bad : metadata)));
    render(<HistoricalReplay/>);
    expect(await screen.findByRole('alert')).toHaveTextContent('inconsistent replay data');
    expect(screen.queryByRole('img', {name: /EXAMPLE/})).not.toBeInTheDocument();
    expect(screen.getByRole('button', {name:'Retry'})).toBeInTheDocument();
  });
});
