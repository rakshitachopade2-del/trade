import { useEffect, useRef, useState } from 'react';
import { number, time } from '../format';
import type { Candle, Setup } from '../historyData';
import styles from './HistoricalReplay.module.css';

export default function ArchiveChart({ setup, bars, future = [] }: { setup: Pick<Setup, 'direction' | 'symbol'> & { level: number | null }; bars: Candle[]; future?: Candle[] }) {
  const chartRef = useRef<SVGSVGElement>(null);
  const [chartWidth, setChartWidth] = useState(710);
  useEffect(() => {
    const svg = chartRef.current;
    if (!svg || typeof ResizeObserver === 'undefined') return;
    const resize = new ResizeObserver(([entry]) => {
      if (entry.contentRect.width > 0) setChartWidth(Math.round(entry.contentRect.width));
    });
    resize.observe(svg);
    return () => resize.disconnect();
  }, []);
  const right = chartWidth - 65;
  const all = [...bars, ...future];
  const values = all.flatMap((bar) => [bar.low, bar.high]);
  if (setup.level !== null) values.push(setup.level);
  const bottom = Math.min(...values);
  const top = Math.max(...values);
  const pad = Math.max((top - bottom) * 0.12, 0.05);
  const low = bottom - pad, high = top + pad;
  const start = Date.parse(all[0].bar_end) - 150_000;
  const end = Date.parse(all[all.length - 1].bar_end) + 150_000;
  const px = (ms: number) => 10 + (right - 10) * (ms - start) / (end - start);
  const py = (price: number) => 209 - 197 * (price - low) / (high - low);
  const step = px(start + 300_000) - px(start);
  const width = Math.max(1, Math.min(17, step * 0.58));
  const split = px(Date.parse(bars[bars.length - 1].bar_end)) + step / 2;
  const ticks = [...new Set([0, Math.floor((all.length - 1) / 2), all.length - 1])];
  return <figure className={styles.figure}>
    <div className={styles.chartLegend}><span><i className={styles.sessionKey}/>Five-minute candles</span>
      {setup.level !== null && <span><i className={styles.levelKey}/>Previous {setup.direction === 'support' ? 'low' : 'high'}</span>}
      {future.length > 0 && <span><i className={styles.futureKey}/>After cutoff</span>}</div>
    <svg ref={chartRef} className={styles.chart} viewBox={`0 0 ${chartWidth} 242`} role="img"
      aria-label={`${setup.symbol} five-minute candles, ${time(all[0].bar_end)} to ${time(all[all.length - 1].bar_end)} IST. ${setup.level !== null ? 'Previous '+(setup.direction === 'support' ? 'low' : 'high')+' ₹'+number(setup.level)+'.' : 'Prior level unavailable.'} ${future.length ? 'Later candles revealed.' : 'Only completed candles known at the cutoff.'}`}>
      {future.length > 0 && <><rect x={split} y={6} width={Math.max(0, right - split)} height={208} fill="#9caeed" opacity=".09"/>
        <line x1={split} x2={split} y1={6} y2={214} stroke="#afbee9" strokeDasharray="3 5"/></>}
      {[0, 0.25, 0.5, 0.75, 1].map((t) => <g key={t}>
        <line x1="6" x2={right} y1={12 + 197 * t} y2={12 + 197 * t} stroke="#263443" strokeDasharray="2 5"/>
        <text x={chartWidth - 3} y={16 + 197 * t} textAnchor="end">{number(high - t * (high - low))}</text></g>)}
      {setup.level !== null && <line x1="6" x2={right} y1={py(setup.level)} y2={py(setup.level)} stroke="#e6bd77" strokeWidth="1.6" strokeDasharray="6 4"/>}
      {all.map((bar) => {
        const x = px(Date.parse(bar.bar_end));
        const color = bar.close >= bar.open ? '#8bd7b4' : '#d99186';
        return <g key={bar.bar_end} fill={color} stroke={color}>
          <title>{time(bar.bar_end)} IST · Open {number(bar.open)} · High {number(bar.high)} · Low {number(bar.low)} · Close {number(bar.close)}</title>
          <line x1={x} x2={x} y1={py(bar.high)} y2={py(bar.low)} strokeWidth="1.45"/>
          <rect x={x - width / 2} y={py(Math.max(bar.close, bar.open))} width={width} height={Math.max(1.5, Math.abs(py(bar.close) - py(bar.open)))}/>
        </g>;
      })}
      {ticks.map((i) => <text key={i} x={px(Date.parse(all[i].bar_end))}
        y="233" textAnchor={i === 0 ? 'start' : i === all.length - 1 ? 'end' : 'middle'}>{time(all[i].bar_end)}</text>)}
    </svg>
  </figure>;
}
