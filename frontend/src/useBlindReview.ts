import { useEffect, useRef, useState } from 'react';
import { createTrial, elapsed, finishRound, restoreTrial, type Round, type Trial } from './reviewTrial';

const key = 'trade:blind-chart-review-v1';
const temporary = 'Progress is available in this tab only. Browser storage is unavailable.';

function read(rounds: Round[]) {
  try {
    const raw = localStorage.getItem(key);
    if (raw === null) return { raw, trial: null, warning: '' };
    const trial = restoreTrial(raw, rounds);
    if (trial?.attempt === 1) return { raw, trial, warning: '' };
    return { raw, trial: null, warning: 'The saved review could not be verified. It will stay untouched. This attempt is temporary.' };
  } catch {
    return { raw: null, trial: null, warning: temporary };
  }
}

/** Only the first attempt is durable. Later practice cannot replace the original decisions. */
export function useBlindReview(rounds: Round[]) {
  const [initial] = useState(() => read(rounds));
  const [warning, setWarning] = useState(initial.warning);
  const [trial, setTrial] = useState(initial.trial);
  const [running, setRunning] = useState(false);
  const saved = useRef(initial.raw);
  const current = useRef(initial.trial);
  const clock = useRef<number | null>(null);
  const writeBlocked = useRef(!!initial.warning);

  function persist(next: Trial) {
    if (next.attempt !== 1 || writeBlocked.current) return;
    try {
      if (localStorage.getItem(key) !== saved.current) {
        writeBlocked.current = true;
        setWarning('The saved review changed in another tab. This tab will keep its own progress in memory.');
        return;
      }
      const raw = JSON.stringify(next);
      localStorage.setItem(key, raw);
      saved.current = raw;
    } catch {
      writeBlocked.current = true;
      setWarning(temporary);
    }
  }
  function update(change: (t: Trial) => Trial) {
    const previous = current.current;
    if (!previous) return;
    const now = performance.now();
    const counted = clock.current === null ? previous : elapsed(previous, Math.round(now - clock.current));
    if (clock.current !== null) clock.current = now;
    const next = change(counted);
    current.current = next;
    setTrial(next);
    persist(next);
  }
  function start() {
    if (!current.current) {
      current.current = createTrial(crypto.getRandomValues(new Uint8Array(1))[0] % 2 ? 'desk' : 'distance');
    }
    if (current.current.completed.length === rounds.length || clock.current !== null) return;
    update(t => t);
    clock.current = performance.now();
    setRunning(true);
  }
  function stop(finish = false) {
    if (clock.current === null) return;
    update(finish ? finishRound : t => t);
    clock.current = null;
    setRunning(false);
  }

  // A hidden page or a tab switch pauses review. A fresh click is needed to resume.
  useEffect(() => {
    if (!running) return;
    const hidden = () => { if (document.hidden) stop(); };
    const pause = () => stop();
    document.addEventListener('visibilitychange', hidden);
    window.addEventListener('pagehide', pause);
    const interval = window.setInterval(() => update(t => t), 1000);
    return () => {
      document.removeEventListener('visibilitychange', hidden);
      window.removeEventListener('pagehide', pause);
      window.clearInterval(interval);
      if (clock.current !== null && current.current) {
        persist(elapsed(current.current, Math.round(performance.now() - clock.current)));
        clock.current = null;
      }
    };
  }, [running]);

  function practice() {
    update(t => createTrial(t.first === 'desk' ? 'distance' : 'desk', t.attempt + 1));
  }
  return { trial, warning, running, start, stop, update, practice };
}
