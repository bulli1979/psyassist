import { render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { forgetWaveCode, rememberWaveCode } from '../waveCode';
import { WaveQuestionnairesPage } from './WaveQuestionnairesPage';

const ACCESS = {
  access_code: 'ABCDEFGHJK',
  wave_number: 1,
  label: 'vor Aufnahme',
  window_open: true,
  window_state: 'open',
  all_done: false,
  valid_from: '2026-01-01T00:00:00Z',
  valid_until: '2026-01-05T00:00:00Z',
  questionnaires: [
    {
      questionnaire_id: 'jipsi',
      title: 'GIPSY / JIPSI',
      file: 'jipsi.v1.json',
      session_uuid: 's1',
      status: 'draft',
      fillable: true,
    },
    {
      questionnaire_id: 'screening',
      title: 'Screening',
      file: 'screening.v1.json',
      session_uuid: 's2',
      status: 'completed',
      fillable: false,
    },
  ],
};

function renderMine() {
  rememberWaveCode('ABCDEFGHJK');
  return render(
    <MemoryRouter initialEntries={['/meine']}>
      <Routes>
        <Route path="/meine" element={<WaveQuestionnairesPage />} />
        <Route path="/s/:uuid" element={<p>Session</p>} />
        <Route path="/code" element={<p>Code</p>} />
      </Routes>
    </MemoryRouter>,
  );
}

describe('WaveQuestionnairesPage', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    forgetWaveCode();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    forgetWaveCode();
  });

  it('listet offene Fragebögen und graut erledigte aus', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => ACCESS,
        text: async () => '',
      }),
    );
    renderMine();
    expect(await screen.findByText('GIPSY / JIPSI')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /GIPSY/i })).toHaveAttribute(
      'href',
      '/s/s1?from=ABCDEFGHJK',
    );
    expect(screen.getByText(/Screening/)).toBeInTheDocument();
    expect(screen.getByText(/erledigt/)).toBeInTheDocument();
    expect(screen.queryByRole('link', { name: /Screening/i })).not.toBeInTheDocument();
  });

  it('zeigt gesperrtes Fenster', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => ({
          ...ACCESS,
          window_open: false,
          window_state: 'not_yet',
          release_message: 'Noch nicht freigegeben.',
          questionnaires: [],
        }),
        text: async () => '',
      }),
    );
    renderMine();
    expect(await screen.findByText(/Noch nicht freigegeben/i)).toBeInTheDocument();
  });

  it('zeigt den Hinweis wenn alle Bögen erledigt sind', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => ({
          ...ACCESS,
          all_done: true,
          questionnaires: [
            {
              questionnaire_id: 'jipsi',
              title: 'GIPSY / JIPSI',
              session_uuid: 's1',
              status: 'completed',
              fillable: false,
            },
          ],
        }),
        text: async () => '',
      }),
    );
    renderMine();
    expect(
      await screen.findByText(/Alle Fragebögen dieses Messzeitpunkts sind ausgefüllt/i),
    ).toBeInTheDocument();
    expect(screen.getByText(/erledigt/)).toBeInTheDocument();
  });
});
