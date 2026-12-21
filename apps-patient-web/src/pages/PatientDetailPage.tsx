import { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { fetchGroups, type CareGroup } from '../api/admin';
import { CARE_LABEL } from '../careSettings';
import { apiFetch } from '../api/client';
import { graphFetch } from '../api/graph';
import {
  DiagnosisList,
  diagnosesFromPatient,
  filledDiagnoses,
  MedicationList,
  medicationsForSave,
} from '../components/ClinicalEditors';
import { EmiMark } from '../components/EmiMark';
import { LoadingStatus, Spinner } from '../components/Spinner';
import { useAuth } from '../auth/AuthContext';
import { appConfig } from '../config';
import type {
  DiagnosisEntry,
  Medication,
  Patient,
  PatientWaveSummary,
  SurveySessionCreateResponse,
  SurveySessionSummary,
} from '../types';
import { ClinicalDetail } from './ClinicalDetail';

export interface GroupSuggestionHighlight {
  param_id: string;
  domain: string;
  title: string;
  z: number;
  band?: string | null;
}

export interface GroupSuggestion {
  available: boolean;
  suggested_group_id: string | null;
  suggested_group_name: string | null;
  reason_text: string | null;
  highlights: GroupSuggestionHighlight[];
  score: number;
  source_wave_numbers: number[];
  significant_z: number;
  message: string | null;
}

function waveStatusLabel(wave: PatientWaveSummary): { text: string; className: string } {
  if (wave.needs_attention || wave.status === 'attention') {
    return { text: 'offen – Handlung nötig', className: 'badge-attention' };
  }
  if (wave.status === 'pending' || wave.window_state === 'not_yet') {
    return {
      text: `gesperrt bis ${new Date(wave.valid_from).toLocaleDateString('de-DE')}`,
      className: 'badge-pre',
    };
  }
  if (wave.status === 'closed' || wave.window_state === 'expired') {
    return { text: 'abgelaufen', className: 'badge-pre' };
  }
  if (wave.status === 'done') {
    return { text: 'erledigt', className: 'badge-admitted' };
  }
  const from = new Date(wave.valid_from).getTime();
  const until = new Date(wave.valid_until).getTime();
  const now = Date.now();
  if (now < from) {
    return {
      text: `gesperrt bis ${new Date(wave.valid_from).toLocaleDateString('de-DE')}`,
      className: 'badge-pre',
    };
  }
  if (now > until) {
    return { text: 'abgelaufen', className: 'badge-pre' };
  }
  return { text: 'freigegeben', className: 'badge-admitted' };
}

export function PatientDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { getAccessToken } = useAuth();
  const [patient, setPatient] = useState<Patient | null>(null);
  const [surveys, setSurveys] = useState<SurveySessionSummary[]>([]);
  const [waves, setWaves] = useState<PatientWaveSummary[]>([]);
  const [groups, setGroups] = useState<CareGroup[]>([]);
  const [groupId, setGroupId] = useState('');
  const [groupSuggestion, setGroupSuggestion] = useState<GroupSuggestion | null>(null);
  const [similar, setSimilar] = useState<Patient[]>([]);
  const [deeplink, setDeeplink] = useState<string | null>(null);
  const [admitDate, setAdmitDate] = useState('');
  const [birthDate, setBirthDate] = useState('');
  const [dischargeNotes, setDischargeNotes] = useState('');
  const [savingDischarge, setSavingDischarge] = useState(false);
  const [savingBirth, setSavingBirth] = useState(false);
  const [loading, setLoading] = useState(true);
  const [linkLoading, setLinkLoading] = useState(false);
  const [openingKey, setOpeningKey] = useState<string | null>(null);
  const [savingAdmit, setSavingAdmit] = useState(false);
  const [savingGroup, setSavingGroup] = useState(false);
  const [diagnosisEntries, setDiagnosisEntries] = useState<DiagnosisEntry[]>([]);
  const [medications, setMedications] = useState<Medication[]>([]);
  const [catalog, setCatalog] = useState<Set<string>>(new Set());
  const [savingDiagnoses, setSavingDiagnoses] = useState(false);
  const [savingMedications, setSavingMedications] = useState(false);
  const [copyMsg, setCopyMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!id) {
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const [p, sim, sessions, waveRows, groupRes, suggestion] = await Promise.all([
        graphFetch<Patient>(`/patients/${id}`, { method: 'GET' }, getAccessToken),
        graphFetch<Patient[]>(
          `/similar?patient_id=${encodeURIComponent(id)}`,
          { method: 'GET' },
          getAccessToken,
        ),
        graphFetch<SurveySessionSummary[]>(
          `/patients/${id}/survey-sessions`,
          { method: 'GET' },
          getAccessToken,
        ),
        graphFetch<PatientWaveSummary[]>(
          `/patients/${id}/waves`,
          { method: 'GET' },
          getAccessToken,
        ),
        fetchGroups(getAccessToken),
        graphFetch<GroupSuggestion>(
          `/patients/${id}/group-suggestion`,
          { method: 'GET' },
          getAccessToken,
        ),
      ]);
      setPatient(p);
      setSimilar(sim);
      setSurveys(sessions);
      setWaves(waveRows);
      setGroups(groupRes.items);
      setGroupSuggestion(suggestion);
      setGroupId(p.group_id ?? '');
      setAdmitDate(p.admitted_at ? p.admitted_at.slice(0, 10) : '');
      setBirthDate(p.birth_date ?? '');
      setDischargeNotes(p.discharge_notes ?? '');
      setDiagnosisEntries(diagnosesFromPatient(p));
      setMedications(
        (p.medications ?? []).map((med) => ({
          ...med,
          started_on: med.started_on ?? '',
          ended_on: med.ended_on ?? '',
        })),
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Daten konnten nicht geladen werden');
    } finally {
      setLoading(false);
    }
  }, [id, getAccessToken]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    void apiFetch<{ items: string[] }>(
      '/admin/diagnosis-catalog',
      { method: 'GET' },
      getAccessToken,
    )
      .then((data) => setCatalog(new Set((data.items || []).map((entry) => entry.toLowerCase()))))
      .catch(() => setCatalog(new Set()));
  }, [getAccessToken]);

  const saveDiagnoses = async () => {
    if (!id) {
      return;
    }
    const entries = filledDiagnoses(diagnosisEntries);
    if (!entries.some((entry) => entry.kind === 'primary')) {
      setError('Hauptdiagnose ist nötig.');
      return;
    }
    setSavingDiagnoses(true);
    setError(null);
    try {
      const updated = await graphFetch<Patient>(
        `/patients/${id}`,
        { method: 'PATCH', body: JSON.stringify({ diagnosis_entries: entries }) },
        getAccessToken,
      );
      setPatient(updated);
      setDiagnosisEntries(diagnosesFromPatient(updated));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Diagnosen speichern fehlgeschlagen');
    } finally {
      setSavingDiagnoses(false);
    }
  };

  const saveMedications = async () => {
    if (!id) {
      return;
    }
    const meds = medicationsForSave(medications);
    const invalid = meds.find(
      (med) => med.started_on && med.ended_on && med.ended_on < med.started_on,
    );
    if (invalid) {
      setError('Enddatum eines Medikaments liegt vor dem Startdatum.');
      return;
    }
    setSavingMedications(true);
    setError(null);
    try {
      const updated = await graphFetch<Patient>(
        `/patients/${id}`,
        { method: 'PATCH', body: JSON.stringify({ medications: meds }) },
        getAccessToken,
      );
      setPatient(updated);
      setMedications(
        (updated.medications ?? []).map((med) => ({
          ...med,
          started_on: med.started_on ?? '',
          ended_on: med.ended_on ?? '',
        })),
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Medikamente speichern fehlgeschlagen');
    } finally {
      setSavingMedications(false);
    }
  };

  const saveBirthDate = async () => {
    if (!id) {
      return;
    }
    if (birthDate && admitDate && birthDate >= admitDate) {
      setError('Geburtsdatum muss vor dem Aufnahmedatum liegen.');
      return;
    }
    setSavingBirth(true);
    setError(null);
    try {
      const updated = await graphFetch<Patient>(
        `/patients/${id}`,
        {
          method: 'PATCH',
          body: JSON.stringify({ birth_date: birthDate || null }),
        },
        getAccessToken,
      );
      setPatient(updated);
      setBirthDate(updated.birth_date ?? '');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Geburtsdatum speichern fehlgeschlagen');
    } finally {
      setSavingBirth(false);
    }
  };

  const saveAdmission = async () => {
    if (!id) {
      return;
    }
    if (birthDate && admitDate && birthDate >= admitDate) {
      setError('Geburtsdatum muss vor dem Aufnahmedatum liegen.');
      return;
    }
    setSavingAdmit(true);
    setError(null);
    try {
      const updated = await graphFetch<Patient>(
        `/patients/${id}`,
        {
          method: 'PATCH',
          body: JSON.stringify({
            admitted_at: admitDate ? new Date(`${admitDate}T12:00:00`).toISOString() : null,
          }),
        },
        getAccessToken,
      );
      setPatient(updated);
      const waveRows = await graphFetch<PatientWaveSummary[]>(
        `/patients/${id}/waves`,
        { method: 'GET' },
        getAccessToken,
      );
      setWaves(waveRows);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Aufnahmedatum speichern fehlgeschlagen');
    } finally {
      setSavingAdmit(false);
    }
  };

  const saveDischarge = async () => {
    if (!id) {
      return;
    }
    setSavingDischarge(true);
    setError(null);
    try {
      const notes = dischargeNotes.trim();
      const updated = await graphFetch<Patient>(
        `/patients/${id}`,
        {
          method: 'PATCH',
          body: JSON.stringify({
            discharged_at: patient?.discharged_at ?? new Date().toISOString(),
            discharge_notes: notes || null,
          }),
        },
        getAccessToken,
      );
      setPatient(updated);
      setDischargeNotes(updated.discharge_notes ?? '');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Entlassung speichern fehlgeschlagen');
    } finally {
      setSavingDischarge(false);
    }
  };

  const saveGroup = async () => {
    if (!id) {
      return;
    }
    setSavingGroup(true);
    setError(null);
    try {
      const updated = await graphFetch<Patient>(
        `/patients/${id}`,
        {
          method: 'PATCH',
          body: JSON.stringify({ group_id: groupId || null }),
        },
        getAccessToken,
      );
      setPatient(updated);
      setGroupId(updated.group_id ?? '');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gruppe speichern fehlgeschlagen');
    } finally {
      setSavingGroup(false);
    }
  };

  const createSurveyLink = async () => {
    if (!id) {
      return;
    }
    setLinkLoading(true);
    setError(null);
    try {
      const res = await graphFetch<SurveySessionCreateResponse>(
        `/patients/${id}/survey-sessions`,
        { method: 'POST', body: JSON.stringify({}) },
        getAccessToken,
      );
      setDeeplink(res.deeplink);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Link konnte nicht erzeugt werden');
    } finally {
      setLinkLoading(false);
    }
  };

  const openDocument = async (patientId: string, key: string) => {
    const name = key.split('/').pop();
    if (!name || openingKey) {
      return;
    }
    setOpeningKey(key);
    try {
      const token = await getAccessToken();
      const headers = new Headers();
      if (token) {
        headers.set('Authorization', `Bearer ${token}`);
      }
      const base = appConfig.apiBaseUrl.replace(/\/$/, '');
      const res = await fetch(
        `${base}/graph/patients/${encodeURIComponent(patientId)}/documents/${encodeURIComponent(name)}`,
        { headers },
      );
      if (!res.ok) {
        setError('PDF konnte nicht geladen werden.');
        return;
      }
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      window.open(url, '_blank', 'noopener');
    } catch {
      setError('PDF konnte nicht geladen werden.');
    } finally {
      setOpeningKey(null);
    }
  };

  const copyLink = async () => {
    if (!deeplink) {
      return;
    }
    try {
      await navigator.clipboard.writeText(deeplink);
      setCopyMsg('Link kopiert.');
    } catch {
      setCopyMsg('Kopieren fehlgeschlagen — bitte manuell markieren.');
    }
  };

  if (loading) {
    return <LoadingStatus>Wird geladen…</LoadingStatus>;
  }

  if (!patient) {
    return <p className="error-text">{error ?? 'Patient nicht gefunden.'}</p>;
  }

  const title =
    [patient.first_name, patient.last_name].filter(Boolean).join(' ') ||
    patient.patient_number ||
    patient.external_ref ||
    patient.id;

  return (
    <div>
      <p>
        <Link to="/" className="link-back">
          ← Zurück zur Liste
        </Link>
      </p>
      <h2 className="patient-title">
        {title}
        <EmiMark score={patient.emi_score} />
      </h2>
      {patient.admitted_at ? (
        <p className="badge-admitted">
          Aufgenommen am {new Date(patient.admitted_at).toLocaleDateString('de-DE')}
        </p>
      ) : (
        <p className="badge-pre">
          {patient.care_setting === 'ambulant'
            ? 'Ambulant — erste Fragebögen, vier Tage gültig'
            : 'Noch nicht aufgenommen'}
        </p>
      )}
      {error && <p className="error-text">{error}</p>}

      <section className="card">
        <h3>Stammdaten</h3>
        <dl className="meta-grid">
          <div>
            <dt>Patientennummer</dt>
            <dd>{patient.patient_number ?? patient.external_ref ?? '—'}</dd>
          </div>
          <div>
            <dt>Aufenthaltsform</dt>
            <dd>{patient.care_setting ? CARE_LABEL[patient.care_setting] : '—'}</dd>
          </div>
          <div>
            <dt>Geburtsdatum</dt>
            <dd>{patient.birth_date ?? '—'}</dd>
          </div>
          <div>
            <dt>Alter / Geschlecht</dt>
            <dd>
              {patient.age != null ? `${patient.age} J.` : '—'}
              {patient.sex ? ` / ${patient.sex}` : ''}
            </dd>
          </div>
        </dl>
      </section>

      <section className="card">
        <h3>Diagnosen</h3>
        <p className="muted">
          Mehrere Haupt- und Nebendiagnosen. Gespeicherte Einträge bleiben hier änderbar.
        </p>
        <DiagnosisList
          title="Hauptdiagnose"
          kind="primary"
          entries={diagnosisEntries}
          catalog={catalog}
          onChange={setDiagnosisEntries}
        />
        <DiagnosisList
          title="Nebendiagnosen organisch"
          addLabel="Nebendiagnose organisch hinzufügen"
          kind="secondary_organic"
          entries={diagnosisEntries}
          catalog={catalog}
          onChange={setDiagnosisEntries}
        />
        <DiagnosisList
          title="Nebendiagnosen psychisch"
          addLabel="Nebendiagnose psychisch hinzufügen"
          kind="secondary_psychic"
          entries={diagnosisEntries}
          catalog={catalog}
          onChange={setDiagnosisEntries}
        />
        <button
          type="button"
          className="btn btn-primary"
          disabled={savingDiagnoses}
          aria-busy={savingDiagnoses || undefined}
          onClick={() => void saveDiagnoses()}
        >
          {savingDiagnoses && <Spinner />}
          Diagnosen speichern
        </button>
      </section>

      <section className="card">
        <h3>Geburtsdatum</h3>
        <div className="inline-form">
          <label className="field grow">
            <span>Datum</span>
            <input
              type="date"
              aria-label="Geburtsdatum"
              value={birthDate}
              onChange={(e) => setBirthDate(e.target.value)}
            />
          </label>
          <button
            type="button"
            className="btn btn-primary"
            disabled={savingBirth || birthDate === (patient.birth_date ?? '')}
            aria-busy={savingBirth || undefined}
            onClick={() => void saveBirthDate()}
          >
            {savingBirth && <Spinner />}
            Geburtsdatum speichern
          </button>
        </div>
      </section>

      <section className="card">
        <h3>Aufnahmedatum</h3>
        <p className="muted">
          Das Datum darf leer bleiben. Ein gesetztes Datum legt Messzeitpunkte 2–6 an und terminiert
          sie.
        </p>
        <div className="inline-form">
          <label className="field grow">
            <span>Datum</span>
            <input
              type="date"
              aria-label="Aufnahmedatum"
              value={admitDate}
              onChange={(e) => setAdmitDate(e.target.value)}
            />
          </label>
          <button
            type="button"
            className="btn btn-primary"
            disabled={
              savingAdmit ||
              admitDate === (patient.admitted_at ? patient.admitted_at.slice(0, 10) : '')
            }
            aria-busy={savingAdmit || undefined}
            onClick={() => void saveAdmission()}
          >
            {savingAdmit && <Spinner />}
            {admitDate
              ? patient.admitted_at
                ? 'Aufnahme aktualisieren'
                : 'Aufnahme setzen'
              : 'Aufnahme leeren'}
          </button>
        </div>
      </section>

      <section className="card">
        <h3>Entlassung</h3>
        <p className="muted">
          Die Entlassung ist jederzeit möglich, auch ohne Aufnahmedatum. Danach erscheint die Person
          nicht mehr in neuen EMI- und Soziogramm-Läufen.
        </p>
        {patient.discharged_at ? (
          <p>Entlassen am {new Date(patient.discharged_at).toLocaleString('de-DE')}</p>
        ) : null}
        <label className="field">
          <span>Bemerkungen zur Entlassung</span>
          <textarea
            aria-label="Bemerkungen zur Entlassung"
            rows={4}
            value={dischargeNotes}
            onChange={(e) => setDischargeNotes(e.target.value)}
          />
        </label>
        <button
          type="button"
          className="btn btn-primary"
          disabled={savingDischarge}
          aria-busy={savingDischarge || undefined}
          onClick={() => void saveDischarge()}
        >
          {savingDischarge && <Spinner />}
          {patient.discharged_at ? 'Bemerkungen speichern' : 'Jetzt entlassen'}
        </button>
      </section>

      <section className="card">
        <h3>Gruppe</h3>
        <p className="muted">
          Genau eine Gruppe je Patient. Vorschlag aus Kennzahlen der Wellen 1 und 2 (übersteuerbar).
        </p>
        {groupSuggestion?.available && groupSuggestion.suggested_group_id ? (
          <div className="group-suggest-box" role="status">
            <p>
              Vorschlag <strong>{groupSuggestion.suggested_group_name}</strong>
              {groupSuggestion.source_wave_numbers?.length
                ? ` (Welle ${groupSuggestion.source_wave_numbers.join(' + ')})`
                : ''}
              , weil{' '}
              {groupSuggestion.highlights.map((h, i) => (
                <span key={h.param_id}>
                  {i > 0 ? (i === groupSuggestion.highlights.length - 1 ? ' und ' : ', ') : null}
                  <strong>
                    {h.title} z = {h.z > 0 ? '+' : ''}
                    {h.z}
                  </strong>
                </span>
              ))}{' '}
              deutlich von der Norm abweichen.
            </p>
            {groupId !== groupSuggestion.suggested_group_id ? (
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => setGroupId(groupSuggestion.suggested_group_id ?? '')}
              >
                Vorschlag übernehmen
              </button>
            ) : (
              <p className="muted">Aktuelle Auswahl entspricht dem Vorschlag.</p>
            )}
          </div>
        ) : (
          <p className="muted">{groupSuggestion?.message ?? 'Kein Gruppen-Vorschlag verfügbar.'}</p>
        )}
        <div className="inline-form">
          <label className="field grow">
            <span>Zuweisung</span>
            <select
              value={groupId}
              onChange={(e) => setGroupId(e.target.value)}
              aria-label="Gruppe zuweisen"
            >
              <option value="">Keine Gruppe</option>
              {groups.map((group) => (
                <option key={group.id} value={group.id}>
                  {group.name} ({CARE_LABEL[group.care_setting] ?? group.care_setting})
                  {groupSuggestion?.suggested_group_id === group.id ? ' · Vorschlag' : ''}
                </option>
              ))}
            </select>
          </label>
          <button
            type="button"
            className="btn btn-primary"
            disabled={savingGroup || groupId === (patient.group_id ?? '')}
            aria-busy={savingGroup || undefined}
            onClick={() => void saveGroup()}
          >
            {savingGroup && <Spinner />}
            Gruppe speichern
          </button>
        </div>
      </section>

      <section className="card">
        <h3>Messzeitpunkte</h3>
        {waves[0]?.code_entry_url ? (
          <p>
            Übersicht für Patienten, dort wird der Code eingegeben:{' '}
            <a href={waves[0].code_entry_url} target="_blank" rel="noreferrer">
              {waves[0].code_entry_url}
            </a>
          </p>
        ) : (
          <p className="muted">Jeder Messzeitpunkt hat einen eigenen Zugangscode.</p>
        )}
        {waves.length === 0 ? (
          <p className="muted">Keine Wellen angelegt.</p>
        ) : (
          <ul className="admin-list">
            {waves.map((wave) => {
              const from = new Date(wave.valid_from);
              const until = new Date(wave.valid_until);
              const badge = waveStatusLabel(wave);
              return (
                <li key={`${wave.wave_number}-${wave.access_code}`} className="admin-list-row">
                  <span>
                    {wave.needs_attention ? (
                      <span className="attention-dot" aria-hidden="true" />
                    ) : null}{' '}
                    <strong>
                      {wave.code_label ?? `B${wave.treatment_number ?? 1}-MZ${wave.wave_number}`}:{' '}
                      {wave.label}
                    </strong>
                    {wave.description ? (
                      <span className="muted"> — {wave.description}</span>
                    ) : null}
                    <span className="muted">
                      {' '}
                      · Code {wave.access_code} · {from.toLocaleDateString('de-DE')}–
                      {until.toLocaleDateString('de-DE')}
                      {typeof wave.open_incomplete_count === 'number'
                        ? ` · offen ${wave.open_incomplete_count}/${wave.total_count ?? '?'}`
                        : ''}
                    </span>{' '}
                    <span className={badge.className}>{badge.text}</span>
                  </span>
                </li>
              );
            })}
          </ul>
        )}
      </section>

      <ClinicalDetail
        patient={patient}
        surveys={surveys}
        waves={waves}
        onOpen={(pid, key) => void openDocument(pid, key)}
        openingKey={openingKey}
      />

      <section className="card">
        <h3>Medikamente</h3>
        <p className="muted">
          Das Startdatum ist der Tag der Erfassung. Beenden setzt das Enddatum. Der Eintrag bleibt
          und kann später geändert werden.
        </p>
        <MedicationList medications={medications} onChange={setMedications} draft={false} />
        <button
          type="button"
          className="btn btn-primary"
          disabled={savingMedications}
          aria-busy={savingMedications || undefined}
          onClick={() => void saveMedications()}
        >
          {savingMedications && <Spinner />}
          Medikamente speichern
        </button>
      </section>

      <section className="card">
        <h3>Neuer Fragebogen</h3>
        <p className="muted">Link für eine weitere Befragung erzeugen und weitergeben.</p>
        <button
          type="button"
          className="btn btn-primary"
          disabled={linkLoading}
          aria-busy={linkLoading || undefined}
          onClick={() => void createSurveyLink()}
        >
          {linkLoading && <Spinner />}
          Neuen Fragebogen anlegen
        </button>
        {deeplink && (
          <div className="deeplink-box">
            <code>{deeplink}</code>
            <button type="button" className="btn btn-secondary" onClick={() => void copyLink()}>
              Kopieren
            </button>
            {copyMsg && <p className="muted">{copyMsg}</p>}
          </div>
        )}
      </section>

      <section className="card">
        <h3>Ähnliche Patienten</h3>
        {similar.length === 0 ? (
          <p className="muted">Keine ähnlichen Fälle gefunden.</p>
        ) : (
          <ul className="patient-list">
            {similar.map((p) => (
              <li key={p.id}>
                <Link to={`/${p.id}`} className="patient-list-item">
                  <span>
                    {[p.first_name, p.last_name].filter(Boolean).join(' ') ||
                      p.patient_number ||
                      p.external_ref ||
                      p.id}
                  </span>
                  <span className="muted">
                    {p.age != null ? `${p.age} J.` : ''}
                    {p.sex ? `, ${p.sex}` : ''}
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
