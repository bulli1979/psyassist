import { screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { renderWithAuth } from '../test/test-utils';
import { GroupsListPage } from './GroupsListPage';

const fetchGroups = vi.fn();

vi.mock('../api/admin', async () => {
  const actual = await vi.importActual('../api/admin');
  return {
    ...actual,
    fetchGroups: (...args: unknown[]) => fetchGroups(...args),
  };
});

function renderPage() {
  return renderWithAuth(
    <MemoryRouter initialEntries={['/admin/gruppen']}>
      <Routes>
        <Route path="/admin/gruppen" element={<GroupsListPage />} />
        <Route path="/admin/gruppen/:id" element={<div>Detail-Seite</div>} />
      </Routes>
    </MemoryRouter>,
  );
}

describe('GroupsListPage', () => {
  beforeEach(() => {
    fetchGroups.mockReset();
    fetchGroups.mockResolvedValue({
      items: [
        {
          id: 'g1',
          name: 'Gruppe Schmerzfokus',
          care_setting: 'stationaer',
          therapy_ids: ['t1'],
          assignment_params: ['funktion'],
        },
      ],
    });
  });

  it('zeigt schlanke Liste mit Öffnen-Link, ohne Formular', async () => {
    renderPage();
    expect(await screen.findByRole('heading', { name: 'Gruppen' })).toBeInTheDocument();
    expect(screen.getByText('Gruppe Schmerzfokus')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Öffnen' })).toHaveAttribute(
      'href',
      '/admin/gruppen/g1',
    );
    expect(screen.queryByRole('button', { name: 'Gruppe anlegen' })).not.toBeInTheDocument();
    expect(screen.queryByRole('checkbox')).not.toBeInTheDocument();
  });
});
