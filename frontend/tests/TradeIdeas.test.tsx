import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import TradeIdeas from '../src/components/TradeIdeas';
import { ledger, today } from './ideasFixtures';

afterEach(() => vi.unstubAllGlobals());

function serve(day: object, past: object = ledger) {
  const fetchMock = vi.fn((url: string, init?: RequestInit) => {
    const body = url.startsWith('/api/ideas/settings') ? { ai_enabled: JSON.parse(String(init?.body)).ai_enabled }
      : url.startsWith('/api/ideas/ledger') ? past : day;
    return Promise.resolve(new Response(JSON.stringify(body), { status: 'status' in body ? Number(body.status) : 200 }));
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

it('shows the header, scorecard warning and actionable cards first', async () => {
  serve(today());
  render(<TradeIdeas />);
  expect(await screen.findByRole('status', { name: /Data freshness/ })).toBeInTheDocument();
  expect(screen.getByRole('switch', { name: 'AI analysis on' })).toHaveAttribute('aria-checked', 'true');
  expect(screen.getByText('Engine: Claude · claude-opus-5-5')).toBeVisible();
  expect(screen.getByText('Today: 4 candidates · 3 analysed · 5 reused from cache · 1 ideas')).toBeVisible();
  expect(screen.getByText(/Too few graded ideas to judge \(3 of 30 graded\)/)).toBeVisible();
  const cards = screen.getAllByRole('article');
  expect(cards.map(c => within(c).getByRole('heading', { level: 3 }).textContent)).toEqual(['BEST', 'LOWC']);
  const best = within(cards[0]);
  expect(best.getByText('Short')).toBeVisible();
  expect(best.getByText('₹100.00 – ₹101.00')).toBeVisible();
  expect(best.getByText('2.40 : 1')).toBeVisible();
  expect(best.getAllByRole('listitem').map(li => li.textContent)).toEqual(
    expect.arrayContaining(['Trend up', 'Held level', 'Volume dried', 'Sector unknown', 'Nifty weak']));
  expect(best.queryByText('Fourth reason')).toBeNull();
  expect(best.getByRole('link', { name: 'Q2 results' })).toHaveAttribute('href', 'https://nse.example/q2.pdf');
  expect(best.getByRole('link', { name: 'Open BEST in Chart shortlist' })).toHaveAttribute('href', '#charts');
  fireEvent.click(best.getByText('Checks the AI ran (2)'));
  expect(best.getByText('daily_history')).toBeVisible();
  expect(within(cards[1]).getByText('Watch only')).toBeVisible();
  expect(within(cards[1]).getAllByText('Low confidence: watch only.')[0]).toBeVisible();
});

it('keeps watch and no-trade reasons collapsed, and hides open outcomes in the ledger', async () => {
  serve(today());
  render(<TradeIdeas />);
  const summary = await screen.findByText('Watch / no trade (2)');
  expect(summary.closest('details')).not.toHaveAttribute('open');
  expect(screen.getByText(/Trend unclear\./)).not.toBeVisible();
  fireEvent.click(summary);
  expect(screen.getByText(/Analysis failed: Claude Code reported an error/)).toBeVisible();
  const rows = within(await screen.findByRole('region', { name: 'Past ideas' })).getAllByRole('row');
  expect(rows[1]).toHaveTextContent('Open · shown after the time stop');
  expect(rows[2]).toHaveTextContent('Target hit');
  expect(rows[2]).toHaveTextContent('+1.67');
});

it.each([
  [{ run: null, analyses: [] }, 'The ideas worker has not run yet'],
  [{ run: { status: 'scanner_failed', started_at: 'x', finished_at: 'y', candidates: 0 }, analyses: [] }, 'Scanner failed.'],
  [{ today: { candidates: 0, analysed: 0, reused: 0, ideas: 0 }, analyses: [], ai_enabled: false },
    'No candidates passed the filters since 09:45. AI off.'],
  [{ ai_enabled: false, analyses: [] }, 'AI off. 4 candidates passed the filters'],
])('states an empty day explicitly (%#)', async (extra, message) => {
  serve(today(extra), { ideas: [], scorecard: today().scorecard });
  render(<TradeIdeas />);
  expect(await screen.findByText(new RegExp(message.replace(/[.()]/g, '\\$&')))).toBeVisible();
  expect(await screen.findByText('No ideas have been recorded yet.')).toBeVisible();
});

it('switches AI on and reads the tab again', async () => {
  const fetchMock = serve(today({ ai_enabled: false }));
  render(<TradeIdeas />);
  const toggle = await screen.findByRole('switch', { name: 'AI analysis off' });
  toggle.focus();
  fireEvent.click(toggle);
  await waitFor(() => expect(fetchMock.mock.calls.filter(([u]) => u === '/api/ideas').length).toBe(2));
  expect(screen.getByRole('switch')).toHaveFocus();  // Focus survives the save for a second key press.
  const post = fetchMock.mock.calls.find(([u]) => u === '/api/ideas/settings')!;
  expect(JSON.parse(String(post[1]?.body))).toEqual({ ai_enabled: true });
});

it('says when the tab could not be loaded', async () => {
  vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(new Response(JSON.stringify({ detail: 'The local ideas store could not be read.' }), { status: 503 }))));
  render(<TradeIdeas />);
  expect(await screen.findByText(/Trade ideas could not be loaded\. The local ideas store could not be read\./)).toBeVisible();
});
