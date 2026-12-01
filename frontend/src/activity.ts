import { useSyncExternalStore } from 'react';

type Outcome = 'success' | 'error';
interface ViewActivity {
  activeLabel: string | null;
  activeCount: number;
  last: { label: string; finishedAt: string; outcome: Outcome } | null;
}

const pending = new Map<symbol, string>();
const listeners = new Set<() => void>();
let current: ViewActivity = { activeLabel: null, activeCount: 0, last: null };

function publish(last: ViewActivity['last']) {
  current = {
    activeLabel: Array.from(pending.values()).at(-1) ?? null,
    activeCount: pending.size,
    last,
  };
  listeners.forEach(listener => listener());
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => { listeners.delete(listener); };
}

export function useActivity(): ViewActivity {
  return useSyncExternalStore(subscribe, () => current);
}

/** Track a view operation through response validation. Superseded requests have no result to announce. */
export async function trackActivity<T>(label: string, work: () => Promise<T>, signal?: AbortSignal): Promise<T> {
  signal?.throwIfAborted();
  const id = Symbol(label);
  const cancelled = () => {
    if (pending.delete(id)) publish(current.last);
  };
  pending.set(id, label);
  signal?.addEventListener('abort', cancelled, { once: true });
  publish(current.last);
  let outcome: Outcome = 'success';
  try {
    return await work();
  } catch (error) {
    outcome = 'error';
    throw error;
  } finally {
    signal?.removeEventListener('abort', cancelled);
    if (pending.delete(id)) publish({ label, outcome, finishedAt: new Date().toISOString() });
  }
}
