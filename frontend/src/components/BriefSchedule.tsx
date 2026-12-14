import { useState } from 'react';
import type { FormEvent } from 'react';
import { time } from '../format';
import { useLocalRequest } from '../useLocalRequest';
import { statusChanged } from '../analysis';
import styles from './BriefSchedule.module.css';

type Schedule = {
  scheduled_at: string | null;
  include_news: boolean;
  state: 'off' | 'scheduled' | 'missed' | 'unavailable';
  message: string;
};

async function request(init: RequestInit): Promise<Schedule> {
  const response = await fetch('/api/workspace/brief-schedule', { cache: 'no-store', ...init });
  const body = await response.json().catch(() => null);
  if (!response.ok) throw Error(typeof body?.detail === 'string' ? body.detail : 'Could not access the schedule.');
  if (!['off', 'scheduled', 'missed', 'unavailable'].includes(body?.state) ||
      typeof body.message !== 'string' || typeof body.include_news !== 'boolean' ||
      (body.state === 'scheduled' && !Number.isFinite(Date.parse(body.scheduled_at)))) {
    throw Error('Could not verify the schedule.');
  }
  return body;
}

const readSchedule = (signal: AbortSignal) => request({ signal });
const istDate = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Kolkata' });

export default function BriefSchedule({ onChange }: { onChange: () => void }) {
  const { data, error, refresh } = useLocalRequest(null, readSchedule, true);
  const [date, setDate] = useState(() => istDate.format(Date.now() + 86400000));
  const [clock, setClock] = useState('06:00');
  const [news, setNews] = useState(false);
  const [edit, setEdit] = useState(false);
  const [saving, setSaving] = useState(false);
  const [failure, setFailure] = useState('');
  const scheduled = data?.state === 'scheduled' && !!data.scheduled_at;
  const when = data?.scheduled_at;
  const summary = !data ? 'Checking schedule…' : scheduled && when && Date.parse(when) > Date.now()
    ? 'Scheduled for ' + time(when, true) + ' IST' + (data.include_news ? ' · Includes news' : '')
    : data.state === 'off' ? 'Off · Runs only when you ask.' : data.message;

  async function save(event?: FormEvent) {
    event?.preventDefault();
    if (saving) return;
    const scheduled_at = date + 'T' + clock + ':00+05:30';
    if (event && Date.parse(scheduled_at) <= Date.now()) {
      setFailure('Choose a future date and time in India.');
      return;
    }
    setFailure('');
    setSaving(true);
    try {
      await request(event ? {
        method: 'PUT', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ scheduled_at, include_news: news }),
      } : { method: 'DELETE' });
      setEdit(false);
      refresh();
      onChange();
      window.dispatchEvent(new Event(statusChanged));
    } catch (err) {
      setFailure(err instanceof Error ? err.message : 'Could not save the schedule.');
      refresh();
    } finally {
      setSaving(false);
    }
  }

  function open() {
    if (scheduled && data?.scheduled_at) {
      setDate(istDate.format(new Date(data.scheduled_at)));
      setClock(time(data.scheduled_at));
      setNews(data.include_news);
    }
    setFailure('');
    setEdit(true);
  }

  return (
    <section className={styles.schedule} aria-label="Quarterly results schedule">
      <div className={styles.header}>
        <div>
          <h3>One-time schedule</h3>
          <div aria-live="polite" className={styles.description}>
            {error || summary}
          </div>
        </div>
        {!edit && <div className={styles.actions}>
          {error ? <button onClick={refresh}>Retry</button> :
            <button onClick={open} disabled={saving || !data}>{scheduled ? 'Edit time' : 'Schedule once'}</button>}
          {scheduled && <button onClick={() => void save()} disabled={saving}>Cancel schedule</button>}
        </div>}
      </div>
      {edit && <form onSubmit={save}>
        <label>Date (IST)
          <input type="date" required min={istDate.format(Date.now())} value={date}
            onChange={e => setDate(e.target.value)} />
        </label>
        <label>Start time (IST)
          <input type="time" required max="15:29" value={clock} onChange={e => setClock(e.target.value)} />
        </label>
        <label className={styles.checkbox}>
          <input type="checkbox" checked={news} onChange={e => setNews(e.target.checked)} />
          Include news &amp; filings
        </label>
        <div className={styles.actions}>
          <button type="submit" className={styles.save} disabled={saving}>{saving ? 'Saving…' : 'Save schedule'}</button>
          <button type="button" disabled={saving} onClick={() => { setEdit(false); setFailure(''); }}>Cancel</button>
        </div>
        <span className={styles.help}>Runs once on this Mac before 15:30 IST. Keep it awake, signed in and online at the chosen time.</span>
      </form>}
      {failure && <p role="alert">{failure}</p>}
    </section>
  );
}
