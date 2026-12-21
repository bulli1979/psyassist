import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { renderWithAuth } from '../test/test-utils';
import { GroupSocioPanel } from './GroupSocioPanel';

const fetchGroupSocioContext = vi.fn();
const createSocioSession = vi.fn();

vi.mock('../api/admin', async () => {
  const actual = await vi.importActual('../api/admin');
  return {
    ...actual,
    fetchGroupSocioContext: (...args: unknown[]) => fetchGroupSocioContext(...args),
    createSocioSession: (...args: unknown[]) => createSocioSession(...args),
  };
});

function renderPanel() {
  return renderWithAuth(
    <MemoryRouter initialEntries={['/admin/gruppen/g1']}>
      <Routes>
        <Route path="/admin/gruppen/:id" element={<GroupSocioPanel groupId="g1" />} />
        <Route path="/admin/sozio/:sessionId" element={<div data-testid="socio-session">Lauf</div>} />
      </Routes>
    </MemoryRouter>,
  );
}

describe('GroupSocioPanel', () => {
  beforeEach(() => {
    fetchGroupSocioContext.mockReset();
    createSocioSession.mockReset();
    fetchGroupSocioContext.mockResolvedValue({
      group: { id: 'g1', name: 'Gruppe A', care_setting: 'stationaer' },
      therapies: [{ id: 't1', name: 'Schmerztherapie' }],
      all_therapies: [{ id: 't1', name: 'Schmerztherapie' }],
      rows: [
        { person_id: 'p1', kind: 'patient', name: 'Anna Test', patient_number: '77' },
        { person_id: 'th1', kind: 'therapist', name: 'Dr. Holm' },
      ],
      sessions: [],
    });
  });

  it('startet ein Soziogramm für Patienten und Therapeuten', async () => {
    const user = userEvent.setup();
    createSocioSession.mockResolvedValue({ id: 's1' });
    renderPanel();
    expect(await screen.findByRole('heading', { name: 'Soziogramm' })).toBeInTheDocument();
    expect(screen.getByText(/Anna Test/)).toBeInTheDocument();
    expect(screen.getByText(/Dr. Holm/)).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Soziogramm starten' }));
    await waitFor(() => expect(createSocioSession).toHaveBeenCalled());
    expect(createSocioSession.mock.calls[0][0]).toBe('g1');
    expect(createSocioSession.mock.calls[0][1]).toMatchObject({ therapy_id: 't1' });
    expect(await screen.findByTestId('socio-session')).toBeInTheDocument();
  });
});
