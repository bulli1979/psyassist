import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { renderWithAuth } from '../test/test-utils';
import { WavePlanAdminPage } from './WavePlanAdminPage';

const fetchWavePlan = vi.fn();
const saveWavePlan = vi.fn();

vi.mock('../api/admin', () => ({
  fetchWavePlan: (...args: unknown[]) => fetchWavePlan(...args),
  saveWavePlan: (...args: unknown[]) => saveWavePlan(...args),
}));

function renderPage() {
  return renderWithAuth(
    <MemoryRouter initialEntries={['/admin/messzeitpunkte']}>
      <Routes>
        <Route path="/admin/messzeitpunkte" element={<WavePlanAdminPage />} />
      </Routes>
    </MemoryRouter>,
  );
}

describe('WavePlanAdminPage', () => {
  beforeEach(() => {
    fetchWavePlan.mockReset();
    saveWavePlan.mockReset();
    fetchWavePlan.mockResolvedValue({
      source: 'seed',
      assignable_status: 'active',
      questionnaires: [
        { id: 'jipsi', title: 'GIPSY / JIPSI', status: 'active' },
        { id: 'screening', title: 'Screening', status: 'active' },
      ],
      plan: {
        version: 1,
        open_days: 4,
        waves: [
          { wave_number: 1, label: 'vor Aufnahme', questionnaire_ids: ['jipsi', 'screening'] },
          { wave_number: 2, label: 'bei Aufnahme', questionnaire_ids: ['jipsi', 'screening'] },
          { wave_number: 3, label: '2 Wochen', questionnaire_ids: ['jipsi'] },
          { wave_number: 4, label: '5 Wochen', questionnaire_ids: [] },
          { wave_number: 5, label: '8 Wochen', questionnaire_ids: ['screening'] },
          { wave_number: 6, label: '6 Monate', questionnaire_ids: ['jipsi'] },
        ],
      },
    });
  });

  it('lädt Wellen und speichert Zuordnung', async () => {
    const user = userEvent.setup();
    saveWavePlan.mockResolvedValue({
      source: 'override',
      questionnaires: [
        { id: 'jipsi', title: 'GIPSY / JIPSI', status: 'active' },
        { id: 'screening', title: 'Screening', status: 'active' },
      ],
      plan: {
        version: 1,
        open_days: 4,
        waves: [
          { wave_number: 1, label: 'vor Aufnahme', questionnaire_ids: ['jipsi'] },
          { wave_number: 2, label: 'bei Aufnahme', questionnaire_ids: ['jipsi', 'screening'] },
          { wave_number: 3, label: '2 Wochen', questionnaire_ids: ['jipsi'] },
          { wave_number: 4, label: '5 Wochen', questionnaire_ids: [] },
          { wave_number: 5, label: '8 Wochen', questionnaire_ids: ['screening'] },
          { wave_number: 6, label: '6 Monate', questionnaire_ids: ['jipsi'] },
        ],
      },
    });

    renderPage();
    expect(
      await screen.findByRole('heading', { name: 'Messzeitpunkte je Aufenthaltsform' }),
    ).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'MZ 1: vor Aufnahme' })).toBeInTheDocument();

    await user.click(document.getElementById('wave-1-screening') as HTMLInputElement);
    await user.click(screen.getByRole('button', { name: 'Speichern' }));

    await waitFor(() => {
      expect(saveWavePlan).toHaveBeenCalled();
    });
    const body = saveWavePlan.mock.calls[0][0];
    expect(body.waves[0].questionnaire_ids).toEqual(['jipsi']);
    expect(
      await screen.findByText(/Bestehende Patientenwellen bleiben unverändert/i),
    ).toBeInTheDocument();
  });
});
