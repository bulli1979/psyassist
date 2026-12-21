import { FormEvent, useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  createGroup,
  deleteGroup,
  fetchAssignmentParams,
  fetchGroups,
  fetchTherapies,
  updateGroup,
  type AssignmentParam,
  type CareSetting,
  type Therapy,
} from '../api/admin';
import { CareSettingOptions } from '../careSettings';
import { useAuth } from '../auth/AuthContext';
import { LoadingStatus, Spinner } from '../components/Spinner';
import { GroupEmiPanel } from '../components/GroupEmiPanel';
import { GroupSocioPanel } from '../components/GroupSocioPanel';

const emptyForm = {
  name: '',
  care_setting: 'stationaer' as CareSetting,
  therapy_ids: [] as string[],
  assignment_params: [] as string[],
};

export function GroupDetailPage() {
  const { id } = useParams<{ id: string }>();
  const isNew = id === 'neu' || !id;
  const navigate = useNavigate();
  const { getAccessToken } = useAuth();

  const [therapies, setTherapies] = useState<Therapy[]>([]);
  const [params, setParams] = useState<AssignmentParam[]>([]);
  const [form, setForm] = useState(emptyForm);
  const [loading, setLoading] = useState(true);
  const [pending, setPending] = useState<'save' | 'delete' | null>(null);
  const saving = pending !== null;
  const [error, setError] = useState<string | null>(null);
  const [hint, setHint] = useState<string | null>(null);
  const [notFound, setNotFound] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    setNotFound(false);
    try {
      const [t, p, g] = await Promise.all([
        fetchTherapies(getAccessToken),
        fetchAssignmentParams(getAccessToken),
        fetchGroups(getAccessToken),
      ]);
      setTherapies(t.items);
      setParams(p.items);
      if (isNew) {
        setForm(emptyForm);
      } else {
        const group = g.items.find((item) => item.id === id);
        if (!group) {
          setNotFound(true);
        } else {
          setForm({
            name: group.name,
            care_setting: group.care_setting,
            therapy_ids: [...group.therapy_ids],
            assignment_params: [...group.assignment_params],
          });
        }
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Laden fehlgeschlagen');
    } finally {
      setLoading(false);
    }
  }, [getAccessToken, id, isNew]);

  useEffect(() => {
    void load();
  }, [load]);

  const toggleInList = (list: string[], value: string) =>
    list.includes(value) ? list.filter((x) => x !== value) : [...list, value];

  const onSave = async (event: FormEvent) => {
    event.preventDefault();
    const name = form.name.trim();
    if (!name) {
      setError('Gruppenname fehlt.');
      return;
    }
    setPending('save');
    setError(null);
    setHint(null);
    try {
      if (isNew) {
        const created = await createGroup(
          {
            name,
            care_setting: form.care_setting,
            therapy_ids: form.therapy_ids,
            assignment_params: form.assignment_params,
          },
          getAccessToken,
        );
        navigate(`/admin/gruppen/${created.id}`, { replace: true });
        setHint('Gruppe angelegt.');
        return;
      }
      await updateGroup(
        id!,
        {
          name,
          care_setting: form.care_setting,
          therapy_ids: form.therapy_ids,
          assignment_params: form.assignment_params,
        },
        getAccessToken,
      );
      setHint('Gruppe gespeichert.');
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Speichern fehlgeschlagen');
    } finally {
      setPending(null);
    }
  };

  const onDelete = async () => {
    if (isNew || !id) {
      return;
    }
    if (!window.confirm('Gruppe wirklich löschen?')) {
      return;
    }
    setPending('delete');
    setError(null);
    try {
      await deleteGroup(id, getAccessToken);
      navigate('/admin/gruppen', { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Löschen fehlgeschlagen');
      setPending(null);
    }
  };

  if (loading) {
    return <LoadingStatus>Gruppe wird geladen…</LoadingStatus>;
  }

  if (notFound) {
    return (
      <div className="admin-page">
        <p className="error-text">Gruppe nicht gefunden.</p>
        <Link className="btn btn-secondary" to="/admin/gruppen">
          Zurück zur Liste
        </Link>
      </div>
    );
  }

  return (
    <div className="admin-page">
      <div className="page-header">
        <div>
          <h1>{isNew ? 'Neue Gruppe' : 'Gruppe bearbeiten'}</h1>
          <p className="muted">Name, Bereich, Therapien und Zuweisungsparameter.</p>
        </div>
        <Link className="btn btn-secondary" to="/admin/gruppen">
          Zurück zur Liste
        </Link>
      </div>

      {error && <p className="error-text">{error}</p>}
      {hint && <p className="success-text">{hint}</p>}

      {!isNew && id && <GroupEmiPanel groupId={id} />}
      {!isNew && id && <GroupSocioPanel groupId={id} />}

      <section className="admin-section">
        <h2>{isNew ? 'Stammdaten' : 'Gruppe bearbeiten'}</h2>
        <form className="stack-form" onSubmit={(e) => void onSave(e)}>
          <label className="field">
            <span>Name</span>
            <input
              value={form.name}
              onChange={(e) => setForm((prev) => ({ ...prev, name: e.target.value }))}
              placeholder="z. B. Gruppe Schmerzfokus"
            />
          </label>
          <label className="field">
            <span>Bereich</span>
            <select
              value={form.care_setting}
              onChange={(e) =>
                setForm((prev) => ({
                  ...prev,
                  care_setting: e.target.value as CareSetting,
                }))
              }
            >
              <CareSettingOptions />
            </select>
          </label>

          <fieldset className="check-fieldset">
            <legend>Therapien (0…n)</legend>
            {therapies.length === 0 ? (
              <p className="muted">
                Noch keine Therapien. <Link to="/admin/therapien">Therapien anlegen</Link>
              </p>
            ) : (
              therapies.map((therapy) => {
                const checked = form.therapy_ids.includes(therapy.id);
                return (
                  <label
                    key={therapy.id}
                    className={`check-row${checked ? ' is-checked' : ''}`}
                    htmlFor={`group-therapy-${therapy.id}`}
                  >
                    <input
                      id={`group-therapy-${therapy.id}`}
                      type="checkbox"
                      checked={checked}
                      onChange={() =>
                        setForm((prev) => ({
                          ...prev,
                          therapy_ids: toggleInList(prev.therapy_ids, therapy.id),
                        }))
                      }
                    />
                    <span>{therapy.name}</span>
                  </label>
                );
              })
            )}
          </fieldset>

          <fieldset className="check-fieldset">
            <legend>Zuweisungsparameter</legend>
            {params.map((param) => {
              const checked = form.assignment_params.includes(param.id);
              return (
                <label
                  key={param.id}
                  className={`check-row${checked ? ' is-checked' : ''}`}
                  htmlFor={`group-param-${param.id}`}
                >
                  <input
                    id={`group-param-${param.id}`}
                    type="checkbox"
                    checked={checked}
                    onChange={() =>
                      setForm((prev) => ({
                        ...prev,
                        assignment_params: toggleInList(prev.assignment_params, param.id),
                      }))
                    }
                  />
                  <span>{param.title}</span>
                </label>
              );
            })}
          </fieldset>

          <div className="form-actions">
            {!isNew && (
              <button
                type="button"
                className="btn btn-ghost"
                disabled={saving}
                aria-busy={pending === 'delete' || undefined}
                onClick={() => void onDelete()}
              >
                {pending === 'delete' && <Spinner />}
                Löschen
              </button>
            )}
            <button
              type="submit"
              className="btn btn-primary"
              disabled={saving}
              aria-busy={pending === 'save' || undefined}
            >
              {pending === 'save' && <Spinner />}
              {isNew ? 'Gruppe anlegen' : 'Speichern'}
            </button>
          </div>
        </form>
      </section>
    </div>
  );
}
