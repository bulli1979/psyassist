import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { renderWithAuth } from '../test/test-utils';
import { SocioSessionPage } from './SocioSessionPage';

const questions = [
  { id: 'frage_1', kind: 'scale', text: 'Die heutige Gruppenstunde war …' },
  { id: 'frage_2', kind: 'scale', text: 'Ich fühlte mich …' },
  {
    id: 'einfluss',
    kind: 'votes',
    role: 'alpha',
    text: 'Wer hatte den größten Einfluss auf den Verlauf der Gruppe?',
  },
  {
    id: 'wirklichkeit',
    kind: 'votes',
    role: 'beta',
    text: 'Wer stand Ihrer Meinung nach am deutlichsten auf dem Boden der Wirklichkeit?',
  },
  {
    id: 'gestoert',
    kind: 'votes',
    role: 'omega',
    text: 'Wessen Verhalten hat Sie am stärksten gestört?',
  },
  {
    id: 'zusammen',
    kind: 'votes',
    text: 'Mit welchem Gruppenmitglied wären Sie nach dieser Stunde am liebsten zusammen?',
  },
  {
    id: 'kontakt',
    kind: 'votes',
    text: 'Mit wem möchten Sie nach dieser Stunde möglichst keinen Kontakt haben?',
  },
];

function emptyRow(personId: string, name: string) {
  return {
    person_id: personId,
    kind: 'patient',
    name,
    patient_number: null,
    frage_1: null,
    frage_2: null,
    einfluss: 0,
    wirklichkeit: 0,
    gestoert: 0,
    zusammen: 0,
    kontakt: 0,
    alpha: false,
    beta: false,
    omega: false,
  };
}

const session = {
  id: 'sozio1',
  group_id: 'g1',
  group_name: 'Gruppe C',
  therapy_id: 't1',
  therapy_name: 'Gruppe',
  session_date: '2026-11-20',
  group_hour_label: '2. Stunde',
  status: 'in_progress',
  questions,
  row_count: 2,
  rows: [emptyRow('p1', 'Mia Kurz'), emptyRow('p2', 'Leo Lang')],
};

describe('SocioSessionPage', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('speichert die Auswahl der anderen Gruppenmitglieder', async () => {
    const fetchMock = vi.fn().mockImplementation(async (_url: string, init?: RequestInit) => {
      if (init?.method === 'PUT') {
        const body = JSON.parse(String(init.body));
        return {
          ok: true,
          status: 200,
          json: async () => ({
            ...session,
            status: 'completed',
            rows: session.rows.map((row) => ({
              ...row,
              ...body.rows.find(
                (entry: { person_id: string }) => entry.person_id === row.person_id,
              ),
              alpha: row.person_id === 'p1',
              beta: false,
              omega: row.person_id === 'p2',
            })),
          }),
        };
      }
      return { ok: true, status: 200, json: async () => session };
    });
    vi.stubGlobal('fetch', fetchMock);
    renderWithAuth(
      <MemoryRouter initialEntries={['/admin/sozio/sozio1']}>
        <Routes>
          <Route path="/admin/sozio/:sessionId" element={<SocioSessionPage />} />
        </Routes>
      </MemoryRouter>,
    );

    const user = userEvent.setup();
    expect(
      await screen.findAllByText('Wer hatte den größten Einfluss auf den Verlauf der Gruppe?'),
    ).toHaveLength(2);
    await user.selectOptions(
      screen.getByLabelText('Die heutige Gruppenstunde war … Mia Kurz'),
      '4',
    );
    await user.selectOptions(screen.getByLabelText('Ich fühlte mich … Mia Kurz'), '5');
    await user.selectOptions(
      screen.getByLabelText('Die heutige Gruppenstunde war … Leo Lang'),
      '3',
    );
    await user.selectOptions(screen.getByLabelText('Ich fühlte mich … Leo Lang'), '2');
    await user.selectOptions(
      screen.getByLabelText('Wer hatte den größten Einfluss auf den Verlauf der Gruppe? Mia Kurz'),
      'p2',
    );
    await user.selectOptions(
      screen.getByLabelText('Wessen Verhalten hat Sie am stärksten gestört? Leo Lang'),
      'p1',
    );
    expect(
      screen.getByLabelText('Wer hatte den größten Einfluss auf den Verlauf der Gruppe? Mia Kurz'),
    ).not.toHaveTextContent('Mia Kurz');
    await user.click(screen.getByRole('button', { name: 'Speichern' }));
    await waitFor(() =>
      expect(screen.getByText('Soziobögen dieser Stunde gespeichert.')).toBeInTheDocument(),
    );
    expect(screen.getByText('Alpha')).toBeInTheDocument();
    expect(screen.getByText('Omega')).toBeInTheDocument();
    const saveCall = fetchMock.mock.calls.find(
      (call) => (call[1] as RequestInit | undefined)?.method === 'PUT',
    );
    const body = JSON.parse(String((saveCall?.[1] as RequestInit).body));
    expect(body.rows).toEqual([
      {
        person_id: 'p1',
        frage_1: 4,
        frage_2: 5,
        wahl_einfluss: 'p2',
        wahl_wirklichkeit: null,
        wahl_gestoert: null,
        wahl_zusammen: null,
        wahl_kontakt: null,
      },
      {
        person_id: 'p2',
        frage_1: 3,
        frage_2: 2,
        wahl_einfluss: null,
        wahl_wirklichkeit: null,
        wahl_gestoert: 'p1',
        wahl_zusammen: null,
        wahl_kontakt: null,
      },
    ]);
  });
});
