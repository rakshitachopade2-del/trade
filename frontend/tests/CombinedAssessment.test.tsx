import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it } from 'vitest';
import CombinedAssessment, { type AssessmentExample } from '../src/components/CombinedAssessment';

const at = (clock: string) => '2026-12-16T' + clock + ':00+05:30';
const source = 'SYNTHETIC · Test';
const returning: AssessmentExample = {
  mode: 'synthetic', symbol: 'DEMO_ONE', name: 'One', sector: 'Metals', id: 'back', title: 'Back inside',
  selected_at: at('09:26'), as_of: at('09:31'), rule: 'opening-test', rules: ['news-test'], sources: [source],
  verdict: 'reversal', reasons: ['Price and gap both fell.'], next_check: 'Watch for a wider gap.',
  stock: { close: 102, path_pct: [0, 1, 3, 2], peer_path_pct: [0, 0, 0.1, 0.2], initial_gap_pp: 2.9, gap_pp: 1.8,
    peer_count: 3, peers_aligned: 0 },
  market: { direction: 'sideways', path_pct: [0, 0.05, -0.1, 0] },
  history: { observed: 51, planned: 60, unusual: true, median_abs_pct: 0.3, p90_abs_pct: 1.4 },
  level: { side: 'resistance', price: 102.5, move_pct: 2.5, state: 'rejected',
    end: '2026-12-15T15:30:00+05:30', available_at: '2026-12-15T15:35:00+05:30', source },
  news: { label: 'No timely match', impact: 'Unknown', coverage: 'complete', reason: 'Other news may exist.',
    lead: null, checks: [{ source_label: 'Synthetic feed', status: 'complete', checked_at: at('09:31') }] },
  later: { as_of: at('10:56'), received_at: at('10:55'), source, rule: 'technical-test',
    indicators: { close: 102.21, rsi: 54.38, lower_band: 101.07, upper_band: 102.73 } },
};
const filing: AssessmentExample = {
  ...returning, id: 'filing', title: 'Same chart with news', verdict: 'wait', reasons: ['Read the filing.'],
  news: { ...returning.news, label: 'Quarterly filing verified', reason: 'Price impact remains unknown.',
    impact: 'Potentially material', lead: { title: 'Quarterly results', source_label: 'Synthetic filing',
      published_at: at('09:20'), first_seen_at: at('09:28') } },
};
const missing: AssessmentExample = {
  ...returning, id: 'late', title: 'Late observations', verdict: 'wait', reasons: ['The previous range is missing.'],
  history: { observed: 8, planned: 60, unusual: null, median_abs_pct: null, p90_abs_pct: null },
  market: { direction: 'unknown', path_pct: [null, null, null, null] },
  level: null, news: { ...returning.news, coverage: 'partial' },
  later: { ...returning.later, indicators: null, received_at: null, source: null },
};

it('distinguishes the opening assessment from later indicators and resets both controls on a scenario change', async () => {
  const user = userEvent.setup();
  render(<CombinedAssessment examples={[returning, filing]} />);
  expect(screen.getByText('Synthetic exercise')).toBeVisible();
  expect(screen.getByText(/3 of 20/)).toBeVisible();
  expect(screen.queryByText('54.38')).toBeNull();
  const chart = () => within(screen.getByRole('region', { name: 'Opening chart' }));
  expect(chart().getByText('+2.00%')).toBeVisible();
  expect(chart().getByText('+2.50%')).toBeVisible();
  await user.click(chart().getByRole('button', { name: '09:25' }));
  expect(chart().getByText('+3.00%')).toBeVisible();
  await user.click(screen.getByRole('button', { name: 'Reveal 10:56 check' }));
  expect(screen.getByText('54.38')).toBeVisible();
  expect(screen.getByText(/At 09:30 .*102.00, below the prior high of 102.50.*10:55 it closed below/)).toBeVisible();
  expect(screen.getByText('Investigate a reversal')).toBeVisible();
  expect(screen.getByText('Watch for a wider gap.')).toBeVisible();
  await user.click(screen.getByRole('button', { name: 'Next scenario' }));
  expect(screen.getByText('Wait for more evidence')).toBeVisible();
  expect(screen.getByText('Read the filing.')).toBeVisible();
  expect(chart().getByRole('button', { name: '09:30' })).toHaveAttribute('aria-pressed', 'true');
  expect(screen.queryByText('54.38')).toBeNull();
  await user.click(screen.getByText('View item and timing'));
  expect(screen.getByText('Quarterly results')).toBeVisible();
  expect(screen.getByText(/Published .*09:20.*First seen .*09:28/)).toBeVisible();
  await user.click(screen.getByRole('button', { name: 'Previous scenario' }));
  expect(screen.queryByText('Quarterly results')).toBeNull();
  expect(screen.queryByText('54.38')).toBeNull();
});

it('keeps unavailable observations explicit, including the later check', async () => {
  const user = userEvent.setup();
  render(<CombinedAssessment examples={[returning, missing]} />);
  await user.selectOptions(screen.getByRole('combobox', { name: 'Scenario' }), '1');
  expect(screen.getByText('Level unavailable')).toBeVisible();
  expect(screen.getByText('Too little history')).toBeVisible();
  expect(screen.getByText(/8 of 60 prior openings/)).toBeVisible();
  expect(screen.getByText(/partial coverage/)).toBeVisible();
  expect(screen.getByText(/Market at 09:30 · Unavailable/)).toBeVisible();
  await user.click(screen.getByRole('button', { name: 'Reveal 10:56 check' }));
  expect(screen.getByText(/Indicators unavailable/)).toBeVisible();
  expect(screen.queryByText('Cutler RSI')).toBeNull();
  await user.click(screen.getByText('Method, sources and timing'));
  expect(screen.getByText(/opening-test · news-test/)).toBeVisible();
});

it.each([
  [104, 70, 'above the upper band', 'at or above 70'],
  [100, 30, 'below the lower band', 'at or below 30'],
  [103, 50, 'within the bands', 'between 30 and 70'],
] as const)('describes a later close of %s independently of the opening verdict', async (close, rsi, band, zone) => {
  const user = userEvent.setup();
  const indicators = { close, rsi, lower_band: 101, upper_band: 103 };
  render(<CombinedAssessment examples={[{ ...filing, later: { ...filing.later, indicators } }]} />);
  await user.click(screen.getByRole('button', { name: 'Reveal 10:56 check' }));
  expect(screen.getByText(/The close was/)).toHaveTextContent('The close was ' + band + '. RSI was ' + zone);
  expect(screen.getByText('Wait for more evidence')).toBeVisible();
  await user.click(screen.getByRole('button', { name: 'Hide 10:56 check' }));
  expect(screen.queryByText(/The close was/)).toBeNull();
});

it('withholds the exercise if any scenario is not synthetic', () => {
  render(<CombinedAssessment examples={[returning, { ...filing, mode: 'other' } as unknown as AssessmentExample]} />);
  expect(screen.getByText('Synthetic assessment unavailable.')).toBeVisible();
  expect(screen.queryByRole('article')).toBeNull();
});
