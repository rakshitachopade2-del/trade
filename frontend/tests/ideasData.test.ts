import { afterEach, expect, it, vi } from 'vitest';
import { getIdeas, sortAnalyses, validOutput, watchReason } from '../src/ideasData';
import { analysis, output, today } from './ideasFixtures';

afterEach(() => vi.unstubAllGlobals());
const serve = (body: unknown, status = 200) =>
  vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(new Response(JSON.stringify(body), { status }))));

it('orders actionable ideas first, then by confidence and reward to risk', () => {
  const { cards, watch } = sortAnalyses(today().analyses);
  expect(cards.map(a => a.symbol)).toEqual(['BEST', 'LOWC']);
  expect(watch.map(watchReason)).toEqual(['Trend unclear.', 'Analysis failed: Claude Code reported an error: Not logged in']);
});

it('rejects malformed engine output and unsafe source links', async () => {
  expect(validOutput(output())).toBe(true);
  expect(validOutput({ ...output(), verdict: 'buy' })).toBe(false);
  expect(validOutput({ ...output(), targets: ['106'] })).toBe(false);
  const unsafe = analysis(1, 'AAA', { sources: [{ label: 'x', url: 'javascript:alert(1)', as_of: null }] });
  serve(today({ analyses: [unsafe] }));
  expect((await getIdeas(new AbortController().signal)).analyses[0].sources).toEqual([]);
  serve(today({ today: { candidates: -1, analysed: 0, reused: 0, ideas: 0 } }));
  await expect(getIdeas(new AbortController().signal)).rejects.toThrow('invalid trade ideas record');
  serve({ detail: 'The local ideas store could not be read.' }, 503);
  await expect(getIdeas(new AbortController().signal)).rejects.toThrow('could not be read');
});
