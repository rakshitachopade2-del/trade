import { useEffect, useState } from 'react';
import { settingsChanged } from '../analysis';
import styles from './EngineSwitch.module.css';

interface Engine { id: string; label: string; models: { id: string; label: string }[] }
interface Settings { ai_enabled: boolean; engine: string; model: string | null; engines: Engine[] }

const OFF = 'off';
const valueOf = (s: Settings) => s.ai_enabled ? `${s.engine}|${s.model ?? ''}` : OFF;

function readSettings(payload: unknown): Settings {
  const s = payload as Settings;
  if (!s || typeof s.ai_enabled !== 'boolean' || typeof s.engine !== 'string' || !Array.isArray(s.engines))
    throw new Error((payload as { detail?: string })?.detail || 'AI settings could not be read.');
  return s;
}

async function request(init?: RequestInit) {
  const res = await fetch('/api/ideas/settings', { headers: { Accept: 'application/json', 'Content-Type': 'application/json' }, ...init });
  const payload = await res.json().catch(() => null);
  if (!res.ok) throw new Error(typeof payload?.detail === 'string' ? payload.detail : 'AI settings could not be saved.');
  return readSettings(payload);
}

/** Chooses the AI engine and model for trade ideas, or switches AI analysis off. */
export default function EngineSwitch() {
  const [settings, setSettings] = useState<Settings | null>(null);
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    let active = true;
    const sync = () => request().then(s => active && setSettings(s)).catch((e: unknown) => active && setError(e instanceof Error ? e.message : 'AI settings could not be read.'));
    const onChange = (event: Event) => {
      if (!(event instanceof CustomEvent && event.detail === 'selector')) void sync();
    };
    void sync();
    window.addEventListener(settingsChanged, onChange);
    return () => { active = false; window.removeEventListener(settingsChanged, onChange); };
  }, []);

  async function choose(value: string) {
    const [engine, model] = value.split('|');
    setSaving(true);
    setError('');
    try {
      const body = value === OFF ? { ai_enabled: false } : { ai_enabled: true, engine, model: model || null };
      setSettings(await request({ method: 'POST', body: JSON.stringify(body) }));
      window.dispatchEvent(new CustomEvent(settingsChanged, { detail: 'selector' }));
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'AI settings could not be saved.');
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className={styles.switch}>
      <label htmlFor="ai-engine" className={styles.label}>AI model</label>
      <select id="ai-engine" value={settings ? valueOf(settings) : ''} disabled={!settings || saving}
              onChange={event => void choose(event.target.value)} aria-describedby={error ? 'ai-engine-error' : undefined}
              title="AI used for trade ideas. Every trade stays manual.">
        {!settings && <option value="">{error ? 'Settings unavailable' : 'Loading settings…'}</option>}
        <option value={OFF}>Off</option>
        {settings?.engines.map(engine => (
          <optgroup key={engine.id} label={engine.label}>
            <option value={`${engine.id}|`}>{engine.label} · default model</option>
            {engine.models.map(model => <option key={model.id} value={`${engine.id}|${model.id}`}>{engine.label} · {model.label}</option>)}
          </optgroup>
        ))}
      </select>
      {error && <span id="ai-engine-error" role="alert" className={styles.error} title={error} aria-label={error}>!</span>}
    </div>
  );
}
