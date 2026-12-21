import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { graphFetch } from '../api/graph';
import { appConfig } from '../config';
import { EmiMark } from '../components/EmiMark';
import { Spinner } from '../components/Spinner';
import { OmegaBadge } from '../components/OmegaBadge';
import { useAuth } from '../auth/AuthContext';
import { CARE_LABEL, careRank } from '../careSettings';
import type { PatientListItem, PatientListStatus } from '../types';

const SEX: Record<string, string> = {
  m: 'männlich',
  f: 'weiblich',
  d: 'divers',
  u: 'unbekannt',
};

type ListSort = 'standard' | 'care' | 'group';

function formatDate(value?: string | null): string {
  if (!value) {
    return '—';
  }
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return '—';
  }
  return date.toLocaleDateString('de-DE');
}

function patientNumber(patient: PatientListItem): string {
  return patient.patient_number ?? patient.external_ref ?? patient.id;
}

function comparePatients(a: PatientListItem, b: PatientListItem, sort: ListSort): number {
  if (sort === 'care') {
    const diff = careRank(a.care_setting) - careRank(b.care_setting);
    if (diff !== 0) {
      return diff;
    }
  }
  if (sort === 'group') {
    const left = (a.group_name ?? '').trim();
    const right = (b.group_name ?? '').trim();
    if (!left !== !right) {
      return left ? -1 : 1;
    }
    const byGroup = left.localeCompare(right, 'de');
    if (byGroup !== 0) {
      return byGroup;
    }
  }
  return patientNumber(a).localeCompare(patientNumber(b), 'de', { numeric: true });
}

function displayName(patient: PatientListItem): string {
  const name = [patient.first_name, patient.last_name].filter(Boolean).join(' ');
  if (name) {
    return name;
  }
  if (patient.age != null) {
    return `${patient.age} J.${patient.sex ? `, ${SEX[patient.sex] ?? patient.sex}` : ''}`;
  }
  return '—';
}

export function PatientListPage() {
  const { getAccessToken } = useAuth();
  const [patients, setPatients] = useState<PatientListItem[]>([]);
  const [query, setQuery] = useState('');
  const [status, setStatus] = useState<PatientListStatus>('active');
  const [sort, setSort] = useState<ListSort>('standard');
  const [loading, setLoading] = useState(true);
  const [exporting, setExporting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams({ status });
      const trimmed = query.trim();
      if (trimmed) {
        params.set('q', trimmed);
      }
      const data = await graphFetch<PatientListItem[]>(
        `/patients?${params.toString()}`,
        { method: 'GET' },
        getAccessToken,
      );
      setPatients(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Patientenliste konnte nicht geladen werden');
    } finally {
      setLoading(false);
    }
  }, [getAccessToken, query, status]);

  useEffect(() => {
    const handle = window.setTimeout(
      () => {
        void load();
      },
      query ? 200 : 0,
    );
    return () => window.clearTimeout(handle);
  }, [load, query]);

  const visible = useMemo(() => {
    if (sort === 'standard') {
      return patients;
    }
    return [...patients].sort((a, b) => comparePatients(a, b, sort));
  }, [patients, sort]);

  const downloadMeasurements = async () => {
    setExporting(true);
    setError(null);
    try {
      const params = new URLSearchParams({ status });
      const trimmed = query.trim();
      if (trimmed) {
        params.set('q', trimmed);
      }
      const headers = new Headers();
      const token = await getAccessToken();
      if (token) {
        headers.set('Authorization', `Bearer ${token}`);
      }
      const response = await fetch(
        `${appConfig.apiBaseUrl.replace(/\/$/, '')}/graph/measurements.xlsx?${params.toString()}`,
        { method: 'GET', headers },
      );
      if (!response.ok) {
        throw new Error((await response.text().catch(() => '')) || 'Export fehlgeschlagen');
      }
      const blob = await response.blob();
      const stamp = new Date().toISOString().slice(0, 10);
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = `befragungen-${stamp}.xlsx`;
      link.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Export fehlgeschlagen');
    } finally {
      setExporting(false);
    }
  };

  const summary = useMemo(() => {
    const surveys = patients.reduce((sum, item) => sum + (item.completed_survey_count ?? 0), 0);
    const admitted = patients.filter((p) => p.is_admitted).length;
    return { patients: patients.length, surveys, admitted };
  }, [patients]);

  return (
    <div>
      <div className="page-toolbar">
        <h2>Patienten</h2>
        <Link className="btn btn-primary" to="/neu">
          Patient anlegen
        </Link>
      </div>

      <div className="list-controls card">
        <label className="list-search">
          <span className="sr-only">Suche</span>
          <input
            type="search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Nummer, Name, Diagnose…"
            aria-label="Patienten suchen"
          />
        </label>
        <label className="list-filter">
          <span>Sortierung</span>
          <select
            value={sort}
            onChange={(event) => setSort(event.target.value as ListSort)}
            aria-label="Sortierung"
          >
            <option value="standard">Standard</option>
            <option value="care">Aufenthaltsform</option>
            <option value="group">Gruppe</option>
          </select>
        </label>
        <label className="list-filter">
          <span>Status</span>
          <select
            value={status}
            onChange={(event) => setStatus(event.target.value as PatientListStatus)}
            aria-label="Behandlungsstatus"
          >
            <option value="active">In Behandlung</option>
            <option value="discharged">Entlassen</option>
            <option value="all">Alle</option>
          </select>
        </label>
        <button
          type="button"
          className="btn btn-secondary"
          disabled={loading || exporting || visible.length === 0}
          aria-busy={exporting || undefined}
          title="Excel mit einem Blatt je Messzeitpunkt: alle Fragen und errechneten Werte als Spalten, Patienten anonymisiert."
          onClick={() => void downloadMeasurements()}
        >
          {exporting && <Spinner />}
          {exporting ? 'Export läuft…' : 'Befragungen herunterladen'}
        </button>
        <p className="muted list-summary" role={loading ? 'status' : undefined}>
          {loading && <Spinner />}
          {loading ? (
            'Wird geladen…'
          ) : (
            <>
              {summary.patients} Patient{summary.patients === 1 ? '' : 'en'} · {summary.admitted}{' '}
              aufgenommen · {summary.surveys} abgeschlossene Fragebögen
            </>
          )}
        </p>
      </div>

      {error && <p className="error-text">{error}</p>}

      {!loading && patients.length === 0 && (
        <p className="muted">
          {query.trim()
            ? 'Keine Patienten für diese Suche.'
            : status === 'discharged'
              ? 'Keine entlassenen Patienten.'
              : 'Noch keine Patienten erfasst.'}
        </p>
      )}

      {visible.length > 0 && (
        <div className={`table-wrap patient-table-wrap${loading ? ' is-loading' : ''}`}>
          <table className="patient-table">
            <thead>
              <tr>
                <th aria-label="Offene Fragebögen" />
                <th>Nummer</th>
                <th>Name</th>
                <th>Aufenthaltsform</th>
                <th>Gruppe</th>
                <th>Diagnosen</th>
                <th>Fragebögen</th>
                <th>Aufnahme</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {visible.map((patient) => (
                <tr
                  key={patient.id}
                  className={patient.is_admitted ? 'patient-row-admitted' : 'patient-row-pre'}
                >
                  <td className="attention-cell">
                    {patient.needs_attention ? (
                      <span
                        className="attention-dot"
                        title={
                          patient.attention_wave_numbers?.length
                            ? `Offene Fragebögen: MZ ${patient.attention_wave_numbers.join(', ')}`
                            : 'Offene Fragebögen im Freigabefenster'
                        }
                        aria-label="Offene Fragebögen im Freigabefenster"
                      />
                    ) : (
                      <span className="attention-dot-empty" aria-hidden="true" />
                    )}
                  </td>
                  <td>
                    <Link to={`/${patient.id}`} className="patient-ref">
                      {patient.patient_number ?? patient.external_ref ?? patient.id}
                    </Link>
                  </td>
                  <td>
                    <span className="patient-name-cell">
                      {displayName(patient)}
                      <EmiMark score={patient.emi_score} />
                      <OmegaBadge count={patient.omega_count} />
                    </span>
                  </td>
                  <td>{patient.care_setting ? CARE_LABEL[patient.care_setting] : '—'}</td>
                  <td>{patient.group_name?.trim() || '—'}</td>
                  <td className="patient-diagnoses">
                    {patient.diagnoses?.length ? patient.diagnoses.join(', ') : '—'}
                  </td>
                  <td>
                    <span className="metric-pill">
                      {patient.completed_survey_count ?? 0}
                      <span className="muted"> / {patient.survey_count ?? 0}</span>
                    </span>
                  </td>
                  <td>
                    {patient.is_admitted ? (
                      <span className="badge-admitted" title="Aufgenommen">
                        {formatDate(patient.admitted_at)}
                      </span>
                    ) : (
                      <span className="badge-pre">vor Aufnahme</span>
                    )}
                  </td>
                  <td>
                    <span className={patient.in_treatment ? 'status-active' : 'status-discharged'}>
                      {patient.in_treatment ? 'In Behandlung' : 'Entlassen'}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="muted table-hint">
            Roter Punkt: Messzeitpunkt freigegeben, aber noch offene Fragebögen. Ambulant ohne
            Aufnahmedatum hat nur die ersten Fragebögen, vier Tage gültig.
          </p>
        </div>
      )}
    </div>
  );
}
