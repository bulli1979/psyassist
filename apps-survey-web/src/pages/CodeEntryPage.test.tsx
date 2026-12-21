import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { render } from '@testing-library/react';
import { CodeEntryPage } from './CodeEntryPage';
import { forgetWaveCode, readWaveCode, rememberWaveCode } from '../waveCode';

const BASE = 'http://localhost:8080';

function renderPage() {
  return render(
    <MemoryRouter initialEntries={['/code']}>
      <Routes>
        <Route path="/code" element={<CodeEntryPage />} />
        <Route path="/meine" element={<p>Liste</p>} />
      </Routes>
    </MemoryRouter>,
  );
}

describe('wave code cookie', () => {
  beforeEach(() => {
    forgetWaveCode();
  });

  it('merkt und liest den Wellen-Code', () => {
    rememberWaveCode('ABCDEFGHJK');
    expect(readWaveCode()).toBe('ABCDEFGHJK');
    expect(document.cookie).toContain('prom_wave_code=ABCDEFGHJK');
  });
});

describe('CodeEntryPage', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    forgetWaveCode();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    forgetWaveCode();
  });

  it('validiert zu kurze Codes lokal', async () => {
    const user = userEvent.setup();
    renderPage();
    await user.type(screen.getByLabelText('Zugangscode'), 'AB');
    await user.click(screen.getByRole('button', { name: 'Weiter' }));
    expect(await screen.findByText(/10-Zeichen-Code/i)).toBeInTheDocument();
  });

  it('navigiert nach erfolgreichem Access', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => ({
          access_code: 'ABCDEFGHJK',
          wave_number: 1,
          label: 'vor Aufnahme',
          window_open: true,
          questionnaires: [],
          all_done: false,
          valid_from: '2026-01-01T00:00:00Z',
          valid_until: '2026-01-05T00:00:00Z',
        }),
        text: async () => '',
      }),
    );
    const user = userEvent.setup();
    renderPage();
    await user.type(screen.getByLabelText('Zugangscode'), 'abcdefghjk');
    await user.click(screen.getByRole('button', { name: 'Weiter' }));
    expect(await screen.findByText('Liste')).toBeInTheDocument();
    expect(readWaveCode()).toBe('ABCDEFGHJK');
    await waitFor(() => {
      expect(fetch).toHaveBeenCalledWith(
        `${BASE}/survey/access`,
        expect.objectContaining({ method: 'POST' }),
      );
    });
  });

  it('zeigt Fehler bei unbekanntem Code', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: false,
        status: 404,
        statusText: 'Not Found',
        text: async () => 'unbekannt',
        json: async () => ({ detail: 'unbekannt' }),
      }),
    );
    const user = userEvent.setup();
    renderPage();
    await user.type(screen.getByLabelText('Zugangscode'), 'ZZZZZZZZZZ');
    await user.click(screen.getByRole('button', { name: 'Weiter' }));
    expect(await screen.findByText(/Code unbekannt/i)).toBeInTheDocument();
  });
});
