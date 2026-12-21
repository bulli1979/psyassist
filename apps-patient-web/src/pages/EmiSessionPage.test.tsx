import { fireEvent, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { EmiSessionPage } from './EmiSessionPage';
import { renderWithAuth } from '../test/test-utils';

const session = {
  id: 'emi1',
  group_id: 'g1',
  group_name: 'Gruppe A',
  therapy_id: 't1',
  therapy_name: 'EMI',
  session_date: '2026-11-20',
  group_hour_label: null,
  status: 'in_progress',
  participants: [
    {
      patient_id: 'p1',
      patient_number: '11',
      first_name: 'Mia',
      last_name: 'Kurz',
      status: 'open',
      emi_score: null,
    },
    {
      patient_id: 'p2',
      patient_number: '12',
      first_name: 'Leo',
      last_name: 'Lang',
      status: 'open',
      emi_score: null,
    },
  ],
  completed_count: 0,
  participant_count: 2,
};

describe('EmiSessionPage', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('saves one EMI value for every entered member', async () => {
    const fetchMock = vi.fn().mockImplementation(async (url: string, init?: RequestInit) => {
      if (init?.method === 'PUT' && url.includes('/scores')) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            ...session,
            completed_count: 2,
            participants: session.participants.map((participant) => ({
              ...participant,
              status: 'done',
              emi_score: participant.patient_id === 'p1' ? 5 : 4,
            })),
          }),
        };
      }
      return { ok: true, status: 200, json: async () => session };
    });
    vi.stubGlobal('fetch', fetchMock);
    renderWithAuth(
      <MemoryRouter initialEntries={['/admin/emi/emi1']}>
        <Routes>
          <Route path="/admin/emi/:sessionId" element={<EmiSessionPage />} />
        </Routes>
      </MemoryRouter>,
    );
    expect(
      await screen.findByRole('columnheader', { name: 'Patientennummer' }),
    ).toBeInTheDocument();
    expect(screen.getByText('Mia')).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('EMI-Wert 11'), { target: { value: '5' } });
    fireEvent.change(screen.getByLabelText('EMI-Wert 12'), { target: { value: '4' } });
    await userEvent.setup().click(screen.getByRole('button', { name: 'Speichern' }));
    await waitFor(() => expect(screen.getByText('EMI-Werte gespeichert.')).toBeInTheDocument());
    const saveCall = fetchMock.mock.calls.find(
      (call) => (call[1] as RequestInit | undefined)?.method === 'PUT',
    );
    expect(saveCall).toBeTruthy();
    expect(JSON.parse(String((saveCall?.[1] as RequestInit).body))).toEqual({
      scores: [
        { patient_id: 'p1', emi_score: 5 },
        { patient_id: 'p2', emi_score: 4 },
      ],
    });
  });
});
