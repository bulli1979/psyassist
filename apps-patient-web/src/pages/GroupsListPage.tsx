import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { fetchGroups, type CareGroup } from '../api/admin';
import { CARE_LABEL } from '../careSettings';
import { useAuth } from '../auth/AuthContext';
import { LoadingStatus } from '../components/Spinner';

export function GroupsListPage() {
  const { getAccessToken } = useAuth();
  const [groups, setGroups] = useState<CareGroup[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchGroups(getAccessToken);
      setGroups(res.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Laden fehlgeschlagen');
    } finally {
      setLoading(false);
    }
  }, [getAccessToken]);

  useEffect(() => {
    void load();
  }, [load]);

  if (loading) {
    return <LoadingStatus>Gruppen werden geladen…</LoadingStatus>;
  }

  return (
    <div className="admin-page">
      <div className="page-header">
        <div>
          <h1>Gruppen</h1>
          <p className="muted">
            Übersicht der Behandlungsgruppen. Details und Zuweisungen öffnen Sie über den Button
            „Öffnen“.
          </p>
        </div>
        <div className="form-actions">
          <Link className="btn btn-secondary" to="/admin/therapien">
            Therapien
          </Link>
          <Link className="btn btn-primary" to="/admin/gruppen/neu">
            Neue Gruppe
          </Link>
        </div>
      </div>

      {error && <p className="error-text">{error}</p>}

      <section className="admin-section">
        {groups.length === 0 ? (
          <p className="muted">
            Noch keine Gruppen. Legen Sie zuerst Therapien und dann eine Gruppe an.
          </p>
        ) : (
          <ul className="admin-list">
            {groups.map((group) => (
              <li key={group.id} className="admin-list-row">
                <div>
                  <strong>{group.name}</strong>
                  <p className="muted">
                    {CARE_LABEL[group.care_setting]} · {group.therapy_ids.length} Therapien ·{' '}
                    {group.assignment_params.length} Parameter
                  </p>
                </div>
                <Link className="btn btn-secondary" to={`/admin/gruppen/${group.id}`}>
                  Öffnen
                </Link>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
