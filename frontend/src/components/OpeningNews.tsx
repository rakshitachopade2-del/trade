import { useId, useState, type ReactNode } from 'react';
import { safeSourceUrl, time } from '../format';
import { readOpeningNews, type OpeningNewsNote } from '../openingNews';
import type { OpeningRow } from '../strategyData';
import s from './OpeningNews.module.css';

const timing = {
  before_move: 'Public by the start',
  during_move: 'Published during the move',
  after_move: 'Published at or after the end',
  unknown: 'Publication time unknown',
};
const coverage = {
  complete: 'Feeds checked',
  partial: 'Partial coverage',
  unavailable: 'Coverage unavailable',
};
const clock = new Intl.DateTimeFormat('en-IN', {
  timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short',
  hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23',
});
const stamp = (value: string) => clock.format(new Date(value)) + ' IST';

function Checks({ note, update = false }: { note: OpeningNewsNote; update?: boolean }) {
  if (!note.checks.length) return <small>{update && 'Later review · '}No source checks recorded.</small>;
  return <details className={s.checks}>
    <summary>{update ? 'Later source checks' : 'Source checks'} ({note.checks.length})</summary>
    {update && <small>Reviewed {stamp(note.as_of)} · {coverage[note.coverage]}</small>}
    <ul>{note.checks.map((check, i) => <li key={i}>{check.source_label} · {check.status}
      <small>{check.checked_at ? stamp(check.checked_at) : 'Check time unknown'}</small>
    </li>)}</ul>
  </details>;
}

function Evidence({ note, later = false, updatedChecks }: {
  note: OpeningNewsNote; later?: boolean; updatedChecks?: OpeningNewsNote | null;
}) {
  const { lead } = note;
  const url = safeSourceUrl(lead?.url ?? null);
  return <section className={s.note}>
    <div>
      <strong>{later ? 'Later review' : 'At scan'} · {stamp(note.as_of)}</strong>
      <span>{note.label} · {coverage[note.coverage]}</span>
      <p>{note.reason}</p>
      {note.impact !== 'Unknown' && <p>Potential business impact · {note.impact}</p>}
      {later && note.attention && <p className={s.attention}>{note.attention}</p>}
    </div>
    <div>
      {lead && <div className={s.lead}>
        {url ? <a href={url} rel="noreferrer" target="_blank">{lead.title}</a> : <strong>{lead.title}</strong>}
        {lead.summary && lead.summary !== lead.title && <span>{lead.summary}</span>}
        <small>{lead.source_label} · {timing[lead.timing]}</small>
        {lead.published_at && <small>Published {stamp(lead.published_at)}</small>}
        <small>First seen {stamp(lead.first_seen_at)}</small>
      </div>}
      <Checks note={note} />
      {updatedChecks && <Checks note={updatedChecks} update />}
    </div>
  </section>;
}

function sameFinding(a: OpeningNewsNote, b: OpeningNewsNote) {
  return a.kind === b.kind && a.label === b.label && a.impact === b.impact && a.reason === b.reason
    && a.attention === b.attention && JSON.stringify(a.lead) === JSON.stringify(b.lead);
}

function updateLabel(note: OpeningNewsNote) {
  const latest = Math.max(...note.checks.map(check => check.checked_at ? Date.parse(check.checked_at) : -Infinity));
  return Number.isFinite(latest) ? 'Checks updated ' + time(new Date(latest).toISOString()) : 'Review ' + time(note.as_of);
}

export function OpeningNews({ row, windowEnd, capturedAt, evidenceAt, reviewAt, children }: {
  row: OpeningRow; windowEnd: string; capturedAt: string; evidenceAt?: string | null; reviewAt?: string | null;
  children?: (trigger: ReactNode, panel: ReactNode) => ReactNode;
}) {
  const id = useId();
  const [expanded, setExpanded] = useState(false);
  const news = readOpeningNews(row, windowEnd, capturedAt, evidenceAt, reviewAt);
  if (!news) {
    const unavailable = <small className={s.missing}>News review unavailable</small>;
    return children ? children(unavailable, null) : unavailable;
  }
  const { original, later } = news;
  const unchanged = later && sameFinding(original, later);
  const trigger = <button type="button" className={s.trigger} aria-label={'News for ' + row.symbol + ' · ' + original.label}
    aria-expanded={expanded} aria-controls={expanded ? id : undefined} onClick={() => setExpanded(!expanded)}>
    <strong>{original.label}</strong>
    <small>At scan {time(original.as_of)} IST · {coverage[original.coverage]}</small>
    {original.attention && <small className={s.attention}>{original.attention}</small>}
    {later && <small className={s.update}>{unchanged ? updateLabel(later) + ' · Same finding' : 'Later review · ' + later.label}</small>}
  </button>;
  const panel = expanded && <div id={id} className={s.body} role="region" aria-label={'News details for ' + row.symbol}>
    <small>Move from {stamp(news.move_start)} to {stamp(news.move_end)}</small>
    <div className={s.notes}>
      <Evidence note={original} updatedChecks={unchanged ? later : null} />
      {later && !unchanged && <Evidence note={later} later />}
    </div>
    <small>{news.rule_version} · {news.classifier_version}</small>
  </div>;
  return children ? children(trigger, panel) : <>{trigger}{panel}</>;
}
