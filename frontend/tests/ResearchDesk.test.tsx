import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import ResearchDesk from '../src/components/ResearchDesk';
import { catalystFixture } from './catalystFixture';
import { jsonResponse } from './fixtures';

// Synthetic payloads for UI checks only.
const asOf = '2026-11-30T11:01:00+05:30',
  cutoff = '2026-11-30T11:00:00+05:30';
const waiting = {
  state: 'waiting',
  as_of: null,
  bar_end: null,
  session_date: null,
  source: 'Fictional test',
  rule_version: 'test',
  universe_size: 0,
  screened: 0,
  qualified: 0,
  coverage: {},
  ranked: [],
  message: 'Awaiting capture.',
};
const stock = {
  rank: 1,
  symbol: 'TESTCO',
  direction: 'support',
  level: 98,
  close: 99,
  previous_session: '2026-11-27',
  bar_end: cutoff,
  available_at: asOf,
  gap_rupees: 1,
  distance_fraction: 0.05,
  rsi: 26,
  bb_confirmed: true,
  rsi_confirmed: true,
  lower_band: 99.5,
  upper_band: 105,
  reasons: ['Fictional setup.'],
  invalidation: 'Gap widens.',
  bars: [{ bar_end: cutoff, available_at: asOf, open: 100, low: 98.5, high: 101, close: 99 }],
};
const complete = {
  ...waiting,
  state: 'current',
  as_of: asOf,
  bar_end: cutoff,
  session_date: '2026-11-30',
  universe_size: 2,
  screened: 2,
  qualified: 1,
  ranked: [stock],
  coverage: { TESTCO: 'qualified', OTHER: 'outside_rule' },
  message: 'Fictional scan.',
};
const brief = {
  status: 'partial',
  as_of: asOf,
  window_start: '2026-11-30',
  window_end: '2026-12-01',
  universe_count: null,
  universe_as_of: null,
  last_success_at: null,
  rule_version: 'test',
  message: 'Membership lookup failed.',
  events: [],
  sources: [
    {
      name: 'Mock source',
      url: 'https://example.test',
      status: 'error',
      observed_at: asOf,
      detail: 'Coverage unknown.',
    },
  ],
};
const alerts = { rule_version: 'test', events: [], levels: [] };
beforeEach(() => window.history.replaceState({}, '', '/desk'));
function mockRoutes(chartPayload: unknown = waiting) {
  const levels: { id: number; symbol: string; price: number; direction: string; created_at: string }[] = [];
  const mock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    if (url.endsWith('/charts')) return jsonResponse(chartPayload);
    if (url.endsWith('/earnings')) return jsonResponse(brief);
    if (url.endsWith('/alerts')) return jsonResponse({ ...alerts, levels });
    if (url.endsWith('/start-scanner') && init?.method === 'POST')
      return jsonResponse({ message: 'Terminal opened.' });
    if (url.endsWith('/levels') && init?.method === 'POST') {
      const entry = { ...JSON.parse(String(init.body)), id: 1, created_at: asOf };
      levels.push(entry);
      return jsonResponse(entry);
    }
    if (url.endsWith('/levels/1') && init?.method === 'DELETE') {
      levels.splice(0);
      return new Response(null, { status: 204 });
    }
    return new Response(null, { status: 404 });
  });
  vi.stubGlobal('fetch', mock);
  return mock;
}
describe('daily desk', () => {
  it('keeps all chart ranks accessible when news coverage differs', async () => {
    const user = userEvent.setup();
    const first = { ...stock, catalyst: catalystFixture(stock.symbol, asOf, cutoff) };
    const second = { ...stock, rank: 2, symbol: 'UNKNOWN' };
    mockRoutes({ ...complete, qualified: 2, ranked: [first, second] });
    render(<ResearchDesk />);
    const firstStock = await screen.findByRole('button', { name: /1\s*TESTCO/ });
    const secondStock = screen.getByRole('button', { name: /2\s*UNKNOWN/ });
    expect(firstStock.compareDocumentPosition(secondStock) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(screen.queryByLabelText('Filter displayed stocks')).not.toBeInTheDocument();
    expect(screen.getByText('News check unavailable')).toBeVisible();
    await user.click(secondStock);
    expect(screen.getByRole('heading', { name: 'UNKNOWN' })).toBeVisible();
    expect(firstStock).toBeVisible();
  });
  it('withholds future news while keeping the observed chart available', async () => {
    const catalyst = catalystFixture(stock.symbol, asOf, cutoff);
    catalyst.evidence = catalyst.later_review!.evidence;
    mockRoutes({ ...complete, ranked: [{ ...stock, catalyst }] });
    render(<ResearchDesk />);
    expect(await screen.findByRole('button', { name: /1\s*TESTCO/ })).toBeVisible();
    expect(screen.getByText('News check unavailable')).toBeVisible();
    expect(screen.queryByText('Synthetic quarterly release')).not.toBeInTheDocument();
  });
  it.each([
    { state: 'current', coverage: 'warming_up', screened: 0, title: 'Indicators are warming up' },
    { state: 'partial', coverage: 'warming_up', screened: 0, title: 'Indicators are warming up' },
    { state: 'partial', coverage: 'missing_previous_session', screened: 0, title: 'No stocks could be screened' },
    { state: 'stale', coverage: 'warming_up', screened: 0, title: 'No stocks could be screened' },
    { state: 'current', coverage: 'outside_rule', screened: 1, title: 'No qualifying charts in this scan' },
  ])('shows the empty shortlist reason for $state/$coverage', async ({ state, coverage, screened, title }) => {
    mockRoutes({ ...complete, state, screened, universe_size: 1, qualified: 0, ranked: [], coverage: { TESTCO: coverage } });
    render(<ResearchDesk />);
    expect(await screen.findByRole('heading', { name: title })).toBeVisible();
    if (title === 'Indicators are warming up') {
      expect(screen.getByText(/20 completed five-minute candles.*10:55 IST.*Scan coverage and rules/)).toBeVisible();
    }
    if (state === 'stale') expect(screen.getByText('Stale scan')).toBeVisible();
  });
  it('offers an explicit login action and keeps source failures distinct from a clean earnings calendar', async () => {
    const user = userEvent.setup();
    const fetch = mockRoutes();
    render(<ResearchDesk />);
    expect(await screen.findByText('Waiting for market candles')).toBeVisible();
    expect(fetch.mock.calls.some(([u]) => String(u).includes('start-scanner'))).toBe(false);
    expect(screen.getByRole('link', { name: /Explore historical charts/ })).toHaveAttribute(
      'href',
      '/history',
    );
    await user.click(screen.getByRole('button', { name: 'Open scanner login' }));
    expect(await screen.findByText('Terminal opened.')).toBeVisible();
    await user.click(screen.getByRole('link', { name: 'Quarterly results' }));
    expect(await screen.findByText('Partial coverage')).toBeVisible();
    await user.click(screen.getByRole('link', { name: 'Skip to workspace' }));
    expect(screen.getByRole('main')).toHaveFocus();
    expect(window.location.hash).toBe('#earnings');
    expect(screen.getByText('Coverage unknown.')).toBeVisible();
    expect(screen.queryByText('No matching results notices')).not.toBeInTheDocument();
  });
  it('saves a chart-derived level only after the explicit save, then removes it', async () => {
    const user = userEvent.setup();
    const fetch = mockRoutes(complete);
    render(<ResearchDesk />);
    expect(await screen.findByRole('img', { name: /TESTCO five-minute candles/ })).toBeVisible();
    await user.click(screen.getByRole('button', { name: 'Watch this level' }));
    expect(await screen.findByRole('textbox', { name: 'NSE symbol' })).toHaveValue('TESTCO');
    expect(screen.getByRole('spinbutton', { name: 'Price (₹)' })).toHaveValue(98);
    expect(fetch.mock.calls.some(([, init]) => init?.method === 'POST')).toBe(false);
    await user.click(screen.getByRole('button', { name: 'Save watch level' }));
    const remove = await screen.findByRole('button', { name: /Remove TESTCO/ });
    expect(remove).toBeVisible();
    await user.click(remove);
    await waitFor(() =>
      expect(screen.queryByRole('button', { name: /Remove TESTCO/ })).not.toBeInTheDocument(),
    );
  });
  it('rejects a future candle on the live view', async () => {
    mockRoutes({
      ...complete,
      ranked: [{ ...stock, bars: [{ ...stock.bars[0], available_at: '2026-11-30T11:02:00+05:30' }] }],
    });
    render(<ResearchDesk />);
    expect(await screen.findByRole('alert')).toHaveTextContent('incomplete research record');
    expect(screen.queryByRole('img', { name: /TESTCO/ })).not.toBeInTheDocument();
  });
});
