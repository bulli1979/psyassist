import type { Page, Route } from '@playwright/test';
import type { SurveySession, WaveAccessResponse } from '../../src/types';

const API = 'http://localhost:8080';

export type MockSessionState = {
  uuid: string;
  questionnaire_id: string;
  file: string;
  title: string;
  answers: Record<string, string | number>;
  progress_index: number;
  status: SurveySession['status'];
  completed: boolean;
};

export function createSessionState(
  overrides: Partial<MockSessionState> & Pick<MockSessionState, 'uuid' | 'file' | 'questionnaire_id'>,
): MockSessionState {
  return {
    title: overrides.title ?? overrides.questionnaire_id,
    answers: {},
    progress_index: 0,
    status: 'draft',
    completed: false,
    ...overrides,
  };
}

function json(route: Route, body: unknown, status = 200) {
  return route.fulfill({
    status,
    contentType: 'application/json',
    body: status === 204 ? '' : JSON.stringify(body),
  });
}

function toSession(state: MockSessionState): SurveySession {
  return {
    uuid: state.uuid,
    status: state.completed ? 'completed' : state.status,
    questionnaire_id: state.questionnaire_id,
    file: state.file,
    title: state.title,
    answers: state.answers,
    progress_index: state.progress_index,
  };
}

/** Interceptiert Survey-API; Fragebogen-JSON kommt weiter von Vite (`/questionnaires/*`). */
export async function mockSurveyApi(
  page: Page,
  options: {
    sessions?: Record<string, MockSessionState>;
    access?: WaveAccessResponse | null;
    accessErrorStatus?: number;
  } = {},
) {
  const sessions = options.sessions ?? {};

  await page.route(`${API}/survey/**`, async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const path = url.pathname;
    const method = request.method();

    if (path === '/survey/access' && method === 'POST') {
      if (options.accessErrorStatus) {
        return route.fulfill({
          status: options.accessErrorStatus,
          contentType: 'text/plain',
          body: options.accessErrorStatus === 404 ? 'not found' : 'error',
        });
      }
      if (!options.access) {
        return route.fulfill({ status: 404, body: 'not found' });
      }
      return json(route, options.access);
    }

    const sessionMatch = path.match(/^\/survey\/sessions\/([^/]+)(?:\/(answers|complete))?$/);
    if (!sessionMatch) {
      return route.fulfill({ status: 404, body: `unmocked ${path}` });
    }

    const uuid = decodeURIComponent(sessionMatch[1]);
    const action = sessionMatch[2];
    const state = sessions[uuid];

    if (!state) {
      return route.fulfill({ status: 404, body: 'session not found' });
    }

    if (state.status === 'completed' || state.completed) {
      if (!action) {
        return route.fulfill({
          status: 410,
          contentType: 'text/plain',
          body: 'Diese Umfrage ist abgeschlossen. Der Link ist nicht mehr gültig.',
        });
      }
    }

    if (!action && method === 'GET') {
      return json(route, toSession(state));
    }

    if (action === 'answers' && method === 'POST') {
      const body = request.postDataJSON() as {
        answers?: Record<string, string | number>;
        progress_index?: number;
      };
      state.answers = { ...state.answers, ...(body.answers ?? {}) };
      if (typeof body.progress_index === 'number') {
        state.progress_index = body.progress_index;
      }
      return route.fulfill({ status: 204, body: '' });
    }

    if (action === 'complete' && method === 'POST') {
      state.completed = true;
      state.status = 'completed';
      return json(route, {
        status: 'completed',
        message: 'Vielen Dank. Die Umfrage wurde abgeschickt.',
      });
    }

    return route.fulfill({ status: 405, body: `unmocked ${method} ${path}` });
  });
}

export function waveAccessFixture(
  overrides: Partial<WaveAccessResponse> = {},
): WaveAccessResponse {
  return {
    wave_number: 1,
    label: 'Messzeitpunkt 1',
    valid_from: '2020-01-01T00:00:00Z',
    valid_until: '2099-12-31T00:00:00Z',
    window_open: true,
    window_state: 'open',
    access_code: 'AB3DK7MPQ2',
    questionnaires: [
      {
        questionnaire_id: 'jipsi',
        title: 'GIPSY / JIPSI',
        file: 'jipsi.v1.json',
        session_uuid: 'sess-jipsi',
        status: 'draft',
        fillable: true,
      },
      {
        questionnaire_id: 'screening',
        title: 'Screening',
        file: 'screening.v1.json',
        session_uuid: 'sess-screening',
        status: 'draft',
        fillable: true,
      },
    ],
    all_done: false,
    ...overrides,
  };
}
