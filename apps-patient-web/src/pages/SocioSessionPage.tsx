import { FormEvent, useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  fetchSocioSession,
  saveSocioSheets,
  type SocioQuestion,
  type SocioSession,
  type SocioSheet,
} from '../api/admin';
import { useAuth } from '../auth/AuthContext';
import { LoadingStatus, Spinner } from '../components/Spinner';

const WAHL_FIELD: Record<string, keyof SocioSheet> = {
  einfluss: 'wahl_einfluss',
  wirklichkeit: 'wahl_wirklichkeit',
  gestoert: 'wahl_gestoert',
  zusammen: 'wahl_zusammen',
  kontakt: 'wahl_kontakt',
};

function messageFromError(err: unknown): string {
  if (!(err instanceof Error)) {
    return 'Speichern fehlgeschlagen';
  }
  try {
    const parsed = JSON.parse(err.message) as { detail?: unknown };
    if (typeof parsed.detail === 'string') {
      return parsed.detail;
    }
  } catch {
    return err.message;
  }
  return err.message;
}

function roleLabel(row: SocioSheet): string {
  return [row.alpha ? 'Alpha' : '', row.beta ? 'Beta' : '', row.omega ? 'Omega' : '']
    .filter(Boolean)
    .join(', ');
}

function personLabel(row: SocioSheet): string {
  const kind = row.kind === 'therapist' ? 'Therapeut' : row.patient_number;
  return kind ? `${row.name} (${kind})` : row.name;
}

function scaleValue(row: SocioSheet, questionId: string): string {
  const value = row[questionId as keyof SocioSheet];
  if (value == null || value === '' || value === 0) {
    return '';
  }
  return String(value);
}

export function SocioSessionPage() {
  const { sessionId } = useParams<{ sessionId: string }>();
  const { getAccessToken } = useAuth();
  const [session, setSession] = useState<SocioSession | null>(null);
  const [values, setValues] = useState<Record<string, Record<string, string>>>({});
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [dirty, setDirty] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const applySession = (data: SocioSession) => {
    setSession(data);
    setValues(
      Object.fromEntries(
        data.rows.map((row) => [
          row.person_id,
          Object.fromEntries(
            data.questions.map((question) => {
              if (question.kind === 'votes') {
                const chosen = row[WAHL_FIELD[question.id]];
                return [question.id, typeof chosen === 'string' ? chosen : ''];
              }
              return [question.id, scaleValue(row, question.id)];
            }),
          ),
        ]),
      ),
    );
  };

  const load = useCallback(async () => {
    if (!sessionId) {
      return;
    }
    setLoading(true);
    setError(null);
    try {
      applySession(await fetchSocioSession(sessionId, getAccessToken));
    } catch (err) {
      setError(messageFromError(err));
    } finally {
      setLoading(false);
    }
  }, [getAccessToken, sessionId]);

  useEffect(() => {
    void load();
  }, [load]);

  const onSave = async (event: FormEvent) => {
    event.preventDefault();
    if (!session) {
      return;
    }
    const payload = [];
    for (const row of session.rows) {
      const cells = values[row.person_id] ?? {};
      const frage1 = Number(cells.frage_1);
      const frage2 = Number(cells.frage_2);
      if (
        !Number.isInteger(frage1) ||
        frage1 < 1 ||
        frage1 > 5 ||
        !Number.isInteger(frage2) ||
        frage2 < 1 ||
        frage2 > 5
      ) {
        setError('Frage 1 und Frage 2 dürfen nur Zahlen von 1 bis 5 enthalten.');
        setSaved(false);
        return;
      }
      const entry: Record<string, number | string | null> = {
        person_id: row.person_id,
        frage_1: frage1,
        frage_2: frage2,
      };
      for (const question of session.questions) {
        if (question.kind !== 'votes') {
          continue;
        }
        const chosen = cells[question.id] ?? '';
        if (
          chosen &&
          !session.rows.some(
            (other) => other.person_id === chosen && other.person_id !== row.person_id,
          )
        ) {
          setError(
            'Die Auswahl muss ein anderes Gruppenmitglied oder ein zugeordneter Therapeut sein.',
          );
          setSaved(false);
          return;
        }
        entry[WAHL_FIELD[question.id]] = chosen || null;
      }
      payload.push(
        entry as {
          person_id: string;
          frage_1: number;
          frage_2: number;
          wahl_einfluss: string | null;
          wahl_wirklichkeit: string | null;
          wahl_gestoert: string | null;
          wahl_zusammen: string | null;
          wahl_kontakt: string | null;
        },
      );
    }
    setSaving(true);
    setError(null);
    setSaved(false);
    try {
      applySession(await saveSocioSheets(session.id, payload, getAccessToken));
      setSaved(true);
      setDirty(false);
    } catch (err) {
      setError(messageFromError(err));
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return <LoadingStatus>Soziogramm wird geladen…</LoadingStatus>;
  }
  if (!session) {
    return <p className="error-text">{error || 'Soziogramm nicht gefunden'}</p>;
  }

  const questions: SocioQuestion[] = session.questions;
  const scales = questions.filter((question) => question.kind === 'scale');
  const votes = questions.filter((question) => question.kind === 'votes');

  return (
    <div className="admin-page">
      <div className="page-header">
        <div>
          <h1>Soziogramm</h1>
          <p className="muted">
            {session.group_name} · {session.session_date}
            {session.group_hour_label ? ` · ${session.group_hour_label}` : ''} ·{' '}
            {session.therapy_name}
          </p>
        </div>
        <Link className="btn btn-secondary" to={`/admin/gruppen/${session.group_id}`}>
          Zurück zur Gruppe
        </Link>
      </div>
      <form className="socio-form" onSubmit={(event) => void onSave(event)}>
        <p className="muted">
          Jede Karte ist der Bogen einer Person. Frage 1 und 2 von 1 bis 5. Bei den übrigen Fragen
          wird ein anderes Gruppenmitglied gewählt. Die meisten Nennungen werden Alpha, Beta und
          Omega.
        </p>
        {session.rows.length === 0 ? (
          <p className="muted">
            Keine aktiven Gruppenmitglieder und keine zugeordneten Therapeuten.
          </p>
        ) : (
          session.rows.map((row) => (
            <section key={row.person_id} className="card socio-sheet">
              <header className="socio-sheet-head">
                <h2>{personLabel(row)}</h2>
                {!dirty && roleLabel(row) ? (
                  <span className="socio-role">{roleLabel(row)}</span>
                ) : null}
              </header>
              <div className="socio-scales">
                {scales.map((question) => (
                  <label key={question.id} className="field">
                    <span>{question.text}</span>
                    {question.hint ? (
                      <span className="muted socio-hint">{question.hint}</span>
                    ) : null}
                    <select
                      aria-label={`${question.text} ${row.name}`}
                      value={values[row.person_id]?.[question.id] ?? ''}
                      onChange={(event) => {
                        setDirty(true);
                        setSaved(false);
                        setValues((prev) => ({
                          ...prev,
                          [row.person_id]: {
                            ...prev[row.person_id],
                            [question.id]: event.target.value,
                          },
                        }));
                      }}
                    >
                      <option value="">Bitte wählen</option>
                      {[1, 2, 3, 4, 5].map((score) => (
                        <option key={score} value={String(score)}>
                          {score}
                        </option>
                      ))}
                    </select>
                  </label>
                ))}
              </div>
              {votes.map((question) => (
                <label key={question.id} className="field">
                  <span>{question.text}</span>
                  <select
                    aria-label={`${question.text} ${row.name}`}
                    value={values[row.person_id]?.[question.id] ?? ''}
                    onChange={(event) => {
                      setDirty(true);
                      setSaved(false);
                      setValues((prev) => ({
                        ...prev,
                        [row.person_id]: {
                          ...prev[row.person_id],
                          [question.id]: event.target.value,
                        },
                      }));
                    }}
                  >
                    <option value="">niemand</option>
                    {session.rows
                      .filter((other) => other.person_id !== row.person_id)
                      .map((other) => (
                        <option key={other.person_id} value={other.person_id}>
                          {personLabel(other)}
                        </option>
                      ))}
                  </select>
                </label>
              ))}
            </section>
          ))
        )}
        {error && <p className="error-text">{error}</p>}
        {saved && <p className="muted">Soziobögen dieser Stunde gespeichert.</p>}
        <button
          type="submit"
          className="btn btn-primary"
          disabled={saving || session.rows.length === 0}
          aria-busy={saving || undefined}
        >
          {saving && <Spinner />}
          Speichern
        </button>
      </form>
    </div>
  );
}
