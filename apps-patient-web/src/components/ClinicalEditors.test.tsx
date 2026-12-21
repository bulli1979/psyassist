import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import {
  DiagnosisList,
  diagnosesFromPatient,
  filledDiagnoses,
  isKnownDiagnosis,
  medicationsForSave,
} from './ClinicalEditors';
import type { Patient } from '../types';

describe('ClinicalEditors', () => {
  it('erkennt Katalogcodes und ignoriert einen leeren Katalog', () => {
    const catalog = new Set(['f32.1', 'k50.0']);
    expect(isKnownDiagnosis('F32.1 depressive Episode', catalog)).toBe(true);
    expect(isKnownDiagnosis('ZZZ', catalog)).toBe(false);
    expect(isKnownDiagnosis('ZZZ', new Set())).toBe(true);
  });

  it('übernimmt vorhandene Diagnosen und verwirft leere Zeilen', () => {
    const patient = {
      id: 'p1',
      diagnoses: [],
      medications: [],
      primary_diagnosis: 'F32.1',
      secondary_diagnosis_organic: 'K50.0',
    } satisfies Patient;
    const rows = diagnosesFromPatient(patient);
    expect(rows.map((row) => row.text)).toEqual(['F32.1', 'K50.0']);
    expect(filledDiagnoses([...rows, { id: 'x', kind: 'secondary_psychic', text: '  ' }])).toHaveLength(
      2,
    );
  });

  it('speichert nur benannte Medikamente', () => {
    expect(
      medicationsForSave([
        { name: '  ', dose: '1' },
        { id: 'm1', name: ' Aza ', dose: ' 50mg ', started_on: '2026-01-01', ended_on: '' },
      ]),
    ).toEqual([
      {
        id: 'm1',
        name: 'Aza',
        dose: '50mg',
        regimen: null,
        notes: null,
        started_on: '2026-01-01',
        ended_on: null,
      },
    ]);
  });

  it('hängt eine weitere Nebendiagnose an', async () => {
    const user = userEvent.setup();
    const entries = [{ id: 'p', kind: 'secondary_psychic' as const, text: 'F32.1' }];
    const onChange = vi.fn();
    render(
      <DiagnosisList
        title="Nebendiagnosen psychisch"
        addLabel="Nebendiagnose psychisch hinzufügen"
        kind="secondary_psychic"
        entries={entries}
        catalog={new Set(['f32.1'])}
        onChange={onChange}
      />,
    );
    await user.click(screen.getByRole('button', { name: 'Nebendiagnose psychisch hinzufügen' }));
    expect(onChange).toHaveBeenCalledWith([
      entries[0],
      expect.objectContaining({ kind: 'secondary_psychic', text: '' }),
    ]);
  });
});
