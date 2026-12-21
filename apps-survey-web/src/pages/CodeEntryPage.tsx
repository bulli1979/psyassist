import { FormEvent, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ApiError, apiFetch } from '../api/client';
import type { WaveAccessResponse } from '../types';
import { rememberWaveCode } from '../waveCode';
import { SurveyLayout } from '../components/SurveyLayout';
import { Spinner } from '../components/Spinner';

export function CodeEntryPage() {
  const navigate = useNavigate();
  const [code, setCode] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault();
    const trimmed = code.trim();
    if (trimmed.length < 4) {
      setError('Bitte geben Sie den 10-Zeichen-Code ein.');
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const data = await apiFetch<WaveAccessResponse>('/survey/access', {
        method: 'POST',
        body: JSON.stringify({ code: trimmed }),
      });
      rememberWaveCode(data.access_code);
      navigate('/meine', { state: data });
    } catch (err) {
      if (err instanceof ApiError && err.status === 404) {
        setError('Code unbekannt. Bitte prüfen Sie die Eingabe.');
      } else {
        setError(err instanceof Error ? err.message : 'Zugang fehlgeschlagen');
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <SurveyLayout hero>
    <div className="survey-screen">
      <p>
        <Link to="/">← Zur Übersicht</Link>
      </p>
      <h1>Code eingeben</h1>
      <p className="muted">
        Geben Sie den Code für diesen Messzeitpunkt ein. Danach sehen Sie alle zugehörigen
        Fragebögen.
      </p>
      <form className="code-form" onSubmit={(e) => void onSubmit(e)}>
        <label className="code-label" htmlFor="access-code">
          Zugangscode
        </label>
        <input
          id="access-code"
          className="code-input"
          name="code"
          autoComplete="one-time-code"
          inputMode="text"
          spellCheck={false}
          maxLength={16}
          value={code}
          onChange={(e) => setCode(e.target.value.toUpperCase())}
          placeholder="z. B. AB3DK7MPQ2"
          aria-describedby={error ? 'code-error' : undefined}
        />
        {error && (
          <p id="code-error" className="error-text">
            {error}
          </p>
        )}
        <button
          type="submit"
          className="btn btn-primary"
          disabled={loading}
          aria-busy={loading || undefined}
        >
          {loading && <Spinner />}
          Weiter
        </button>
      </form>
    </div>
    </SurveyLayout>
  );
}
