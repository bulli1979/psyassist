import { FormEvent, useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  createEmiSession,
  fetchGroupEmiContext,
  type EmiSession,
  type GroupEmiContext,
} from '../api/admin';
import { useAuth } from '../auth/AuthContext';
import { LoadingStatus, Spinner } from '../components/Spinner';

function todayIso(): string {
  const d = new Date();
  const yyyy = d.getFullYear();
  const mm = String(d.getMonth() + 1).padStart(2, '0');
  const dd = String(d.getDate()).padStart(2, '0');
  return `${yyyy}-${mm}-${dd}`;
}

function formatSessionStatus(session: EmiSession): string {
  if (session.status === 'completed') {
    return 'fertig';
  }
  if (session.completed_count === 0) {
    return 'offen';
  }
  return 'laufend';
}

type Props = {
  groupId: string;
};

export function GroupEmiPanel({ groupId }: Props) {
  const navigate = useNavigate();
  const { getAccessToken } = useAuth();
  const [ctx, setCtx] = useState<GroupEmiContext | null>(null);
  const [therapyId, setTherapyId] = useState('');
  const [sessionDate, setSessionDate] = useState(todayIso);
  const [groupHour, setGroupHour] = useState('');
  const [loading, setLoading] = useState(true);
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchGroupEmiContext(groupId, getAccessToken);
      setCtx(data);
      setTherapyId((prev) => {
        if (prev && data.therapies.some((t) => t.id === prev)) {
          return prev;
        }
        return data.therapies[0]?.id || data.all_therapies[0]?.id || '';
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'EMI-Kontext laden fehlgeschlagen');
    } finally {
      setLoading(false);
    }
  }, [getAccessToken, groupId]);

  useEffect(() => {
    void load();
  }, [load]);

  const therapyOptions = useMemo(() => {
    if (!ctx) {
      return [];
    }
    return ctx.therapies.length > 0 ? ctx.therapies : ctx.all_therapies;
  }, [ctx]);

  const usingFallbackTherapies = Boolean(
    ctx && ctx.therapies.length === 0 && ctx.all_therapies.length > 0,
  );

  const onStart = async (event: FormEvent) => {
    event.preventDefault();
    if (!therapyId) {
      setError('Bitte eine Therapie wählen.');
      return;
    }
    if (!sessionDate) {
      setError('Bitte ein Datum wählen.');
      return;
    }
    setStarting(true);
    setError(null);
    try {
      const session = await createEmiSession(
        groupId,
        {
          therapy_id: therapyId,
          session_date: sessionDate,
          group_hour_label: groupHour.trim() || undefined,
        },
        getAccessToken,
      );
      navigate(`/admin/emi/${session.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Start fehlgeschlagen');
      setStarting(false);
    }
  };

  if (loading) {
    return <LoadingStatus>EMI-Bereich wird geladen…</LoadingStatus>;
  }

  if (!ctx) {
    return error ? <p className="error-text">{error}</p> : null;
  }

  return (
    <section className="admin-section emi-start-panel">
      <div className="emi-start-header">
        <div>
          <h2>EMI / Gruppenbewertung</h2>
          <p className="muted">Lauf für diese Gruppe starten. Therapie ist Pflicht.</p>
        </div>
      </div>

      {error && <p className="error-text">{error}</p>}

      <form className="emi-start-form" onSubmit={(e) => void onStart(e)}>
        <div className="field-row">
          <label className="field">
            <span>Therapie *</span>
            <select
              value={therapyId}
              onChange={(e) => setTherapyId(e.target.value)}
              required
              disabled={therapyOptions.length === 0}
            >
              {therapyOptions.length === 0 ? (
                <option value="">Keine Therapie vorhanden</option>
              ) : (
                therapyOptions.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.name}
                  </option>
                ))
              )}
            </select>
            {usingFallbackTherapies && (
              <span className="field-hint-muted">
                Gruppe hat noch keine Therapien — alle Therapien zur Auswahl.{' '}
                <Link to={`/admin/gruppen/${groupId}`}>Zuordnung speichern</Link>
              </span>
            )}
            {therapyOptions.length === 0 && (
              <span className="field-hint-muted">
                Zuerst <Link to="/admin/therapien">Therapie anlegen</Link>.
              </span>
            )}
          </label>
          <label className="field">
            <span>Datum *</span>
            <input
              type="date"
              value={sessionDate}
              onChange={(e) => setSessionDate(e.target.value)}
              required
            />
          </label>
        </div>

        <label className="field">
          <span>Gruppenstunde</span>
          <input
            value={groupHour}
            onChange={(e) => setGroupHour(e.target.value)}
            placeholder="optional, z. B. 3. Stunde"
          />
        </label>

        <div className="emi-members-box">
          <div className="emi-members-head">
            <strong>Teilnehmer-Snapshot</strong>
            <span className="muted">{ctx.members.length} Person(en)</span>
          </div>
          {ctx.members.length === 0 ? (
            <p className="muted">
              Noch niemand dieser Gruppe zugewiesen. Der Lauf kann trotzdem gestartet werden (leere
              Teilnehmerliste).
            </p>
          ) : (
            <ul className="emi-member-chips">
              {ctx.members.map((m) => (
                <li key={m.id}>
                  {m.display_name}
                  {m.patient_number ? ` · ${m.patient_number}` : ''}
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="form-actions">
          <button
            type="submit"
            className="btn btn-primary"
            disabled={starting || !therapyId}
            aria-busy={starting || undefined}
          >
            {starting && <Spinner />}
            {starting ? 'Wird gestartet…' : 'EMI-Lauf starten'}
          </button>
        </div>
      </form>

      <div className="emi-session-list">
        <h3>Frühere Läufe</h3>
        {ctx.sessions.length === 0 ? (
          <p className="muted">Noch keine EMI-Läufe für diese Gruppe.</p>
        ) : (
          <ul className="admin-list">
            {ctx.sessions.map((session) => (
              <li key={session.id} className="admin-list-row">
                <div>
                  <strong>{session.session_date}</strong>
                  <span className="muted">
                    {' '}
                    · {session.therapy_name} · {session.completed_count}/{session.participant_count}{' '}
                    · {formatSessionStatus(session)}
                  </span>
                </div>
                <Link className="btn btn-secondary" to={`/admin/emi/${session.id}`}>
                  Öffnen
                </Link>
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}
