import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import type { Patient, SurveySessionSummary } from '../types';
import { ClinicalDetail } from './ClinicalDetail';

const patient: Patient = {
  id: 'p1',
  external_ref: '12',
  age: 40,
  sex: 'f',
  diagnoses: ['F32.1'],
  medications: [],
  profile: { zusammenfassung: 'docs/p1/zusammenfassung.pdf' },
};

const survey: SurveySessionSummary = {
  uuid: 's1',
  questionnaire_id: 'jipsi',
  status: 'completed',
  answers: { Messzeitpunkt: 1, Hauptdiagnose: 'F32.1' },
  metrics: { scores: { angst_t: 61, angst_band: 'leicht auffällig' } },
};

describe('ClinicalDetail', () => {
  it('zeigt Stammdaten, Kennzahl und öffnet die Zusammenfassung', async () => {
    const user = userEvent.setup();
    const onOpen = vi.fn();
    render(<ClinicalDetail patient={patient} surveys={[survey]} onOpen={onOpen} />);

    expect(screen.getByText('12')).toBeInTheDocument();
    expect(screen.getByText('weiblich')).toBeInTheDocument();
    expect(screen.getByText('F32.1')).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Befragungszeitraum B1-MZ1 · F32.1' })).toBeInTheDocument();
    expect(screen.getAllByText('61').length).toBeGreaterThan(0);

    await user.click(screen.getByRole('button', { name: 'Zusammenfassung' }));
    expect(onOpen).toHaveBeenCalledWith('p1', 'docs/p1/zusammenfassung.pdf');
  });

  it('findet Auswertungs-PDFs auch unter dem alten Messzeitpunkt', async () => {
    const user = userEvent.setup();
    const onOpen = vi.fn();
    render(
      <ClinicalDetail
        patient={{
          ...patient,
          profile: {
            reports: [
              {
                messzeitpunkt: '1',
                befragung: 'p1/befragung-mz-1.pdf',
                gesundheitsstatus: 'p1/gesundheitsstatus-mz-1.pdf',
                screening: 'p1/screening-mz-1.pdf',
                ace_d: 'p1/ace_d-mz-1.pdf',
              },
            ],
          },
        }}
        surveys={[survey]}
        waves={[
          {
            wave_number: 1,
            treatment_number: 1,
            code_label: 'B1-MZ1',
            label: 'vor Aufnahme',
            access_code: 'ABCDEFGHJK',
            valid_from: '2026-01-01T00:00:00Z',
            valid_until: '2026-01-05T00:00:00Z',
            questionnaire_ids: ['jipsi'],
          },
        ]}
        onOpen={onOpen}
      />,
    );

    expect(screen.queryByText('Keine Berichte zu diesem Befragungszeitraum.')).not.toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'GIPSY / JIPSI' }));
    expect(onOpen).toHaveBeenCalledWith('p1', 'p1/befragung-mz-1.pdf');
    await user.click(screen.getByRole('button', { name: 'ACE-D' }));
    expect(onOpen).toHaveBeenCalledWith('p1', 'p1/ace_d-mz-1.pdf');
  });
});
