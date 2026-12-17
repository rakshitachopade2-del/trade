import { useEffect, useState } from 'react';
import { statusChanged } from './analysis';

const jobs = { charts: 'Chart scan', earnings: 'Quarterly brief', news: 'News & filings', paper: 'Paper tests', ideas: 'Trade ideas' } as const;
const states = ['waiting', 'running', 'complete', 'partial', 'error', 'interrupted', 'stale', 'unknown'] as const;
type JobState = typeof states[number];

export interface CollectorJob {
  session_only?: boolean;
  id: keyof typeof jobs;
  label: string;
  state: JobState;
  started_at: string | null;
  finished_at: string | null;
  next_at: string | null;
  detail: string;
}

interface CollectorSnapshot {
  observed_at: string;
  jobs: CollectorJob[];
}

function record(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function stamp(value: unknown): value is string {
  return typeof value === 'string' && /(?:Z|[+-]\d{2}:\d{2})$/.test(value) && Number.isFinite(Date.parse(value));
}

function nullableStamp(value: unknown): value is string | null {
  return value === null || stamp(value);
}

function parseSnapshot(payload: unknown): CollectorSnapshot {
  if (!record(payload) || !stamp(payload.as_of) || !record(payload.jobs)) throw Error('Invalid collector status');
  const rows = payload.jobs;
  return {
    observed_at: payload.as_of,
    jobs: (Object.keys(jobs) as (keyof typeof jobs)[]).map(id => {
      const row = rows[id];
      if (!record(row) || !states.includes(row.state as JobState) || typeof row.message !== 'string' ||
          (row.session_only !== undefined && typeof row.session_only !== 'boolean') ||
          !nullableStamp(row.started_at) || !nullableStamp(row.last_published_at) || !nullableStamp(row.next_at) ||
          ((id === 'news' || id === 'paper') && !nullableStamp(row.source_as_of))) {
        throw Error('Invalid collector status');
      }
      return { id, label: jobs[id], state: row.state as JobState, detail: row.message,
        started_at: row.started_at, finished_at: stamp(row.source_as_of) ? row.source_as_of : row.last_published_at,
        next_at: row.next_at, session_only: row.session_only === true };
    }),
  };
}

/** Poll the local status endpoint independently of the visible page's data requests. */
export function useCollectorActivity() {
  const [data, setData] = useState<CollectorSnapshot | null>(null);
  const [error, setError] = useState(false);
  useEffect(() => {
    let request: AbortController | null = null;
    let timer: ReturnType<typeof setTimeout> | undefined;
    function stop() {
      clearTimeout(timer);
      request?.abort();
      request = null;
    }
    async function read() {
      if (document.hidden || request) return;
      const controller = new AbortController();
      request = controller;
      const timeout = setTimeout(() => controller.abort(), 8_000);
      try {
        const response = await fetch('/api/workspace/activity', { signal: controller.signal, cache: 'no-store' });
        if (!response.ok) throw Error('Collector status unavailable');
        const snapshot = parseSnapshot(await response.json());
        if (request === controller && !controller.signal.aborted) {
          setData(snapshot);
          setError(false);
        }
      } catch {
        if (request === controller) setError(true);
      } finally {
        clearTimeout(timeout);
        if (request === controller) {
          request = null;
          timer = setTimeout(read, 5_000);
        }
      }
    }
    function visibilityChanged() {
      if (document.hidden) stop();
      else void read();
    }
    function checkNow() {
      stop();
      void read();
    }
    window.addEventListener(statusChanged, checkNow);
    document.addEventListener('visibilitychange', visibilityChanged);
    void read();
    return () => {
      stop();
      window.removeEventListener(statusChanged, checkNow);
      document.removeEventListener('visibilitychange', visibilityChanged);
    };
  }, []);
  return { data, error };
}
