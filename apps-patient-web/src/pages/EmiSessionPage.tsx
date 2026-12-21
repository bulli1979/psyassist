import { FormEvent, useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { fetchEmiSession, saveEmiScores, type EmiSession } from '../api/admin';
import { useAuth } from '../auth/AuthContext';
import { LoadingStatus, Spinner } from '../components/Spinner';

function parseScore(raw: string): number | null | 'invalid' {
  const text = raw.trim();
  if (!text) {
    return null;
  }
  if (!/^[1-6]$/.test(text)) {
    return 'invalid';
  }
  return Number(text);
}

export function EmiSessionPage() {
  const { sessionId } = useParams<{ sessionId: string }>();
  const { getAccessToken } = useAuth();
  const [session, setSession] = useState<EmiSession | null>(null);
  const [scores, setScores] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!sessionId) {
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const data = await fetchEmiSession(sessionId, getAccessToken);
      setSession(data);
      setScores(
        Object.fromEntries(
          data.participants.map((participant) => [
            participant.patient_id,
            participant.emi_score == null ? '' : String(participant.emi_score),
          ]),
        ),
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Laden fehlgeschlagen');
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
    const payload: Array<{ patient_id: string; emi_score: number | null }> = [];
    for (const participant of session.participants) {
      const parsed = parseScore(scores[participant.patient_id] ?? '');
      if (parsed === 'invalid') {
        setError('EMI-Werte sind ganze Zahlen von 1 bis 6. Leere Felder bleiben ohne Wert.');
        setSaved(false);
        return;
      }
      payload.push({ patient_id: participant.patient_id, emi_score: parsed });
    }
    setSaving(true);
    setError(null);
    setSaved(false);
    try {
      const updated = await saveEmiScores(session.id, payload, getAccessToken);
      setSession(updated);
      setSaved(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Speichern fehlgeschlagen');
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return <LoadingStatus>EMI-Lauf wird geladen…</LoadingStatus>;
  }

  if (error || !session) {
    return (
      <div className="admin-page">
        <p className="error-text">{error || 'Lauf nicht gefunden.'}</p>
        <Link className="btn btn-secondary" to="/admin/gruppen">
          Zu den Gruppen
        </Link>
      </div>
    );
  }

  return (
    <div className="admin-page">
      <div className="page-header">
        <div>
          <h1>EMI / Sozio</h1>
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

      <form className="card emi-score-card" onSubmit={(event) => void onSave(event)}>
        <p className="muted">
          Ein EMI-Wert je Gruppenmitglied, Skala 1–6. Leere Felder bleiben ohne Wert. Der letzte
          Wert wird am Patienten gespeichert.
        </p>
        {session.participants.length === 0 ? (
          <p className="muted">Keine Gruppenmitglieder zum Zeitpunkt des Starts.</p>
        ) : (
          <div className="table-wrap">
            <table className="emi-score-table">
              <thead>
                <tr>
                  <th>Patientennummer</th>
                  <th>Vorname</th>
                  <th>Name</th>
                  <th>EMI-Wert</th>
                </tr>
              </thead>
              <tbody>
                {session.participants.map((participant) => (
                  <tr key={participant.patient_id}>
                    <td>{participant.patient_number || '—'}</td>
                    <td>{participant.first_name || '—'}</td>
                    <td>{participant.last_name || '—'}</td>
                    <td>
                      <input
                        className="emi-score-input"
                        type="number"
                        min={1}
                        max={6}
                        step={1}
                        inputMode="numeric"
                        aria-label={`EMI-Wert ${participant.patient_number || participant.last_name || participant.patient_id}`}
                        value={scores[participant.patient_id] ?? ''}
                        onChange={(event) => {
                          setSaved(false);
                          setScores((prev) => ({
                            ...prev,
                            [participant.patient_id]: event.target.value,
                          }));
                        }}
                      />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {error && <p className="error-text">{error}</p>}
        {saved && <p className="muted">EMI-Werte gespeichert.</p>}
        <button
          type="submit"
          className="btn btn-primary"
          disabled={saving || session.participants.length === 0}
          aria-busy={saving || undefined}
        >
          {saving && <Spinner />}
          Speichern
        </button>
      </form>
    </div>
  );
}
