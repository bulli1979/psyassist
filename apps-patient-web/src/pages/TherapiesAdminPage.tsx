import { FormEvent, useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { createTherapy, deleteTherapy, fetchTherapies, type Therapy } from '../api/admin';
import { useAuth } from '../auth/AuthContext';
import { LoadingStatus, Spinner } from '../components/Spinner';

export function TherapiesAdminPage() {
  const { getAccessToken } = useAuth();
  const [therapies, setTherapies] = useState<Therapy[]>([]);
  const [name, setName] = useState('');
  const [loading, setLoading] = useState(true);
  const [pending, setPending] = useState<string | null>(null);
  const saving = pending !== null;
  const [error, setError] = useState<string | null>(null);
  const [hint, setHint] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchTherapies(getAccessToken);
      setTherapies(res.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Laden fehlgeschlagen');
    } finally {
      setLoading(false);
    }
  }, [getAccessToken]);

  useEffect(() => {
    void load();
  }, [load]);

  const onCreate = async (event: FormEvent) => {
    event.preventDefault();
    const trimmed = name.trim();
    if (!trimmed) {
      setError('Therapie-Name fehlt.');
      return;
    }
    setPending('create');
    setError(null);
    setHint(null);
    try {
      await createTherapy(trimmed, getAccessToken);
      setName('');
      setHint('Therapie angelegt.');
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Therapie speichern fehlgeschlagen');
    } finally {
      setPending(null);
    }
  };

  const onDelete = async (id: string) => {
    if (!window.confirm('Therapie wirklich löschen? Sie wird aus allen Gruppen entfernt.')) {
      return;
    }
    setPending(id);
    setError(null);
    try {
      await deleteTherapy(id, getAccessToken);
      setHint('Therapie gelöscht.');
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Löschen fehlgeschlagen');
    } finally {
      setPending(null);
    }
  };

  if (loading) {
    return <LoadingStatus>Therapien werden geladen…</LoadingStatus>;
  }

  return (
    <div className="admin-page">
      <div className="page-header">
        <div>
          <h1>Therapien</h1>
          <p className="muted">
            Katalog der Therapien. Gruppen weisen Therapien auf der Gruppenseite zu.
          </p>
        </div>
        <Link className="btn btn-secondary" to="/admin/gruppen">
          Zu den Gruppen
        </Link>
      </div>

      {error && <p className="error-text">{error}</p>}
      {hint && <p className="success-text">{hint}</p>}

      <section className="admin-section">
        <h2>Neue Therapie</h2>
        <form className="inline-form" onSubmit={(e) => void onCreate(e)}>
          <label className="field grow">
            <span>Name</span>
            <input
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="z. B. Schmerztherapie"
            />
          </label>
          <button
            type="submit"
            className="btn btn-primary"
            disabled={saving}
            aria-busy={pending === 'create' || undefined}
          >
            {pending === 'create' && <Spinner />}
            Therapie anlegen
          </button>
        </form>
      </section>

      <section className="admin-section">
        <h2>Bestehende Therapien</h2>
        {therapies.length === 0 ? (
          <p className="muted">Noch keine Therapien.</p>
        ) : (
          <ul className="admin-list">
            {therapies.map((therapy) => (
              <li key={therapy.id} className="admin-list-row">
                <span>{therapy.name}</span>
                <button
                  type="button"
                  className="btn btn-ghost"
                  disabled={saving}
                  aria-busy={pending === therapy.id || undefined}
                  onClick={() => void onDelete(therapy.id)}
                >
                  {pending === therapy.id && <Spinner />}
                  Löschen
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
