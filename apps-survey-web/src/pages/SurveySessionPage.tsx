import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useParams, useSearchParams } from 'react-router-dom';
import { ApiError, apiFetch } from '../api/client';
import { loadQuestionnaireDefinition, type ResolvedDefinition } from '../questionnaires/resolve';
import type { SurveySession } from '../types';
import { rememberWaveCode } from '../waveCode';
import { SurveyLayout } from '../components/SurveyLayout';
import { LoadingStatus, Spinner } from '../components/Spinner';
import { AddictionFreeTextPanel } from '../components/AddictionFreeTextPanel';
import type { AddictionFreeText } from '../lib/addictionFreeText';

function isYesNo(options: { label: string }[]) {
  if (options.length !== 2) {
    return false;
  }
  const labels = new Set(options.map((opt) => opt.label.trim().toLowerCase()));
  return labels.has('ja') && labels.has('nein');
}

function isNumericScale(options: { label: string }[]) {
  return options.length >= 7 && options.every((opt) => /^\d+$/.test(opt.label.trim()));
}

function fieldKind(type: string): 'text' | 'number' | 'date' | null {
  if (type === 'text' || type === 'string') {
    return 'text';
  }
  if (type === 'number' || type === 'integer') {
    return 'number';
  }
  if (type === 'date') {
    return 'date';
  }
  return null;
}

function defaultScaleOptions(min: number, max: number) {
  const opts = [];
  for (let v = min; v <= max; v += 1) {
    opts.push({ value: v, label: String(v) });
  }
  return opts;
}

export function SurveySessionPage() {
  const { uuid } = useParams<{ uuid: string }>();
  const [searchParams] = useSearchParams();
  const returnCode = searchParams.get('from');
  const [session, setSession] = useState<SurveySession | null>(null);
  const [definition, setDefinition] = useState<ResolvedDefinition | null>(null);
  const [answers, setAnswers] = useState<Record<string, string | number>>({});
  const [index, setIndex] = useState(0);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [pendingNav, setPendingNav] = useState<'forward' | 'back' | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [finished, setFinished] = useState(false);
  const [addictionFreeText, setAddictionFreeText] = useState<AddictionFreeText | null>(null);
  const [linkInvalid, setLinkInvalid] = useState(false);
  const answersRef = useRef(answers);
  const indexRef = useRef(0);
  const itemsRef = useRef<ResolvedDefinition['items']>([]);
  const flight = useRef(0);
  const tail = useRef(Promise.resolve());
  const savingRef = useRef(false);
  const scrollRef = useRef<HTMLDivElement>(null);
  const [medienPreview, setMedienPreview] = useState<AddictionFreeText | null>(null);

  useEffect(() => {
    if (returnCode) {
      rememberWaveCode(returnCode);
    }
  }, [returnCode]);

  const items = definition?.items ?? [];
  const current = items[index];
  const isLast = index >= items.length - 1;
  answersRef.current = answers;
  indexRef.current = index;
  itemsRef.current = items;

  const loadSession = useCallback(async () => {
    if (!uuid) {
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const data = await apiFetch<SurveySession>(`/survey/sessions/${uuid}`);
      setSession(data);
      setAnswers(data.answers ?? {});
      if (!data.file) {
        throw new Error('Keine Fragebogen-Datei in der Session hinterlegt.');
      }
      const resolved = await loadQuestionnaireDefinition(data.file);
      const omit = new Set(data.omit_item_ids ?? []);
      const filtered =
        omit.size === 0
          ? resolved
          : { ...resolved, items: resolved.items.filter((item) => !omit.has(item.id)) };
      setDefinition(filtered);
      const startIndex =
        typeof data.progress_index === 'number'
          ? Math.min(Math.max(data.progress_index, 0), Math.max(filtered.items.length - 1, 0))
          : 0;
      setIndex(startIndex);
    } catch (err) {
      if (err instanceof ApiError && err.status === 410) {
        setLinkInvalid(true);
        setError(null);
      } else {
        setError(err instanceof Error ? err.message : 'Sitzung konnte nicht geladen werden');
      }
    } finally {
      setLoading(false);
    }
  }, [uuid]);

  useEffect(() => {
    void loadSession();
  }, [loadSession]);

  useEffect(() => {
    if (session?.questionnaire_id !== 'screening' || current?.id !== 'MEDIEN3') {
      setMedienPreview(null);
      return;
    }
    const raw = answers.MEDIEN3;
    const text = raw === undefined || raw === null ? '' : String(raw).trim();
    if (text.length < 3) {
      setMedienPreview(null);
      return;
    }
    const handle = window.setTimeout(() => {
      void apiFetch<AddictionFreeText>('/survey/addiction-match', {
        method: 'POST',
        body: JSON.stringify({ text }),
      })
        .then((data) => setMedienPreview(data))
        .catch(() => setMedienPreview(null));
    }, 450);
    return () => window.clearTimeout(handle);
  }, [answers, current?.id, session?.questionnaire_id]);

  useEffect(() => {
    const node = scrollRef.current;
    if (!node) {
      return;
    }
    if (typeof node.scrollTo === 'function') {
      node.scrollTo({ top: 0 });
    } else {
      node.scrollTop = 0;
    }
  }, [index]);

  const persistAnswers = async (nextAnswers: Record<string, string | number>, progress: number) => {
    if (!uuid) {
      return;
    }
    await apiFetch(`/survey/sessions/${uuid}/answers`, {
      method: 'POST',
      body: JSON.stringify({ answers: nextAnswers, progress_index: progress }),
    });
  };

  const enqueue = (task: () => Promise<void>) => {
    tail.current = tail.current.then(task, task);
  };

  const failSave = (ticket: number, err: unknown) => {
    if (flight.current !== ticket) {
      return;
    }
    if (err instanceof ApiError && err.status === 410) {
      setLinkInvalid(true);
    } else {
      setError(err instanceof Error ? err.message : 'Speichern fehlgeschlagen');
    }
  };

  const commitForward = async (
    ticket: number,
    nextAnswers: Record<string, string | number>,
    idx: number,
  ) => {
    if (flight.current !== ticket || !uuid) {
      return;
    }
    const list = itemsRef.current;
    const item = list[idx];
    if (!item) {
      return;
    }
    let payload = nextAnswers;
    let value = payload[item.id];
    if ((item.type === 'number' || item.type === 'integer') && typeof value === 'string') {
      const parsed = Number(value.replace(',', '.'));
      if (value.trim() === '' || Number.isNaN(parsed)) {
        setError('Bitte geben Sie eine Zahl ein.');
        if (flight.current === ticket) {
          savingRef.current = false;
          setSaving(false);
          setPendingNav(null);
        }
        return;
      }
      value = parsed;
      payload = { ...payload, [item.id]: parsed };
    }
    if (value === undefined || value === '') {
      setError('Bitte wählen Sie eine Antwort.');
      if (flight.current === ticket) {
        savingRef.current = false;
        setSaving(false);
        setPendingNav(null);
      }
      return;
    }
    savingRef.current = true;
    setSaving(true);
    setError(null);
    try {
      const last = idx >= list.length - 1;
      if (last) {
        await persistAnswers(payload, idx);
        if (flight.current !== ticket) {
          return;
        }
        const completeBody = await apiFetch<{
          addiction_free_text?: AddictionFreeText;
        }>(`/survey/sessions/${uuid}/complete`, {
          method: 'POST',
          body: JSON.stringify({}),
        });
        if (flight.current !== ticket) {
          return;
        }
        setAddictionFreeText(completeBody.addiction_free_text ?? null);
        setFinished(true);
        setSession((s) => (s ? { ...s, status: 'completed' } : s));
      } else {
        const nextIndex = idx + 1;
        await persistAnswers(payload, nextIndex);
        if (flight.current !== ticket) {
          return;
        }
        indexRef.current = nextIndex;
        setIndex(nextIndex);
      }
    } catch (err) {
      failSave(ticket, err);
    } finally {
      if (flight.current === ticket) {
        savingRef.current = false;
        setSaving(false);
        setPendingNav(null);
      }
    }
  };

  const choose = (value: string | number) => {
    if (!uuid) {
      return;
    }
    const idx = indexRef.current;
    const item = itemsRef.current[idx];
    if (!item) {
      return;
    }
    const same = String(answersRef.current[item.id] ?? '') === String(value);
    if (same && savingRef.current) {
      return;
    }
    const nextAnswers = { ...answersRef.current, [item.id]: value };
    answersRef.current = nextAnswers;
    setAnswers(nextAnswers);
    setError(null);
    const ticket = ++flight.current;
    savingRef.current = true;
    setSaving(true);
    setPendingNav('forward');
    enqueue(() => commitForward(ticket, nextAnswers, idx));
  };

  const onField = (raw: string) => {
    if (!current) {
      return;
    }
    const next = { ...answersRef.current };
    if (raw.trim() === '') {
      delete next[current.id];
    } else {
      next[current.id] = raw;
    }
    answersRef.current = next;
    setAnswers(next);
    setError(null);
  };

  const onWeiter = () => {
    if (!uuid) {
      return;
    }
    const idx = indexRef.current;
    const item = itemsRef.current[idx];
    if (!item) {
      return;
    }
    const nextAnswers = answersRef.current;
    const value = nextAnswers[item.id];
    if (value === undefined || value === '') {
      setError('Bitte wählen Sie eine Antwort.');
      return;
    }
    const ticket = ++flight.current;
    savingRef.current = true;
    setSaving(true);
    setPendingNav('forward');
    enqueue(() => commitForward(ticket, nextAnswers, idx));
  };

  const onZurueck = () => {
    if (!uuid || indexRef.current === 0) {
      return;
    }
    const ticket = ++flight.current;
    const nextIndex = indexRef.current - 1;
    savingRef.current = true;
    setSaving(true);
    setPendingNav('back');
    setError(null);
    enqueue(async () => {
      if (flight.current !== ticket) {
        return;
      }
      try {
        await persistAnswers(answersRef.current, nextIndex);
        if (flight.current !== ticket) {
          return;
        }
        indexRef.current = nextIndex;
        setIndex(nextIndex);
      } catch (err) {
        failSave(ticket, err);
      } finally {
        if (flight.current === ticket) {
          savingRef.current = false;
          setSaving(false);
          setPendingNav(null);
        }
      }
    });
  };

  if (loading) {
    return (
      <SurveyLayout>
        <div className="survey-screen">
          <LoadingStatus>Wird geladen…</LoadingStatus>
        </div>
      </SurveyLayout>
    );
  }

  if (linkInvalid) {
    return (
      <SurveyLayout>
        <div className="survey-screen">
          <h1>Link ungültig</h1>
          <p className="muted">
            Diese Umfrage ist abgeschlossen oder der Link ist nicht mehr gültig.
          </p>
        </div>
      </SurveyLayout>
    );
  }

  if (finished) {
    return (
      <SurveyLayout>
        <div className="survey-screen">
          <h1>Vielen Dank</h1>
          <p className="muted">Ihre Antworten wurden übermittelt.</p>
          {session?.questionnaire_id === 'screening' ? (
            <AddictionFreeTextPanel data={addictionFreeText} />
          ) : null}
          {returnCode ? (
            <Link className="btn btn-primary" to="/meine">
              Weitere Fragebögen
            </Link>
          ) : (
            <p className="muted">Sie können dieses Fenster schliessen.</p>
          )}
        </div>
      </SurveyLayout>
    );
  }

  if (error && !session) {
    return (
      <SurveyLayout>
        <div className="survey-screen">
          <p className="error-text">{error}</p>
        </div>
      </SurveyLayout>
    );
  }

  if (!current) {
    return (
      <SurveyLayout>
        <div className="survey-screen">
          <p className="muted">Keine Fragen in dieser Umfrage.</p>
        </div>
      </SurveyLayout>
    );
  }

  const options =
    current.options?.length > 0
      ? current.options
      : current.type === 'scale10' || current.min !== undefined
        ? defaultScaleOptions(current.min ?? 0, current.max ?? 10)
        : [];

  const yesNo = isYesNo(options);
  const numericScale = !yesNo && isNumericScale(options);
  const choiceOptions = yesNo
    ? [...options].sort((a, b) => a.label.localeCompare(b.label, 'de'))
    : options;
  const entry = choiceOptions.length === 0 ? fieldKind(current.type) : null;
  const fieldValue =
    answers[current.id] === undefined || answers[current.id] === null
      ? ''
      : String(answers[current.id]);

  return (
    <SurveyLayout footer={false}>
    <div className="survey-screen survey-session">
      <div className="survey-scroll" ref={scrollRef}>
        <p className="progress-label">
          Frage {index + 1} von {items.length}
        </p>
        <h1 className="question-title">{current.label}</h1>
        {current.note ? <p className="question-note">{current.note}</p> : null}

        {choiceOptions.length > 0 ? (
          <div
            className={yesNo ? 'yes-no-options' : numericScale ? 'scale-pad' : 'choice-options'}
            role="radiogroup"
            aria-label={current.label}
          >
            {choiceOptions.map((opt) => {
              const checked = String(answers[current.id] ?? '') === String(opt.value);
              const optionClass = yesNo
                ? 'yes-no-option'
                : numericScale
                  ? 'scale-key'
                  : 'choice-option';
              return (
                <label
                  key={String(opt.value)}
                  className={`${optionClass}${checked ? ' selected' : ''}`}
                  onClick={(event) => {
                    event.preventDefault();
                    choose(opt.value);
                  }}
                >
                  <input
                    type="radio"
                    name={current.id}
                    value={opt.value}
                    checked={checked}
                    onChange={() => choose(opt.value)}
                  />
                  <span>{opt.label}</span>
                </label>
              );
            })}
          </div>
        ) : entry === 'text' ? (
          <textarea
            className="touch-field"
            rows={4}
            value={fieldValue}
            aria-label="Antwort"
            enterKeyHint="done"
            autoComplete="off"
            onChange={(event) => onField(event.target.value)}
          />
        ) : entry === 'number' ? (
          <input
            className="touch-field"
            type="text"
            inputMode="decimal"
            value={fieldValue}
            aria-label="Antwort"
            enterKeyHint="done"
            autoComplete="off"
            onChange={(event) => onField(event.target.value)}
          />
        ) : entry === 'date' ? (
          <input
            className="touch-field"
            type="date"
            value={fieldValue}
            aria-label="Antwort"
            autoComplete="off"
            onChange={(event) => onField(event.target.value)}
          />
        ) : null}

        {session?.questionnaire_id === 'screening' && current.id === 'MEDIEN3' ? (
          <AddictionFreeTextPanel data={medienPreview} />
        ) : null}

        {error && <p className="error-text">{error}</p>}
      </div>

      <div className="survey-actions">
        <button
          type="button"
          className="btn btn-secondary"
          disabled={index === 0 || saving}
          aria-busy={pendingNav === 'back' || undefined}
          onClick={() => void onZurueck()}
        >
          {pendingNav === 'back' && <Spinner />}
          Zurück
        </button>
        {isLast ? (
          <button
            type="button"
            className="btn btn-primary"
            disabled={saving}
            aria-busy={pendingNav === 'forward' || undefined}
            onClick={() => void onWeiter()}
          >
            {pendingNav === 'forward' && <Spinner />}
            Abschliessen
          </button>
        ) : (
          <button
            type="button"
            className="btn btn-primary"
            disabled={saving}
            aria-busy={pendingNav === 'forward' || undefined}
            onClick={() => void onWeiter()}
          >
            {pendingNav === 'forward' && <Spinner />}
            Weiter
          </button>
        )}
      </div>
    </div>
    </SurveyLayout>
  );
}
