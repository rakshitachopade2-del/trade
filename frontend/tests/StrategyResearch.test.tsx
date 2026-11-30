import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import ResearchDesk from '../src/components/ResearchDesk';
import { getLiveMoves } from '../src/strategyData';
import { catalystFixture } from './catalystFixture';
import { jsonResponse } from './fixtures';

// Synthetic records for testing UI state transitions.
const first = '2025-11-03T11:01:00+05:30',
  second = '2025-11-03T11:06:00+05:30';
const cutoff = '2025-11-03T11:00:00+05:30';
const run = {
  cohort: 'november',
  fingerprint: 'test-fingerprint',
  recorded_at: first,
  evaluation_start: '2025-11-03',
  evaluation_end: '2025-11-21',
  sources: ['Test fixture'],
  availability: 'Fictional availability.',
  archive_revision: 'test',
  as_of_times: [first, second],
  outlier_times: [second],
  signal_times: { levels: [first, second], overreaction: [second] },
  rule_versions: { levels: 'levels-test', overreaction: 'relative-test' },
};
const candidate = {
  rank: 1,
  symbol: 'TEST',
  level: 95,
  close: 96,
  direction: 'support',
  rsi: 28,
  rsi_confirmed: true,
  bb_confirmed: false,
  distance_fraction: 0.2,
  stock_return_pct: -1.42,
  peer_return_pct: -0.07,
  peer_count: 3,
  peer_symbols: ['TEST2', 'TEST3', 'TEST4'],
  relative_move_pp: -1.35,
  reasons: ['Fixture support evidence.'],
  previous_session: '2025-10-31',
  last_available_at: first,
  source: 'Test fixture',
  timeframes: [
    {
      label: '1mo',
      status: 'unknown',
      bar_start: null,
      bar_end: null,
      available_at: null,
      return_pct: null,
      reason: 'Incomplete fixture month.',
    },
  ],
};
const scored = {
  scans: 2,
  signals: 2,
  scored: 2,
  level_visits: 1,
  mean_signed_move_pct: 0.21,
  median_signed_move_pct: 0.21,
  unknown: 0,
};
const summary = {
  ...run,
  summary: { levels: scored, overreaction: { ...scored, signals: 1, scored: 1, level_visits: 0 } },
  paired_summary: {
    paired_signals: 1,
    same_first: 1,
    different_first: 0,
    paired_scored: 1,
    mean_signed_move_pct: { levels: 0.13, overreaction: 0.13 },
  },
};
const bar = { bar_end: cutoff, available_at: first, open: 97, close: 96, high: 98, low: 94 };
const decemberHoldout = {
  study: 'synthetic-december',
  evaluation_start: '2025-12-01',
  evaluation_end: '2025-12-24',
  session_count: 8,
  symbols: ['TEST', 'TEST2', 'TEST3', 'TEST4', 'TEST5'],
  price_basis_check: { excluded_symbols: ['TEST5'] },
  primary: {
    levels: { paired_scans: 16, selected_visit_pct: 62.5, control_visit_pct: 37.5, signed_move_difference_pp: 0.142 },
    overreaction: { paired_scans: 0, selected_visit_pct: null, control_visit_pct: null, signed_move_difference_pp: null },
  },
  cadence: { overreaction: { distinct_stock_days: 0 } },
  ranking: { top_one: { changed_scans: 4 }, top_five: { changed_scans: 0 } },
};
const februaryHoldout = {
  ...decemberHoldout,
  study: 'synthetic-february',
  evaluation_start: '2026-02-02',
  evaluation_end: '2026-02-27',
  primary: {
    levels: { paired_scans: 8, selected_visit_pct: 27.5, control_visit_pct: 13.5, signed_move_difference_pp: -0.076 },
    overreaction: { paired_scans: 3, selected_visit_pct: 0, control_visit_pct: 12.5, signed_move_difference_pp: -0.033 },
  },
  cadence: { overreaction: { distinct_stock_days: 2 } },
};
const holdoutPath = '/api/research/shortlist-tests';
const methodsPath = '/api/research/methods-tests';
const methodStats = {
  scans: 40, candidate_scans: 16, scored_scans: 15, scored_charts: 22, contributing_days: 8,
  wins: 10, flats: 2, losses: 10, favorable_pct: 34.2, revisit_pct: 39, gross_pct: 0.075,
  net_pct_by_cost_bps: { '0': 0.075, '5': 0.025, '10': -0.025 },
};
const methodComparison = {
  paired_scans: 10, contributing_days: 8, selected_revisit_pct: 39,
  control_revisit_pct: 40.8, revisit_difference_pp: -1.8, gross_difference_pp: 0.021,
};
const januaryMethods = {
  period: 'january', evaluation_start: '2026-01-05', evaluation_end: '2026-01-23',
  methods: {
    levels: methodStats, matched: methodStats, hourly: { ...methodStats, contributing_days: 5 },
    opening_range: { ...methodStats, revisit_pct: null },
  },
  comparisons: { matched: methodComparison, hourly: methodComparison, opening_range: methodComparison },
};
const marchMethods = {
  ...januaryMethods, period: 'march', evaluation_start: '2026-03-02', evaluation_end: '2026-03-27',
  methods: { ...januaryMethods.methods, matched: { ...methodStats, favorable_pct: 61 } },
};
const renderRoute = (hash: string) => {
  window.history.replaceState({}, '', '/desk#strategies/' + hash);
  return render(<ResearchDesk />);
};
function routes(mutateScan = false, empty = false, withCatalysts = false) {
  const fetch = vi.fn(async (input: RequestInfo | URL) => {
    const u = new URL(String(input), 'http://test.local');
    if (u.pathname === '/api/workspace/alerts')
      return jsonResponse({ rule_version: 'test', levels: [], events: [] });
    if (u.pathname === '/api/strategies')
      return jsonResponse({ cohorts: empty ? [] : [run], missing_cohorts: ['october'] });
    if (u.pathname === holdoutPath)
      return jsonResponse({
        studies: empty ? [] : [decemberHoldout, februaryHoldout],
        missing_periods: empty ? ['december', 'february'] : [],
      });
    if (u.pathname === methodsPath)
      return jsonResponse({ studies: empty ? [] : [januaryMethods, marchMethods], missing_periods: empty ? ['january','march'] : [] });
    if (u.pathname === '/api/workspace/relative-moves')
      return jsonResponse({
        state: 'current',
        as_of: first,
        bar_end: cutoff,
        rule_version: 'local-test',
        benchmark_name: 'Eligible test stocks',
        peer_universe_size: 4,
        qualified: 0,
        ranked: [],
        message: 'Synthetic live snapshot',
        market: { status: 'observed', name: 'Test index', return_pct: 0.1 },
        market_outliers: [
          {
            symbol: 'LIVETEST',
            ...(withCatalysts ? { catalyst: catalystFixture('LIVETEST', first, cutoff) } : {}),
            stock_return_pct: 1.6,
            benchmark_return_pct: 0.1,
            excess_pp: 1.5,
            quarterly_event: {
              status: 'scheduled',
              event_date: '2025-11-04',
              source_url: 'https://example.test/notice',
            },
            bars: [bar],
            level: 95,
            direction: 'support',
            timeframes: candidate.timeframes,
          },
          ...(withCatalysts ? [{
            symbol: 'UNEXPLAINED',
            stock_return_pct: 1.2, benchmark_return_pct: 0.1, excess_pp: 1.1,
            catalyst: {
              ...catalystFixture('UNEXPLAINED', first, cutoff),
              status: 'no_match', review_flag: null, evidence: [], later_review: null,
              news_context: {
                kind: 'no_match', label: 'No matching news found', impact: 'Unknown',
                explanation: 'No timely company item appeared in the checked sources.', lead: null,
              },
            },
          }] : []),
        ],
      });
    if (u.searchParams.get('run_id') !== run.fingerprint) return new Response(null, { status: 404 });
    if (u.pathname.endsWith('/summary')) return jsonResponse(summary);
    const asOf = u.searchParams.get('as_of');
    if (u.pathname.endsWith('/scan'))
      return jsonResponse({
        ...run,
        as_of: asOf,
        bar_end: cutoff,
        coverage: { TEST: 'qualified' },
        ranked: { levels: [candidate], overreaction: asOf === first ? [] : [candidate] },
        outliers:
          asOf === second
            ? [{ symbol: 'TESTMOVE', stock_return_pct: 1.2, benchmark_return_pct: 0.1, excess_pp: 1.1 }]
            : [],
        charts: { TEST: [mutateScan ? { ...bar, available_at: '2025-11-03T12:00:00+05:30' } : bar] },
      });
    if (u.pathname.endsWith('/outlier-chart'))
      return jsonResponse({
        ...run,
        as_of: asOf,
        bar_end: cutoff,
        symbol: u.searchParams.get('symbol'),
        source: 'Synthetic archive',
        bars: [bar],
        timeframes: candidate.timeframes,
        level: 100,
        direction: 'resistance',
      });
    if (u.pathname.endsWith('/reveal'))
      return jsonResponse({
        ...run,
        as_of: asOf,
        window_start: '2025-11-03T11:10:00+05:30',
        window_end: '2025-11-03T11:40:00+05:30',
        levels: {
          symbol: 'TEST',
          level_visited: true,
          signed_move_pct: 0.23,
          available_at: '2025-11-03T11:41:00+05:30',
        },
        overreaction: null,
      });
    return new Response(null, { status: 404 });
  });
  vi.stubGlobal('fetch', fetch);
  return fetch;
}

beforeEach(() => window.history.replaceState({}, '', '/desk'));
afterEach(() => vi.unstubAllGlobals());

it('keeps relative price rows in order when a news item belongs to a later cutoff', async () => {
  const catalyst = catalystFixture('SYNTHA', first, cutoff);
  catalyst.evidence = catalyst.later_review!.evidence;
  const common = { stock_return_pct: 2, benchmark_return_pct: 0.5, excess_pp: 1.5 };
  const a = { symbol: 'SYNTHA', ...common, catalyst };
  const b = { symbol: 'SYNTHB', ...common, catalyst: catalystFixture('SYNTHB', first, cutoff) };
  const payload = { state: 'current', as_of: first, bar_end: cutoff, rule_version: 'fixture',
    benchmark_name: 'Synthetic peers', peer_universe_size: 4, qualified: 1, message: 'Synthetic price scan',
    market: { status: 'observed', name: 'Synthetic index', return_pct: 0.5 }, market_outliers: [a, b],
    ranked: [{ ...a, direction: 'resistance', level: 100, peer_count: 3 }] };
  vi.stubGlobal('fetch', vi.fn(async () => jsonResponse(payload)));
  const result = await getLiveMoves(new AbortController().signal);
  expect(result.market_outliers?.map(r => r.symbol)).toEqual(['SYNTHA', 'SYNTHB']);
  expect(result.ranked[0].catalyst).toBeNull();
  expect(result.market_outliers?.[0].catalyst).toBeNull();
  expect(result.market_outliers?.[1].catalyst?.symbol).toBe('SYNTHB');
});
describe('strategy research', () => {
  it('opens the overall comparison from its hash without requesting individual outcomes', async () => {
    const fetch = routes();
    renderRoute('overall');
    expect(await screen.findByRole('table', { name: /First-ranked stock/ })).toHaveTextContent('Scored first picks');
    expect(screen.getByText(/ranked the same stock first on 1/)).toBeVisible();
    expect(fetch.mock.calls.some(([url]) => String(url).includes('/reveal'))).toBe(false);
  });
  it('compares both holdout periods and distinguishes unavailable outcomes from a measured zero', async () => {
    const user = userEvent.setup();
    routes();
    renderRoute('overall');
    const table = await screen.findByRole('table', { name: /Up to five charts per scan/ });
    const cells = (label: RegExp) =>
      within(within(table).getByRole('row', { name: label })).getAllByRole('cell').map((cell) => cell.textContent);
    expect(within(table).getAllByRole('columnheader').map((c) => c.textContent)).toEqual([
      'Measure', 'Dec 2025', 'Feb 2026',
    ]);
    expect(cells(/Shortlisted charts revisiting/)).toEqual(['62.5%', '27.5%']);
    expect(cells(/Other charts revisiting/)).toEqual(['37.5%', '13.5%']);
    expect(cells(/Reversal-direction stock move/)).toEqual(['+0.142 pp', '-0.076 pp']);
    expect(cells(/indicators changed the top five/)).toEqual(['0', '0']);
    await user.selectOptions(screen.getByLabelText('Rule under test'), 'overreaction');
    expect(cells(/Scans with a scored comparison/)).toEqual(['0', '3']);
    expect(cells(/Shortlisted charts revisiting/)).toEqual(['Unknown', '0.0%']);
    expect(cells(/Other charts revisiting/)).toEqual(['Unknown', '12.5%']);
    expect(cells(/Reversal-direction stock move/)).toEqual(['Unknown', '-0.033 pp']);
    expect(cells(/Stock-days qualifying/)).toEqual(['0', '2']);
    expect(within(table).queryByRole('row', { name: /indicators changed/ })).not.toBeInTheDocument();
    await user.selectOptions(screen.getByLabelText('Rule under test'), 'levels');
    expect(cells(/indicators changed the first pick/)).toEqual(['4', '4']);
  });
  it('loads the January and March outcomes on demand and compares all four methods', async () => {
    const user = userEvent.setup(), fetch = routes();
    renderRoute('overall');
    const open = await screen.findByText('Compare January and March methods');
    const requests = () => fetch.mock.calls.filter(([url]) => String(url).includes(methodsPath));
    expect(requests()).toHaveLength(0);
    await user.click(open);
    const table = await screen.findByRole('table', { name: /Stock outcomes over 30 minutes/ });
    const cells = (label: RegExp) =>
      within(within(table).getByRole('row', { name: label })).getAllByRole('cell').map((c) => c.textContent);
    expect(cells(/^Favorable moves/)).toEqual(['34.2%', '61.0%']);
    expect(cells(/Revisit rate above/)).toEqual(['-1.80 pp', '-1.80 pp']);
    expect(cells(/After 0.10% round-trip/)).toEqual(['-0.025%', '-0.025%']);
    const select = screen.getByLabelText('Method to compare');
    await user.selectOptions(select, 'levels');
    expect(cells(/Favorable \/ flat \/ adverse/)).toEqual(['10 / 2 / 10', '10 / 2 / 10']);
    expect(within(table).queryByText('Signed move above comparison group')).not.toBeInTheDocument();
    await user.selectOptions(select, 'hourly');
    expect(cells(/^Contributing sessions/)).toEqual(['5','5']);
    await user.selectOptions(select, 'opening_range');
    expect(cells(/Signed move above/)).toEqual(['+0.021 pp','+0.021 pp']);
    expect(within(table).queryByText(/revisit/i)).not.toBeInTheDocument();
    expect(requests()).toHaveLength(1);
    await user.click(open);
    await waitFor(() => expect(screen.queryByLabelText('Method to compare')).not.toBeInTheDocument());
  });
  it('hides outcomes before reveal, on a new stop, and after switching methods', async () => {
    const user = userEvent.setup(),
      fetch = routes();
    renderRoute('levels');
    expect(await screen.findByText('Fixture support evidence.')).toBeVisible();
    expect(fetch.mock.calls.some(([url]) => String(url).includes('/reveal'))).toBe(false);
    expect(fetch.mock.calls.some(([url]) => String(url).includes('/summary'))).toBe(false);
    await user.click(screen.getByText('Completed candles across timeframes'));
    expect(screen.getByText('Incomplete fixture month.')).toBeVisible();
    await user.click(screen.getByRole('button', { name: 'Reveal first-pick outcome' }));
    expect(await screen.findByText('+0.23%')).toBeVisible();
    await user.click(screen.getByRole('button', { name: 'Next scan' }));
    expect(await screen.findByRole('button', { name: 'Reveal first-pick outcome' })).toBeVisible();
    expect(screen.queryByText('+0.23%')).not.toBeInTheDocument();
    await user.click(screen.getByRole('link', { name: 'Relative moves' }));
    expect(await screen.findByRole('heading', { name: 'Relative moves rule' })).toBeVisible();
    expect(screen.getByLabelText('Scan time · IST')).toHaveValue(second);
    await user.click(screen.getByRole('button', { name: 'Previous scan' }));
    expect(await screen.findByText(/No stock met both/)).toBeVisible();
    await user.click(screen.getByText('Jump to an archived signal'));
    await user.click(screen.getByRole('button', { name: 'Next qualifying scan' }));
    await waitFor(() => expect(screen.getByLabelText('Scan time · IST')).toHaveValue(second));
    expect(await screen.findByText('Fixture support evidence.')).toBeVisible();
    expect(screen.getByText('TESTMOVE')).toBeVisible();
    expect(fetch.mock.calls.filter(([url]) => String(url).includes('/reveal'))).toHaveLength(1);
    expect(fetch.mock.calls.some(([url]) => String(url).includes(holdoutPath))).toBe(false);
    expect(fetch.mock.calls.some(([url]) => String(url).includes(methodsPath))).toBe(false);
  });
  it('opens a specified archive stop and keeps its outcome hidden', async () => {
    const fetch = routes();
    window.history.replaceState(
      {},
      '',
      '/desk?cohort=november&as_of=' + encodeURIComponent(second) + '#strategies/relative',
    );
    render(<ResearchDesk />);
    expect(await screen.findByText('TESTMOVE')).toBeVisible();
    expect(screen.getByLabelText('Scan time · IST')).toHaveValue(second);
    expect(fetch.mock.calls.some(([url]) => String(url).includes('/outlier-chart'))).toBe(false);
    await userEvent.setup().click(screen.getByRole('button', { name: 'Inspect TESTMOVE chart' }));
    expect(await screen.findByRole('img', { name: /TESTMOVE five-minute candles/ })).toBeVisible();
    expect(fetch.mock.calls.some(([url]) => String(url).includes('/reveal'))).toBe(false);
    expect(fetch.mock.calls.some(([url]) => String(url).includes(holdoutPath))).toBe(false);
  });
  it('opens a live benchmark outlier chart without an archive reveal and links its known filing', async () => {
    const user = userEvent.setup(),
      fetch = routes();
    renderRoute('relative');
    await screen.findByRole('heading', { name: 'Blind shortlist' });
    await user.click(screen.getByText('Live relative-move shortlist', { exact: true }));
    const open = await screen.findByRole('button', { name: 'Inspect LIVETEST chart' });
    await user.click(open);
    expect(await screen.findByRole('img', { name: /LIVETEST five-minute candles/ })).toBeVisible();
    expect(screen.getByRole('link', { name: /Quarterly meeting scheduled/ })).toHaveAttribute(
      'href',
      'https://example.test/notice',
    );
    expect(
      fetch.mock.calls.some(
        ([url]) => String(url).includes('/outlier-chart') || String(url).includes('/reveal'),
      ),
    ).toBe(false);
  });
  it('opens a pinned capture directly and refreshes later evidence using the same price cutoff', async () => {
    const user = userEvent.setup(), fetch = routes(false, false, true);
    const query = new URLSearchParams({ capture_at: first });
    window.history.replaceState({}, '', '/desk?' + query + '#strategies/relative');
    render(<ResearchDesk />);
    expect(await screen.findByText('Pinned capture')).toBeVisible();
    expect(screen.getByRole('link', { name: 'Return to live' })).toHaveAttribute('href', '/desk#strategies/relative/live');
    const calls = () => fetch.mock.calls.map(([url]) => new URL(String(url), window.location.href))
      .filter(url => url.pathname === '/api/workspace/relative-moves');
    expect(calls()).toHaveLength(1);
    await user.click(screen.getByRole('button', { name: 'Refresh later evidence' }));
    await waitFor(() => expect(calls()).toHaveLength(2));
    for (const url of calls()) {
      expect(url.searchParams.get('as_of')).toBe(first);
      expect(url.searchParams.get('later_review')).toBe('true');
    }
  });
  it('can reopen the same later assessment with its own evidence cutoff', async () => {
    const fetch = routes(false, false, true);
    const reviewAt = catalystFixture('LIVETEST', first, cutoff).later_review!.as_of;
    const query = new URLSearchParams({ capture_at: first, review_at: reviewAt });
    window.history.replaceState({}, '', '/desk?' + query + '#strategies/relative');
    render(<ResearchDesk />);
    expect(await screen.findByRole('button', { name: 'Reload saved review' })).toBeVisible();
    const request = fetch.mock.calls.map(([url]) => new URL(String(url), window.location.href))
      .find(url => url.pathname === '/api/workspace/relative-moves')!;
    expect(request.searchParams.get('as_of')).toBe(first);
    expect(request.searchParams.get('review_at')).toBe(reviewAt);
    expect(request.searchParams.has('later_review')).toBe(false);
  });
  it('opens the live moves dashboard with every mover in order, including a rise with no news match', async () => {
    const user = userEvent.setup(), fetch = routes(false, false, true);
    window.history.replaceState({}, '', '/desk#moves');
    render(<ResearchDesk />);
    const firstStock = await screen.findByRole('rowheader', { name: /LIVETEST/ });
    const secondStock = screen.getByRole('rowheader', { name: /UNEXPLAINED/ });
    expect(firstStock.compareDocumentPosition(secondStock) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(screen.getByText('No matching news found')).toBeVisible();
    expect(screen.getByRole('link', { name: 'Live moves & news' })).toHaveAttribute('aria-current', 'page');
    expect(screen.queryByLabelText('Filter displayed stocks')).not.toBeInTheDocument();
    const link = new URL(screen.getByRole('link', { name: 'Link to this scan' }).getAttribute('href')!, window.location.href);
    expect(link.searchParams.get('capture_at')).toBe(first);
    expect(link.hash).toBe('#moves');
    await user.click(screen.getByRole('button', { name: 'Inspect LIVETEST chart' }));
    expect(await screen.findByRole('img', { name: /LIVETEST five-minute candles/ })).toBeVisible();
    expect(secondStock).toBeVisible();
    const requested = fetch.mock.calls.map(([url]) => String(url));
    expect(requested).toContain('/api/workspace/relative-moves');
    expect(requested.some(url => url.startsWith('/api/strategies'))).toBe(false);
  });
  it('displays a missing store and rejects an archive chart with a future receipt', async () => {
    routes(false, true);
    const { unmount } = renderRoute('overall');
    expect(await screen.findByText('No saved historical comparisons')).toBeVisible();
    unmount();
    routes(true);
    renderRoute('levels');
    expect(await screen.findByRole('alert')).toHaveTextContent('incomplete or inconsistent');
    expect(screen.queryByRole('button', { name: 'Reveal first-pick outcome' })).not.toBeInTheDocument();
  });
});
