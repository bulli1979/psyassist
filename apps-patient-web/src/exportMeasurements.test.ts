import { describe, expect, it } from 'vitest';
import { measurementsToCsv, type MeasurementExportRow } from './exportMeasurements';

const rows: MeasurementExportRow[] = [
  {
    patient_id: 'p1',
    patient_number: '77',
    wave_number: 1,
    wave_label: 'vor Aufnahme',
    questionnaire_id: 'jipsi',
    completed_at: '2026-02-01T10:00:00Z',
    scores: { funktion_t: 40, gesamtwert_z: 1.2 },
  },
  {
    patient_id: 'p1',
    patient_number: '77',
    wave_number: 2,
    wave_label: 'Aufnahme',
    questionnaire_id: 'jipsi',
    completed_at: '2026-03-01T10:00:00Z',
    scores: { funktion_t: 42, gesamtwert_z: 0.8 },
  },
];

describe('measurementsToCsv', () => {
  it('repeats the patient id per timepoint and omits name and birth date', () => {
    const csv = measurementsToCsv(rows);
    const lines = csv.split('\r\n');
    expect(lines[0]).toBe(
      'Patienten-ID;Patientennummer;Messzeitpunkt;Bezeichnung;Fragebogen;Abgeschlossen;funktion_t;gesamtwert_z',
    );
    expect(lines).toHaveLength(3);
    expect(lines[1].startsWith('p1;77;1;')).toBe(true);
    expect(lines[2].startsWith('p1;77;2;')).toBe(true);
    expect(csv).not.toContain('Name');
    expect(csv).not.toContain('Geburts');
  });
});
