import { fireEvent, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ageFromBirthDate, PatientCreatePage } from './PatientCreatePage';
import { renderWithAuth } from '../test/test-utils';

function renderCreateFlow() {
  return renderWithAuth(
    <MemoryRouter initialEntries={['/neu']}>
      <Routes>
        <Route path="/neu" element={<PatientCreatePage />} />
        <Route path="/:id" element={<div data-testid="patient-detail">Detail geladen</div>} />
      </Routes>
    </MemoryRouter>,
  );
}

describe('PatientCreatePage', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('fills age from the birth date and allows an empty admission date', async () => {
    const fetchMock = vi.fn().mockImplementation(async (url: string) => {
      if (String(url).includes('diagnosis-catalog')) {
        return { ok: true, status: 200, json: async () => ({ items: ['F32.1'] }) };
      }
      return {
        ok: true,
        status: 200,
        json: async () => ({
          id: 'new-patient-id',
          patient_number: '1',
          first_name: 'Max',
          last_name: 'Muster',
          primary_diagnosis: 'F32.1',
          birth_date: '1981-03-15',
          admitted_at: null,
          age: Number(ageFromBirthDate('1981-03-15', '')),
          waves: [],
        }),
      };
    });
    vi.stubGlobal('fetch', fetchMock);
    const user = userEvent.setup();
    renderCreateFlow();
    await user.type(screen.getByLabelText('Patientennummer *'), '1');
    await user.type(screen.getByLabelText('Vorname *'), 'Max');
    await user.type(screen.getByLabelText('Name *'), 'Muster');
    await user.type(screen.getByLabelText('Hauptdiagnose *'), 'F32.1');
    fireEvent.change(screen.getByLabelText('Geburtsdatum'), { target: { value: '1981-03-15' } });
    expect(screen.getByLabelText('Alter')).toHaveValue(ageFromBirthDate('1981-03-15', ''));
    expect(screen.getByLabelText('Aufnahmedatum')).toHaveValue('');
    await user.click(screen.getByRole('button', { name: 'Speichern' }));
    await waitFor(() => {
      expect(screen.getByTestId('patient-detail')).toBeInTheDocument();
    });
    const patientCall = fetchMock.mock.calls.find((call) =>
      String(call[0]).includes('/graph/patients'),
    );
    const body = JSON.parse(String((patientCall?.[1] as RequestInit).body));
    expect(body.birth_date).toBe('1981-03-15');
    expect(body.admitted_at).toBeUndefined();
    expect(body.age).toBe(Number(ageFromBirthDate('1981-03-15', '')));
  });

  it('creates patient and navigates to detail', async () => {
    const fetchMock = vi.fn().mockImplementation(async (url: string) => {
      if (String(url).includes('diagnosis-catalog')) {
        return {
          ok: true,
          status: 200,
          json: async () => ({ items: ['F32.1'] }),
        };
      }
      return {
        ok: true,
        status: 200,
        json: async () => ({
          id: 'new-patient-id',
          patient_number: '45',
          first_name: 'Anna',
          last_name: 'Test',
          care_setting: 'stationaer',
          primary_diagnosis: 'F32.1',
          age: 45,
          sex: 'f',
          diagnoses: ['F32.1'],
          medications: [],
          waves: [{ wave_number: 1 }],
        }),
      };
    });
    vi.stubGlobal('fetch', fetchMock);

    const user = userEvent.setup();
    renderCreateFlow();
    await user.type(screen.getByLabelText('Patientennummer *'), '45');
    await user.type(screen.getByLabelText('Vorname *'), 'Anna');
    await user.type(screen.getByLabelText('Name *'), 'Test');
    await user.type(screen.getByLabelText('Hauptdiagnose *'), 'F32.1');
    await user.click(screen.getByRole('button', { name: 'Speichern' }));

    await waitFor(() => {
      expect(screen.getByTestId('patient-detail')).toBeInTheDocument();
    });
    const patientCall = fetchMock.mock.calls.find((call) =>
      String(call[0]).includes('/graph/patients'),
    );
    expect(patientCall).toBeTruthy();
    expect((patientCall?.[1] as RequestInit).method).toBe('POST');
  });

  it('sends birth date and admission date as entered', async () => {
    const fetchMock = vi.fn().mockImplementation(async (url: string) => {
      if (String(url).includes('diagnosis-catalog')) {
        return { ok: true, status: 200, json: async () => ({ items: ['F32.1'] }) };
      }
      return {
        ok: true,
        status: 200,
        json: async () => ({
          id: 'new-patient-id',
          patient_number: '45',
          first_name: 'Anna',
          last_name: 'Test',
          care_setting: 'stationaer',
          primary_diagnosis: 'F32.1',
          birth_date: '1981-03-15',
          admitted_at: '2026-11-29T11:00:00.000Z',
          age: 45,
          sex: 'f',
          diagnoses: ['F32.1'],
          medications: [],
          waves: [],
        }),
      };
    });
    vi.stubGlobal('fetch', fetchMock);

    const user = userEvent.setup();
    renderCreateFlow();
    await user.type(screen.getByLabelText('Patientennummer *'), '45');
    await user.type(screen.getByLabelText('Vorname *'), 'Anna');
    await user.type(screen.getByLabelText('Name *'), 'Test');
    await user.type(screen.getByLabelText('Hauptdiagnose *'), 'F32.1');
    fireEvent.change(screen.getByLabelText('Geburtsdatum'), { target: { value: '1981-03-15' } });
    fireEvent.change(screen.getByLabelText('Aufnahmedatum'), { target: { value: '2026-11-29' } });
    expect(screen.getByLabelText('Alter')).toHaveValue('45');
    await user.selectOptions(screen.getByLabelText('Geschlecht'), 'f');
    await user.click(screen.getByRole('button', { name: 'Speichern' }));

    await waitFor(() => {
      expect(screen.getByTestId('patient-detail')).toBeInTheDocument();
    });
    const patientCall = fetchMock.mock.calls.find((call) =>
      String(call[0]).includes('/graph/patients'),
    );
    const body = JSON.parse(String((patientCall?.[1] as RequestInit).body));
    expect(body.birth_date).toBe('1981-03-15');
    expect(body.admitted_at.startsWith('2026-11-29')).toBe(true);
    expect(body.birth_date).not.toBe(body.admitted_at.slice(0, 10));
    expect(body.age).toBe(45);
    expect(body.sex).toBe('f');
    expect(body.patient_number).toBe('45');
    expect(body.first_name).toBe('Anna');
    expect(body.last_name).toBe('Test');
    expect(body.primary_diagnosis).toBe('F32.1');
    expect(body.diagnosis_entries).toEqual([
      expect.objectContaining({ kind: 'primary', text: 'F32.1' }),
    ]);
  });

  it('sends one primary and secondary diagnoses', async () => {
    const fetchMock = vi.fn().mockImplementation(async (url: string) => {
      if (String(url).includes('diagnosis-catalog')) {
        return {
          ok: true,
          status: 200,
          json: async () => ({ items: ['F32.1', 'F33.1', 'K50.0'] }),
        };
      }
      return {
        ok: true,
        status: 200,
        json: async () => ({ id: 'new-patient-id', waves: [] }),
      };
    });
    vi.stubGlobal('fetch', fetchMock);
    const user = userEvent.setup();
    renderCreateFlow();
    await user.type(screen.getByLabelText('Patientennummer *'), '45');
    await user.type(screen.getByLabelText('Vorname *'), 'Anna');
    await user.type(screen.getByLabelText('Name *'), 'Test');
    await user.type(screen.getByLabelText('Hauptdiagnose *'), 'F32.1');
    expect(
      screen.queryByRole('button', { name: 'Hauptdiagnose hinzufügen' }),
    ).not.toBeInTheDocument();
    await user.type(screen.getByLabelText('Nebendiagnose organisch'), 'K50.0');
    await user.click(screen.getByRole('button', { name: 'Nebendiagnose psychisch hinzufügen' }));
    await user.type(screen.getByLabelText('Nebendiagnose psychisch'), 'F33.1');
    await user.click(screen.getByRole('button', { name: 'Speichern' }));
    await waitFor(() => {
      expect(screen.getByTestId('patient-detail')).toBeInTheDocument();
    });
    const patientCall = fetchMock.mock.calls.find((call) =>
      String(call[0]).includes('/graph/patients'),
    );
    const body = JSON.parse(String((patientCall?.[1] as RequestInit).body));
    expect(body.diagnosis_entries.map((entry: { text: string }) => entry.text)).toEqual([
      'F32.1',
      'K50.0',
      'F33.1',
    ]);
    expect(body.primary_diagnosis).toBe('F32.1');
  });

  it('rejects a birth date that is not before the admission date', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => ({ items: ['F32.1'] }),
      }),
    );
    const user = userEvent.setup();
    renderCreateFlow();
    await user.type(screen.getByLabelText('Patientennummer *'), '45');
    await user.type(screen.getByLabelText('Vorname *'), 'Anna');
    await user.type(screen.getByLabelText('Name *'), 'Test');
    await user.type(screen.getByLabelText('Hauptdiagnose *'), 'F32.1');
    fireEvent.change(screen.getByLabelText('Geburtsdatum'), { target: { value: '2026-11-29' } });
    fireEvent.change(screen.getByLabelText('Aufnahmedatum'), { target: { value: '2026-11-29' } });
    const form = screen.getByLabelText('Geburtsdatum').closest('form');
    expect(form).not.toBeNull();
    form!.noValidate = true;
    fireEvent.submit(form!);
    expect(
      await screen.findByText('Geburtsdatum muss vor dem Aufnahmedatum liegen.'),
    ).toBeInTheDocument();
  });
});
