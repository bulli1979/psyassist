import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { renderWithAuth } from '../test/test-utils';
import { TherapiesAdminPage } from './TherapiesAdminPage';

const fetchTherapies = vi.fn();
const createTherapy = vi.fn();

vi.mock('../api/admin', async () => {
  const actual = await vi.importActual('../api/admin');
  return {
    ...actual,
    fetchTherapies: (...args: unknown[]) => fetchTherapies(...args),
    createTherapy: (...args: unknown[]) => createTherapy(...args),
    deleteTherapy: vi.fn(),
  };
});

function renderPage() {
  return renderWithAuth(
    <MemoryRouter initialEntries={['/admin/therapien']}>
      <Routes>
        <Route path="/admin/therapien" element={<TherapiesAdminPage />} />
      </Routes>
    </MemoryRouter>,
  );
}

describe('TherapiesAdminPage', () => {
  beforeEach(() => {
    fetchTherapies.mockReset();
    createTherapy.mockReset();
    fetchTherapies.mockResolvedValue({ items: [] });
  });

  it('legt eine Therapie an', async () => {
    const user = userEvent.setup();
    createTherapy.mockImplementation(async () => {
      fetchTherapies.mockResolvedValue({ items: [{ id: 't1', name: 'Schmerztherapie' }] });
      return { id: 't1', name: 'Schmerztherapie' };
    });

    renderPage();
    expect(await screen.findByRole('heading', { name: 'Therapien' })).toBeInTheDocument();

    await user.type(screen.getByPlaceholderText(/Schmerztherapie/i), 'Schmerztherapie');
    await user.click(screen.getByRole('button', { name: 'Therapie anlegen' }));

    await waitFor(() =>
      expect(createTherapy).toHaveBeenCalledWith('Schmerztherapie', expect.any(Function)),
    );
    expect(await screen.findByText('Schmerztherapie')).toBeInTheDocument();
  });
});
