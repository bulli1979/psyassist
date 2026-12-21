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

  it('kennzeichnet die hervorgehobene Medien-Angabe als KI-Einschätzung', () => {
    render(
      <ClinicalDetail
        patient={{
          ...patient,
          profile: {
            reports: [
              {
                messzeitpunkt: 'B1-MZ1',
                screening: 'p1/screening-mz-B1-MZ1.pdf',
                pds_icd11: 'p1/pds_icd11-mz-B1-MZ1.pdf',
                lpfs_bf: 'p1/lpfs_bf-mz-B1-MZ1.pdf',
              },
            ],
          },
        }}
        surveys={[
          survey,
          {
            uuid: 's2',
            questionnaire_id: 'screening',
            status: 'completed',
            answers: { MEDIEN3: 'Fortnite und Playstation zocken' },
            metrics: {
              addiction_free_text: {
                item_id: 'MEDIEN3',
                raw_text: 'Fortnite und Playstation zocken',
                matches: [{ id: 'gaming', label_de: 'Computerspiele / Gaming' }],
              },
            },
          },
          {
            uuid: 's3',
            questionnaire_id: 'pds_icd11',
            status: 'completed',
            answers: {},
            metrics: { scores: { pds_sum: 7 } },
          },
          {
            uuid: 's4',
            questionnaire_id: 'lpfs_bf',
            status: 'completed',
            answers: {},
            metrics: { scores: { lpfs_sum: 25 } },
          },
        ]}
        onOpen={vi.fn()}
      />,
    );

    expect(screen.getAllByText('Fortnite und Playstation zocken').length).toBeGreaterThan(0);
    expect(screen.getAllByText(/Computerspiele \/ Gaming/).length).toBeGreaterThan(0);
    expect(
      screen.getByText(
        'Hinweis: Die Hervorhebung wurde durch KI erstellt und muss durch Fachpersonal überprüft werden.',
      ),
    ).toHaveClass('addiction-ki-note');
    expect(
      screen.getByText(
        'Hinweis: Diese Einschätzung wurde durch KI (automatisierte Auswertung) erstellt und muss durch Fachpersonal überprüft werden.',
      ),
    ).toHaveClass('addiction-ki-note');
    expect(screen.getByText('PDS-ICD-11 Summe')).toBeInTheDocument();
    expect(screen.getByText('7')).toBeInTheDocument();
    expect(screen.getByText('LPFS-BF Summe')).toBeInTheDocument();
    expect(screen.getByText('25')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'PDS-ICD-11' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'LPFS-BF' })).toBeInTheDocument();
  });
});
