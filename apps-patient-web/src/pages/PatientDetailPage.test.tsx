import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import { PatientDetailPage } from './PatientDetailPage';
import { renderWithAuth } from '../test/test-utils';

const PATIENT = {
  id: 'p99',
  patient_number: 'EXT-99',
  first_name: 'Eva',
  last_name: 'Beispiel',
  care_setting: 'stationaer',
  primary_diagnosis: 'K50.0',
  age: 50,
  sex: 'm',
  diagnoses: ['K50.0'],
  medications: [],
  admitted_at: null,
  profile: {
    reports: [
      {
        messzeitpunkt: 'B1-MZ1',
        befragung: 'p99/befragung-mz-1.pdf',
        gesundheitsstatus: 'p99/gesundheitsstatus-mz-1.pdf',
        screening: 'p99/screening-mz-1.pdf',
      },
    ],
  },
};

function renderDetail() {
  return renderWithAuth(
    <MemoryRouter initialEntries={['/p99']}>
      <Routes>
        <Route path="/:id" element={<PatientDetailPage />} />
      </Routes>
    </MemoryRouter>,
  );
}

function withMockedClipboard() {
  const writeText = vi.fn().mockResolvedValue(undefined);
  const nav = new Proxy(navigator, {
    get(target, prop, receiver) {
      if (prop === 'clipboard') {
        return { writeText };
      }
      return Reflect.get(target, prop, receiver);
    },
  });
  vi.stubGlobal('navigator', nav);
  return writeText;
}

describe('PatientDetailPage', () => {
  it('creates survey deeplink and copies to clipboard', async () => {
    const writeTextSpy = withMockedClipboard();
    const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.includes('diagnosis-catalog')) {
        return Promise.resolve({
          ok: true,
          status: 200,
          json: async () => ({ items: ['K50.0', 'F33.1'] }),
        });
      }
      if (url.includes('/admin/groups')) {
        return Promise.resolve({
          ok: true,
          status: 200,
          json: async () => ({
            items: [
              {
                id: 'g1',
                name: 'Gruppe Schmerzfokus',
                care_setting: 'stationaer',
                therapy_ids: [],
                assignment_params: ['schmerz'],
              },
            ],
          }),
        });
      }
      if (url.includes('/patients/p99/waves')) {
        return Promise.resolve({
          ok: true,
          status: 200,
          json: async () => [
            {
              id: 'w1',
              wave_number: 1,
              label: 'vor Aufnahme',
              access_code: 'ABCDEFGHJK',
              valid_from: '2026-01-01T00:00:00Z',
              valid_until: '2026-01-05T00:00:00Z',
              questionnaire_ids: ['jipsi'],
              code_entry_url: 'http://localhost:3003/',
              needs_attention: true,
              status: 'attention',
              window_state: 'open',
              open_incomplete_count: 1,
              total_count: 1,
            },
          ],
        });
      }
      if (url.includes('/group-suggestion')) {
        return Promise.resolve({
          ok: true,
          status: 200,
          json: async () => ({
            available: true,
            suggested_group_id: 'g1',
            suggested_group_name: 'Gruppe Schmerzfokus',
            reason_text:
              'Vorschlag Gruppe Schmerzfokus, weil Schmerzbeeinträchtigung z = +2.1 deutlich von der Norm abweichen.',
            highlights: [
              {
                param_id: 'schmerz',
                domain: 'schmerz',
                title: 'Schmerzbeeinträchtigung',
                z: 2.1,
                band: 'sehr auffällig',
              },
            ],
            score: 2.1,
            source_wave_numbers: [1],
            significant_z: 1.5,
            message: null,
          }),
        });
      }
      if (
        url.includes('/graph/patients/p99') &&
        !url.includes('survey') &&
        !url.includes('waves') &&
        !url.includes('group-suggestion')
      ) {
        if (init?.method === 'PATCH') {
          const body = JSON.parse(String(init.body ?? '{}')) as { group_id?: string | null };
          return Promise.resolve({
            ok: true,
            status: 200,
            json: async () => ({ ...PATIENT, group_id: body.group_id ?? null }),
          });
        }
        return Promise.resolve({
          ok: true,
          status: 200,
          json: async () => PATIENT,
        });
      }
      if (url.includes('/survey-sessions') && init?.method !== 'POST') {
        return Promise.resolve({
          ok: true,
          status: 200,
          json: async () => [
            {
              uuid: 'sj',
              status: 'completed',
              questionnaire_id: 'jipsi',
              wave_id: 'w1',
              answers: { Q01: 1 },
            },
            {
              uuid: 'ss',
              status: 'completed',
              questionnaire_id: 'screening',
              wave_id: 'w1',
              answers: { ESS1: 0 },
            },
            {
              uuid: 's1',
              status: 'completed',
              answers: { Messzeitpunkt: 2, Hauptdiagnose: 'F40.1' },
              metrics: {
                scores: {
                  funktion_t: 37.9,
                  funktion_band: 'leicht auffällig',
                  gesamtwert_z: 1.52,
                  gesamtwert_band: 'auffällig',
                },
              },
            },
            {
              uuid: 's2',
              status: 'completed',
              answers: { Messzeitpunkt: 3, Hauptdiagnose: 'F40.1' },
              metrics: { scores: { funktion_t: 42.1, funktion_band: 'unauffällig' } },
            },
          ],
        });
      }
      if (url.includes('/graph/similar')) {
        return Promise.resolve({
          ok: true,
          status: 200,
          json: async () => [],
        });
      }
      if (url.includes('/survey-sessions') && init?.method === 'POST') {
        return Promise.resolve({
          ok: true,
          status: 200,
          json: async () => ({
            uuid: 'uuid-1',
            deeplink: 'https://survey.example/s/uuid-1',
          }),
        });
      }
      return Promise.reject(new Error(`unexpected ${url}`));
    });
    vi.stubGlobal('fetch', fetchMock);

    const user = userEvent.setup();
    renderDetail();
    expect(await screen.findByRole('heading', { name: 'Eva Beispiel' })).toBeInTheDocument();
    expect(screen.getByText('EXT-99')).toBeInTheDocument();
    expect(screen.getByText('offen – Handlung nötig')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'http://localhost:3003/' })).toHaveAttribute(
      'href',
      'http://localhost:3003/',
    );
    expect(screen.queryByRole('link', { name: 'Fragebogen öffnen' })).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Vorschlag übernehmen' })).toBeInTheDocument();
    expect(screen.getByText(/Schmerzbeeinträchtigung z = \+2\.1/)).toBeInTheDocument();
    expect(screen.getAllByText(/Gruppe Schmerzfokus/).length).toBeGreaterThan(0);
    expect(screen.getByRole('heading', { name: 'Befragungszeitraum B1-MZ1' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'GIPSY / JIPSI' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Screening' })).toBeInTheDocument();
    expect(
      screen.getByRole('heading', { name: 'Befragungszeitraum B1-MZ2 · F40.1' }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole('heading', { name: 'Befragungszeitraum B1-MZ3 · F40.1' }),
    ).toBeInTheDocument();
    expect(screen.getAllByText('37.9').length).toBeGreaterThan(0);
    expect(screen.getAllByText('leicht auffällig').length).toBeGreaterThan(0);

    await user.selectOptions(screen.getByLabelText('Gruppe zuweisen'), 'g1');
    await user.click(screen.getByRole('button', { name: 'Gruppe speichern' }));
    await screen.findByRole('button', { name: 'Gruppe speichern' });
    expect(
      fetchMock.mock.calls.some(
        (call) =>
          String(call[0]).includes('/graph/patients/p99') &&
          call[1]?.method === 'PATCH' &&
          String(call[1]?.body ?? '').includes('"group_id":"g1"'),
      ),
    ).toBe(true);

    await user.click(screen.getByRole('button', { name: 'Neuen Fragebogen anlegen' }));
    expect(await screen.findByText('https://survey.example/s/uuid-1')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Kopieren' }));
    expect(await screen.findByText('Link kopiert.')).toBeInTheDocument();
    expect(writeTextSpy).toHaveBeenCalledWith('https://survey.example/s/uuid-1');
  });

  it('saves further diagnoses and ends a medication with a date', async () => {
    const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const ok = (data: unknown) =>
        Promise.resolve({ ok: true, status: 200, json: async () => data });
      if (url.includes('diagnosis-catalog')) {
        return ok({ items: ['K50.0', 'F33.1'] });
      }
      if (url.includes('/admin/groups')) {
        return ok({ items: [] });
      }
      if (url.includes('/waves')) {
        return ok([]);
      }
      if (url.includes('/group-suggestion')) {
        return ok({
          available: false,
          suggested_group_id: null,
          suggested_group_name: null,
          reason_text: null,
          highlights: [],
          score: 0,
          source_wave_numbers: [],
          significant_z: 1.5,
          message: 'Kein Vorschlag',
        });
      }
      if (url.includes('/survey-sessions')) {
        return ok([]);
      }
      if (url.includes('/similar')) {
        return ok([]);
      }
      if (url.includes('/graph/patients/p99')) {
        if (init?.method === 'PATCH') {
          const body = JSON.parse(String(init.body ?? '{}')) as {
            diagnosis_entries?: { kind: string; text: string }[];
            medications?: { name: string; ended_on?: string | null }[];
          };
          return ok({ ...PATIENT, ...body });
        }
        return ok({
          ...PATIENT,
          medications: [
            { id: 'med-1', name: 'Aza', dose: '50mg', started_on: '2026-01-10', ended_on: null },
          ],
        });
      }
      return Promise.reject(new Error(`unexpected ${url}`));
    });
    vi.stubGlobal('fetch', fetchMock);
    const user = userEvent.setup();
    renderDetail();
    expect(await screen.findByDisplayValue('K50.0')).toBeInTheDocument();
    expect(
      screen.queryByRole('button', { name: 'Hauptdiagnose hinzufügen' }),
    ).not.toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Nebendiagnose psychisch hinzufügen' }));
    await user.type(screen.getByLabelText('Nebendiagnose psychisch'), 'F33.1');
    await user.click(screen.getByRole('button', { name: 'Diagnosen speichern' }));
    await waitFor(() => {
      const diagnosisCall = fetchMock.mock.calls.find(
        (call) =>
          String(call[0]).includes('/graph/patients/p99') &&
          call[1]?.method === 'PATCH' &&
          String(call[1]?.body ?? '').includes('F33.1'),
      );
      expect(diagnosisCall).toBeTruthy();
    });

    expect(screen.getByDisplayValue('Aza')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Medikament beenden' }));
    await user.click(screen.getByRole('button', { name: 'Medikamente speichern' }));
    await waitFor(() => {
      const medCall = fetchMock.mock.calls.find(
        (call) =>
          String(call[0]).includes('/graph/patients/p99') &&
          String(call[1]?.body ?? '').includes('ended_on'),
      );
      expect(medCall).toBeTruthy();
      const body = JSON.parse(String(medCall?.[1]?.body));
      expect(body.medications[0].name).toBe('Aza');
      expect(body.medications[0].started_on).toBe('2026-01-10');
      expect(body.medications[0].ended_on).toMatch(/^\d{4}-\d{2}-\d{2}$/);
    });
  });
});
