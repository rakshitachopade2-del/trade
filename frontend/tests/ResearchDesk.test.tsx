import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import ResearchDesk from '../src/components/ResearchDesk';
import { CollectorContext } from '../src/analysis';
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
const calendar = {
  status: 'checked', source_url: 'https://example.test/calendar', observed_at: asOf,
  window_rows: 12, eligible_rows: 1,
  unresolved: [{ symbol: 'TESTCO', event_date: '2026-12-01', purpose: 'Financial results' }],
};
beforeEach(() => window.history.replaceState({}, '', '/desk'));
afterEach(() => vi.useRealTimers());
function mockRoutes(chartPayload: unknown = waiting, earningsPayload: unknown = brief) {
  const levels: { id: number; symbol: string; price: number; direction: string; created_at: string }[] = [];
  const mock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    if (url.endsWith('/charts')) return jsonResponse(chartPayload);
    if (url.endsWith('/earnings')) return jsonResponse(earningsPayload);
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
  it('shows session-only charts without saved links, alert actions or manual price checks', async () => {
    vi.useFakeTimers({ toFake: ['Date'] });
    vi.setSystemTime(new Date(asOf));
    mockRoutes({ ...complete, session_only: true });
    render(<ResearchDesk />);
    expect(await screen.findByRole('heading', { name: 'TESTCO' })).toBeVisible();
    expect(screen.getByText(/Prices update automatically/)).toHaveTextContent('Control+C');
    expect(screen.queryByRole('button', { name: /Watch this level|Reanalyze price analysis/ })).toBeNull();
    expect(screen.getByRole('button', { name: 'Reanalyze news & filings' })).toBeEnabled();
    expect(screen.queryByRole('link', { name: /Review TESTCO|Link to this/ })).toBeNull();
  });
  it('avoids duplicate logins and explains unavailable tools while waiting for session prices', async () => {
    vi.useFakeTimers({ toFake: ['Date'] });
    vi.setSystemTime(new Date(asOf));
    mockRoutes({ ...waiting, session_only: true });
    render(<CollectorContext.Provider value={{ error: false, data: { observed_at: asOf, jobs: [{
      id: 'charts', label: 'Chart scan', state: 'waiting', session_only: true,
      started_at: null, finished_at: null, next_at: null, detail: 'Waiting',
    }] } }}><ResearchDesk /></CollectorContext.Provider>);
    expect(await screen.findByText(/Complete the Kite sign-in/)).toBeVisible();
    expect(screen.queryByRole('button', { name: 'Open scanner login' })).toBeNull();
    const user = userEvent.setup();
    for (const name of ['Stock review', 'Watch levels & alerts', 'Trade ideas']) {
      await user.click(screen.getByRole('link', { name }));
      expect(screen.getByRole('heading', { name })).toBeVisible();
      expect(screen.getByText(/Saved stock reviews, alerts and trade ideas are paused/)).toBeVisible();
    }
  });
  it('preserves chart selection and open details through a slow poll, failure and retry', async () => {
    vi.useFakeTimers();
    const data = { ...complete, qualified: 2, ranked: [stock, { ...stock, symbol: 'OTHER', rank: 2 }] };
    let reads = 0;
    let finishPoll!: (value: Response) => void;
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
      if (String(input).endsWith('/alerts')) return jsonResponse(alerts);
      if (String(input).endsWith('/charts')) {
        if (++reads === 2) return new Promise<Response>(resolve => { finishPoll = resolve; });
        return jsonResponse(data);
      }
      return new Response(null, { status: 404 });
    }));
    await act(async () => { render(<ResearchDesk />); });
    fireEvent.click(screen.getByRole('button', { name: /2\s*OTHER/ }));
    const summary = screen.getByText('Scan coverage and rules');
    fireEvent.click(summary);
    const chart = screen.getByRole('heading', { name: 'OTHER' });
    await act(async () => { vi.advanceTimersByTime(30_000); });
    expect(reads).toBe(2);
    expect(chart).toBeVisible();
    expect(summary.closest('details')).toHaveAttribute('open');
    await act(async () => { finishPoll(jsonResponse({}, 503)); });
    expect(screen.getByRole('alert')).toHaveTextContent('Showing the last loaded results');
    expect(screen.getByText('Last loaded scan')).toBeVisible();
    expect(chart).toBeVisible();
    await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Retry connection' })); });
    expect(reads).toBe(3);
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    expect(chart).toBeVisible();
    expect(summary.closest('details')).toHaveAttribute('open');
  });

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
    vi.useFakeTimers({ toFake: ['Date'] });
    vi.setSystemTime(new Date(asOf));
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
    expect(screen.getByRole('heading', { name: 'No confirmed quarterly notices in the sources checked' })).toBeVisible();
    expect(screen.getByText(/an eligible company could still have results scheduled/i)).toBeVisible();
    expect(screen.getByText('Mock source', { exact: false }).closest('details')).toHaveAttribute('open');
  });
  it('closes scanner login at 15:30 IST while keeping saved research accessible', async () => {
    vi.useFakeTimers({ toFake: ['Date'] });
    vi.setSystemTime(new Date('2026-11-30T15:30:00+05:30'));
    const fetch = mockRoutes();
    render(<ResearchDesk />);
    expect(await screen.findByText('Scanner closed for today at 15:30 IST.')).toBeVisible();
    expect(screen.queryByRole('button', { name: 'Open scanner login' })).toBeNull();
    expect(screen.getByRole('link', { name: /Explore historical charts/ })).toHaveAttribute('href', '/history');
    expect(fetch.mock.calls.some(([u]) => String(u).includes('start-scanner'))).toBe(false);
  });
  it.each([
    ['ready', 'No quarterly notices found for this window'],
    ['unavailable', 'Quarterly results could not be verified'],
    ['not_run', 'The quarterly results check has yet to run'],
    ['stale', 'Today’s quarterly results are still unknown'],
  ])('explains the empty quarterly calendar when the saved brief is %s', async (status, heading) => {
    const collected = status === 'ready' || status === 'stale';
    mockRoutes(waiting, {
      ...brief, status, as_of: collected ? asOf : null, universe_count: collected ? 2 : null,
      universe_as_of: collected ? '2026-11-27' : null, last_success_at: collected ? asOf : null,
      sources: [], message: 'Synthetic calendar check.',
    });
    window.location.hash = '#earnings';
    render(<ResearchDesk />);
    expect(await screen.findByRole('heading', { name: heading })).toBeVisible();
    expect(screen.getByText(/Window 30 Nov 2026 – 1 Dec 2026/)).toBeVisible();
    expect(screen.getByRole('button', { name: 'Reanalyze quarterly results' })).toBeVisible();
    const metric = (name: string) => screen.getByText(name).nextElementSibling;
    expect(metric('Latest saved check')).toHaveTextContent(collected ? /11:01 IST/ : 'Unknown');
    expect(metric('Options-listed stocks')).toHaveTextContent(collected ? '2' : 'Unknown');
    expect(metric('Stock list dated')).toHaveTextContent(collected ? '27 Nov 2026' : 'Unknown');
  });
  it('shows eligible calendar entries with an unknown period separately from confirmed results', async () => {
    mockRoutes(waiting, { ...brief, calendar_check: calendar });
    window.location.hash = '#earnings';
    render(<ResearchDesk />);
    const section = within(await screen.findByRole('region', { name: 'NSE equity event calendar' }));
    expect(section.getByText('All equity entries in this window').nextElementSibling).toHaveTextContent('12');
    expect(section.getByText('Entries for options-listed stocks').nextElementSibling).toHaveTextContent('1');
    expect(section.getByRole('heading', { name: /awaiting quarterly confirmation/ })).toBeVisible();
    expect(section.getByRole('listitem')).toHaveTextContent('TESTCO · 1 Dec 2026 · Financial results');
    expect(section.getByRole('link', { name: /Exchange calendar source/ })).toHaveAttribute('href', calendar.source_url);
    expect(screen.getByRole('heading', { name: /No confirmed quarterly notices/ })).toBeVisible();
    expect(section.queryByText(/listed meeting purposes/)).toBeNull();
  });
  it('explains an eligible calendar meeting with no quarterly purpose', async () => {
    mockRoutes(waiting, { ...brief, calendar_check: { ...calendar, unresolved: [] } });
    window.location.hash = '#earnings';
    render(<ResearchDesk />);
    expect(await screen.findByText('The listed meeting purposes did not identify quarterly results.')).toBeVisible();
    expect(screen.queryByRole('heading', { name: /awaiting quarterly confirmation/ })).toBeNull();
  });
  it('keeps an unavailable exchange calendar count unknown', async () => {
    mockRoutes(waiting, { ...brief, calendar_check: { ...calendar, status: 'unavailable',
      window_rows: null, eligible_rows: null, unresolved: [] } });
    window.location.hash = '#earnings';
    render(<ResearchDesk />);
    expect(await screen.findByText('The exchange calendar could not be checked for this window.')).toBeVisible();
    expect(screen.queryByText('Entries for options-listed stocks')).toBeNull();
  });
  it('rejects a calendar observation that arrived after the saved brief', async () => {
    mockRoutes(waiting, { ...brief, calendar_check: { ...calendar, observed_at: '2026-11-30T12:00:00+05:30' } });
    window.location.hash = '#earnings';
    render(<ResearchDesk />);
    expect(await screen.findByText(/The local server returned an incomplete research record/)).toBeVisible();
    expect(screen.queryByText('TESTCO')).toBeNull();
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
