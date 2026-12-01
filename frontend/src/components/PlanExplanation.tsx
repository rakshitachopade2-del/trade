import { useState } from 'react';
import { trackActivity } from '../activity';
import styles from './PlanExplanation.module.css';

export default function PlanExplanation() {
  const [answer, setAnswer] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  async function explain() {
    setBusy(true);
    setError('');
    try {
      const explanation = await trackActivity('ChatGPT rule explanation', async () => {
        const response = await fetch('/api/workspace/explain-rule', { method: 'POST', headers: { Accept: 'application/json' } });
        const data = await response.json();
        if (!response.ok || typeof data.explanation !== 'string') {
          throw new Error(typeof data.detail === 'string' ? data.detail : 'The explanation is unavailable.');
        }
        return data.explanation;
      });
      setAnswer(explanation);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'The local server is unavailable.');
    } finally {
      setBusy(false);
    }
  }
  return <details className={styles.panel}><summary>Explain the ranking with ChatGPT</summary>
    <p>This uses your local Codex sign-in and ChatGPT plan allowance. The prompt contains the ranking rules only. Scans run locally.</p>
    {!answer && <button type="button" disabled={busy} onClick={explain}>{busy ? 'Asking ChatGPT…' : 'Ask ChatGPT about the rules'}</button>}
    {answer && <p className={styles.answer}>{answer}</p>}
    {error && <p role="alert">{error}</p>}
  </details>;
}
