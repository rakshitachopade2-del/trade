import { render, screen, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { type Catalyst, type NewsContext, validCatalyst } from '../src/catalystData';
import { CatalystReview } from '../src/components/CatalystReview';
import { catalystFixture } from './catalystFixture';

// Fictional prices and filings for the news annotation only.
const observed = '2026-10-12T11:02:00+05:30';
const end = '2026-10-12T11:00:00+05:30';
const noMatch: NewsContext = {
  kind: 'no_match', label: 'No matching news found', impact: 'Unknown',
  explanation: 'The available sources had no timely company report.', lead: null,
};
function base(): Catalyst {
  return {
    ...catalystFixture('TEST', observed, end), later_review: null,
    news_context: noMatch, status: 'insufficient_coverage', coverage_status: 'partial', evidence: [],
  };
}

describe('inline news annotation', () => {
  it('highlights actual growth on a checked search even when Nifty rose more', () => {
    render(<CatalystReview catalyst={{ ...base(), stock_return_pct: 1.4, excess_pp: -2 }} />);
    const summary = within(screen.getByRole('group', { name: 'News for TEST' }));
    expect(summary.getByText(/Price rose 1.40%/)).toBeVisible();
    expect(summary.getByText('No matching news found')).toBeVisible();
    expect(summary.getByText(/Partial source coverage/)).toBeVisible();
  });

  it('keeps a fall, an unknown stock return and an unchecked rise distinct from a rise without a news match', () => {
    const row = { ...base(), excess_pp: 4 };
    const view = render(<CatalystReview catalyst={row} stockReturnPct={-0.45} />);
    expect(screen.queryByText(/Price rose/)).toBeNull();
    view.rerender(<CatalystReview catalyst={row} />);
    expect(screen.queryByText(/Price rose/)).toBeNull();
    view.rerender(<CatalystReview catalyst={{ ...row, news_context: {
      ...noMatch, kind: 'unchecked', label: 'News check unavailable',
    } }} stockReturnPct={5} />);
    expect(screen.getByText('News check unavailable')).toBeVisible();
    expect(screen.queryByText(/Price rose/)).toBeNull();
    view.rerender(<CatalystReview catalyst={null} stockReturnPct={5} />);
    expect(screen.getByText('News check unavailable')).toBeVisible();
    expect(screen.queryByText(/No matching news/)).toBeNull();
  });

  it('shows a later finding, its potential impact, source and timing without opening any details', () => {
    const history = catalystFixture('TEST', observed, end);
    const later = history.later_review!;
    const item = later.evidence[0];
    render(<CatalystReview catalyst={{ ...base(), later_review: { ...later, news_context: {
      kind: 'specific', label: 'Quarterly results released', impact: 'Potentially material',
      explanation: 'Reported earnings could change the outlook for the business.',
      lead: { ...item, url: item.url ?? null, published_at: item.published_at ?? null, title: 'Synthetic Company Limited', summary: 'Quarterly operating profit increased.' },
    } } }} stockReturnPct={3} />);
    const summary = within(screen.getByRole('group', { name: 'News for TEST' }));
    expect(summary.getByText('Quarterly results released')).toBeVisible();
    expect(summary.getByText(/Potentially material/)).toBeVisible();
    expect(summary.getByText('Quarterly operating profit increased.')).toBeVisible();
    expect(summary.getByRole('link', { name: 'Synthetic Company Limited' })).toHaveAttribute('href', item.url);
    expect(summary.getByText(/Found after this scan/)).toBeVisible();
    expect(summary.queryByText(/Price rose/)).toBeNull();
  });

  it('discards a future or malformed annotation without losing a usable price row', () => {
    const row = base();
    const futureLead = {
      ...noMatch, label: 'Synthetic premature item',
      lead: { title: 'Synthetic future information', url: null, source_label: 'Synthetic',
        timing: 'before_move', published_at: end, first_seen_at: '2026-10-13T12:00:00+05:30' },
    };
    const input = { ...row, news_context: futureLead };
    expect(validCatalyst(input, 'TEST', Date.parse(observed))).toBe(true);
    render(<CatalystReview catalyst={input} stockReturnPct={1} />);
    expect(screen.getByRole('group', { name: 'News for TEST' })).toBeVisible();
    expect(screen.queryByText(/premature item|future information|Price rose/)).toBeNull();
  });
});
