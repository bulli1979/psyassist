import { FormEvent, useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { apiFetch } from '../api/client';
import { graphFetch } from '../api/graph';
import { CareSettingOptions } from '../careSettings';
import {
  DiagnosisList,
  filledDiagnoses,
  localToday,
  MedicationList,
  medicationsForSave,
  newClinicalId,
} from '../components/ClinicalEditors';
import { useAuth } from '../auth/AuthContext';
import { Spinner } from '../components/Spinner';
import type { CareSetting, DiagnosisEntry, Medication, Patient, PatientSex } from '../types';

/** Vollendete Jahre am Aufnahmetag, ohne Aufnahme am heutigen Tag. */
export function ageFromBirthDate(birth: string, admission: string): string {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(birth)) {
    return '';
  }
  const on = admission || localToday();
  if (!/^\d{4}-\d{2}-\d{2}$/.test(on) || birth >= on) {
    return '';
  }
  const [birthYear, birthMonth, birthDay] = birth.split('-').map(Number);
  const [onYear, onMonth, onDay] = on.split('-').map(Number);
  let years = onYear - birthYear;
  if (onMonth < birthMonth || (onMonth === birthMonth && onDay < birthDay)) {
    years -= 1;
  }
  return years < 0 ? '' : String(years);
}

export function PatientCreatePage() {
  const navigate = useNavigate();
  const { getAccessToken } = useAuth();

  const [patientNumber, setPatientNumber] = useState('');
  const [firstName, setFirstName] = useState('');
  const [lastName, setLastName] = useState('');
  const [careSetting, setCareSetting] = useState<CareSetting>('ambulant');
  const [birthDate, setBirthDate] = useState('');
  const [admittedAt, setAdmittedAt] = useState('');
  const [age, setAge] = useState('');
  const [sex, setSex] = useState<PatientSex>('m');
  const [entries, setEntries] = useState<DiagnosisEntry[]>(() => [
    { id: newClinicalId(), kind: 'primary', text: '' },
    { id: newClinicalId(), kind: 'secondary_organic', text: '' },
    { id: newClinicalId(), kind: 'secondary_psychic', text: '' },
  ]);
  const [medications, setMedications] = useState<Medication[]>(() => [
    {
      id: newClinicalId(),
      name: '',
      dose: '',
      regimen: '',
      started_on: localToday(),
      ended_on: '',
    },
  ]);
  const [catalog, setCatalog] = useState<Set<string>>(new Set());
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void apiFetch<{ items: string[] }>(
      '/admin/diagnosis-catalog',
      { method: 'GET' },
      getAccessToken,
    )
      .then((data) => setCatalog(new Set((data.items || []).map((e) => e.toLowerCase()))))
      .catch(() => setCatalog(new Set()));
  }, [getAccessToken]);

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    const diagnosisEntries = filledDiagnoses(entries);
    const primary = diagnosisEntries.find((entry) => entry.kind === 'primary');
    if (!patientNumber.trim() || !firstName.trim() || !lastName.trim() || !primary) {
      setError('Bitte Pflichtfelder ausfüllen (Nummer, Name, Aufenthaltsform, Hauptdiagnose).');
      return;
    }
    const ageNum = age.trim() === '' ? undefined : Number(age);
    if (ageNum !== undefined && (!Number.isFinite(ageNum) || ageNum < 0)) {
      setError('Bitte ein gültiges Alter angeben.');
      return;
    }
    if (birthDate && admittedAt && birthDate >= admittedAt) {
      setError('Geburtsdatum muss vor dem Aufnahmedatum liegen.');
      return;
    }
    const meds = medicationsForSave(medications);
    const invalidMed = meds.find(
      (med) => med.started_on && med.ended_on && med.ended_on < med.started_on,
    );
    if (invalidMed) {
      setError('Enddatum eines Medikaments liegt vor dem Startdatum.');
      return;
    }
    const admittedIso = admittedAt ? new Date(`${admittedAt}T12:00:00`).toISOString() : undefined;

    setSaving(true);
    try {
      const created = await graphFetch<Patient>(
        '/patients',
        {
          method: 'POST',
          body: JSON.stringify({
            patient_number: patientNumber.trim(),
            first_name: firstName.trim(),
            last_name: lastName.trim(),
            care_setting: careSetting,
            age: ageNum,
            sex,
            birth_date: birthDate || undefined,
            primary_diagnosis: primary.text,
            secondary_diagnosis_organic: diagnosisEntries.find(
              (entry) => entry.kind === 'secondary_organic',
            )?.text,
            secondary_diagnosis_psychic: diagnosisEntries.find(
              (entry) => entry.kind === 'secondary_psychic',
            )?.text,
            diagnosis_entries: diagnosisEntries,
            medications: meds,
            admitted_at: admittedIso,
          }),
        },
        getAccessToken,
      );
      navigate(`/${created.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Speichern fehlgeschlagen');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div>
      <p>
        <Link to="/" className="link-back">
          ← Zurück zur Liste
        </Link>
      </p>
      <h2>Patient anlegen</h2>
      <p className="muted">
        Neue Eintritte starten ambulant. Ambulant löst die ersten Fragebögen aus, vier Tage gültig.
        Ein Aufnahmedatum legt danach die Messzeitpunkte 2–6 an.
      </p>

      <form className="card form-card" onSubmit={(e) => void onSubmit(e)}>
        <div className="field-row">
          <div className="field">
            <label htmlFor="patient_number">Patientennummer *</label>
            <input
              id="patient_number"
              value={patientNumber}
              onChange={(e) => setPatientNumber(e.target.value)}
              required
            />
          </div>
          <div className="field">
            <label htmlFor="care_setting">Aufenthaltsform *</label>
            <select
              id="care_setting"
              value={careSetting}
              onChange={(e) => setCareSetting(e.target.value as CareSetting)}
              required
            >
              <CareSettingOptions />
            </select>
          </div>
        </div>

        <div className="field-row">
          <div className="field">
            <label htmlFor="first_name">Vorname *</label>
            <input
              id="first_name"
              value={firstName}
              onChange={(e) => setFirstName(e.target.value)}
              required
            />
          </div>
          <div className="field">
            <label htmlFor="last_name">Name *</label>
            <input
              id="last_name"
              value={lastName}
              onChange={(e) => setLastName(e.target.value)}
              required
            />
          </div>
        </div>

        <div className="field-row">
          <div className="field">
            <label htmlFor="birth_date">Geburtsdatum</label>
            <input
              id="birth_date"
              type="date"
              value={birthDate}
              onChange={(e) => {
                const value = e.target.value;
                setBirthDate(value);
                setAge(ageFromBirthDate(value, admittedAt));
              }}
            />
          </div>
          <div className="field">
            <label htmlFor="admitted_at">Aufnahmedatum</label>
            <input
              id="admitted_at"
              type="date"
              value={admittedAt}
              onChange={(e) => {
                const value = e.target.value;
                setAdmittedAt(value);
                setAge(ageFromBirthDate(birthDate, value));
              }}
            />
          </div>
          <div className="field">
            <label htmlFor="age">Alter</label>
            <input id="age" type="text" value={age} readOnly aria-readonly="true" />
          </div>
          <div className="field">
            <label htmlFor="sex">Geschlecht</label>
            <select id="sex" value={sex} onChange={(e) => setSex(e.target.value as PatientSex)}>
              <option value="m">männlich (m)</option>
              <option value="f">weiblich (f)</option>
              <option value="d">divers (d)</option>
            </select>
          </div>
        </div>

        <DiagnosisList
          title="Hauptdiagnose"
          kind="primary"
          entries={entries}
          catalog={catalog}
          onChange={setEntries}
        />
        <DiagnosisList
          title="Nebendiagnosen organisch"
          addLabel="Nebendiagnose organisch hinzufügen"
          kind="secondary_organic"
          entries={entries}
          catalog={catalog}
          onChange={setEntries}
        />
        <DiagnosisList
          title="Nebendiagnosen psychisch"
          addLabel="Nebendiagnose psychisch hinzufügen"
          kind="secondary_psychic"
          entries={entries}
          catalog={catalog}
          onChange={setEntries}
        />
        <MedicationList medications={medications} onChange={setMedications} draft />

        {error && <p className="error-text">{error}</p>}

        <button
          type="submit"
          className="btn btn-primary"
          disabled={saving}
          aria-busy={saving || undefined}
        >
          {saving && <Spinner />}
          Speichern
        </button>
      </form>
    </div>
  );
}
