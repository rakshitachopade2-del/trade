import { fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { MovesAndNews } from '../src/components/StrategyResearch';
import MoveWindows from '../src/components/MoveWindows';
import { getLiveMoves, type LiveMoves, type OpeningWindow } from '../src/strategyData';
import { jsonResponse } from './fixtures';

// Synthetic UI records only. No market observations or live API calls.
const time = (hm: string) => '2026-12-16T' + hm + ':00+05:30';
const opening = time('09:15'), end = time('09:25'), published = time('09:27');
const prior = '2026-12-15T15:15:00+05:30';
function period(from: string | null, to: string, at: string): OpeningWindow {
  const rows = ['TEST_A','TEST_B','TEST_C','TEST_D'].map((symbol, i) => ({
    symbol, start: from, start_price: 100, end_price: 99 + i, available_at: at, stock_return_pct: -1 + i,
    sector: 'Fictional', sector_return_pct: 1 - i / 3, sector_excess_pp: -2 + i * 4 / 3, sector_peer_count: 3,
  }));
  return { status: 'available', as_of: at, start: from, end: to, total: 4, compared: 4, over_1pp: 2,
    sector_top: [rows[0], rows[3], rows[1], rows[2]], stock_top: [rows[3], rows[0], rows[2], rows[1]],
    message: '', sector_as_of: time('09:00'), sector_source: 'https://example.test', sector_sha256: 'test' };
}
function synthetic() {
  const waiting: OpeningWindow = { ...period(opening, end, published), status: 'waiting', start: null, end: null,
    as_of: null, total: 0, compared: 0, over_1pp: 0, sector_top: [], stock_top: [], message: 'Waiting for 09:30.' };
  return { state: 'current' as const, as_of: published, bar_end: end, rule_version: 'test',
    market: { status: 'unknown' as const, name: 'Synthetic index', return_pct: null },
    benchmark_name: 'Synthetic peers', peer_universe_size: 0, qualified: 0, ranked: [], message: 'Rolling unavailable.',
    opening: { rule_version: 'test', source: 'Synthetic prices', windows: {
      gap: period(prior, opening, published), since_open: period(opening, end, published), first_15: waiting,
    } } };
}
function load(scan: LiveMoves) {
  const get = vi.fn(async () => jsonResponse(scan));
  vi.stubGlobal('fetch', get);
  render(<MovesAndNews />);
  return get;
}

beforeEach(() => vi.setSystemTime(new Date(time('10:00'))));
afterEach(() => {
  vi.useRealTimers();
  window.history.replaceState({}, '', '/desk#moves');
});

it('retains session-only opening comparisons without saved scan or stock review links', async () => {
  load({ ...synthetic(), session_only: true });
  fireEvent.click(await screen.findByRole('button', { name: 'Stock move' }));
  expect(screen.getAllByRole('rowheader')[0]).toHaveTextContent('TEST_D');
  expect(screen.getByText(/Prices update automatically/)).toBeVisible();
  expect(screen.queryByRole('button', { name: 'Reanalyze price analysis' })).toBeNull();
  expect(document.querySelector('a[href*="capture_at"], a[href*="#review/"]')).toBeNull();
});

it('shows since-open peers immediately, switches ranking locally and separates the opening gap', async () => {
  const get = load(synthetic());
  expect(await screen.findByRole('button', { name: /Since open/ })).toHaveAttribute('aria-pressed', 'true');
  expect(screen.queryByText(/08:55|0 stocks measured|Nifty|Rolling unavailable/)).toBeNull();
  expect(screen.getByRole('button', { name: /First 15 min From 09:30/ })).toBeDisabled();
  expect(screen.getByRole('button', { name: /Last 30 min From 09:50/ })).toBeDisabled();
  expect(screen.getAllByRole('rowheader')[0]).toHaveTextContent('TEST_A');
  expect(screen.getByText(/4 of 4 stocks/)).toHaveTextContent('2 at least 1 pp above or below peers');
  fireEvent.click(screen.getByRole('button', { name: 'Stock move' }));
  expect(screen.getAllByRole('rowheader')[0]).toHaveTextContent('TEST_D');
  fireEvent.click(screen.getByRole('button', { name: /Opening gap/ }));
  expect(screen.getByText(/Previous session’s last five-minute close/)).toBeVisible();
  const link = new URL(screen.getByRole('link', { name: 'Link to this scan' }).getAttribute('href')!, location.href);
  expect(link.searchParams.get('move_rank')).toEqual('stock');
  expect(link.searchParams.get('move_window')).toEqual('gap');
  expect(get).toHaveBeenCalledTimes(1);
});

it('keeps the selected period when rolling comparisons become available, then pins the original 15-minute scan', () => {
  const scan = synthetic();
  function view(data: LiveMoves) {
    return <MoveWindows scan={data} panel="moves">Rolling ready</MoveWindows>;
  }
  const { rerender } = render(view(scan));
  fireEvent.click(screen.getByRole('button', { name: /Opening gap/ }));
  scan.peer_universe_size = 4;
  scan.as_of = time('09:52');
  scan.bar_end = time('09:50');
  scan.opening.windows.first_15 = period(opening, time('09:30'), time('09:32'));
  rerender(view(scan));
  expect(screen.getByRole('button', { name: /Opening gap/ })).toHaveAttribute('aria-pressed', 'true');
  fireEvent.click(screen.getByRole('button', { name: /First 15 min/ }));
  const link = screen.getByRole('link', { name: /Chart and news for TEST_A/ });
  expect(link).toHaveAttribute('href', '/desk?capture_at=' + encodeURIComponent(time('09:32')) + '#review/TEST_A');
  fireEvent.click(screen.getByRole('button', { name: /Last 30 min/ }));
  expect(screen.getByText('Rolling ready')).toBeVisible();
  expect(screen.queryByRole('table')).toBeNull();
});

it('uses rolling by default after warm-up, supports a pinned opening view and discloses a missing sector', async () => {
  const scan = synthetic();
  scan.peer_universe_size = 4;
  scan.bar_end = time('09:50');
  scan.as_of = time('09:51');
  scan.opening.windows.since_open = period(opening, scan.bar_end, scan.as_of);
  scan.opening.windows.first_15 = period(opening, time('09:30'), time('09:32'));
  const initial = render(<MoveWindows scan={scan} panel="moves">Rolling ready</MoveWindows>);
  expect(screen.getByText('Rolling ready')).toBeVisible();
  initial.unmount();
  const w = scan.opening.windows.gap;
  w.compared = w.over_1pp = 0;
  w.sector_top = [];
  w.sector_as_of = null;
  w.stock_top = w.stock_top.map(r => ({ ...r, sector: null, sector_return_pct: null,
    sector_excess_pp: null, sector_peer_count: 0 }));
  w.message = 'Sector data unavailable.';
  window.history.replaceState({}, '', '/desk?capture_at=' + encodeURIComponent(scan.as_of) + '&move_window=gap#moves');
  load(scan);
  expect(await screen.findByText('Sector data unavailable.')).toBeVisible();
  expect(screen.getByRole('button', { name: 'Sector gap' })).toBeDisabled();
  expect(screen.getByRole('button', { name: 'Stock move' })).toHaveAttribute('aria-pressed', 'true');
  expect(screen.getAllByRole('rowheader')[0]).toHaveTextContent('TEST_D');
});

it('labels quote previews and hides prior-session rankings and stock links', async () => {
  const at = time('09:16');
  vi.setSystemTime(new Date(Date.parse(at) + 12_000));
  const scan = synthetic();
  const gap = period(null, at, at), since = period(opening, at, at);
  for (const w of [gap, since]) {
    for (const row of w.stock_top) Object.assign(row, { last_trade_at: at, quote_at: at });
  }
  load({ ...scan, peer_universe_size: 4, as_of: prior, bar_end: prior,
    opening: { ...scan.opening, preview: true, windows: {
      ...scan.opening.windows, gap, since_open: since,
    } } });
  expect(await screen.findByText(/Opening quotes · provisional/)).toBeVisible();
  expect(screen.getByText(/excluded from paper tests/)).toBeVisible();
  expect(screen.getByText(/Quote snapshot received 09:16:00 IST · 12s old/)).toBeVisible();
  expect(screen.getAllByRole('rowheader')[0]).toHaveTextContent('Last trade 09:16:00 IST');
  expect(screen.queryByRole('link', { name: /Chart and news/ })).toBeNull();
  expect(screen.queryByRole('button', { name: /Last 30/ })).toBeNull();
  expect(screen.queryByText(/stocks measured|Saved session/)).toBeNull();
  fireEvent.click(screen.getByRole('button', { name: /Opening gap/ }));
  expect(screen.getByText(/Previous close from Kite/)).toBeVisible();
});

it('rejects future opening observations and incomplete peer evidence', async () => {
  for (const kind of ['row', 'first_15', 'sector', 'peers']) {
    const scan = synthetic();
    const windows = scan.opening.windows;
    if (kind === 'row') windows.gap.sector_top[0].available_at = time('09:28');
    if (kind === 'first_15') windows.first_15 = period(opening, time('09:30'), time('09:32'));
    if (kind === 'sector') windows.since_open.sector_as_of = time('09:31');
    if (kind === 'peers') windows.gap.sector_top[0].sector_peer_count = 2;
    vi.stubGlobal('fetch', vi.fn(async () => jsonResponse(scan)));
    await expect(getLiveMoves(new AbortController().signal)).rejects.toThrow(/incomplete or inconsistent/);
  }
});
