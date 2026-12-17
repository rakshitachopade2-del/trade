import { act, renderHook, waitFor } from '@testing-library/react';
import { expect, it, vi } from 'vitest';
import { trackActivity, useActivity } from '../src/activity';
import { useCollectorActivity } from '../src/collectorActivity';

it('tracks concurrent reads and immediately removes an abandoned read even if the loader ignores abort', async () => {
  const { result } = renderHook(useActivity);
  const controller = new AbortController();
  let finishFirst!: () => void;
  let finishSecond!: () => void;
  let first!: Promise<void>;
  let second!: Promise<void>;
  act(() => {
    first = trackActivity('First chart', () => new Promise<void>(resolve => { finishFirst = resolve; }), controller.signal);
    second = trackActivity('Second chart', () => new Promise<void>(resolve => { finishSecond = resolve; }));
  });
  expect(result.current).toMatchObject({ activeLabel: 'Second chart', activeCount: 2 });
  act(() => controller.abort());
  expect(result.current.activeCount).toBe(1);
  await act(async () => { finishSecond(); await second; });
  await act(async () => { finishFirst(); await first; });
  expect(result.current).toMatchObject({ activeLabel: null, activeCount: 0, last: { label: 'Second chart', outcome: 'success' } });
  await act(async () => {
    await expect(trackActivity('Quarterly brief', async () => { throw Error('offline'); })).rejects.toThrow('offline');
  });
  expect(result.current.last).toMatchObject({ label: 'Quarterly brief', outcome: 'error' });
});

it('keeps the last collector observation if a later check fails and recovers independently of page reads', async () => {
  const now = '2026-12-01T09:40:05+05:30';
  const job = { state: 'running', message: 'Checking stock charts', started_at: now, last_published_at: null, next_at: null };
  const snapshot = { as_of: now, jobs: { charts: { ...job, session_only: true }, earnings: { ...job, state: 'partial' },
    news: { ...job, source_as_of: now }, paper: { ...job, source_as_of: null }, ideas: job } };
  let hidden = false;
  const visibility = vi.spyOn(document, 'hidden', 'get').mockImplementation(() => hidden);
  const fetch = vi.fn()
    .mockResolvedValueOnce(Response.json(snapshot))
    .mockResolvedValueOnce(Response.json({ unexpected: 'unavailable' }))
    .mockResolvedValueOnce(Response.json({ ...snapshot, jobs: { ...snapshot.jobs, charts: { ...job, state: 'complete' } } }));
  vi.stubGlobal('fetch', fetch);
  const { result, unmount } = renderHook(useCollectorActivity);
  function resume() {
    act(() => {
      hidden = true;
      document.dispatchEvent(new Event('visibilitychange'));
      hidden = false;
      document.dispatchEvent(new Event('visibilitychange'));
    });
  }
  try {
    await waitFor(() => expect(result.current.data?.jobs[0].state).toBe('running'));
    expect(result.current.data?.jobs[0].session_only).toBe(true);
    resume();
    await waitFor(() => expect(result.current.error).toBe(true));
    expect(result.current.data?.observed_at).toBe(now);
    resume();
    await waitFor(() => expect(result.current.data?.jobs[0].state).toBe('complete'));
    expect(result.current.data?.jobs[0].session_only).toBe(false);
    expect(result.current.error).toBe(false);
    expect(fetch).toHaveBeenCalledTimes(3);
  } finally {
    unmount();
    visibility.mockRestore();
  }
});
