import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { CollectorContext } from '../src/analysis';
import AnalysisPanel, { PriceControls } from '../src/components/AnalysisPanel';
import BriefSchedule from '../src/components/BriefSchedule';
import { MovesAndNews } from '../src/components/StrategyResearch';
import { jsonResponse } from './fixtures';

// Synthetic UI fixtures only. No external requests or native alarms.
const cutoff = '2026-12-14T11:00:00+05:30';
const finished = '2026-12-14T11:01:15+05:30';
const coverage = { status: 'partial', compared: 4, total: 6, as_of: cutoff,
  source_url: 'https://example.test/sectors', rule_version: 'test', message: 'Insufficient sector data.' };
const scan = {
  state: 'current', as_of: finished, bar_end: cutoff, rule_version: 'test', market: { status: 'observed', name: 'Nifty 50', return_pct: 0.1 },
  benchmark_name: 'Fictional peers', peer_universe_size: 6, qualified: 0, ranked: [], message: 'Synthetic scan',
  sector_coverage: coverage, sector_outliers: [{ symbol: 'TESTSECTOR', stock_return_pct: 2, sector: 'Fictional',
    sector_peer_count: 3, sector_return_pct: 0.5, sector_excess_pp: 1.5, benchmark_return_pct: 0.1, excess_pp: 1.9 }],
  market_outliers: [{ symbol: 'TESTINDEX', stock_return_pct: 3, benchmark_return_pct: 0.1, excess_pp: 2.9,
    sector: null, sector_excess_pp: null, sector_peer_count: null, sector_return_pct: null }],
};
beforeEach(() => { vi.setSystemTime(new Date(finished)); });
afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); });

it('keeps rolling sector and Nifty comparisons without session replay or review links', async () => {
  vi.stubGlobal('fetch', vi.fn(async () => jsonResponse({ ...scan, session_only: true })));
  render(<MovesAndNews />);
  expect(await screen.findByText('TESTSECTOR')).toBeVisible();
  expect(document.querySelector('a[href*="capture_at"], a[href*="#review/"]')).toBeNull();
  fireEvent.click(screen.getByRole('button', { name: 'Nifty 50' }));
  expect(screen.getByText('TESTINDEX')).toBeVisible();
  expect(document.querySelector('a[href*="capture_at"], a[href*="#review/"]')).toBeNull();
});

it('ranks by sector, shows both gaps, and can switch to a different Nifty list without new requests', async () => {
  const get = vi.fn(async () => jsonResponse(scan));
  vi.stubGlobal('fetch', get);
  render(<MovesAndNews />);
  expect(await screen.findByText('TESTSECTOR')).toBeVisible();
  expect(screen.getByText('4 of 6 stocks compared with peers')).toBeVisible();
  expect(screen.getByText('Fictional · 3 peers averaged +0.50%')).toBeVisible();
  expect(screen.getByText('+1.50 pp')).toBeVisible();
  expect(screen.getByText('+1.90 pp')).toBeVisible();
  fireEvent.click(screen.getByRole('button', { name: 'Nifty 50' }));
  expect(screen.getByText('TESTINDEX')).toBeVisible();
  expect(screen.getByText('—')).toBeVisible();
  expect(screen.queryByText('TESTSECTOR')).toBeNull();
  expect(get).toHaveBeenCalledTimes(1);
});

it('falls back to Nifty explicitly when sector data is unavailable', async () => {
  vi.stubGlobal('fetch', vi.fn(async () => jsonResponse({ ...scan,
    sector_coverage: { ...coverage, compared: 0, status: 'unavailable' }, sector_outliers: [] })));
  render(<MovesAndNews />);
  expect(await screen.findByText(/Showing Nifty instead/)).toBeVisible();
  expect(screen.getByRole('button', { name: 'Sector' })).toBeDisabled();
  expect(screen.getByText('TESTINDEX')).toBeVisible();
});

it('keeps sector comparisons when the index is missing', async () => {
  vi.stubGlobal('fetch', vi.fn(async () => jsonResponse({ ...scan,
    market: { ...scan.market, status: 'unknown', return_pct: null }, market_outliers: [],
    sector_outliers: [{ ...scan.sector_outliers[0], benchmark_return_pct: null, excess_pp: null }] })));
  render(<MovesAndNews />);
  expect(await screen.findByText('TESTSECTOR')).toBeVisible();
  expect(screen.getByRole('button', { name: 'Nifty 50' })).toBeDisabled();
  expect(screen.getByText('—')).toBeVisible();
});

it('saves exactly one IST alarm with optional news and can cancel it', async () => {
  const off = { state: 'off', scheduled_at: null, include_news: false, message: 'Off' };
  let saved = off;
  const change = vi.fn();
  const fetch = vi.fn(async (_url: string, init: RequestInit) => {
    if (init.method === 'PUT') saved = { ...JSON.parse(String(init.body)), message: 'Once', state: 'scheduled' };
    if (init.method === 'DELETE') saved = off;
    return jsonResponse(saved);
  });
  vi.stubGlobal('fetch', fetch);
  render(<BriefSchedule onChange={change} />);
  fireEvent.click(await screen.findByRole('button', { name: 'Schedule once' }));
  expect(fetch).toHaveBeenCalledTimes(1);
  fireEvent.change(screen.getByLabelText('Date (IST)'), { target: { value: '2099-04-16' } });
  fireEvent.change(screen.getByLabelText('Start time (IST)'), { target: { value: '07:12' } });
  fireEvent.click(screen.getByLabelText('Include news & filings'));
  fireEvent.click(screen.getByRole('button', { name: 'Save schedule' }));
  expect(await screen.findByText(/07:12 IST · Includes news/)).toBeVisible();
  expect(fetch).toHaveBeenCalledWith('/api/workspace/brief-schedule', expect.objectContaining({ method: 'PUT',
    body: JSON.stringify({ scheduled_at: '2099-04-16T07:12:00+05:30', include_news: true }) }));
  fireEvent.click(screen.getByRole('button', { name: 'Cancel schedule' }));
  expect(await screen.findByText(/Off · Runs only when you ask/)).toBeVisible();
  expect(change).toHaveBeenCalledTimes(2);
});

it('shows independent news and price status and keeps the price request alive across tabs', async () => {
  let finish!: (response: Response) => void;
  const fetch = vi.fn(() => new Promise<Response>(resolve => { finish = resolve; }));
  vi.stubGlobal('fetch', fetch);
  const reload = vi.fn();
  const value = { error: false, data: { observed_at: finished, jobs: [
    { id: 'news' as const, label: 'News', state: 'partial' as const, started_at: null,
      finished_at: cutoff, next_at: null, detail: 'Missing source' },
  ] } };
  const view = render(<CollectorContext.Provider value={value}>
    <PriceControls view="moves" reload={reload} />
  </CollectorContext.Provider>);
  fireEvent.click(screen.getByRole('button', { name: 'Reanalyze price analysis' }));
  expect(within(screen.getByRole('region', { name: 'News & filings' })).getByText('Idle')).toBeVisible();
  expect(screen.getByRole('button', { name: 'Reanalyze news & filings' })).toBeEnabled();
  view.rerender(<PriceControls view="alerts" reload={reload} />);
  expect(screen.getByRole('button', { name: 'Reanalyze watch levels' })).toBeDisabled();
  expect(screen.getByText(/Also checks Chart shortlist and Live moves/)).toBeVisible();
  await act(async () => finish(jsonResponse({ job: 'charts', state: 'complete', finished_at: finished, message: 'Rechecked.' })));
  expect(reload).toHaveBeenCalledTimes(1);
  expect(fetch).toHaveBeenCalledTimes(1);
  expect(screen.getByText('Rechecked.')).toBeVisible();
});

it('surfaces a refused analysis without inventing a new completed timestamp', async () => {
  const fetch = vi.fn(async () => new Response(JSON.stringify({ detail: 'Collection closed at 15:30 IST.' }), { status: 409 }));
  vi.stubGlobal('fetch', fetch);
  render(<AnalysisPanel job="ideas" label="Trade ideas" reload={vi.fn()} />);
  expect(fetch).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole('button', { name: 'Reanalyze trade ideas' }));
  await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent('Collection closed'));
  expect(screen.getByText('Last analysis —')).toBeVisible();
  expect(fetch).toHaveBeenCalledWith('/api/workspace/reanalyze/ideas',
    expect.objectContaining({ method: 'POST', body: '{"use_ai":false}' }));
});


it('locks reanalysis after 15:30 IST without hiding the last result', () => {
  vi.setSystemTime(new Date('2026-12-14T15:30:00+05:30'));
  render(<AnalysisPanel job="earnings" label="Quarterly results" reload={vi.fn()} />);
  expect(screen.getByRole('button', { name: 'Reanalyze quarterly results' })).toBeDisabled();
  expect(screen.getByText('Checks stop at 15:30 IST')).toBeVisible();
});
