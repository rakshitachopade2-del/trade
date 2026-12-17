import { useEffect, useId, useRef, useState, useSyncExternalStore } from 'react';
import { CollectorContext } from '../analysis';
import type { ReactNode } from 'react';
import { useActivity } from '../activity';
import { useCollectorActivity, type CollectorJob } from '../collectorActivity';
import { time } from '../format';
import EngineSwitch from './EngineSwitch';
import styles from './ActivityBar.module.css';

const jobStates: Record<CollectorJob['state'], string> = {
  waiting: 'Waiting', running: 'In progress', complete: 'Complete', partial: 'Partial coverage',
  error: 'Failed', interrupted: 'Interrupted', stale: 'Out of date', unknown: 'Status unconfirmed',
};
const stamp = (value: string) => time(value, true) + ' IST';
const pageClock = new Intl.DateTimeFormat('en-IN', {
  timeZone: 'Asia/Kolkata', hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23',
});
function resultLabel(job: CollectorJob) {
  if (job.id === 'news') return 'Last source check';
  if (job.id === 'paper') return 'Last evaluated';
  return 'Last published';
}
function Marker({ busy, warn }: { busy?: boolean; warn?: boolean }) {
  return <i aria-hidden="true" className={busy ? styles.spinner : warn ? styles.warning : styles.dot} />;
}

function ViewActivity() {
  const { activeLabel, activeCount, last } = useActivity();
  const busy = activeCount > 0;
  const warn = !busy && last?.outcome === 'error';
  let message = 'No request yet';
  if (busy) {
    message = (activeLabel || 'Request') + ' in progress' + (activeCount > 1 ? ` · ${activeCount} requests` : '');
  } else if (last) {
    message = last.label + (warn ? ' failed' : ' loaded') + ' · ' + pageClock.format(new Date(last.finishedAt)) + ' IST';
  }
  return (
    <div className={styles.line}>
      <Marker busy={busy} warn={warn} />
      <span className={styles.caption}>View</span>
      <span className={styles.text} aria-live="polite" title={message}>{message}</span>
    </div>
  );
}

function JobDetails({ job, paused }: { job: CollectorJob; paused: boolean }) {
  return (
    <div className={styles.job}>
      <div className={styles.jobTitle}><strong>{job.label}</strong><span>{paused ? 'Paused' : jobStates[job.state]}</span></div>
      <p>{paused ? 'This session keeps live prices out of saved research.' : job.detail}</p>
      <dl>
        {!paused && job.started_at && <><dt>Run started</dt><dd>{stamp(job.started_at)}</dd></>}
        {job.finished_at && <><dt>{resultLabel(job)}</dt><dd>{stamp(job.finished_at)}</dd></>}
        {!paused && job.next_at && <><dt>Next scheduled</dt><dd>{stamp(job.next_at)}</dd></>}
      </dl>
    </div>
  );
}

function watchHash(onChange: () => void) {
  window.addEventListener('hashchange', onChange);
  return () => window.removeEventListener('hashchange', onChange);
}
function preferredJob() {
  const [panel, method] = window.location.hash.split('/');
  if (panel === '#earnings') return 'earnings';
  if (panel === '#moves' || window.location.hash === '#strategies/relative/live') return 'charts';
  if (panel === '#ideas') return 'ideas';
  if (panel === '#strategies' && method === 'blind') return 'blind';
  if (panel === '#strategies') return method === 'paper' ? 'paper' : null;  // Frozen studies have no live job.
  return 'charts';
}

function DeskActivity({ data, error }: ReturnType<typeof useCollectorActivity>) {
  const preferred = useSyncExternalStore(watchHash, preferredJob);
  const [open, setOpen] = useState(false);
  const toggle = useRef<HTMLButtonElement>(null);
  const controls = useRef<HTMLDivElement>(null);
  const id = useId();
  useEffect(() => {
    if (!open) return;
    const outside = (event: PointerEvent) => {
      if (event.target instanceof Node && !controls.current?.contains(event.target)) setOpen(false);
    };
    const escape = (event: KeyboardEvent) => {
      if (event.key !== 'Escape') return;
      setOpen(false);
      if (controls.current?.contains(document.activeElement)) toggle.current?.focus();
    };
    document.addEventListener('pointerdown', outside);
    document.addEventListener('keydown', escape);
    return () => {
      document.removeEventListener('pointerdown', outside);
      document.removeEventListener('keydown', escape);
    };
  }, [open]);

  const jobs = data?.jobs || [];
  const sessionOnly = jobs.some(j => j.id === 'charts' && j.session_only);
  const paused = (j: CollectorJob) => sessionOnly && (j.id === 'paper' || j.id === 'ideas')
    && ['unknown', 'complete', 'stale', 'partial'].includes(j.state);
  const frozen = preferred === null || preferred === 'blind';
  const job = frozen ? undefined : jobs.find(job => job.id === preferred) || jobs[0];
  const otherRunning = error ? 0 : jobs.filter(j => j.id !== job?.id && j.state === 'running').length;
  let summary = 'Checking research activity…';
  if (preferred === 'blind') summary = 'Blind review · synthetic charts';
  else if (frozen) summary = 'Historical study · frozen dataset';
  else if (error) summary = 'Research status unavailable';
  else if (job && paused(job)) summary = job.label + ' · Paused';
  else if (job) {
    summary = ['unknown', 'waiting'].includes(job.state) ? job.detail : `${job.label} · ${jobStates[job.state]}`;
  }
  let timing = '';
  if (job && !error) {
    if (job.state === 'running' && job.started_at) timing = 'Started ' + stamp(job.started_at);
    else if (job.state === 'waiting' && job.next_at) timing = 'Next scheduled ' + stamp(job.next_at);
    else if (job.finished_at) timing = resultLabel(job) + ' ' + stamp(job.finished_at);
  }
  const warn = !frozen && (error || (job && !paused(job) && ['partial', 'stale', 'error', 'interrupted'].includes(job.state)));
  return (
    <div className={styles.deskRow}>
      <div className={styles.line}>
        <Marker busy={!error && job?.state === 'running'} warn={warn} />
        <span className={styles.caption}>{frozen ? 'Study' : 'Live desk'}</span>
        <span className={styles.text} aria-live="polite" title={summary}>{summary}</span>
        {timing && <span className={styles.timing}>{timing}</span>}
      </div>
      <ViewActivity />
      <div className={styles.controls} ref={controls}>
        <EngineSwitch />
        <button type="button" className={styles.toggle} aria-expanded={open} aria-controls={open ? id : undefined}
                aria-label="Activity details" ref={toggle} onClick={() => setOpen(v => !v)}>
          {otherRunning > 0 && <Marker busy />}
          {otherRunning > 0 ? `${otherRunning} active` : 'Activity'} <span className={styles.chevron} aria-hidden="true" />
        </button>
        {open && (
          <section id={id} className={styles.panel} aria-label="Collection activity">
            <h2>Collection activity</h2>
            {error && <p>Current research status is unavailable.</p>}
            {data && <p>Last status check {stamp(data.observed_at)}</p>}
            {!error && !data && <p>Reading saved activity…</p>}
            {!error && jobs.map(job => <JobDetails key={job.id} job={job} paused={paused(job)} />)}
          </section>
        )}
      </div>
    </div>
  );
}

function LiveBar({ children }: { children?: ReactNode }) {
  const status = useCollectorActivity();
  return (
    <CollectorContext.Provider value={status}>
      <section aria-label="Workspace activity" className={styles.bar + ' ' + styles.live}>
        <div className={styles.inner}><DeskActivity {...status} /></div>
      </section>
      {children}
    </CollectorContext.Provider>
  );
}

export default function ActivityBar({ liveDesk, children }: { liveDesk: boolean; children?: ReactNode }) {
  if (liveDesk) return <LiveBar>{children}</LiveBar>;
  return (
    <>
      <section aria-label="Workspace activity" className={styles.bar}>
        <div className={styles.inner}><ViewActivity /></div>
      </section>
      {children}
    </>
  );
}
