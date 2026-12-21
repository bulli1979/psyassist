import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { renderWithAuth } from '../test/test-utils';
import { GroupDetailPage } from './GroupDetailPage';

const fetchTherapies = vi.fn();
const fetchGroups = vi.fn();
const fetchAssignmentParams = vi.fn();
const createGroup = vi.fn();
const updateGroup = vi.fn();

vi.mock('../api/admin', async () => {
  const actual = await vi.importActual('../api/admin');
  return {
    ...actual,
    fetchTherapies: (...args: unknown[]) => fetchTherapies(...args),
    fetchGroups: (...args: unknown[]) => fetchGroups(...args),
    fetchAssignmentParams: (...args: unknown[]) => fetchAssignmentParams(...args),
    createGroup: (...args: unknown[]) => createGroup(...args),
    updateGroup: (...args: unknown[]) => updateGroup(...args),
    deleteGroup: vi.fn(),
  };
});

function renderNew() {
  return renderWithAuth(
    <MemoryRouter initialEntries={['/admin/gruppen/neu']}>
      <Routes>
        <Route path="/admin/gruppen/:id" element={<GroupDetailPage />} />
      </Routes>
    </MemoryRouter>,
  );
}

describe('GroupDetailPage', () => {
  beforeEach(() => {
    fetchTherapies.mockReset();
    fetchGroups.mockReset();
    fetchAssignmentParams.mockReset();
    createGroup.mockReset();
    updateGroup.mockReset();
    fetchTherapies.mockResolvedValue({ items: [{ id: 't1', name: 'Schmerztherapie' }] });
    fetchGroups.mockResolvedValue({ items: [] });
    fetchAssignmentParams.mockResolvedValue({
      items: [{ id: 'funktion', title: 'Körperliche Funktion' }],
    });
  });

  it('legt Gruppe auf der Detailseite an', async () => {
    const user = userEvent.setup();
    createGroup.mockResolvedValue({
      id: 'g1',
      name: 'Gruppe Schmerzfokus',
      care_setting: 'stationaer',
      therapy_ids: ['t1'],
      assignment_params: ['funktion'],
    });

    renderNew();
    expect(await screen.findByRole('heading', { name: 'Neue Gruppe' })).toBeInTheDocument();

    await user.type(screen.getByPlaceholderText(/Gruppe Schmerzfokus/i), 'Gruppe Schmerzfokus');
    await user.click(screen.getByRole('checkbox', { name: 'Schmerztherapie' }));
    await user.click(screen.getByRole('checkbox', { name: 'Körperliche Funktion' }));
    await user.click(screen.getByRole('button', { name: 'Gruppe anlegen' }));

    await waitFor(() => expect(createGroup).toHaveBeenCalled());
    expect(createGroup.mock.calls[0][0]).toMatchObject({
      name: 'Gruppe Schmerzfokus',
      therapy_ids: ['t1'],
      assignment_params: ['funktion'],
    });
  });
});
