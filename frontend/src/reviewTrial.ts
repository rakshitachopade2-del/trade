/** Local decisions for the synthetic chart review. No price or trading outcomes. */
const version = 'blind-chart-review-v1';
const roundCount = 4;
const listSize = 5;
const maxMs = Math.floor(Number.MAX_SAFE_INTEGER / roundCount);

export type Method = 'desk' | 'distance';
export type Decision = 'useful' | 'pass';
export type Round = Record<Method, string[]>;
export type Result = { opened: string[]; votes: Record<string, Decision>; ms: number };
export type Trial = {
  version: typeof version;
  first: Method;
  attempt: number;
  completed: Result[];
  current: Result;
};

const empty = (): Result => ({ opened: [], votes: {}, ms: 0 });
const validMethod = (m: Method) => m === 'desk' || m === 'distance';
const validVote = (d: Decision) => d === 'useful' || d === 'pass';
const validSymbol = (s: string) => typeof s === 'string' && !!s.trim() && !Object.hasOwn(Object.prototype, s);
const validMs = (n: number) => Number.isSafeInteger(n) && n >= 0 && n <= maxMs;

export function createTrial(first: Method, attempt = 1): Trial {
  if (!validMethod(first) || !Number.isSafeInteger(attempt) || attempt < 1) throw Error('Invalid review assignment');
  return { version, first, attempt, completed: [], current: empty() };
}

// ABBA or BAAB gives each method one earlier and one later round.
export function methodAt(first: Method, index: number): Method {
  if (!validMethod(first) || !Number.isInteger(index) || index < 0 || index >= roundCount) {
    throw Error('Invalid review round');
  }
  if (index === 0 || index === 3) return first;
  return first === 'desk' ? 'distance' : 'desk';
}

function validResult(r: Result, symbols: string[], closed: boolean) {
  if (!r || Object.keys(r).length !== 3 || !validMs(r.ms) || !Array.isArray(r.opened) ||
      new Set(r.opened).size !== r.opened.length || !r.opened.every(s => symbols.includes(s)) ||
      !r.votes || typeof r.votes !== 'object' || Array.isArray(r.votes)) return false;
  const votes = Object.entries(r.votes);
  return (!closed || votes.length === r.opened.length) &&
    votes.every(([s, d]) => r.opened.includes(s) && validVote(d));
}

export function restoreTrial(raw: string, rounds: Round[]): Trial | null {
  try {
    const t: Trial = JSON.parse(raw);
    if (!t || Object.keys(t).length !== 5 || t.version !== version || !validMethod(t.first) ||
        !Number.isSafeInteger(t.attempt) || t.attempt < 1 || !Array.isArray(t.completed) ||
        t.completed.length > roundCount || rounds.length !== roundCount) return null;
    const lists = rounds.map((round, i) => round[methodAt(t.first, i)]);
    if (!lists.every(list => Array.isArray(list) && list.length === listSize &&
        new Set(list).size === listSize && list.every(validSymbol))) return null;
    if (!t.completed.every((r, i) => validResult(r, lists[i], true))) return null;
    const active = lists[t.completed.length];
    if (!validResult(t.current, active ?? [], false) || (!active && t.current.ms !== 0)) return null;
    return t;
  } catch {
    return null;
  }
}

export function openChart(t: Trial, symbol: string): Trial {
  const { opened } = t.current;
  if (t.completed.length >= roundCount || !validSymbol(symbol) || opened.includes(symbol) || opened.length >= listSize) return t;
  return { ...t, current: { ...t.current, opened: [...opened, symbol] } };
}

export function vote(t: Trial, symbol: string, value: Decision): Trial {
  const { opened, votes } = t.current;
  if (t.completed.length >= roundCount || !opened.includes(symbol) || !validVote(value) || votes[symbol] === value) return t;
  return { ...t, current: { ...t.current, votes: { ...votes, [symbol]: value } } };
}

export function elapsed(t: Trial, ms: number): Trial {
  if (t.completed.length >= roundCount || !validMs(ms) || !ms || !validMs(t.current.ms + ms)) return t;
  return { ...t, current: { ...t.current, ms: t.current.ms + ms } };
}

export function finishRound(t: Trial): Trial {
  const { opened, votes } = t.current;
  if (t.completed.length >= roundCount || opened.some(s => !validVote(votes[s]))) return t;
  return { ...t, completed: [...t.completed, t.current], current: empty() };
}

export function summarize(t: Trial) {
  if (t.completed.length !== roundCount) return null;
  const totals = () => ({ ms: 0, opened: 0, useful: 0, passed: 0, shown: 0 });
  const results = { desk: totals(), distance: totals() };
  t.completed.forEach((r, i) => {
    const result = results[methodAt(t.first, i)];
    result.shown += listSize;
    result.opened += r.opened.length;
    result.ms += r.ms;
    for (const d of Object.values(r.votes)) result[d === 'useful' ? 'useful' : 'passed']++;
  });
  return results;
}
