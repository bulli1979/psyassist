import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ChatPage } from './ChatPage';
import { renderWithAuth } from '../test/test-utils';

describe('ChatPage', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('sends a message and shows reply with citations', async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({
        reply: 'Antwort aus dem RAG',
        citations: [{ title: 'Studie A', snippet: ' relevanter Auszug' }],
      }),
    });
    vi.stubGlobal('fetch', fetchMock);

    const user = userEvent.setup();
    renderWithAuth(<ChatPage />);

    await user.type(screen.getByLabelText('Nachricht'), 'Wie ist der Verlauf?');
    await user.click(screen.getByRole('button', { name: 'Senden' }));

    expect(await screen.findByText('Wie ist der Verlauf?')).toBeInTheDocument();
    expect(await screen.findByText('Antwort aus dem RAG')).toBeInTheDocument();
    expect(screen.getByText('Studie A')).toBeInTheDocument();
    expect(screen.getByText(/relevanter Auszug/)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Studie A' })).not.toBeInTheDocument();

    await waitFor(() => expect(fetchMock).toHaveBeenCalled());
    const [, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(JSON.parse(String(init.body))).toEqual({ message: 'Wie ist der Verlauf?' });
  });

  it('renders an assistant reply as markdown', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => ({
          reply: '## Patient 1\n\n- **Funktion:** 39.1',
        }),
      }),
    );

    const user = userEvent.setup();
    renderWithAuth(<ChatPage />);
    await user.type(screen.getByLabelText('Nachricht'), 'Patient 1');
    await user.click(screen.getByRole('button', { name: 'Senden' }));

    expect(await screen.findByRole('heading', { name: 'Patient 1' })).toBeInTheDocument();
    expect(screen.getByText('Funktion:').tagName).toBe('STRONG');
    expect(screen.getByRole('listitem')).toHaveTextContent('Funktion: 39.1');
  });

  it('renders a named patient source as a link', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => ({
          reply: 'Patient 1',
          citations: [
            {
              title: 'Patient 1 · Messzeitpunkt 2 · Befragung',
              patient_id: 'pt-csv-1',
              document: 'pt-csv-1/befragung-mz-2.pdf',
              href: '/graph/patients/pt-csv-1/documents/befragung-mz-2.pdf',
            },
          ],
        }),
      }),
    );

    const user = userEvent.setup();
    renderWithAuth(<ChatPage />);
    await user.type(screen.getByLabelText('Nachricht'), 'Patient 1');
    await user.click(screen.getByRole('button', { name: 'Senden' }));

    expect(
      await screen.findByRole('button', { name: 'Patient 1 · Messzeitpunkt 2 · Befragung' }),
    ).toBeInTheDocument();
  });

  it('shows error when chat request fails', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: false,
        status: 500,
        statusText: 'Error',
        text: async () => 'Chat kaputt',
      }),
    );

    const user = userEvent.setup();
    renderWithAuth(<ChatPage />);
    await user.type(screen.getByLabelText('Nachricht'), 'Test');
    await user.click(screen.getByRole('button', { name: 'Senden' }));

    expect(await screen.findByText('Chat kaputt')).toBeInTheDocument();
  });
});
