import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { clearQuestionnaireCache } from '../questionnaires/resolve';
import type { SurveySession } from '../types';
import { SurveySessionPage } from './SurveySessionPage';

const UUID = 'session-abc-123';
const BASE = 'http://localhost:8080';

const DEMO_FILE = 'demo.v1.json';
const DEMO_RAW = {
  id: 'demo',
  version: '1.0.0',
  title: 'Demo',
  items: [
    {
      id: 'q1',
      label: 'Wie fühlen Sie sich?',
      type: 'choice',
      options: [
        { value: 'gut', label: 'Gut' },
        { value: 'schlecht', label: 'Schlecht' },
      ],
    },
    {
      id: 'q2',
      label: 'Schmerzskala',
      type: 'scale10',
      min: 0,
      max: 2,
    },
  ],
};

const OPTION_SETS = { version: 1, sets: {} };
const QUESTION_TYPES = {
  version: 1,
  types: [
    { id: 'choice', requires_options: true, answer_value: 'scalar', ui_hint: 'radio', aliases: [] },
    {
      id: 'scale10',
      requires_options: false,
      answer_value: 'number',
      ui_hint: 'numeric_scale',
      aliases: ['scale'],
      default_min: 0,
      default_max: 10,
    },
  ],
};

function activeSession(overrides: Partial<SurveySession> = {}): SurveySession {
  return {
    uuid: UUID,
    status: 'draft',
    questionnaire_id: 'demo',
    file: DEMO_FILE,
    title: 'Demo',
    answers: {},
    progress_index: 0,
    ...overrides,
  };
}

function renderSurvey() {
  return render(
    <MemoryRouter initialEntries={[`/s/${UUID}`]}>
      <Routes>
        <Route path="/s/:uuid" element={<SurveySessionPage />} />
      </Routes>
    </MemoryRouter>,
  );
}

function jsonResponse(body: unknown, status = 200) {
  return {
    ok: status >= 200 && status < 300,
    status,
    statusText: status === 200 ? 'OK' : 'Error',
    text: async () => (typeof body === 'string' ? body : JSON.stringify(body)),
    json: async () => body,
  };
}

function mockFetch(handler: (url: string, init?: RequestInit) => unknown) {
  return vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const result = handler(url, init);
    if (result instanceof Promise) {
      return result;
    }
    return Promise.resolve(result);
  });
}

function withQuestionnaireAssets(sessionHandler: (url: string, init?: RequestInit) => unknown) {
  return mockFetch((url, init) => {
    if (url.includes(`/questionnaires/${DEMO_FILE}`)) {
      return jsonResponse(DEMO_RAW);
    }
    if (url.includes('/questionnaires/option_sets.json')) {
      return jsonResponse(OPTION_SETS);
    }
    if (url.includes('/questionnaires/question_types.json')) {
      return jsonResponse(QUESTION_TYPES);
    }
    return sessionHandler(url, init);
  });
}

describe('SurveySessionPage', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    clearQuestionnaireCache();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('shows loading state initially', () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() => new Promise(() => {})),
    );
    renderSurvey();
    expect(screen.getByText('Wird geladen…')).toBeInTheDocument();
  });

  it('shows load error when session fetch fails', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: false,
        status: 500,
        statusText: 'Server Error',
        text: async () => 'kaputt',
      }),
    );
    renderSurvey();
    expect(await screen.findByText('kaputt')).toBeInTheDocument();
  });

  it('letzter Klick auf Ja oder Nein gilt und überspringt keine Frage', async () => {
    const posts: Array<{ answers: Record<string, unknown>; progress_index: number }> = [];
    const pending: Array<() => void> = [];
    vi.stubGlobal(
      'fetch',
      mockFetch((url, init) => {
        if (url.includes('/questionnaires/yn.v1.json')) {
          return jsonResponse({
            id: 'yn',
            version: '1.0.0',
            title: 'YN',
            items: ['Frage A', 'Frage B', 'Frage C'].map((label, index) => ({
              id: `q${index + 1}`,
              label,
              type: 'choice',
              options: [
                { value: 1, label: 'Ja' },
                { value: 0, label: 'Nein' },
              ],
            })),
          });
        }
        if (url.includes('/questionnaires/option_sets.json')) {
          return jsonResponse(OPTION_SETS);
        }
        if (url.includes('/questionnaires/question_types.json')) {
          return jsonResponse(QUESTION_TYPES);
        }
        if (url.includes(`/survey/sessions/${UUID}/answers`) && init?.method === 'POST') {
          posts.push(
            JSON.parse(String(init.body)) as {
              answers: Record<string, unknown>;
              progress_index: number;
            },
          );
          return new Promise((resolve) => {
            pending.push(() => resolve(jsonResponse({}, 204)));
          });
        }
        if (url.includes(`/survey/sessions/${UUID}`)) {
          return jsonResponse(activeSession({ file: 'yn.v1.json', questionnaire_id: 'yn' }));
        }
        return Promise.reject(new Error(`Unexpected: ${url}`));
      }),
    );

    const user = userEvent.setup();
    renderSurvey();
    expect(await screen.findByText('Frage A')).toBeInTheDocument();
    await user.click(screen.getByText('Ja'));
    await waitFor(() => expect(posts).toHaveLength(1));
    await user.click(screen.getByText('Nein'));
    expect(screen.getByRole('radio', { name: 'Nein' })).toBeChecked();
    expect(screen.getByRole('radio', { name: 'Ja' })).not.toBeChecked();
    expect(screen.getByText('Frage A')).toBeInTheDocument();

    pending[0]?.();
    await waitFor(() => expect(posts.length).toBeGreaterThanOrEqual(2));
    pending[1]?.();

    expect(await screen.findByText('Frage B')).toBeInTheDocument();
    expect(screen.queryByText('Frage C')).not.toBeInTheDocument();
    expect(posts.at(-1)?.answers.q1).toBe(0);
    expect(posts.at(-1)?.progress_index).toBe(1);
  });

  it('zeigt Ja und Nein als Buttons', async () => {
    vi.stubGlobal(
      'fetch',
      mockFetch((url) => {
        if (url.includes('/questionnaires/screening.v1.json')) {
          return jsonResponse({
            id: 'screening',
            version: '1.0.0',
            title: 'Screening',
            items: [
              {
                id: 'ALK1',
                label: 'Trinken Sie Alkohol?',
                type: 'choice',
                options: [
                  { value: 1, label: 'Ja' },
                  { value: 0, label: 'Nein' },
                ],
              },
            ],
          });
        }
        if (url.includes('/questionnaires/option_sets.json')) {
          return jsonResponse(OPTION_SETS);
        }
        if (url.includes('/questionnaires/question_types.json')) {
          return jsonResponse(QUESTION_TYPES);
        }
        if (url.includes(`/survey/sessions/${UUID}`)) {
          return jsonResponse(
            activeSession({ file: 'screening.v1.json', questionnaire_id: 'screening' }),
          );
        }
        return Promise.reject(new Error(`Unexpected: ${url}`));
      }),
    );
    renderSurvey();
    expect(await screen.findByRole('radio', { name: 'Ja' })).toBeInTheDocument();
    expect(screen.getByRole('radio', { name: 'Nein' })).toBeInTheDocument();
    expect(screen.queryByRole('combobox', { name: 'Antwort' })).not.toBeInTheDocument();
  });

  it('displays the current question after load', async () => {
    vi.stubGlobal(
      'fetch',
      withQuestionnaireAssets((url) => {
        if (url.includes(`/survey/sessions/${UUID}`)) {
          return jsonResponse(activeSession());
        }
        return Promise.reject(new Error(`Unexpected: ${url}`));
      }),
    );
    renderSurvey();
    expect(await screen.findByText('Wie fühlen Sie sich?')).toBeInTheDocument();
    expect(screen.getByText('Frage 1 von 2')).toBeInTheDocument();
  });

  it('requires an answer before Weiter', async () => {
    vi.stubGlobal(
      'fetch',
      withQuestionnaireAssets((url) => {
        if (url.includes(`/survey/sessions/${UUID}`)) {
          return jsonResponse(activeSession());
        }
        return Promise.reject(new Error(`Unexpected: ${url}`));
      }),
    );
    const user = userEvent.setup();
    renderSurvey();
    await screen.findByText('Wie fühlen Sie sich?');
    await user.click(screen.getByRole('button', { name: 'Weiter' }));
    expect(await screen.findByText('Bitte wählen Sie eine Antwort.')).toBeInTheDocument();
  });

  it('speichert die Antwort und geht beim Klick auf die Option weiter', async () => {
    const fetchMock = withQuestionnaireAssets((url, init) => {
      if (url === `${BASE}/survey/sessions/${UUID}` && (!init?.method || init.method === 'GET')) {
        return jsonResponse(activeSession());
      }
      if (url === `${BASE}/survey/sessions/${UUID}/answers` && init?.method === 'POST') {
        const body = JSON.parse(String(init.body)) as {
          answers: Record<string, unknown>;
          progress_index: number;
        };
        expect(body.answers.q1).toBe('gut');
        expect(body.progress_index).toBe(1);
        return jsonResponse({}, 204);
      }
      return Promise.reject(new Error(`Unexpected fetch: ${url}`));
    });
    vi.stubGlobal('fetch', fetchMock);

    const user = userEvent.setup();
    renderSurvey();
    await screen.findByText('Wie fühlen Sie sich?');
    expect(screen.queryByRole('combobox', { name: 'Antwort' })).not.toBeInTheDocument();
    await user.click(screen.getByText('Gut'));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        `${BASE}/survey/sessions/${UUID}/answers`,
        expect.objectContaining({ method: 'POST' }),
      );
    });
    expect(await screen.findByText('Schmerzskala')).toBeInTheDocument();
  });

  it('legt fünf und sechs Antworten untereinander', async () => {
    const many = ['nie', 'selten', 'manchmal', 'oft', 'meistens', 'immer'];
    vi.stubGlobal(
      'fetch',
      mockFetch((url, init) => {
        if (url.includes(`/questionnaires/${DEMO_FILE}`)) {
          return jsonResponse({
            ...DEMO_RAW,
            items: [
              {
                id: 'freq',
                label: 'Wie oft?',
                type: 'choice',
                options: many.map((label, index) => ({ value: index, label })),
              },
              DEMO_RAW.items[1],
            ],
          });
        }
        if (url.includes('/questionnaires/option_sets.json')) {
          return jsonResponse(OPTION_SETS);
        }
        if (url.includes('/questionnaires/question_types.json')) {
          return jsonResponse(QUESTION_TYPES);
        }
        if (url.includes(`/survey/sessions/${UUID}/answers`) && init?.method === 'POST') {
          return jsonResponse({}, 204);
        }
        if (url.includes(`/survey/sessions/${UUID}`)) {
          return jsonResponse(activeSession());
        }
        return Promise.reject(new Error(`Unexpected: ${url}`));
      }),
    );

    const user = userEvent.setup();
    renderSurvey();
    expect(await screen.findByRole('radio', { name: 'nie' })).toBeInTheDocument();
    for (const label of many) {
      expect(screen.getByRole('radio', { name: label })).toBeInTheDocument();
    }
    expect(screen.queryByRole('combobox', { name: 'Antwort' })).not.toBeInTheDocument();
    expect(screen.getByRole('radiogroup', { name: 'Wie oft?' })).toHaveClass('choice-options');
    await user.click(screen.getByText('oft'));
    expect(await screen.findByText('Schmerzskala')).toBeInTheDocument();
  });

  it('legt eine Zahlenskala als grosse Tippflächen', async () => {
    vi.stubGlobal(
      'fetch',
      mockFetch((url, init) => {
        if (url.includes(`/questionnaires/${DEMO_FILE}`)) {
          return jsonResponse({
            ...DEMO_RAW,
            items: [
              {
                id: 'pain',
                label: 'Schmerz von 0 bis 10',
                type: 'scale10',
                min: 0,
                max: 10,
              },
              DEMO_RAW.items[0],
            ],
          });
        }
        if (url.includes('/questionnaires/option_sets.json')) {
          return jsonResponse(OPTION_SETS);
        }
        if (url.includes('/questionnaires/question_types.json')) {
          return jsonResponse(QUESTION_TYPES);
        }
        if (url.includes(`/survey/sessions/${UUID}/answers`) && init?.method === 'POST') {
          const body = JSON.parse(String(init.body)) as { answers: Record<string, unknown> };
          expect(body.answers.pain).toBe(7);
          return jsonResponse({}, 204);
        }
        if (url.includes(`/survey/sessions/${UUID}`)) {
          return jsonResponse(activeSession());
        }
        return Promise.reject(new Error(`Unexpected: ${url}`));
      }),
    );

    const user = userEvent.setup();
    renderSurvey();
    expect(await screen.findByRole('radio', { name: '0' })).toBeInTheDocument();
    expect(screen.getByRole('radio', { name: '10' })).toBeInTheDocument();
    expect(screen.getByRole('radiogroup', { name: 'Schmerz von 0 bis 10' })).toHaveClass(
      'scale-pad',
    );
    expect(screen.queryByRole('combobox', { name: 'Antwort' })).not.toBeInTheDocument();
    await user.click(screen.getByText('7'));
    expect(await screen.findByText('Wie fühlen Sie sich?')).toBeInTheDocument();
  });

  it('Freitext bleibt stehen, bis Weiter gedrückt wird', async () => {
    const fetchMock = mockFetch((url, init) => {
      if (url.includes(`/questionnaires/${DEMO_FILE}`)) {
        return jsonResponse({
          ...DEMO_RAW,
          items: [{ id: 'note', label: 'Was belastet Sie?', type: 'text' }, DEMO_RAW.items[0]],
        });
      }
      if (url.includes('/questionnaires/option_sets.json')) {
        return jsonResponse(OPTION_SETS);
      }
      if (url.includes('/questionnaires/question_types.json')) {
        return jsonResponse(QUESTION_TYPES);
      }
      if (url.includes(`/survey/sessions/${UUID}/answers`) && init?.method === 'POST') {
        const body = JSON.parse(String(init.body)) as {
          answers: Record<string, unknown>;
          progress_index: number;
        };
        expect(body.answers.note).toBe('Kopfschmerzen');
        expect(body.progress_index).toBe(1);
        return jsonResponse({}, 204);
      }
      if (url.includes(`/survey/sessions/${UUID}`)) {
        return jsonResponse(activeSession());
      }
      return Promise.reject(new Error(`Unexpected: ${url}`));
    });
    vi.stubGlobal('fetch', fetchMock);

    const user = userEvent.setup();
    renderSurvey();
    const field = await screen.findByRole('textbox', { name: 'Antwort' });
    await user.type(field, 'Kopfschmerzen');
    expect(screen.getByText('Was belastet Sie?')).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalledWith(
      `${BASE}/survey/sessions/${UUID}/answers`,
      expect.anything(),
    );
    await user.click(screen.getByRole('button', { name: 'Weiter' }));
    expect(await screen.findByText('Wie fühlen Sie sich?')).toBeInTheDocument();
  });

  it('navigates Zurück and persists progress', async () => {
    const fetchMock = withQuestionnaireAssets((url, init) => {
      if (url.includes(`/survey/sessions/${UUID}`) && !url.includes('/answers') && !init?.method) {
        return jsonResponse(activeSession({ progress_index: 1, answers: { q1: 'gut' } }));
      }
      if (url.includes('/answers') && init?.method === 'POST') {
        const body = JSON.parse(String(init.body)) as { progress_index: number };
        expect(body.progress_index).toBe(0);
        return jsonResponse({}, 204);
      }
      return Promise.reject(new Error(`Unexpected: ${url}`));
    });
    vi.stubGlobal('fetch', fetchMock);

    const user = userEvent.setup();
    renderSurvey();
    await screen.findByText('Schmerzskala');
    await user.click(screen.getByRole('button', { name: 'Zurück' }));

    await waitFor(() => {
      expect(screen.getByText('Wie fühlen Sie sich?')).toBeInTheDocument();
    });
  });

  it('Abschliessen shows thank-you without metrics', async () => {
    const fetchMock = withQuestionnaireAssets((url, init) => {
      if (url.includes(`/survey/sessions/${UUID}`) && !url.includes('/answers') && !init?.method) {
        return jsonResponse(
          activeSession({
            progress_index: 1,
            answers: { q1: 'gut' },
          }),
        );
      }
      if (url.includes('/answers') && init?.method === 'POST') {
        return jsonResponse({}, 204);
      }
      if (url.includes('/complete') && init?.method === 'POST') {
        return jsonResponse({
          status: 'completed',
          message: 'Vielen Dank. Die Umfrage wurde abgeschickt.',
        });
      }
      return Promise.reject(new Error(`Unexpected: ${url}`));
    });
    vi.stubGlobal('fetch', fetchMock);

    const user = userEvent.setup();
    renderSurvey();
    await screen.findByText('Schmerzskala');
    const scaleGroup = screen.getByRole('radiogroup', { name: 'Schmerzskala' });
    await user.click(within(scaleGroup).getByText('1'));

    expect(await screen.findByRole('heading', { name: 'Vielen Dank' })).toBeInTheDocument();
    expect(screen.queryByText('total_score')).not.toBeInTheDocument();
    expect(screen.queryByText('Ergebnis')).not.toBeInTheDocument();
  });

  it('completed/invalid link shows ungültig message (410)', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        new Response('Diese Umfrage ist abgeschlossen. Der Link ist nicht mehr gültig.', {
          status: 410,
          headers: { 'Content-Type': 'text/plain' },
        }),
      ),
    );
    renderSurvey();
    expect(await screen.findByRole('heading', { name: 'Link ungültig' })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Weiter' })).not.toBeInTheDocument();
  });
});
