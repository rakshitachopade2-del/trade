import { fireEvent, render, screen } from '@testing-library/react';
import { expect, it } from 'vitest';
import MoveWindows from '../src/components/MoveWindows';
import { OpeningNews } from '../src/components/OpeningNews';
import { readOpeningNews, type OpeningNewsData, type OpeningNewsNote } from '../src/openingNews';
import type { LiveMoves, OpeningRow, OpeningWindow } from '../src/strategyData';

// Synthetic prices, checks, names and headlines. No external requests.
const at = (clock: string) => '2026-12-16T' + clock + '+05:30';
const start = at('09:15:00'), end = at('09:30:00'), observed = at('09:31:00.001005');
const after = at('09:31:00.001006'), review = at('09:45:00');
const original: OpeningNewsNote = {
  as_of: observed, kind: 'incomplete', label: 'Checks incomplete', impact: 'Unknown',
  reason: 'No continuous filing history.', attention: 'Large sector gap. Check other sources.',
  coverage: 'partial', lead: null,
  checks: [{ source_label: 'Synthetic publisher', status: 'partial', checked_at: observed }],
};
const lead = {
  title: 'Synthetic quarterly release', summary: 'Fictional quarter', source_label: 'Synthetic exchange',
  url: 'https://example.test/results', published_at: at('09:22:00'), first_seen_at: at('09:40:00'),
  timing: 'during_move' as const, classification: 'earnings_release',
};
const later: OpeningNewsNote = {
  ...original, as_of: review, label: 'Quarterly results', kind: 'specific', impact: 'Potentially material',
  reason: 'The filing arrived during the move.', attention: null, lead, checks: [],
};
const news: OpeningNewsData = {
  symbol: 'DEMO_A', rule_version: 'synthetic-v1', classifier_version: 'synthetic-classifier',
  move_start: start, move_end: end, observed_at: observed, original, later,
};
const row: OpeningRow = {
  symbol: news.symbol, start, stock_return_pct: 3, start_price: 100, end_price: 103,
  available_at: observed, sector_peer_count: 3, sector_excess_pp: 2.5,
  sector_return_pct: 0.5, sector: 'Fictional sector', news,
};

it('keeps the original finding visible, with a separate later source and receipt time', () => {
  render(<OpeningNews row={row} windowEnd={end} capturedAt={observed} />);
  const disclosure = screen.getByLabelText('News for DEMO_A · Checks incomplete');
  expect(disclosure).toHaveTextContent('Partial coverage');
  expect(disclosure).toHaveTextContent('Large sector gap');
  expect(disclosure).toHaveTextContent('Later review · Quarterly results');
  fireEvent.click(disclosure);
  expect(screen.getByText(original.reason)).toBeVisible();
  expect(screen.getByText(/Potential business impact · Potentially material/)).toBeVisible();
  expect(screen.getByRole('link', { name: lead.title })).toHaveAttribute('href', lead.url);
  expect(screen.getByText(/Synthetic exchange · Published during the move/)).toBeVisible();
  expect(screen.getByText(/Published .*09:22:00 IST/)).toBeVisible();
  expect(screen.getByText(/First seen .*09:40:00 IST/)).toBeVisible();
  fireEvent.click(screen.getByText('Source checks (1)'));
  expect(screen.getByText(/Synthetic publisher · partial/)).toBeVisible();
  expect(screen.getByText(/synthetic-v1 · synthetic-classifier/)).toBeVisible();
});

it('matches the exact stock and evidence window and drops only a premature later review', () => {
  const read = (update: Partial<OpeningNewsData>) =>
    readOpeningNews({ ...row, news: { ...news, ...update } }, end, observed);
  for (const invalid of [
    { symbol: 'DEMO_B' }, { move_start: end }, { move_end: start }, { observed_at: after },
    { original: { ...original, as_of: after } }, { original: { ...original, lead } },
    { original: { ...original, checks: [{ ...original.checks[0], checked_at: after }] } },
    { original: { ...original, checks: [{ ...original.checks[0], checked_at: '2026-12-16T09:29:00' }] } },
  ]) expect(read(invalid)).toBeNull();
  expect(readOpeningNews(row, end, after, after)).toBeNull();
  expect(readOpeningNews(row, end, after, observed, after)).toMatchObject({ original, later: null });
  expect(readOpeningNews(row, end, after, observed, review)).toMatchObject({ original, later });
  expect(read({ later: { ...later, as_of: observed } })).toMatchObject({ original, later: null });
  expect(read({ later: { ...later, lead: { ...lead, published_at: end } } })?.later).toBeNull();
});

it('shows the same headline once while preserving a later recheck and its own time', () => {
  const atScan = { ...later, as_of: observed, lead: { ...lead, first_seen_at: observed } };
  const rechecked = { ...atScan, as_of: review, checks: [
    { source_label: 'Synthetic second check', status: 'partial', checked_at: at('09:43:00') },
  ] };
  render(<OpeningNews row={{ ...row, news: { ...news, original: atScan, later: rechecked } }}
    windowEnd={end} capturedAt={observed} />);
  const button = screen.getByRole('button', { name: /News for DEMO_A/ });
  expect(button).toHaveTextContent('Checks updated 09:43 · Same finding');
  expect(button).toHaveAttribute('aria-expanded', 'false');
  fireEvent.click(button);
  expect(button).toHaveAttribute('aria-expanded', 'true');
  expect(screen.getAllByRole('link', { name: lead.title })).toHaveLength(1);
  expect(screen.getAllByText(atScan.reason)).toHaveLength(1);
  fireEvent.click(screen.getByText('Later source checks (1)'));
  expect(screen.getByText(/Synthetic second check · partial/)).toBeVisible();
  expect(screen.getByText(/Reviewed .*09:45:00 IST/)).toBeVisible();
});

it('keeps a post-move report outside the move and renders untrusted URLs as plain text', () => {
  const update: OpeningNewsNote = { ...later, kind: 'after_move', label: 'Late filing',
    lead: { ...lead, timing: 'after_move', published_at: end, url: 'javascript:void(0)' } };
  render(<OpeningNews row={{ ...row, news: { ...news, later: update } }} windowEnd={end} capturedAt={observed} />);
  fireEvent.click(screen.getByLabelText(/News for DEMO_A/));
  expect(screen.getByText(lead.title)).toBeVisible();
  expect(screen.getByText(/Published at or after the end/)).toBeVisible();
  expect(screen.queryByRole('link')).toBeNull();
});

it('requires actual coverage for a clean no-match and a source for a specific event', () => {
  const read = (note: OpeningNewsNote) =>
    readOpeningNews({ ...row, news: { ...news, original: note, later: null } }, end, observed);
  const noMatch: OpeningNewsNote = { ...original, label: 'No timely match', kind: 'no_match' };
  expect(read(noMatch)).toBeNull();
  expect(read({ ...original, kind: 'specific' })).toBeNull();
  const checked: OpeningNewsNote = {
    ...noMatch, coverage: 'complete', checks: [{ ...original.checks[0], status: 'complete' }],
  };
  expect(read(checked)?.original).toEqual(checked);
  expect(read({ ...checked, checks: [{ ...checked.checks[0], checked_at: start }] })).toBeNull();
});

it('preserves price order and chart links across both lists, with no notes on previews', () => {
  const other = { ...row, symbol: 'DEMO_B', news: null, stock_return_pct: 4, end_price: 104,
    sector_excess_pp: 2, sector_return_pct: 2 };
  const w: OpeningWindow = {
    status: 'available', message: '', as_of: observed, start, end, evidence_at: observed,
    total: 4, compared: 4, over_1pp: 2, sector_top: [row, other], stock_top: [other, row],
    sector_source: 'https://example.test', sector_as_of: start, sector_sha256: 'Synthetic',
  };
  const scan: LiveMoves = {
    state: 'current', as_of: observed, bar_end: end, rule_version: 'Synthetic',
    market: { status: 'unknown', name: 'Synthetic benchmark', return_pct: null },
    benchmark_name: 'Synthetic benchmark', peer_universe_size: 0, qualified: 0, ranked: [], message: '',
    opening: { source: 'Synthetic data', rule_version: 'Synthetic',
      windows: { since_open: w, first_15: w, gap: { ...w, end: start } } },
  };
  const view = render(<MoveWindows scan={scan} panel="moves">Rolling</MoveWindows>);
  expect(screen.getAllByRole('rowheader')[0]).toHaveTextContent('DEMO_A');
  expect(screen.getByText('News review unavailable')).toBeVisible();
  fireEvent.click(screen.getByRole('button', { name: 'Stock move' }));
  expect(screen.getAllByRole('rowheader')[0]).toHaveTextContent('DEMO_B');
  expect(screen.getByRole('link', { name: 'Chart and news for DEMO_B' })).toBeVisible();
  fireEvent.click(screen.getByRole('button', { name: /Opening gap/ }));
  expect(screen.getAllByText('News review unavailable')).toHaveLength(2);
  fireEvent.click(screen.getByRole('button', { name: /First 15 min/ }));
  const button = screen.getByRole('button', { name: /News for DEMO_A/ });
  fireEvent.click(button);
  const region = screen.getByRole('region', { name: 'News details for DEMO_A' });
  expect(button).toHaveAttribute('aria-controls', region.id);
  expect(region.closest('td')).toHaveAttribute('colspan', '5');
  expect(screen.getAllByRole('rowheader')[0]).toHaveTextContent('DEMO_B');
  expect(screen.getByRole('link', { name: 'Chart and news for DEMO_A' })).toBeVisible();
  view.rerender(<MoveWindows scan={{ ...scan, opening: { ...scan.opening!, preview: true } }}
    panel="moves">Rolling</MoveWindows>);
  expect(screen.queryByLabelText(/News for DEMO_A/)).toBeNull();
  expect(screen.queryByText('News review unavailable')).toBeNull();
});
