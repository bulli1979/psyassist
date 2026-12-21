import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { SettingsPage } from './SettingsPage';
import { renderWithAuth } from '../test/test-utils';

const SETTINGS_PAYLOAD = {
  storage: {
    data: { strategy: 'local', local: { path: '/data' } },
    vector: { strategy: 'qdrant', qdrant: { collection: 'prom' } },
    graph: { strategy: 'neo4j' },
    documents: { strategy: 's3' },
  },
  ingest: {
    embedding: { provider: 'sentence_transformers', model: 'Qwen/Qwen3-Embedding-4B' },
    sources: {
      local_db: { enabled: true },
      local_files: { enabled: false },
    },
  },
};

describe('SettingsPage', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('loads ingest sources and storage strategies', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => SETTINGS_PAYLOAD,
      }),
    );
    renderWithAuth(<SettingsPage />);
    expect(await screen.findByText('Ingest-Quellen')).toBeInTheDocument();
    expect(screen.getByText(/Qwen\/Qwen3-Embedding-4B/)).toBeInTheDocument();
    expect(screen.getByText(/Survey-App \(lokale Sessions\)/)).toBeInTheDocument();
    expect(screen.queryByText(/LimeSurvey/i)).not.toBeInTheDocument();
    expect(screen.getByText('Speicher-Strategien (nur Anzeige)')).toBeInTheDocument();
    expect(screen.getByText('local')).toBeInTheDocument();
    expect(screen.getByText(/CSV \/ JSON hochladen/)).toBeInTheDocument();
  });

  it('saves ingest settings via PATCH', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce({
        ok: true,
        status: 200,
        json: async () => SETTINGS_PAYLOAD,
      })
      .mockResolvedValueOnce({
        ok: true,
        status: 200,
        json: async () => SETTINGS_PAYLOAD,
      });
    vi.stubGlobal('fetch', fetchMock);

    const user = userEvent.setup();
    renderWithAuth(<SettingsPage />);
    await screen.findByText('Ingest-Quellen');
    await user.click(screen.getByRole('button', { name: 'Einstellungen speichern' }));

    expect(await screen.findByText('Ingest-Einstellungen gespeichert.')).toBeInTheDocument();
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));
    const [, patchInit] = fetchMock.mock.calls[1] as [string, RequestInit];
    expect(patchInit.method).toBe('PATCH');
    const body = JSON.parse(String(patchInit.body));
    expect(body.ingest.sources.local_db.enabled).toBe(true);
    expect(body.ingest.sources.limesurvey).toBeUndefined();
    expect(body.ingest.embedding.model).toBe('Qwen/Qwen3-Embedding-4B');
  });

  it('uploads a chosen CSV file', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce({
        ok: true,
        status: 200,
        json: async () => SETTINGS_PAYLOAD,
      })
      .mockResolvedValueOnce({
        ok: true,
        status: 200,
        json: async () => ({
          source: 'upload',
          status: 'ok',
          file: 'prom.csv',
          upserted: 2,
        }),
      });
    vi.stubGlobal('fetch', fetchMock);

    const user = userEvent.setup();
    renderWithAuth(<SettingsPage />);
    await screen.findByText(/CSV \/ JSON hochladen/);

    const file = new File(['id;PAF11T0\n1;5\n'], 'prom.csv', { type: 'text/csv' });
    const input = screen.getByLabelText('Datei wählen');
    await user.upload(input, file);
    await user.click(screen.getByRole('button', { name: 'Datei hochladen & importieren' }));

    expect(await screen.findByText(/Datei „prom.csv“ importiert/)).toBeInTheDocument();
    expect(screen.getByText(/"upserted": 2/)).toBeInTheDocument();
    const [, uploadInit] = fetchMock.mock.calls[1] as [string, RequestInit];
    expect(uploadInit.method).toBe('POST');
    expect(uploadInit.body).toBeInstanceOf(FormData);
  });

  it('runs local_db ingest', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce({
        ok: true,
        status: 200,
        json: async () => SETTINGS_PAYLOAD,
      })
      .mockResolvedValueOnce({
        ok: true,
        status: 200,
        json: async () => ({
          embedding_model: 'hash',
          results: [{ source: 'local_db', status: 'ok', upserted: 2 }],
        }),
      });
    vi.stubGlobal('fetch', fetchMock);

    const user = userEvent.setup();
    renderWithAuth(<SettingsPage />);
    await screen.findByText('Ingest-Quellen');
    await user.click(screen.getByRole('button', { name: 'Survey-App jetzt importieren' }));

    expect(await screen.findByText('Import abgeschlossen.')).toBeInTheDocument();
    expect(screen.getByText(/"upserted": 2/)).toBeInTheDocument();
    const [, runInit] = fetchMock.mock.calls[1] as [string, RequestInit];
    expect(runInit.method).toBe('POST');
    expect(JSON.parse(String(runInit.body)).sources).toEqual(['local_db']);
  });
});
