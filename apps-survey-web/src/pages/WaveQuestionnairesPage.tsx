import { useCallback, useEffect, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { ApiError, apiFetch } from '../api/client';
import type { WaveAccessResponse } from '../types';
import { forgetWaveCode, readWaveCode, rememberWaveCode } from '../waveCode';
import { SurveyLayout } from '../components/SurveyLayout';
import { LoadingStatus } from '../components/Spinner';

export function WaveQuestionnairesPage() {
  const location = useLocation();
  const navigate = useNavigate();
  const code = readWaveCode();
  const [data, setData] = useState<WaveAccessResponse | null>(
    (location.state as WaveAccessResponse | null) ?? null,
  );
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(Boolean(code) && !data);

  const load = useCallback(async () => {
    const current = readWaveCode();
    if (!current) {
      navigate('/code', { replace: true });
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const response = await apiFetch<WaveAccessResponse>('/survey/access', {
        method: 'POST',
        body: JSON.stringify({ code: current }),
      });
      rememberWaveCode(response.access_code);
      setData(response);
    } catch (err) {
      if (err instanceof ApiError && err.status === 404) {
        forgetWaveCode();
        setError('Code unbekannt oder ungültig.');
      } else {
        setError(err instanceof Error ? err.message : 'Laden fehlgeschlagen');
      }
      setData(null);
    } finally {
      setLoading(false);
    }
  }, [navigate]);

  useEffect(() => {
    if (!code) {
      navigate('/code', { replace: true });
      return;
    }
    void load();
  }, [code, load, navigate]);

  if (!code) {
    return null;
  }

  if (loading && !data) {
    return (
      <SurveyLayout>
        <div className="survey-screen">
          <LoadingStatus>Wird geladen…</LoadingStatus>
        </div>
      </SurveyLayout>
    );
  }

  if (error && !data) {
    return (
      <SurveyLayout>
        <div className="survey-screen">
          <p className="error-text">{error}</p>
          <Link className="btn btn-secondary" to="/code">
            Anderen Code eingeben
          </Link>
        </div>
      </SurveyLayout>
    );
  }

  if (!data) {
    return null;
  }

  if (!data.window_open) {
    const notYet = data.window_state === 'not_yet';
    return (
      <SurveyLayout>
        <div className="survey-screen">
          <h1>{data.label || `Messzeitpunkt ${data.wave_number}`}</h1>
          <p className="muted">
            {data.release_message ||
              (notYet
                ? `Noch nicht freigegeben. Freigabe ab ${new Date(data.valid_from).toLocaleDateString('de-CH')}.`
                : `Ausfüllfenster abgelaufen (bis ${new Date(data.valid_until).toLocaleDateString('de-CH')}).`)}
          </p>
          <Link className="btn btn-secondary" to="/">
            Zur Übersicht
          </Link>
        </div>
      </SurveyLayout>
    );
  }

  return (
    <SurveyLayout>
    <div className="survey-screen">
      <p>
        <Link to="/">← Zur Übersicht</Link>
      </p>
      <h1>{data.label || `Messzeitpunkt ${data.wave_number}`}</h1>
      <p className="muted">
        {data.all_done
          ? 'Alle Fragebögen dieses Messzeitpunkts sind ausgefüllt.'
          : 'Tippen Sie einen Fragebogen an, um ihn auszufüllen. Erledigte Bögen sind ausgegraut.'}
      </p>
      <ul className="questionnaire-list">
        {data.questionnaires.map((q) => (
          <li key={q.session_uuid}>
            {q.fillable ? (
              <Link
                className="questionnaire-link"
                to={`/s/${q.session_uuid}?from=${encodeURIComponent(data.access_code)}`}
              >
                {q.title}
              </Link>
            ) : (
              <span className="questionnaire-done">
                {q.title}
                <span className="muted"> · erledigt</span>
              </span>
            )}
          </li>
        ))}
      </ul>
      <button type="button" className="btn btn-secondary" onClick={() => void load()}>
        Aktualisieren
      </button>
    </div>
    </SurveyLayout>
  );
}
