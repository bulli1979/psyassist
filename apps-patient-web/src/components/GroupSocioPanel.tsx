import { FormEvent, useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  createSocioSession,
  fetchGroupSocioContext,
  type GroupSocioContext,
  type SocioSession,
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

function formatStatus(session: SocioSession): string {
  return session.status === 'completed' ? 'gespeichert' : 'offen';
}

type Props = {
  groupId: string;
};

export function GroupSocioPanel({ groupId }: Props) {
  const navigate = useNavigate();
  const { getAccessToken } = useAuth();
  const [ctx, setCtx] = useState<GroupSocioContext | null>(null);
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
      const data = await fetchGroupSocioContext(groupId, getAccessToken);
      setCtx(data);
      setTherapyId((prev) => {
        if (prev && data.therapies.some((therapy) => therapy.id === prev)) {
          return prev;
        }
        return data.therapies[0]?.id || data.all_therapies[0]?.id || '';
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Soziogramm laden fehlgeschlagen');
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

  const onStart = async (event: FormEvent) => {
    event.preventDefault();
    if (!therapyId || !sessionDate) {
      setError('Therapie und Datum sind Pflicht.');
      return;
    }
    setStarting(true);
    setError(null);
    try {
      const session = await createSocioSession(
        groupId,
        {
          therapy_id: therapyId,
          session_date: sessionDate,
          group_hour_label: groupHour.trim() || undefined,
        },
        getAccessToken,
      );
      navigate(`/admin/sozio/${session.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Start fehlgeschlagen');
      setStarting(false);
    }
  };

  if (loading) {
    return <LoadingStatus>Soziogramm wird geladen…</LoadingStatus>;
  }
  if (!ctx) {
    return error ? <p className="error-text">{error}</p> : null;
  }

  const patients = ctx.rows.filter((row) => row.kind === 'patient');
  const therapists = ctx.rows.filter((row) => row.kind === 'therapist');

  return (
    <section className="admin-section emi-start-panel">
      <div className="emi-start-header">
        <div>
          <h2>Soziogramm</h2>
          <p className="muted">
            Lauf für aktive Gruppenmitglieder ohne Entlassungsdatum. Zugeordnete Therapeuten stehen
            mit in der Matrix.
          </p>
        </div>
      </div>
      {error && <p className="error-text">{error}</p>}
      <form className="emi-start-form" onSubmit={(event) => void onStart(event)}>
        <div className="field-row">
          <label className="field">
            <span>Therapie *</span>
            <select
              value={therapyId}
              onChange={(event) => setTherapyId(event.target.value)}
              required
            >
              {therapyOptions.length === 0 ? (
                <option value="">Keine Therapie vorhanden</option>
              ) : (
                therapyOptions.map((therapy) => (
                  <option key={therapy.id} value={therapy.id}>
                    {therapy.name}
                  </option>
                ))
              )}
            </select>
          </label>
          <label className="field">
            <span>Datum *</span>
            <input
              type="date"
              value={sessionDate}
              onChange={(event) => setSessionDate(event.target.value)}
              required
            />
          </label>
        </div>
        <label className="field">
          <span>Gruppenstunde</span>
          <input
            value={groupHour}
            onChange={(event) => setGroupHour(event.target.value)}
            placeholder="optional, z. B. 3. Stunde"
          />
        </label>
        <div className="emi-members-box">
          <div className="emi-members-head">
            <strong>Zeilen</strong>
            <span className="muted">{ctx.rows.length} Person(en)</span>
          </div>
          {patients.length === 0 && therapists.length === 0 ? (
            <p className="muted">Keine aktiven Gruppenmitglieder ohne Entlassungsdatum.</p>
          ) : (
            <ul className="emi-member-chips">
              {patients.map((row) => (
                <li key={row.person_id}>
                  {row.name}
                  {row.patient_number ? ` · ${row.patient_number}` : ''}
                </li>
              ))}
              {therapists.map((row) => (
                <li key={row.person_id}>{row.name} · Therapeut</li>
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
            {starting ? 'Wird gestartet…' : 'Soziogramm starten'}
          </button>
        </div>
      </form>
      <div className="emi-session-list">
        <h3>Frühere Soziogramme</h3>
        {ctx.sessions.length === 0 ? (
          <p className="muted">Noch kein Soziogramm für diese Gruppe.</p>
        ) : (
          <ul className="admin-list">
            {ctx.sessions.map((session) => (
              <li key={session.id} className="admin-list-row">
                <div>
                  <strong>{session.session_date}</strong>
                  <span className="muted">
                    {' '}
                    · {session.therapy_name}
                    {session.group_hour_label ? ` · ${session.group_hour_label}` : ''} ·{' '}
                    {formatStatus(session)}
                  </span>
                </div>
                <Link className="btn btn-secondary" to={`/admin/sozio/${session.id}`}>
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
