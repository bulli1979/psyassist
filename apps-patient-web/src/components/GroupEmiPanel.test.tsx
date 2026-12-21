import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { renderWithAuth } from '../test/test-utils';
import { GroupEmiPanel } from './GroupEmiPanel';

const fetchGroupEmiContext = vi.fn();
const createEmiSession = vi.fn();

vi.mock('../api/admin', async () => {
  const actual = await vi.importActual('../api/admin');
  return {
    ...actual,
    fetchGroupEmiContext: (...args: unknown[]) => fetchGroupEmiContext(...args),
    createEmiSession: (...args: unknown[]) => createEmiSession(...args),
  };
});

function renderPanel() {
  return renderWithAuth(
    <MemoryRouter initialEntries={['/admin/gruppen/g1']}>
      <Routes>
        <Route path="/admin/gruppen/:id" element={<GroupEmiPanel groupId="g1" />} />
        <Route path="/admin/emi/:sessionId" element={<div data-testid="emi-session">Lauf</div>} />
      </Routes>
    </MemoryRouter>,
  );
}

describe('GroupEmiPanel', () => {
  beforeEach(() => {
    fetchGroupEmiContext.mockReset();
    createEmiSession.mockReset();
    fetchGroupEmiContext.mockResolvedValue({
      group: {
        id: 'g1',
        name: 'Gruppe A',
        care_setting: 'stationaer',
        therapy_ids: ['t1'],
        assignment_params: [],
      },
      therapies: [{ id: 't1', name: 'Schmerztherapie' }],
      all_therapies: [{ id: 't1', name: 'Schmerztherapie' }],
      members: [{ id: 'pat1', display_name: 'Anna Test', patient_number: '77' }],
      sessions: [],
    });
  });

  it('startet EMI-Lauf mit Therapie', async () => {
    const user = userEvent.setup();
    createEmiSession.mockResolvedValue({
      id: 'emi1',
      group_id: 'g1',
      group_name: 'Gruppe A',
      therapy_id: 't1',
      therapy_name: 'Schmerztherapie',
      session_date: '2026-11-21',
      status: 'in_progress',
      participants: [],
      completed_count: 0,
      participant_count: 1,
    });

    renderPanel();
    expect(
      await screen.findByRole('heading', { name: 'EMI / Gruppenbewertung' }),
    ).toBeInTheDocument();
    expect(screen.getByText(/Anna Test/)).toBeInTheDocument();
    expect(screen.queryByText(/Therapeut/i)).not.toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'EMI-Lauf starten' }));

    await waitFor(() => expect(createEmiSession).toHaveBeenCalled());
    expect(createEmiSession.mock.calls[0][0]).toBe('g1');
    expect(createEmiSession.mock.calls[0][1]).toMatchObject({
      therapy_id: 't1',
    });
    expect(createEmiSession.mock.calls[0][1].therapist_id).toBeUndefined();
    expect(await screen.findByTestId('emi-session')).toBeInTheDocument();
  });
});
