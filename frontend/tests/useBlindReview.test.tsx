import { act, cleanup, renderHook } from '@testing-library/react';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { rounds } from '../src/reviewFixtures.json';
import { createTrial, openChart, restoreTrial, vote } from '../src/reviewTrial';
import { useBlindReview } from '../src/useBlindReview';

const key = 'trade:blind-chart-review-v1';
const review = () => renderHook(() => useBlindReview(rounds));
const advance = (ms: number) => act(() => { vi.advanceTimersByTime(ms); });
const saved = () => restoreTrial(localStorage.getItem(key) ?? '', rounds);

beforeEach(() => {
  vi.useFakeTimers();
  localStorage.removeItem(key);
});
afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.restoreAllMocks();
  localStorage.removeItem(key);
});

it('tracks active milliseconds and pauses on visibility loss or pagehide until explicitly resumed', () => {
  const hidden = vi.spyOn(document, 'hidden', 'get').mockReturnValue(false);
  const { result } = review();
  expect(result.current.trial).toBeNull();
  advance(5000);
  expect(localStorage.getItem(key)).toBeNull();
  act(() => result.current.start());
  advance(1100);
  expect(saved()?.current.ms).toBe(1000);
  hidden.mockReturnValue(true);
  act(() => { document.dispatchEvent(new Event('visibilitychange')); });
  expect(result.current.running).toBe(false);
  expect(saved()?.current.ms).toBe(1100);
  advance(9000);
  hidden.mockReturnValue(false);
  act(() => { document.dispatchEvent(new Event('visibilitychange')); });
  advance(2000);
  expect(result.current.running).toBe(false);
  act(() => result.current.start());
  advance(275);
  act(() => { window.dispatchEvent(new Event('pagehide')); });
  expect(result.current.running).toBe(false);
  expect(saved()?.current.ms).toBe(1375);
  expect(saved()?.completed).toHaveLength(0);
});

it('persists the last fractional second and unfinished decisions across unmount without counting time away', () => {
  const { result, unmount } = review();
  act(() => result.current.start());
  const symbol = rounds[0][result.current.trial!.first][0];
  advance(140);
  act(() => result.current.update(t => openChart(t, symbol)));
  advance(245);
  unmount();
  advance(8500);
  const next = review().result;
  expect(next.current.running).toBe(false);
  expect(next.current.trial?.current).toEqual({ opened: [symbol], votes: {}, ms: 385 });
  act(() => next.current.start());
  advance(50);
  act(() => next.current.update(t => vote(t, symbol, 'useful')));
  act(() => next.current.stop(true));
  expect(saved()?.completed).toEqual([{ opened: [symbol], votes: { [symbol]: 'useful' }, ms: 435 }]);
  expect(saved()?.current.ms).toBe(0);
});

it('alternates practice order while preserving the final result of the first attempt', () => {
  const { result, unmount } = review();
  for (const _round of rounds) {
    act(() => result.current.start());
    advance(200);
    act(() => result.current.stop(true));
  }
  const original = saved()!;
  expect(original.completed).toHaveLength(4);
  act(() => result.current.start());
  expect(result.current.running).toBe(false);
  act(() => result.current.practice());
  expect(result.current.trial).toEqual(createTrial(original.first === 'desk' ? 'distance' : 'desk', 2));
  act(() => result.current.start());
  advance(2300);
  act(() => result.current.stop(true));
  expect(result.current.trial?.completed[0].ms).toBe(2300);
  unmount();
  expect(saved()).toEqual(original);
  expect(review().result.current.trial).toEqual(original);
});

it.each(['{broken', JSON.stringify(createTrial('distance', 2))])('leaves invalid or practice records untouched', raw => {
  localStorage.setItem(key, raw);
  const { result, unmount } = review();
  expect(result.current.trial).toBeNull();
  expect(result.current.warning).toMatch(/could not be verified/);
  act(() => result.current.start());
  advance(2200);
  expect(result.current.trial?.current.ms).toBe(2000);
  unmount();
  expect(localStorage.getItem(key)).toBe(raw);
});

it('preserves another tab’s progress and isolates all later changes from the stale tab', () => {
  const first = review();
  const stale = review();
  act(() => first.result.current.start());
  advance(450);
  act(() => first.result.current.stop(true));
  const original = saved();
  act(() => stale.result.current.start());
  expect(stale.result.current.warning).toMatch(/another tab/);
  advance(1234);
  act(() => stale.result.current.stop(true));
  expect(stale.result.current.trial?.completed[0].ms).toBe(1234);
  stale.unmount();
  expect(saved()).toEqual(original);
});

it('can still review in memory when browser storage refuses writes', () => {
  vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('quota exceeded'); });
  const { result } = review();
  act(() => result.current.start());
  expect(result.current.warning).toMatch(/storage is unavailable/);
  advance(550);
  act(() => result.current.stop(true));
  expect(result.current.trial?.completed[0].ms).toBe(550);
  expect(localStorage.getItem(key)).toBeNull();
});
