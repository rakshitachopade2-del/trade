import { validNewsContext } from '../catalystData';
import type { Catalyst, CatalystItem } from '../catalystData';
import { number, safeSourceUrl, signed, time } from '../format';
import styles from './CatalystReview.module.css';

const itemLabels: Record<string, string> = {
  earnings_release: 'Quarterly results published',
  scheduled_results: 'Scheduled results meeting',
  specific_event: 'Specific company event',
  routine: 'Routine disclosure',
  general: 'General news',
  price_recap: 'Price recap',
  unconfirmed: 'Unconfirmed report',
  conflict: 'Conflicting evidence',
  unknown: 'Unclassified item',
};
const timingLabels: Record<string, string> = {
  before_move: 'Before the move',
  during_move: 'During the move',
  after_move: 'After the move',
  outside_lookback: 'Outside the review window',
  unknown: 'Publication time unknown',
};
const timeFormat = {
  timeZone: 'Asia/Kolkata',
  day: '2-digit',
  month: 'short',
  year: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
  hourCycle: 'h23',
} as const;
const localTime = new Intl.DateTimeFormat('en-IN', { ...timeFormat, second: '2-digit' });
const minuteTime = new Intl.DateTimeFormat('en-IN', timeFormat);
const stamp = (value: string) => localTime.format(new Date(value)) + ' IST';

const assessmentLabels = {
  large_move_general_only: 'Large move with only general news',
  large_move_partial_general: 'Large move with general news and incomplete history',
  general_only: 'General news only',
  specific_event: 'Specific event found',
  no_match: 'No matching catalyst found',
  insufficient_coverage: 'Insufficient coverage',
  uncertain: 'Uncertain or conflicting evidence',
};

function Evidence({ item }: { item: CatalystItem }) {
  const url = safeSourceUrl(item.url ?? null);
  const timingSource = safeSourceUrl(item.publication_time_source ?? null);
  let publication = 'Publication time unknown';
  if (item.published_at) {
    const time = item.publication_precision === 'minute (upper bound)'
      ? minuteTime.format(new Date(item.published_at)) + ' IST (to the minute)'
      : stamp(item.published_at);
    publication = 'Published ' + time;
  }
  return (
    <li>
      {url ? (
        <a href={url} target="_blank" rel="noreferrer">
          {item.title}
        </a>
      ) : (
        <strong>{item.title}</strong>
      )}
      {item.summary && item.summary !== item.title && <span>{item.summary}</span>}
      <span>
        {item.source_label} · {itemLabels[item.classification] ?? item.classification} ·{' '}
        {timingLabels[item.timing] ?? item.timing}
      </span>
      <span>
        {publication} · First
        seen {stamp(item.first_seen_at)}
      </span>
      {timingSource && <a href={timingSource} target="_blank" rel="noreferrer">Filing time source</a>}
    </li>
  );
}

function AssessmentDetails({
  assessment,
  later = false,
}: {
  assessment: Pick<Catalyst, 'evidence' | 'coverage' | 'reason' | 'coverage_status'>;
  later?: boolean;
}) {
  return (
    <>
      <p>{assessment.reason}</p>
      {assessment.evidence.length > 0 && (
        <ul className={styles.items}>
          {assessment.evidence.map((item, index) => (
            <Evidence key={index} item={item} />
          ))}
        </ul>
      )}
      {!assessment.evidence.length && (
        <p>
          {later
            ? 'No newly available matching items in this review.'
            : 'No matching items were available at this scan.'}
        </p>
      )}
      <details className={styles.sources}>
        <summary>Source coverage · {assessment.coverage_status}</summary>
        {assessment.coverage.length ? (
          <ul className={styles.items}>
            {assessment.coverage.map((source, index) => (
              <li key={index}>
                <strong>{source.source_label}</strong> · {source.status}
                <span>
                  {source.checked_at ? 'Checked ' + stamp(source.checked_at) : 'Check time unknown'}
                </span>
                {source.detail && <span>{source.detail}</span>}
              </li>
            ))}
          </ul>
        ) : (
          <p>No source checks recorded for this assessment.</p>
        )}
      </details>
    </>
  );
}

export function NewsSummary({ catalyst }: { catalyst?: Catalyst | null }) {
  if (!catalyst) return <>News check unavailable</>;
  const latest = catalyst.later_review ?? catalyst;
  const context = validNewsContext(latest.news_context, catalyst.later_review?.as_of ?? catalyst.observed_at)
    ? latest.news_context : null;
  const coverage = { complete: 'Feeds checked', partial: 'Partial coverage', unavailable: 'Coverage unavailable' };
  return <>{context?.label ?? assessmentLabels[latest.status]}
    <small>{coverage[latest.coverage_status]}{context?.impact && context.impact !== 'Unknown' && ' · ' + context.impact}</small>
  </>;
}

export function CatalystReview({ catalyst, stockReturnPct }: {
  catalyst?: Catalyst | null;
  stockReturnPct?: number | null;
}) {
  if (!catalyst) {
    return <div className={styles.review}><strong>News check unavailable</strong><p>This move has no saved news assessment.</p></div>;
  }
  const later = catalyst.later_review;
  const latest = later ?? catalyst;
  const context = validNewsContext(latest.news_context, later?.as_of ?? catalyst.observed_at) ? latest.news_context : null;
  const lead = context?.lead;
  const url = safeSourceUrl(lead?.url ?? null);
  const move = stockReturnPct === undefined ? catalyst.stock_return_pct : stockReturnPct;
  const roseWithoutNews = context?.kind === 'no_match' && latest.coverage_status !== 'unavailable'
    && typeof move === 'number' && Number.isFinite(move) && move > 0;
  const discoveredLater = lead && Date.parse(lead.first_seen_at) > Date.parse(catalyst.observed_at);
  const issuerTitle = lead && (lead.title.toUpperCase() === catalyst.symbol || /\b(ltd\.?|limited)$/i.test(lead.title.trim()));
  const coverage = {
    complete: 'Configured feeds checked',
    partial: 'Partial source coverage',
    unavailable: 'Source coverage unavailable',
  }[latest.coverage_status];
  return (
    <div className={styles.review}>
      <div role="group" aria-label={`News for ${catalyst.symbol}`} className={roseWithoutNews ? styles.watch : styles.annotation}>
        <strong className={styles.annotationTitle}>
          {roseWithoutNews && <span>Price rose {move < 0.005 ? 'less than 0.01%' : number(move) + '%'} · </span>}
          {context?.label ?? assessmentLabels[latest.status]}
        </strong>
        {context && <p className={styles.impact}>Potential business impact · {context.impact}</p>}
        <p>{context?.explanation ?? latest.reason}</p>
        {lead && <p className={styles.lead}>
          {url ? <a href={url} target="_blank" rel="noreferrer">{lead.title}</a> : <strong>{lead.title}</strong>}
          {issuerTitle && lead.summary && lead.summary !== lead.title && <span>{lead.summary}</span>}
          <small>{lead.source_label} · {timingLabels[lead.timing] ?? lead.timing}
            {discoveredLater && ' · Found after this scan'}
          </small>
        </p>}
        <p className={styles.coverage}>
          {coverage} · {later ? 'Later review' : 'At scan'} {time(later?.as_of ?? catalyst.observed_at, true)} IST
        </p>
      </div>
      <details>
        <summary>Sources and timing</summary>
        <p><strong>At scan · {assessmentLabels[catalyst.review_flag ?? catalyst.status]}</strong></p>
        <p>
          Move window {stamp(catalyst.move_start)} – {stamp(catalyst.move_end)}. Price observation received{' '}
          {stamp(catalyst.observed_at)}.
        </p>
        <p>
          Move relative to Nifty {signed(catalyst.excess_pp, ' pp')} · review threshold{' '}
          {catalyst.threshold_pp} pp in either direction.
        </p>
        <AssessmentDetails assessment={catalyst} />
        <p className={styles.version}>Rule {catalyst.rule_version}</p>
        {later && (
          <div className={styles.later}>
            <p><strong>Later review · {assessmentLabels[later.review_flag ?? later.status]}</strong></p>
            <p>Reviewed {stamp(later.as_of)}. Items below became available after the original scan.</p>
            <AssessmentDetails assessment={later} later />
          </div>
        )}
      </details>
    </div>
  );
}
