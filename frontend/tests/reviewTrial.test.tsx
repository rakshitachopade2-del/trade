import { expect, it } from 'vitest';
import {
  createTrial, elapsed, finishRound, methodAt, openChart, restoreTrial, summarize, vote,
  type Decision, type Method, type Trial,
} from '../src/reviewTrial';

// Fictional disjoint lists make a mistaken round or method observable on restoration.
const rounds = [0, 1, 2, 3].map(i => ({
  desk: [1, 2, 3, 4, 5].map(n => 'D' + i + n),
  distance: [1, 2, 3, 4, 5].map(n => 'X' + i + n),
}));
const restore = (value: unknown) => restoreTrial(JSON.stringify(value), rounds);

it.each([
  ['desk', ['desk', 'distance', 'distance', 'desk']],
  ['distance', ['distance', 'desk', 'desk', 'distance']],
] as const)('keeps both rankings blind until all four lists are frozen, starting with %s', (first, order) => {
  let t = createTrial(first, 2);
  for (let i = 0; i < rounds.length; i++) {
    expect(methodAt(first, i)).toBe(order[i]);
    expect(summarize(t)).toBeNull();
    const [a, b] = rounds[i][order[i]];
    t = elapsed(t, 100 * (i + 1));
    t = vote(openChart(t, a), a, 'useful');
    if (i === 0) t = vote(openChart(t, b), b, 'pass');
    expect(restore(t)).toEqual(t);
    t = finishRound(t);
    expect(restore(t)).toEqual(t);
    expect(t.current).toEqual({ opened: [], votes: {}, ms: 0 });
  }
  const report = summarize(t);
  expect(report?.[first]).toEqual({ ms: 500, opened: 3, useful: 2, passed: 1, shown: 10 });
  expect(report?.[order[1]]).toEqual({ ms: 500, opened: 2, useful: 2, passed: 0, shown: 10 });
  expect(finishRound(t)).toBe(t);
  expect(elapsed(t, 1)).toBe(t);
  expect(openChart(t, 'D01')).toBe(t);
  expect(vote(t, 'D01', 'pass')).toBe(t);
  expect(restore({ ...t, current: { ...t.current, ms: 1 } })).toBeNull();
  expect(restore({ ...t, current: t.completed[0] })).toBeNull();
  expect(restore({ ...t, completed: [...t.completed, t.current] })).toBeNull();
});

it('counts distinct openings, keeps votes editable until freeze and never infers a pass', () => {
  const start = createTrial('desk');
  expect(start.attempt).toBe(1);
  expect(vote(start, 'D01', 'pass')).toBe(start);
  expect(openChart(start, '__proto__')).toBe(start);
  const one = openChart(start, 'D01');
  expect(openChart(one, 'D01')).toBe(one);
  expect(finishRound(one)).toBe(one);
  expect(start.current.opened).toEqual([]);
  expect(restore(one)).toEqual(one);
  expect(vote(one, 'D01', 'bad' as Decision)).toBe(one);
  const passed = vote(one, 'D01', 'pass');
  const useful = vote(passed, 'D01', 'useful');
  expect(passed.current.votes).toEqual({ D01: 'pass' });
  expect(useful.current.votes).toEqual({ D01: 'useful' });
  const full = rounds[0].desk.reduce(openChart, useful);
  expect(openChart(full, 'extra')).toBe(full);
  expect(finishRound(full)).toBe(full);
  let t = finishRound(useful);
  for (let i = 1; i < 4; i++) t = finishRound(t);
  expect(summarize(t)?.desk).toEqual({ ms: 0, opened: 1, useful: 1, passed: 0, shown: 10 });
  expect(summarize(t)?.distance).toEqual({ ms: 0, opened: 0, useful: 0, passed: 0, shown: 10 });
});

it('only accumulates valid integer deltas within the active round', () => {
  const t = elapsed(elapsed(createTrial('desk'), 500), 700);
  expect(t.current.ms).toBe(1200);
  for (const delta of [0, -1, 0.99, NaN, Infinity, Number.MAX_SAFE_INTEGER]) expect(elapsed(t, delta)).toBe(t);
  const next = elapsed(finishRound(t), 125);
  expect(next.completed[0].ms).toBe(1200);
  expect(next.current.ms).toBe(125);
});

it('rejects corrupted, misassigned, duplicated and incomplete stored results', () => {
  const t: Trial = createTrial('desk');
  const invalid = [
    { opened: ['D01', 'D01'] }, { opened: ['D11'] }, { opened: ['X01'] }, { opened: 'D01' },
    { votes: { D01: 'useful' } }, { opened: ['D01'], votes: { D01: 'maybe' } }, { votes: [] },
    { ms: 0.5 }, { ms: -1 }, { ms: '1' }, { ms: 1e30 }, { stale: true },
  ];
  for (const fields of invalid) expect(restore({ ...t, current: { ...t.current, ...fields } })).toBeNull();
  const incomplete = openChart(t, 'D01').current;
  for (const bad of [null, {}, { ...t, version: 'old' }, { ...t, first: 'unknown' }, { ...t, attempt: 0 },
    { ...t, attempt: 1.2 }, { ...t, completed: [incomplete] }, { ...t, completed: [null] }]) {
    expect(restore(bad)).toBeNull();
  }
  expect(restoreTrial('not JSON', rounds)).toBeNull();
  expect(restoreTrial(JSON.stringify(t), rounds.slice(1))).toBeNull();
  expect(restoreTrial(JSON.stringify(t), [{ ...rounds[0], desk: Array(5).fill('D01') }, ...rounds.slice(1)])).toBeNull();
  expect(() => createTrial('other' as Method)).toThrow();
  expect(() => createTrial('desk', 0)).toThrow();
  expect(() => methodAt('distance', 4)).toThrow();
});
