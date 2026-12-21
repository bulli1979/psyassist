import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  fetchWavePlan,
  saveWavePlan,
  type AdminQuestionnaire,
  type CareSetting,
  type WavePlanEntry,
} from '../api/admin';
import { useAuth } from '../auth/AuthContext';
import { LoadingStatus, Spinner } from '../components/Spinner';

type DraftMap = Record<number, string[]>;
type OffsetMap = Record<number, number | ''>;
type DescriptionMap = Record<number, string>;

const CARE_OPTIONS: { id: CareSetting; label: string }[] = [
  { id: 'stationaer', label: 'Stationär' },
  { id: 'tagesklinik_tk', label: 'Tagesklinik' },
  { id: 'ambulant', label: 'Ambulant' },
];

function toDraft(waves: WavePlanEntry[]): DraftMap {
  const out: DraftMap = {};
  for (const wave of waves) {
    out[wave.wave_number] = [...wave.questionnaire_ids];
  }
  return out;
}

function toOffsets(waves: WavePlanEntry[]): OffsetMap {
  const out: OffsetMap = {};
  for (const wave of waves) {
    out[wave.wave_number] =
      wave.offset_days_from_admission == null ? '' : wave.offset_days_from_admission;
  }
  return out;
}

function toDescriptions(waves: WavePlanEntry[]): DescriptionMap {
  const out: DescriptionMap = {};
  for (const wave of waves) {
    out[wave.wave_number] = wave.description ?? '';
  }
  return out;
}

export function WavePlanAdminPage() {
  const { getAccessToken } = useAuth();
  const [careSetting, setCareSetting] = useState<CareSetting>('stationaer');
  const [waves, setWaves] = useState<WavePlanEntry[]>([]);
  const [catalog, setCatalog] = useState<AdminQuestionnaire[]>([]);
  const [draft, setDraft] = useState<DraftMap>({});
  const [offsets, setOffsets] = useState<OffsetMap>({});
  const [descriptions, setDescriptions] = useState<DescriptionMap>({});
  const [openDays, setOpenDays] = useState(4);
  const [savedOpenDays, setSavedOpenDays] = useState(4);
  const [source, setSource] = useState<string>('defaults');
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [savedHint, setSavedHint] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    setSavedHint(null);
    try {
      const data = await fetchWavePlan(getAccessToken, careSetting);
      setWaves(data.plan.waves);
      setCatalog(data.questionnaires);
      setDraft(toDraft(data.plan.waves));
      setOffsets(toOffsets(data.plan.waves));
      setDescriptions(toDescriptions(data.plan.waves));
      setOpenDays(data.plan.open_days);
      setSavedOpenDays(data.plan.open_days);
      setSource(data.source);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Wellenplan konnte nicht geladen werden');
    } finally {
      setLoading(false);
    }
  }, [getAccessToken, careSetting]);

  useEffect(() => {
    void load();
  }, [load]);

  const dirty = useMemo(() => {
    if (openDays !== savedOpenDays) {
      return true;
    }
    if (waves.length === 0) {
      return false;
    }
    for (const wave of waves) {
      const current = [...(draft[wave.wave_number] ?? [])].sort().join(',');
      const original = [...wave.questionnaire_ids].sort().join(',');
      if (current !== original) {
        return true;
      }
      const currentOffset = offsets[wave.wave_number];
      const originalOffset =
        wave.offset_days_from_admission == null ? '' : wave.offset_days_from_admission;
      if (currentOffset !== originalOffset) {
        return true;
      }
      if ((descriptions[wave.wave_number] ?? '') !== (wave.description ?? '')) {
        return true;
      }
    }
    return false;
  }, [draft, waves, openDays, savedOpenDays, offsets, descriptions]);

  const toggle = (waveNumber: number, questionnaireId: string) => {
    setSavedHint(null);
    setDraft((prev) => {
      const current = new Set(prev[waveNumber] ?? []);
      if (current.has(questionnaireId)) {
        current.delete(questionnaireId);
      } else {
        current.add(questionnaireId);
      }
      return { ...prev, [waveNumber]: Array.from(current) };
    });
  };

  const onSave = async () => {
    setSaving(true);
    setError(null);
    setSavedHint(null);
    try {
      const data = await saveWavePlan(
        {
          care_setting: careSetting,
          open_days: openDays,
          sync_wave1_questionnaires: true,
          waves: waves.map((wave) => ({
            wave_number: wave.wave_number,
            label: wave.label,
            description: descriptions[wave.wave_number] ?? '',
            questionnaire_ids: draft[wave.wave_number] ?? [],
            offset_days_from_admission:
              offsets[wave.wave_number] === '' ? null : Number(offsets[wave.wave_number]),
          })),
        },
        getAccessToken,
      );
      setWaves(data.plan.waves);
      setCatalog(data.questionnaires);
      setDraft(toDraft(data.plan.waves));
      setOffsets(toOffsets(data.plan.waves));
      setDescriptions(toDescriptions(data.plan.waves));
      setOpenDays(data.plan.open_days);
      setSavedOpenDays(data.plan.open_days);
      setSource(data.source);
      setSavedHint(
        'Gespeichert. MZ-1-Fragebögen gelten für alle Aufenthaltsformen. Bestehende Patientenwellen bleiben unverändert.',
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Speichern fehlgeschlagen');
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return <LoadingStatus>Wellenplan wird geladen…</LoadingStatus>;
  }

  return (
    <div className="admin-page">
      <div className="page-header">
        <div>
          <h1>Messzeitpunkte je Aufenthaltsform</h1>
          <p className="muted">
            Stationär und Tagesklinik: mehrere MZ mit Tagen ab Aufnahme. Ambulant: nur Aufnahme (MZ
            1). Die Fragebögen von MZ 1 sind für alle Settings gleich. Quelle:{' '}
            {source === 'override'
              ? 'gespeicherte Zuordnung (DB)'
              : source === 'seed'
                ? 'aus Standarddatei in DB übernommen'
                : 'Standarddatei'}
            .
          </p>
        </div>
        <Link className="btn btn-secondary" to="/">
          Zur Patientenliste
        </Link>
      </div>

      {error && <p className="error-text">{error}</p>}
      {savedHint && <p className="success-text">{savedHint}</p>}

      <div className="field-row" style={{ gap: '0.5rem', flexWrap: 'wrap' }}>
        {CARE_OPTIONS.map((opt) => (
          <button
            key={opt.id}
            type="button"
            className={careSetting === opt.id ? 'btn btn-primary' : 'btn btn-secondary'}
            onClick={() => setCareSetting(opt.id)}
          >
            {opt.label}
          </button>
        ))}
      </div>

      <label className="field">
        <span>Offen-Fenster (Tage)</span>
        <input
          type="number"
          min={1}
          max={30}
          value={openDays}
          onChange={(e) => {
            setSavedHint(null);
            setOpenDays(Number(e.target.value) || 1);
          }}
        />
      </label>

      <div className="wave-admin-grid">
        {waves.map((wave) => {
          const selected = new Set(draft[wave.wave_number] ?? []);
          return (
            <section key={wave.wave_number} className="wave-admin-card">
              <header>
                <h2>
                  MZ {wave.wave_number}: {wave.label}
                </h2>
                <p className="muted">
                  {selected.size === 0
                    ? 'Keine Fragebögen zugewiesen'
                    : selected.size === 1
                      ? '1 Fragebogen zugewiesen'
                      : `${selected.size} Fragebögen zugewiesen`}
                </p>
                <label className="field">
                  <span>Kurzbeschreibung</span>
                  <input
                    type="text"
                    maxLength={200}
                    value={descriptions[wave.wave_number] ?? ''}
                    placeholder="Kurzer Hinweis für Team und Patienten"
                    onChange={(e) => {
                      setSavedHint(null);
                      setDescriptions((prev) => ({
                        ...prev,
                        [wave.wave_number]: e.target.value,
                      }));
                    }}
                  />
                </label>
                {wave.wave_number > 1 ? (
                  <label className="field">
                    <span>Tage ab Aufnahme</span>
                    <input
                      type="number"
                      min={0}
                      value={offsets[wave.wave_number] ?? ''}
                      onChange={(e) => {
                        setSavedHint(null);
                        const raw = e.target.value;
                        setOffsets((prev) => ({
                          ...prev,
                          [wave.wave_number]: raw === '' ? '' : Number(raw),
                        }));
                      }}
                    />
                  </label>
                ) : (
                  <p className="muted">Kein Offset (vor Aufnahme / Aufnahme)</p>
                )}
              </header>
              <ul className="wave-admin-options">
                {catalog.map((q) => {
                  const checked = selected.has(q.id);
                  const inputId = `wave-${wave.wave_number}-${q.id}`;
                  return (
                    <li key={q.id}>
                      <label
                        htmlFor={inputId}
                        className={`check-row${checked ? ' is-checked' : ''}`}
                      >
                        <input
                          id={inputId}
                          type="checkbox"
                          checked={checked}
                          onChange={() => toggle(wave.wave_number, q.id)}
                        />
                        <span>
                          <strong>{q.title}</strong>
                          <span className="muted">
                            {' '}
                            ({q.id}
                            {q.status && q.status !== 'active' ? ` · ${q.status}` : ''})
                          </span>
                        </span>
                      </label>
                    </li>
                  );
                })}
              </ul>
            </section>
          );
        })}
      </div>

      <div className="form-actions">
        <button
          type="button"
          className="btn btn-secondary"
          onClick={() => void load()}
          disabled={saving}
        >
          Zurücksetzen
        </button>
        <button
          type="button"
          className="btn btn-primary"
          onClick={() => void onSave()}
          disabled={saving || !dirty}
          aria-busy={saving || undefined}
        >
          {saving && <Spinner />}
          {saving ? 'Speichern…' : 'Speichern'}
        </button>
      </div>
    </div>
  );
}
