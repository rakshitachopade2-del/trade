import { fireEvent, render, screen, within } from '@testing-library/react';
import { beforeEach, expect, it, vi } from 'vitest';
import { useActivity } from '../src/activity';
import { useCollectorActivity, type CollectorJob } from '../src/collectorActivity';
import ActivityBar from '../src/components/ActivityBar';

vi.mock('../src/activity', () => ({ useActivity: vi.fn() }));
vi.mock('../src/collectorActivity', () => ({ useCollectorActivity: vi.fn() }));

const now = '2026-12-01T10:05:00+05:30';
const page = vi.mocked(useActivity);
const worker = vi.mocked(useCollectorActivity);
const chart: CollectorJob = {
  id: 'charts', label: 'Chart scan', state: 'running', started_at: now,
  finished_at: '2026-12-01T10:01:00+05:30', next_at: null, detail: 'Checking completed candles.',
};
const brief: CollectorJob = {
  id: 'earnings', label: 'Quarterly brief', state: 'partial', started_at: null,
  finished_at: '2026-12-01T06:02:00+05:30', next_at: null, detail: 'Two filing checks are incomplete.',
};

beforeEach(() => {
  vi.clearAllMocks();
  window.history.replaceState(null, '', '/');
  page.mockReturnValue({ activeCount: 0, activeLabel: null, last: null });
  worker.mockReturnValue({ data: { jobs: [chart, brief], observed_at: now }, error: false });
});

it('keeps background analysis and page requests independently visible', () => {
  page.mockReturnValue({ activeCount: 2, activeLabel: 'Quarterly brief', last: null });
  const { rerender } = render(<ActivityBar liveDesk />);
  expect(screen.getByText('Chart scan · In progress')).toBeVisible();
  expect(screen.getByText('Quarterly brief in progress · 2 requests')).toBeVisible();
  page.mockReturnValue({ activeCount: 0, activeLabel: null,
    last: { label: 'Quarterly brief', outcome: 'success', finishedAt: now } });
  rerender(<ActivityBar liveDesk />);
  expect(screen.getByText('Chart scan · In progress')).toBeVisible();
  expect(screen.getByText(/Quarterly brief loaded · 10:05:00 IST/)).toBeVisible();
  const trigger = screen.getByRole('button', { name: 'Activity details' });
  fireEvent.click(trigger);
  const details = screen.getByRole('region', { name: 'Collection activity' });
  expect(within(details).getByText('Partial coverage')).toBeVisible();
  expect(within(details).getByText('Checking completed candles.')).toBeVisible();
  expect(within(details).getByText(/10:01 IST/)).toBeVisible();
  fireEvent.keyDown(document, { key: 'Escape' });
  expect(trigger).toHaveAttribute('aria-expanded', 'false');
  expect(details).not.toBeInTheDocument();
});

it('keeps the selected tab’s worker in view while other workers are active', () => {
  window.history.replaceState(null, '', '/desk#strategies/paper');
  const paper: CollectorJob = { ...chart, id: 'paper', label: 'Paper tests', state: 'complete' };
  worker.mockReturnValue({ data: { jobs: [chart, brief, paper], observed_at: now }, error: false });
  render(<ActivityBar liveDesk />);
  expect(screen.getByText('Paper tests · Complete')).toBeVisible();
  expect(screen.getByText(/Last evaluated.*10:01 IST/)).toBeVisible();
  expect(screen.getByRole('button', { name: 'Activity details' })).toHaveTextContent('1 active');
});

it('labels earlier paper records as paused while session charts are running', () => {
  window.history.replaceState(null, '', '/desk#strategies/paper');
  const paper: CollectorJob = { ...chart, id: 'paper', label: 'Paper tests', state: 'stale' };
  worker.mockReturnValue({ data: { jobs: [{ ...chart, session_only: true }, paper], observed_at: now }, error: false });
  render(<ActivityBar liveDesk />);
  expect(screen.getByText('Paper tests · Paused')).toBeVisible();
  expect(screen.getByText(/Last evaluated.*10:01 IST/)).toBeVisible();
  fireEvent.click(screen.getByRole('button', { name: 'Activity details' }));
  expect(screen.getByText('Paused')).toBeVisible();
  expect(screen.getByText('In progress')).toBeVisible();
});

it('reports a lost collector connection without continuing to claim the previous run is active', () => {
  worker.mockReturnValue({ data: { jobs: [chart], observed_at: now }, error: true });
  page.mockReturnValue({ activeCount: 0, activeLabel: null, last: { label: 'Watch levels', outcome: 'error', finishedAt: now } });
  render(<ActivityBar liveDesk />);
  expect(screen.getByText('Research status unavailable')).toBeVisible();
  expect(screen.getByText('Watch levels failed · 10:05:00 IST')).toBeVisible();
  expect(screen.queryByText('Chart scan · In progress')).not.toBeInTheDocument();
});

it('shows only page operations in replay, without a collector subscription or keyboard stop', () => {
  render(<ActivityBar liveDesk={false} />);
  expect(screen.getByRole('region', { name: 'Workspace activity' })).toBeVisible();
  expect(worker).not.toHaveBeenCalled();
  expect(screen.queryByRole('button')).not.toBeInTheDocument();
});

it('does not show live scanner status on a frozen strategy study', () => {
  window.history.replaceState(null, '', '/desk#strategies/overall');
  render(<ActivityBar liveDesk />);
  expect(screen.getByText('Historical study · frozen dataset')).toBeVisible();
  expect(screen.queryByText('Chart scan · In progress')).not.toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Activity details' })).toHaveTextContent('1 active');
});
