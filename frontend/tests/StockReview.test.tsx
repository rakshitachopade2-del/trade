import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, expect, it, vi } from 'vitest';
import StockReview from '../src/components/StockReview';
import { getStockReport } from '../src/stockReviewData';

// Entirely synthetic companies and prices for the read-only review.
const root = '/api/workspace/stock-review';
const at = '2026-12-14T09:51:30+05:30', end = '2026-12-14T09:50:00+05:30';
const active = '2026-12-14T09:16:00+05:30';
const named = { symbol: 'TESTCO', name: 'Synthetic Company' };
const peers = ['ONE', 'TWO', 'THREE'];
const list = { at, end, state: 'current', data: [named, { symbol: 'OTHER', name: 'Other Fixture' }] };
function fixture() {
  const candles = Array.from({ length: 7 }, (_, i) => ({
    bar_end: new Date(Date.parse(end) - (6-i)*300_000).toISOString(),
    available_at: at, open: 99, high: 100, low: 95, close: i ? 95 : 96, volume: 5,
  }));
  return {
    ...list, active, analyzedAt: at, evidenceAt: at, classification: active, actionsAt: active, actionsStatus: 'checked',
    previousSession: '2026-12-11', exDate: false, source: 'Synthetic fixture', nifty: null, niftyAt: null,
    sourceChecks: [{name: 'Test feed', state: 'partial', at: active}], earningsStatus: 'partial',
    earningsAt: active, events: [], earningsWindow: ['2026-12-14','2026-12-15'], reviewRule: 'synthetic-v1',
    data: { ...named, last: 95, high: 105, low: 97, min: 95, max: 100, prior: 100, priorAt: active, start: 96,
      received: at, sector: 'Sample sector', peers, sessionPeers: peers, returns: [-5, -100/96],
      group: [[-1,-2], [-0.5,-0.4]], gap: -100/96+0.5, candles, rsi: null, bb: null, tf: [],
      chart: null, large: null, chartReason: 'Below prior low.', sectorReason: 'Gap too small.',
      news: 'No matching news found', explanation: 'Company coverage is incomplete.', coverage: 'partial',
      impact: 'Unknown', newsAt: null, title: null, url: null },
  };
}
function setup(path = '/desk#review/TESTCO') {
  window.history.replaceState(null, '', path);
  const fetch = vi.fn(async (url: string, _options: RequestInit) => {
    const path = url.split('?')[0];
    if (path === root) return Response.json(list);
    if (path === root + '/TESTCO') return Response.json(fixture());
    return Response.json({ detail: 'No completed scan for this session.' }, {status: 404});
  });
  vi.stubGlobal('fetch', fetch);
  render(<StockReview/>);
  return { user: userEvent.setup(), fetch };
}
afterEach(() => { window.history.replaceState(null, '', '/'); });

it('only loads a report on selection and keeps the comparison and hypothesis switches local', async () => {
  const {user, fetch} = setup('/desk#review');
  await screen.findByText(/2 eligible stocks/);
  const field = screen.getByRole('combobox');
  await user.type(field, 'Synthetic');
  expect(fetch).toHaveBeenCalledTimes(1);
  await user.keyboard('{Enter}');
  expect(await screen.findByText('Chart comparison unavailable')).toBeVisible();
  expect(screen.getByText('Gap too small.')).toBeVisible();
  expect(screen.getByText(/No matching news found · partial coverage/)).toBeVisible();
  expect(screen.getByText(/Incomplete checks cannot rule out announcements/)).toBeInTheDocument();
  const table = within(screen.getByRole('table'));
  expect(table.getByText('-4.00 pp')).toBeVisible();
  await user.click(screen.getByRole('button', { name: 'Median' }));
  expect(table.getByText('-3.00 pp')).toBeVisible();
  await user.click(screen.getByRole('button', { name: 'Continuation' }));
  expect(screen.getByText(/A failed break/)).toBeVisible();
  expect((screen.getByLabelText('Research question') as HTMLTextAreaElement).value).toContain('possible continuation');
  expect(fetch).toHaveBeenCalledTimes(2);
  await user.click(screen.getByRole('button', {name:'Reanalyze'}));
  expect(fetch.mock.calls.map(c => c[0])).toEqual([root, root + '/TESTCO', root + '/TESTCO']);
  expect(fetch.mock.calls.every(c => c[1].method === undefined)).toBe(true);
});

it('clears the prior stock on selection even if the next report fails', async () => {
  const {user} = setup();
  expect(await screen.findByText('Synthetic Company')).toBeVisible();
  await user.type(screen.getByRole('combobox'), 'OTHER{Enter}');
  expect(await screen.findByRole('alert')).toHaveTextContent('No completed scan');
  expect(screen.queryByText('Synthetic Company')).toBeNull();
  expect(screen.queryByRole('table')).toBeNull();
});

it('pins the stock list and report to the same capture and keeps reanalysis out of replay', async () => {
  const {fetch} = setup('/desk?capture_at=' + encodeURIComponent(at) + '#review/TESTCO');
  expect(await screen.findByText('Return to live review')).toHaveAttribute('href', '/desk#review/TESTCO');
  expect(screen.queryByRole('button', {name:'Reanalyze'})).toBeNull();
  expect(fetch.mock.calls.map(c => c[0]).sort()).toEqual(
    [root, root + '/TESTCO'].map(p => p + '?as_of=' + encodeURIComponent(at)).sort());
});

it('offers a dated replay without silently presenting the last session as current', async () => {
  window.history.replaceState(null, '', '/desk#review/TESTCO');
  const fetch = vi.fn(async () => Response.json({ at: null, end: null, data: [], previousCapture: at }));
  vi.stubGlobal('fetch', fetch);
  render(<StockReview/>);
  expect(await screen.findByRole('link', {name: /Replay the last saved scan/}))
    .toHaveAttribute('href', '/desk?capture_at=' + encodeURIComponent(at) + '#review/TESTCO');
  expect(screen.queryByRole('table')).toBeNull();
  expect(fetch).toHaveBeenCalledTimes(1);
});

it('keeps a missing quarterly brief distinct from a search with no matching notice', async () => {
  window.history.replaceState(null, '', '/desk#review/TESTCO');
  const noBrief = { ...fixture(), earningsAt: null, earningsStatus: 'not_run' };
  vi.stubGlobal('fetch', async (url: string) => Response.json(url === root ? list : noBrief));
  render(<StockReview/>);
  expect(await screen.findByText(/No usable quarterly brief/)).toBeInTheDocument();
  expect(screen.queryByText(/No matching notice/)).toBeNull();
});

it.each(['future bar', 'late news check', 'wrong stock', 'self in peers', 'later scan', 'replay correction'])(
  'rejects an inconsistent report with %s', async failure => {
    const report = fixture(), later = '2026-12-14T09:52:30+05:30';
    if (failure === 'future bar') report.data.candles[0].available_at = later;
    if (failure === 'late news check') report.sourceChecks[0].at = later;
    if (failure === 'wrong stock') report.data.symbol = 'OTHER';
    if (failure === 'self in peers') report.data.peers = [...peers,'TESTCO'];
    if (failure === 'later scan') report.at = later;
    if (failure === 'replay correction') report.evidenceAt = end;
    vi.stubGlobal('fetch', async () => Response.json(report));
    await expect(getStockReport('TESTCO', new AbortController().signal, at)).rejects.toThrow('could not be verified');
  });
