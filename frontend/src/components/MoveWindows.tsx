import { useEffect, useState, type ReactNode } from 'react';
import { captureLink, pinnedCapture, pinnedReview } from '../captureLink';
import { dateLabel, number, safeSourceUrl, signed, time } from '../format';
import { reviewLink } from '../stockReviewData';
import type { LiveMoves, OpeningMoves, OpeningPeriod, OpeningWindow } from '../strategyData';
import { OpeningNews } from './OpeningNews';
import styles from './StrategyResearch.module.css';
import c from './MoveWindows.module.css';

type Period = OpeningPeriod | 'rolling';
type Panel = 'relative' | 'moves';
const periods: Record<Period, string> = {
  gap: 'Opening gap',
  since_open: 'Since open',
  first_15: 'First 15 min',
  rolling: 'Last 30 min',
};
const quoteClock = new Intl.DateTimeFormat('en-IN', {
  timeZone: 'Asia/Kolkata', hourCycle: 'h23', hour: '2-digit', minute: '2-digit', second: '2-digit',
});
const tone = (n: number | null) => n ? n > 0 ? c.up : c.down : undefined;

function QuoteAge({ at }: { at: string }) {
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1_000);
    return () => clearInterval(timer);
  }, []);
  const seconds = Math.max(0, Math.floor((now - Date.parse(at)) / 1_000));
  return <span className={seconds >= 60 ? c.stale : undefined}>
    {seconds >= 60 && 'Stale · '}Quote snapshot received {quoteClock.format(new Date(at))} IST · {seconds}s old
  </span>;
}

function periodLabel(key: Period, data: OpeningMoves, end: string | null, rolling: boolean) {
  if (key === 'rolling') return rolling && end ? 'Through ' + time(end) :
    end && time(end) >= '09:50' ? 'Incomplete' : 'From 09:50';
  const w = data.windows[key];
  if (w.status === 'unavailable') return 'Unavailable';
  if (key === 'gap') return data.preview ? 'Kite close to open' : 'Prior session to open';
  if (key === 'first_15') return w.status === 'waiting' ? 'From 09:30' : '09:15–09:30';
  return w.end ? '09:15–' + time(w.end) : 'From 09:20';
}

function openingLink(asOf: string, panel: Panel, key: OpeningPeriod, sector: boolean) {
  const url = new URL(captureLink(asOf, panel), window.location.href);
  url.searchParams.set('move_window', key);
  if (!sector) url.searchParams.set('move_rank', 'stock');
  return url.pathname + url.search + url.hash;
}

function ComparisonHelp({ data, w }: { data: OpeningMoves; w: OpeningWindow }) {
  const source = safeSourceUrl(w.sector_source);
  return <details className={styles.help}>
    <summary>How to read the gaps</summary>
    <p>The gap in percentage points (pp) is the stock’s move minus the average move
      of at least three other measured stocks in its broad sector. Each peer counts equally.
      A dash means the comparison is unavailable.</p>
    <p>Both lists show up to five stocks, largest moves first in either direction.
      Small differences can appear. A gap alone cannot tell us whether the price will reverse.</p>
    <p>{data.source} · {data.rule_version}
      {source && <> · <a href={source} rel="noreferrer" target="_blank">Sector classifications</a></>}
      {w.sector_as_of && ' · Observed ' + time(w.sector_as_of, true) + ' IST'}</p>
  </details>;
}

function OpeningList({ data, period, panel, sessionOnly }: {
  data: OpeningMoves; period: OpeningPeriod; panel: Panel; sessionOnly?: boolean;
}) {
  const w = data.windows[period];
  const [preferSector, setPreferSector] = useState(() =>
    !pinnedCapture() || new URLSearchParams(window.location.search).get('move_rank') !== 'stock');
  if (w.status !== 'available' || !w.as_of) return <p role="status">{w.message}</p>;
  const sector = w.compared > 0 && preferSector;
  const rows = sector ? w.sector_top : w.stock_top;
  const at = w.as_of;
  const reviewAt = pinnedReview();
  const title = sector ? 'Largest gaps versus sector' : 'Largest stock moves';
  const basis = period === 'gap'
    ? data.preview ? 'Previous close from Kite to opening price' : 'Previous session’s last five-minute close to opening price'
    : period === 'first_15' ? 'First 15 minutes · fixed at the first available scan'
    : data.preview ? 'Open to latest quote' : 'Open to latest completed candle';
  return <>
    <div className={styles.scanLine}>
      <strong>{basis}</strong>
      {data.preview ? <QuoteAge at={at} />
        : <span>Captured {time(at, true)} IST</span>}
      {!sessionOnly && !data.preview && !pinnedCapture() && <a href={openingLink(at, panel, period, sector)}>Link to this scan</a>}
    </div>
    {period === 'gap' && <p>While quotes are provisional, the gap uses Kite’s previous close.
      The completed scan uses the last completed candle from continuous trading. These prices can differ.</p>}
    <div className={styles.compare}>
      <div role="group" aria-label="Rank opening moves by" className={styles.switcher}>
        <button aria-pressed={sector} disabled={!w.compared} onClick={() => setPreferSector(true)}>Sector gap</button>
        <button aria-pressed={!sector} onClick={() => setPreferSector(false)}>Stock move</button>
      </div>
      <span>{w.compared} of {w.total} stocks compared with peers
        {w.compared > 0 && <> · <strong>{w.over_1pp}</strong> at least 1 pp above or below peers</>}</span>
      <ComparisonHelp data={data} w={w} />
    </div>
    {w.message && <p>{w.message}</p>}
    <section className={styles.outliers} aria-label={title}>
      <h3>{title}</h3>
      <table className={styles.table + ' ' + styles.movers + ' ' + c.opening}>
        <thead><tr>
          <th scope="col">Stock</th>
          <th scope="col" className={!sector ? c.selected : undefined}>Stock move</th>
          <th scope="col">Peer average</th>
          <th scope="col" className={sector ? c.selected : undefined}>Gap vs sector</th>
          {!data.preview && <th scope="col" className={styles.newsColumn}>News &amp; filings</th>}
        </tr></thead>
        <tbody>
          {rows.map((row, i) => {
            const href = '/desk?capture_at=' + encodeURIComponent(at) + reviewLink(row.symbol);
            const cells = <>
              <th scope="row">
                <span className={styles.position} aria-label={'Rank ' + (i + 1)}>{i + 1}</span>
                <strong>{data.preview || sessionOnly ? row.symbol : <a href={href}>{row.symbol}</a>}</strong>
                <small>{row.sector ?? 'Sector unavailable'}
                  {row.sector && ' · ' + (row.sector_peer_count >= 3 ? row.sector_peer_count + ' peers' : 'Too few peers')}</small>
                <small>₹{number(row.start_price)} → ₹{number(row.end_price)}
                  {period === 'gap' && row.start && ' · Prior bar ' + time(row.start, true) + ' IST'}
                  {data.preview && period === 'since_open' && row.last_trade_at &&
                    ' · Last trade ' + quoteClock.format(new Date(row.last_trade_at)) + ' IST'}</small>
              </th>
              <td data-heading="Stock move" className={tone(row.stock_return_pct)}>{signed(row.stock_return_pct)}</td>
              <td data-heading="Peer average">{row.sector_return_pct == null ? '—' : signed(row.sector_return_pct)}</td>
              <td data-heading="Gap vs sector" className={tone(row.sector_excess_pp)}>
                {row.sector_excess_pp == null ? '—' : signed(row.sector_excess_pp, ' pp')}
              </td>
            </>;
            if (data.preview) return <tr key={row.symbol} className={styles.mover}>{cells}</tr>;
            return <OpeningNews key={period + row.symbol} row={row} windowEnd={w.end ?? ''}
              capturedAt={at} evidenceAt={w.evidence_at} reviewAt={reviewAt}>
              {(trigger, details) => <>
                <tr className={styles.mover}>
                  {cells}
                  <td className={styles.newsColumn}>
                    {trigger}
                    {!sessionOnly && <a href={href} aria-label={'Chart and news for ' + row.symbol}>Chart &amp; news ↗</a>}
                  </td>
                </tr>
                {details && <tr><td colSpan={5}>{details}</td></tr>}
              </>}
            </OpeningNews>;
          })}
        </tbody>
      </table>
    </section>
  </>;
}

export default function MoveWindows({ scan, panel, children }: {
  scan: LiveMoves; panel: Panel; children: ReactNode;
}) {
  const [choice, setChoice] = useState<Period | null>(() => {
    const key = new URLSearchParams(window.location.search).get('move_window');
    return pinnedCapture() && (key === 'gap' || key === 'since_open' || key === 'first_15') ? key : null;
  });
  const data = scan.opening;
  const rolling = scan.peer_universe_size > 0;
  const earlier = !scan.session_only && !pinnedCapture() && !data?.preview && scan.bar_end &&
    dateLabel(scan.bar_end) !== dateLabel(new Date().toISOString());
  const canUseRolling = rolling && !data?.preview;
  const defaults = canUseRolling ? 'rolling' : 'since_open';
  const active = (choice === 'rolling' && !canUseRolling) || (choice === 'first_15' && data?.preview)
    ? defaults : choice ?? defaults;

  return <>
    {earlier && <p role="status" className={c.notice}>Saved session · {dateLabel(scan.bar_end)} IST.
      Waiting for today’s first scan.</p>}
    {data && (data.preview || scan.as_of) ? <>
      {data.preview && <div role="status" className={c.notice}>
        <strong>Opening quotes · provisional</strong>
        <p>Waiting for the first five-minute scan. These quotes are excluded from paper tests.
          {!scan.session_only && ' Chart review opens with the first completed scan.'}</p>
      </div>}
      <div role="group" className={c.periods} aria-label="Move window (IST)">
        {(Object.keys(periods) as Period[]).map(key => {
          if (data.preview && (key === 'first_15' || key === 'rolling')) return null;
          const waiting = key === 'rolling' ? !rolling : data.windows[key].status === 'waiting';
          return <button key={key} aria-pressed={active === key} disabled={waiting}
            onClick={() => setChoice(key)}>
            {periods[key]} <small>{periodLabel(key, data, scan.bar_end, rolling)}</small>
          </button>;
        })}
      </div>
      {active === 'rolling' ? children : <OpeningList data={data} period={active} panel={panel} sessionOnly={scan.session_only} />}
    </> : rolling ? children : <p>{scan.message}</p>}
  </>;
}
