import { createContext, useContext, useEffect, useSyncExternalStore } from 'react';
import { trackActivity } from './activity';
import type { CollectorJob, useCollectorActivity } from './collectorActivity';

export type JobId = CollectorJob['id'];
export const CollectorContext = createContext<ReturnType<typeof useCollectorActivity> | null>(null);
export const settingsChanged = 'desk-model-changed';
export const statusChanged = 'desk-status-changed';

export function useSessionOnly() {
  return useContext(CollectorContext)?.data?.jobs.some(job => job.id === 'charts' && job.session_only) ?? false;
}

interface ActionState {
  running: boolean;
  requested: number;
  outcome?: 'complete' | 'partial' | 'error';
  finished?: string;
  message?: string;
}

// Keep actions alive across tab changes. All price views share one request.
const active = new Map<JobId, ActionState>();
const listeners = new Set<() => void>();
function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => { listeners.delete(listener); };
}
function publish(job: JobId, state: ActionState) {
  active.set(job, state);
  listeners.forEach(listener => listener());
  window.dispatchEvent(new Event(statusChanged));
}

export async function reanalyze(job: JobId, name: string, useAI = false) {
  if (active.get(job)?.running) return;
  const requested = Date.now();
  publish(job, { running: true, requested });
  try {
    const result = await trackActivity(name, async () => {
      const response = await fetch('/api/workspace/reanalyze/' + job, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(job === 'ideas' ? { use_ai: useAI } : {}),
      });
      const body = await response.json().catch(() => null);
      if (!response.ok) throw Error(typeof body?.detail === 'string' ? body.detail : 'Analysis could not finish.');
      if (body?.job !== job || !['complete', 'partial', 'error'].includes(body.state) ||
          typeof body.message !== 'string' || !Number.isFinite(Date.parse(body.finished_at))) {
        throw Error('Could not verify completion. Check Activity before retrying.');
      }
      return body;
    });
    publish(job, { running: false, requested, outcome: result.state, finished: result.finished_at, message: result.message });
  } catch (e) {
    publish(job, { running: false, requested, outcome: 'error', message: e instanceof Error ? e.message : 'Analysis failed.' });
  }
}

export function useAnalysis(job: JobId, reload: () => void) {
  const collectors = useContext(CollectorContext);
  const worker = collectors?.error ? undefined : collectors?.data?.jobs.find(row => row.id === job);
  const action = useSyncExternalStore(subscribe, () => active.get(job));
  useEffect(() => {
    let previous = active.get(job);
    return subscribe(() => {
      const next = active.get(job);
      if (previous?.running && next && !next.running) reload();
      previous = next;
    });
  }, [job, reload]);
  return { action, worker, unavailable: collectors?.error ?? false };
}
