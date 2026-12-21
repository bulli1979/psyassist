import { FormEvent, useCallback, useEffect, useRef, useState } from 'react';
import { apiFetch } from '../api/client';
import { useAuth } from '../auth/AuthContext';
import { LoadingStatus, Spinner } from '../components/Spinner';
import type { IngestSettings, SettingsResponse, StorageConcernConfig } from '../types';

function StorageBlock({ title, cfg }: { title: string; cfg?: StorageConcernConfig }) {
  if (!cfg) {
    return null;
  }
  return (
    <div className="storage-block card">
      <h3>{title}</h3>
      <p>
        <strong>Strategie:</strong> {cfg.strategy}
      </p>
      <pre className="code-block">{JSON.stringify(cfg, null, 2)}</pre>
    </div>
  );
}

export function SettingsPage() {
  const { getAccessToken } = useAuth();
  const [settings, setSettings] = useState<SettingsResponse | null>(null);
  const [localDbEnabled, setLocalDbEnabled] = useState(true);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [running, setRunning] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [runResult, setRunResult] = useState<unknown>(null);

  const applyIngest = useCallback((ingest?: IngestSettings) => {
    const src = ingest?.sources;
    setLocalDbEnabled(src?.local_db?.enabled !== false);
  }, []);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiFetch<SettingsResponse>('/settings', { method: 'GET' }, getAccessToken);
      setSettings(data);
      applyIngest(data.ingest);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Laden fehlgeschlagen');
    } finally {
      setLoading(false);
    }
  }, [getAccessToken, applyIngest]);

  useEffect(() => {
    void load();
  }, [load]);

  const saveIngest = async (e: FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setMessage(null);
    setError(null);
    try {
      const ingest: IngestSettings = {
        embedding: {
          ...(settings?.ingest?.embedding || {
            provider: 'sentence_transformers',
            model: 'Qwen/Qwen3-Embedding-4B',
          }),
        },
        sources: {
          local_db: { enabled: localDbEnabled },
        },
      };
      const updated = await apiFetch<SettingsResponse>(
        '/settings',
        { method: 'PATCH', body: JSON.stringify({ ingest }) },
        getAccessToken,
      );
      setSettings(updated);
      applyIngest(updated.ingest);
      setMessage('Ingest-Einstellungen gespeichert.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Speichern fehlgeschlagen');
    } finally {
      setSaving(false);
    }
  };

  const runIngest = async (sources: string[]) => {
    setRunning(true);
    setError(null);
    setMessage(null);
    setRunResult(null);
    try {
      const result = await apiFetch<unknown>(
        '/ingest/run',
        { method: 'POST', body: JSON.stringify({ sources }) },
        getAccessToken,
      );
      setRunResult(result);
      setMessage('Import abgeschlossen.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Import fehlgeschlagen');
    } finally {
      setRunning(false);
    }
  };

  const uploadFile = async () => {
    if (!selectedFile) {
      setError('Bitte zuerst eine CSV- oder JSON-Datei wählen.');
      return;
    }
    setUploading(true);
    setError(null);
    setMessage(null);
    setRunResult(null);
    try {
      const form = new FormData();
      form.append('file', selectedFile);
      const result = await apiFetch<unknown>(
        '/ingest/upload',
        { method: 'POST', body: form },
        getAccessToken,
      );
      setRunResult(result);
      setMessage(`Datei „${selectedFile.name}“ importiert.`);
      setSelectedFile(null);
      if (fileInputRef.current) {
        fileInputRef.current.value = '';
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Upload fehlgeschlagen');
    } finally {
      setUploading(false);
    }
  };

  if (loading) {
    return <LoadingStatus>Einstellungen werden geladen…</LoadingStatus>;
  }

  const embeddingModel = settings?.ingest?.embedding?.model || 'Qwen/Qwen3-Embedding-4B';
  const busy = running || uploading;

  return (
    <div className="settings-layout">
      {error && <p className="error-text">{error}</p>}
      {message && <p className="success-text">{message}</p>}

      <section className="card">
        <h2>Embedding (Vector-DB)</h2>
        <p className="muted">
          Lokal über Ollama: Embeddings <code>{embeddingModel}</code>, Chat-LLM aus Env (
          <code>LLM_MODEL</code>). Query und Dokumente nutzen dasselbe Embedding.
        </p>
      </section>

      <section className="card">
        <h2>Ingest-Quellen</h2>
        <p className="muted">
          Primärquelle ist die <strong>Survey-App</strong> (abgeschlossene Sessions). Optional:
          einmaliger CSV/JSON-Upload für Migrationen.
        </p>

        <form onSubmit={(e) => void saveIngest(e)}>
          <fieldset className="source-fieldset">
            <legend>Survey-App (lokale Sessions)</legend>
            <label className="check-row">
              <input
                type="checkbox"
                checked={localDbEnabled}
                onChange={(e) => setLocalDbEnabled(e.target.checked)}
              />
              Abgeschlossene Survey-Sessions in die Vector-DB übernehmen
            </label>
            <p className="muted">
              Liest completed Sessions inkl. Antworten/Metriken aus dem App-Data-Store (Wellen,
              Codes, Scoring).
            </p>
          </fieldset>

          <fieldset className="source-fieldset">
            <legend>CSV / JSON hochladen (Migration)</legend>
            <div className="field">
              <label htmlFor="upload_file">Datei wählen</label>
              <input
                id="upload_file"
                ref={fileInputRef}
                type="file"
                accept=".csv,.json,text/csv,application/json"
                onChange={(e) => setSelectedFile(e.target.files?.[0] ?? null)}
              />
            </div>
            {selectedFile && (
              <p className="muted">
                Gewählt: <strong>{selectedFile.name}</strong> (
                {Math.max(1, Math.round(selectedFile.size / 1024))} KB)
              </p>
            )}
            <p className="muted">
              Excel zuvor als CSV (UTF-8) speichern. Trenner <code>;</code> oder <code>,</code>.
              Spaltenköpfe als Codes (<code>PAF11T0</code>) oder deutsche Labels. Der Import legt
              Patienten, Befragungen und PDFs an und indexiert danach die RAG-Vektoren. Aktuell fest
              auf die ersten 90 Patienten begrenzt.
            </p>
            <div className="form-actions">
              <button
                type="button"
                className="btn btn-primary"
                disabled={busy || !selectedFile}
                aria-busy={uploading || undefined}
                onClick={() => void uploadFile()}
              >
                {uploading && <Spinner />}
                Datei hochladen &amp; importieren
              </button>
            </div>
          </fieldset>

          <div className="form-actions">
            <button
              type="submit"
              className="btn btn-primary"
              disabled={saving}
              aria-busy={saving || undefined}
            >
              {saving && <Spinner />}
              Einstellungen speichern
            </button>
            <button type="button" className="btn btn-secondary" onClick={() => void load()}>
              Neu laden
            </button>
          </div>
        </form>

        <div className="form-actions ingest-actions">
          <button
            type="button"
            className="btn btn-primary"
            disabled={busy}
            aria-busy={running || undefined}
            onClick={() => void runIngest(['local_db'])}
          >
            {running && <Spinner />}
            Survey-App jetzt importieren
          </button>
        </div>

        {runResult != null && (
          <pre className="code-block">{JSON.stringify(runResult, null, 2)}</pre>
        )}
      </section>

      <section>
        <h2>Speicher-Strategien (nur Anzeige)</h2>
        <div className="storage-grid">
          <StorageBlock title="App-Daten" cfg={settings?.storage?.data} />
          <StorageBlock title="Vektoren (RAG)" cfg={settings?.storage?.vector} />
          <StorageBlock title="Knowledge Graph" cfg={settings?.storage?.graph} />
          <StorageBlock title="Dokumente" cfg={settings?.storage?.documents} />
        </div>
      </section>
    </div>
  );
}
