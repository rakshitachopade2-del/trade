import { useCallback, useEffect, useState } from 'react';
import { trackActivity } from './activity';

type Loader<T> = (signal: AbortSignal) => Promise<T>;

interface Read<T> {
  load: Loader<T>;
  data: T | null;
  error: string;
  busy: boolean;
}

/** A stable loader identifies the selected view, including its symbol and time cutoff. */
export function useLocalRequest<T>(label: string | null, load: Loader<T>, poll = false) {
  const [read, setRead] = useState<Read<T> | null>(null);
  const [attempt, setAttempt] = useState(0);
  const refresh = useCallback(() => setAttempt(n => n + 1), []);

  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    let timer: ReturnType<typeof setTimeout>;
    async function check() {
      setRead(last => last?.load === load ? { ...last, busy: true } : { load, data: null, error: '', busy: true });
      try {
        const data = await (label ? trackActivity(label, () => load(signal), signal) : load(signal));
        if (!signal.aborted) setRead({ load, data, error: '', busy: false });
      } catch (failure) {
        if (signal.aborted) return;
        const error = failure instanceof Error ? failure.message : 'Unable to reach the local research API.';
        setRead(last => ({ load, data: last?.load === load ? last.data : null, error, busy: false }));
      }
      if (!signal.aborted && poll) timer = setTimeout(check, 30_000);
    }
    void check();
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [label, load, poll, attempt]);

  // Hide mismatched data on render, before the new context's effect starts.
  const current = read?.load === load ? read : null;
  const error = current?.error ?? '';
  const message = error && current?.data != null ? `Showing the last loaded results. ${error}` : error;
  return { data: current?.data ?? null, error: message, busy: current?.busy ?? true, refresh };
}
