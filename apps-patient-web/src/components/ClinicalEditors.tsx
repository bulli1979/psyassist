import type { DiagnosisEntry, DiagnosisKind, Medication, Patient } from '../types';

export function localToday(): string {
  const now = new Date();
  const month = String(now.getMonth() + 1).padStart(2, '0');
  const day = String(now.getDate()).padStart(2, '0');
  return `${now.getFullYear()}-${month}-${day}`;
}

export function newClinicalId(): string {
  if (typeof crypto !== 'undefined' && 'randomUUID' in crypto) {
    return crypto.randomUUID();
  }
  return `id-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

export function isKnownDiagnosis(value: string, catalog: Set<string>): boolean {
  const text = value.trim();
  if (!text || catalog.size === 0) {
    return true;
  }
  const lower = text.toLowerCase();
  if (catalog.has(lower)) {
    return true;
  }
  const code = text.split(/\s+/)[0]?.toLowerCase();
  return Boolean(code && catalog.has(code));
}

function diagnosisLabel(kind: DiagnosisKind, index: number): string {
  if (kind === 'primary') {
    return 'Hauptdiagnose *';
  }
  if (kind === 'secondary_organic') {
    return index === 0 ? 'Nebendiagnose organisch' : 'Weitere Nebendiagnose organisch';
  }
  return index === 0 ? 'Nebendiagnose psychisch' : 'Weitere Nebendiagnose psychisch';
}

function TrashIcon() {
  return (
    <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" focusable="false">
      <path
        fill="currentColor"
        d="M9 3h6l1 2h5v2H3V5h5l1-2zm-3 6h2v10H6V9zm4 0h2v10h-2V9zm4 0h2v10h-2V9zM5 7h14l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 7z"
      />
    </svg>
  );
}

export function DiagnosisList({
  title,
  addLabel,
  kind,
  entries,
  catalog,
  onChange,
}: {
  title: string;
  addLabel?: string;
  kind: DiagnosisKind;
  entries: DiagnosisEntry[];
  catalog: Set<string>;
  onChange: (next: DiagnosisEntry[]) => void;
}) {
  const allowMultiple = kind !== 'primary';
  const rows = allowMultiple
    ? entries.filter((entry) => entry.kind === kind)
    : [
        entries.find((entry) => entry.kind === 'primary') ?? {
          id: 'primary-single',
          kind: 'primary' as const,
          text: '',
        },
      ];

  const add = () => {
    if (!allowMultiple) {
      return;
    }
    onChange([...entries, { id: newClinicalId(), kind, text: '' }]);
  };

  return (
    <fieldset className="medication-fieldset">
      <legend>{title}</legend>
      <ul className="diagnosis-list">
        {rows.map((row, index) => {
          const label = diagnosisLabel(kind, index);
          const unknown = !isKnownDiagnosis(row.text, catalog);
          const canRemove = allowMultiple;
          return (
            <li key={row.id} className="diagnosis-row">
              <div className="diagnosis-row-main">
                <label className="sr-only" htmlFor={`dx-${row.id}`}>
                  {label}
                </label>
                <input
                  id={`dx-${row.id}`}
                  className={unknown ? 'field-unknown' : undefined}
                  value={row.text}
                  placeholder={label}
                  onChange={(event) => {
                    const text = event.target.value;
                    if (kind === 'primary') {
                      const withoutExtraPrimary = entries.filter(
                        (entry) => entry.kind !== 'primary' || entry.id === row.id,
                      );
                      const hasPrimary = withoutExtraPrimary.some(
                        (entry) => entry.kind === 'primary',
                      );
                      onChange(
                        hasPrimary
                          ? withoutExtraPrimary.map((entry) =>
                              entry.id === row.id ? { ...entry, text } : entry,
                            )
                          : [{ ...row, text }, ...withoutExtraPrimary],
                      );
                      return;
                    }
                    onChange(
                      entries.map((entry) => (entry.id === row.id ? { ...entry, text } : entry)),
                    );
                  }}
                />
                {unknown && row.text.trim() ? (
                  <span className="field-hint-warn">Nicht in Liste gefunden</span>
                ) : null}
              </div>
              {canRemove ? (
                <button
                  type="button"
                  className="btn-icon-trash"
                  aria-label="Diagnose entfernen"
                  title="Diagnose entfernen"
                  onClick={() => onChange(entries.filter((entry) => entry.id !== row.id))}
                >
                  <TrashIcon />
                </button>
              ) : (
                <span className="diagnosis-row-spacer" aria-hidden="true" />
              )}
            </li>
          );
        })}
      </ul>
      {allowMultiple && addLabel ? (
        <button type="button" className="btn btn-secondary" onClick={add}>
          {addLabel}
        </button>
      ) : null}
    </fieldset>
  );
}

export function diagnosesFromPatient(patient: Patient): DiagnosisEntry[] {
  let rows: DiagnosisEntry[];
  if (patient.diagnosis_entries?.length) {
    rows = patient.diagnosis_entries.map((entry) => ({ ...entry }));
  } else {
    rows = [];
    const push = (kind: DiagnosisKind, text?: string | null) => {
      const value = (text ?? '').trim();
      if (value) {
        rows.push({ id: newClinicalId(), kind, text: value });
      }
    };
    push('primary', patient.primary_diagnosis);
    push('secondary_organic', patient.secondary_diagnosis_organic);
    push('secondary_psychic', patient.secondary_diagnosis_psychic);
  }
  const primary = rows.find((row) => row.kind === 'primary');
  const rest = rows.filter((row) => row.kind !== 'primary');
  return [
    primary ?? { id: newClinicalId(), kind: 'primary', text: '' },
    ...rest,
  ];
}

export function filledDiagnoses(entries: DiagnosisEntry[]): DiagnosisEntry[] {
  const cleaned = entries
    .map((entry) => ({ ...entry, text: entry.text.trim() }))
    .filter((entry) => entry.text.length > 0);
  const primary = cleaned.find((entry) => entry.kind === 'primary');
  const rest = cleaned.filter((entry) => entry.kind !== 'primary');
  return primary ? [primary, ...rest] : rest;
}

export function MedicationList({
  medications,
  onChange,
  draft,
}: {
  medications: Medication[];
  onChange: (next: Medication[]) => void;
  draft: boolean;
}) {
  const update = (index: number, patch: Partial<Medication>) => {
    const next = medications.map((med, i) => (i === index ? { ...med, ...patch } : med));
    onChange(next);
  };

  return (
    <fieldset className="medication-fieldset">
      <legend>Medikamente</legend>
      {medications.map((med, index) => {
        const ended = Boolean(med.ended_on);
        return (
          <div
            key={med.id ?? index}
            className={ended ? 'medication-row card is-ended' : 'medication-row card'}
          >
            <div className="field">
              <label htmlFor={`med-name-${med.id ?? index}`}>Name</label>
              <input
                id={`med-name-${med.id ?? index}`}
                value={med.name}
                onChange={(event) => update(index, { name: event.target.value })}
              />
            </div>
            <div className="field-row">
              <div className="field">
                <label htmlFor={`med-dose-${med.id ?? index}`}>Dosis</label>
                <input
                  id={`med-dose-${med.id ?? index}`}
                  value={med.dose ?? ''}
                  onChange={(event) => update(index, { dose: event.target.value })}
                />
              </div>
              <div className="field">
                <label htmlFor={`med-regimen-${med.id ?? index}`}>Schema</label>
                <input
                  id={`med-regimen-${med.id ?? index}`}
                  value={med.regimen ?? ''}
                  onChange={(event) => update(index, { regimen: event.target.value })}
                />
              </div>
            </div>
            <div className="field-row">
              <div className="field">
                <label htmlFor={`med-start-${med.id ?? index}`}>Startdatum</label>
                <input
                  id={`med-start-${med.id ?? index}`}
                  type="date"
                  value={med.started_on ?? ''}
                  onChange={(event) => update(index, { started_on: event.target.value })}
                />
              </div>
              <div className="field">
                <label htmlFor={`med-end-${med.id ?? index}`}>Enddatum</label>
                <input
                  id={`med-end-${med.id ?? index}`}
                  type="date"
                  value={med.ended_on ?? ''}
                  onChange={(event) => update(index, { ended_on: event.target.value })}
                />
              </div>
            </div>
            {draft || !med.name.trim() ? (
              medications.length > 1 || med.name.trim() ? (
                <button
                  type="button"
                  className="btn btn-ghost"
                  onClick={() => onChange(medications.filter((_, i) => i !== index))}
                >
                  Zeile entfernen
                </button>
              ) : null
            ) : !ended ? (
              <button
                type="button"
                className="btn btn-ghost"
                onClick={() => update(index, { ended_on: localToday() })}
              >
                Medikament beenden
              </button>
            ) : (
              <p className="muted">Beendet. Das Enddatum kann korrigiert oder geleert werden.</p>
            )}
          </div>
        );
      })}
      <button
        type="button"
        className="btn btn-secondary"
        onClick={() =>
          onChange([
            ...medications,
            {
              id: newClinicalId(),
              name: '',
              dose: '',
              regimen: '',
              started_on: localToday(),
              ended_on: '',
            },
          ])
        }
      >
        Medikament hinzufügen
      </button>
    </fieldset>
  );
}

export function medicationsForSave(rows: Medication[]): Medication[] {
  return rows
    .filter((med) => med.name.trim().length > 0)
    .map((med) => ({
      id: med.id,
      name: med.name.trim(),
      dose: med.dose?.trim() || null,
      regimen: med.regimen?.trim() || null,
      notes: med.notes?.trim() || null,
      started_on: med.started_on || localToday(),
      ended_on: med.ended_on || null,
    }));
}
