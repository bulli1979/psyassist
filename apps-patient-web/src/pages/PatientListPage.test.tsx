import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { PatientListPage } from './PatientListPage';
import { renderWithAuth } from '../test/test-utils';

describe('PatientListPage', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('shows empty state when list is empty', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => [],
      }),
    );
    renderWithAuth(
      <MemoryRouter>
        <PatientListPage />
      </MemoryRouter>,
    );
    expect(await screen.findByText('Noch keine Patienten erfasst.')).toBeInTheDocument();
  });

  it('renders patients with survey counts and filters by search', async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => [
        {
          id: 'p1',
          patient_number: '1',
          first_name: 'Max',
          last_name: 'Muster',
          care_setting: 'stationaer',
          age: 34,
          sex: 'm',
          diagnoses: ['F40.1'],
          medications: [],
          survey_count: 2,
          completed_survey_count: 1,
          in_treatment: true,
          is_admitted: true,
          admitted_at: '2026-01-10T12:00:00Z',
          discharged_at: null,
          needs_attention: true,
          attention_wave_numbers: [1],
        },
      ],
    });
    vi.stubGlobal('fetch', fetchMock);
    const user = userEvent.setup();
    renderWithAuth(
      <MemoryRouter>
        <PatientListPage />
      </MemoryRouter>,
    );
    expect(await screen.findByRole('link', { name: '1' })).toBeInTheDocument();
    expect(screen.getByText('Max Muster')).toBeInTheDocument();
    expect(screen.getByText('F40.1')).toBeInTheDocument();
    expect(
      screen.getByText(/1 Patient · 1 aufgenommen · 1 abgeschlossene Fragebögen/),
    ).toBeInTheDocument();
    expect(document.querySelector('.badge-admitted')).toBeInTheDocument();
    expect(document.querySelector('.patient-row-admitted')).toBeInTheDocument();
    expect(document.querySelector('.status-active')).toHaveTextContent('In Behandlung');
    expect(document.querySelector('.metric-pill')).toHaveTextContent('1 / 2');
    expect(screen.getByLabelText('Offene Fragebögen im Freigabefenster')).toBeInTheDocument();

    await user.type(screen.getByLabelText('Patienten suchen'), 'F40');
    await waitFor(() => {
      const urls = fetchMock.mock.calls.map((call) => String(call[0]));
      expect(urls.some((url) => url.includes('q=F40') && url.includes('status=active'))).toBe(true);
    });
  });

  it('shows a yellow head at EMI 4 and a red head from EMI 5', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => [
          {
            id: 'p4',
            patient_number: '4',
            first_name: 'Gelb',
            last_name: 'Vier',
            diagnoses: [],
            medications: [],
            survey_count: 0,
            completed_survey_count: 0,
            in_treatment: true,
            is_admitted: false,
            emi_score: 4,
          },
          {
            id: 'p5',
            patient_number: '5',
            first_name: 'Rot',
            last_name: 'Fuenf',
            diagnoses: [],
            medications: [],
            survey_count: 0,
            completed_survey_count: 0,
            in_treatment: true,
            is_admitted: false,
            emi_score: 5,
          },
        ],
      }),
    );
    renderWithAuth(
      <MemoryRouter>
        <PatientListPage />
      </MemoryRouter>,
    );
    const yellow = await screen.findByLabelText('EMI-Wert 4');
    const red = screen.getByLabelText('EMI-Wert 5');
    expect(yellow).toHaveClass('emi-mark-mid');
    expect(red).toHaveClass('emi-mark-high');
  });

  it('sorts by care setting and group and shows an omega badge', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => [
          {
            id: 'tk',
            patient_number: '10',
            first_name: 'Tina',
            last_name: 'Tag',
            care_setting: 'tagesklinik_tk',
            group_name: 'Alpha',
            diagnoses: [],
            medications: [],
            survey_count: 0,
            completed_survey_count: 0,
            in_treatment: true,
            is_admitted: false,
          },
          {
            id: 'st',
            patient_number: '11',
            first_name: 'Sven',
            last_name: 'Stat',
            care_setting: 'stationaer',
            group_name: 'Zeta',
            omega_count: 3,
            diagnoses: [],
            medications: [],
            survey_count: 0,
            completed_survey_count: 0,
            in_treatment: true,
            is_admitted: false,
          },
          {
            id: 'f3',
            patient_number: '12',
            first_name: 'Dora',
            last_name: 'Drei',
            care_setting: 'ambulant',
            group_name: null,
            diagnoses: [],
            medications: [],
            survey_count: 0,
            completed_survey_count: 0,
            in_treatment: true,
            is_admitted: false,
          },
        ],
      }),
    );
    const user = userEvent.setup();
    renderWithAuth(
      <MemoryRouter>
        <PatientListPage />
      </MemoryRouter>,
    );
    expect(await screen.findByText('Ambulant')).toBeInTheDocument();
    expect(screen.getByLabelText('Omega in 3 Soziogrammen')).toHaveTextContent('o(3)');

    const numbers = () =>
      screen
        .getAllByRole('link')
        .map((link) => link.textContent ?? '')
        .filter((text) => /^\d+$/.test(text));
    expect(numbers()).toEqual(['10', '11', '12']);

    await user.selectOptions(screen.getByLabelText('Sortierung'), 'care');
    expect(numbers()).toEqual(['11', '10', '12']);

    await user.selectOptions(screen.getByLabelText('Sortierung'), 'group');
    expect(numbers()).toEqual(['10', '11', '12']);
  });

  it('downloads measurements for the current filter', async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.includes('/measurements')) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            rows: [
              {
                patient_id: 'p1',
                patient_number: '1',
                wave_number: 1,
                wave_label: 'vor Aufnahme',
                questionnaire_id: 'jipsi',
                completed_at: '2026-02-01T00:00:00Z',
                scores: { funktion_t: 40 },
              },
              {
                patient_id: 'p1',
                patient_number: '1',
                wave_number: 2,
                wave_label: 'Aufnahme',
                questionnaire_id: 'jipsi',
                completed_at: '2026-03-01T00:00:00Z',
                scores: { funktion_t: 42 },
              },
            ],
          }),
        };
      }
      return {
        ok: true,
        status: 200,
        json: async () => [
          {
            id: 'p1',
            patient_number: '1',
            first_name: 'Max',
            last_name: 'Muster',
            care_setting: 'stationaer',
            diagnoses: ['F40.1'],
            medications: [],
            survey_count: 2,
            completed_survey_count: 2,
            in_treatment: true,
            is_admitted: true,
          },
        ],
      };
    });
    vi.stubGlobal('fetch', fetchMock);
    let captured: Blob | undefined;
    const createObjectURL = vi.fn((blob: Blob) => {
      captured = blob;
      return 'blob:messergebnisse';
    });
    vi.stubGlobal('URL', { createObjectURL, revokeObjectURL: vi.fn() });
    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {});
    const user = userEvent.setup();
    renderWithAuth(
      <MemoryRouter>
        <PatientListPage />
      </MemoryRouter>,
    );
    await screen.findByRole('link', { name: '1' });
    await user.type(screen.getByLabelText('Patienten suchen'), 'F40');
    await waitFor(() => {
      expect(fetchMock.mock.calls.some((call) => String(call[0]).includes('q=F40'))).toBe(true);
    });
    await user.click(screen.getByRole('button', { name: 'Messergebnisse herunterladen' }));
    await waitFor(() => {
      expect(
        fetchMock.mock.calls.some(
          (call) =>
            String(call[0]).includes('/measurements') &&
            String(call[0]).includes('status=active') &&
            String(call[0]).includes('q=F40'),
        ),
      ).toBe(true);
    });
    expect(captured?.size).toBeGreaterThan(0);
    expect(captured?.type).toContain('text/csv');
  });

  it('shows error when load fails', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: false,
        status: 500,
        statusText: 'Error',
        text: async () => 'Liste fehler',
      }),
    );
    renderWithAuth(
      <MemoryRouter>
        <PatientListPage />
      </MemoryRouter>,
    );
    expect(await screen.findByText('Liste fehler')).toBeInTheDocument();
  });

  it('calls graph API with Authorization header', async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => [],
    });
    vi.stubGlobal('fetch', fetchMock);
    renderWithAuth(
      <MemoryRouter>
        <PatientListPage />
      </MemoryRouter>,
    );
    await waitFor(() => expect(fetchMock).toHaveBeenCalled());
    const [, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    const headers = new Headers(init.headers);
    expect(headers.get('Authorization')).toBe('Bearer test-access-token');
    expect(fetchMock.mock.calls[0]?.[0]).toContain('/graph/patients');
    expect(fetchMock.mock.calls[0]?.[0]).toContain('status=active');
  });
});
