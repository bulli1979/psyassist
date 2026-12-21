import { expect, test } from '@playwright/test';
import { createSessionState, mockSurveyApi, waveAccessFixture } from './helpers/apiMock';
import {
  answerCurrentQuestion,
  completeQuestionnaire,
  expectProgress,
  readQuestionnaireMeta,
} from './helpers/questionnaire';
import { captureShot } from './helpers/screenshots';

test.describe('Fragebogen-Interaktion', () => {
  test('ohne Antwort: Validierung bei Weiter', async ({ page }, testInfo) => {
    const meta = readQuestionnaireMeta('jipsi.v1.json');
    const uuid = 'sess-validate';
    await mockSurveyApi(page, {
      sessions: {
        [uuid]: createSessionState({
          uuid,
          questionnaire_id: 'jipsi',
          file: 'jipsi.v1.json',
          title: meta.title,
        }),
      },
    });

    await page.goto(`/s/${uuid}`);
    await expect(page.getByRole('heading', { level: 1 })).toHaveText(meta.firstLabel);
    await page.getByRole('button', { name: 'Weiter' }).click();
    await expect(page.getByText('Bitte wählen Sie eine Antwort.')).toBeVisible();
    await captureShot(page, 'flow-jipsi-validierung', testInfo);
  });

  test('Weiter / Zurück speichert Fortschritt (jipsi)', async ({ page }, testInfo) => {
    const meta = readQuestionnaireMeta('jipsi.v1.json');
    const uuid = 'sess-nav';
    const state = createSessionState({
      uuid,
      questionnaire_id: 'jipsi',
      file: 'jipsi.v1.json',
      title: meta.title,
    });
    await mockSurveyApi(page, { sessions: { [uuid]: state } });

    await page.goto(`/s/${uuid}`);
    await captureShot(page, 'flow-jipsi-nav-frage-01', testInfo);
    await answerCurrentQuestion(page);
    await expectProgress(page, 2, meta.itemCount);
    await captureShot(page, 'flow-jipsi-nav-frage-02', testInfo);

    await page.getByRole('button', { name: 'Zurück' }).click();
    await expectProgress(page, 1, meta.itemCount);
    await captureShot(page, 'flow-jipsi-nav-zurueck', testInfo);
    expect(Object.keys(state.answers).length).toBeGreaterThan(0);
    expect(state.progress_index).toBe(0);
  });

  test('jipsi komplett ausfüllen und abschliessen', async ({ page }, testInfo) => {
    const meta = readQuestionnaireMeta('jipsi.v1.json');
    const uuid = 'sess-jipsi-full';
    await mockSurveyApi(page, {
      sessions: {
        [uuid]: createSessionState({
          uuid,
          questionnaire_id: 'jipsi',
          file: 'jipsi.v1.json',
          title: meta.title,
        }),
      },
    });

    await page.goto(`/s/${uuid}`);
    await completeQuestionnaire(page, meta.itemCount, {
      id: 'jipsi',
      testInfo,
      afterAnswer: true,
    });
  });

  test('screening komplett ausfüllen und abschliessen', async ({ page }, testInfo) => {
    const meta = readQuestionnaireMeta('screening.v1.json');
    const uuid = 'sess-screening-full';
    await mockSurveyApi(page, {
      sessions: {
        [uuid]: createSessionState({
          uuid,
          questionnaire_id: 'screening',
          file: 'screening.v1.json',
          title: meta.title,
        }),
      },
    });

    await page.goto(`/s/${uuid}`);
    await completeQuestionnaire(page, meta.itemCount, {
      id: 'screening',
      testInfo,
      // jede 3. Frage plus erste und letzte, inklusive Antwortzustände
      every: 3,
      afterAnswer: true,
    });
  });

  for (const file of ['ebi.v1.json', 'scl_k9.v1.json', 'ace_d.v1.json'] as const) {
    test(`${file} komplett ausfüllen und abschliessen`, async ({ page }, testInfo) => {
      const meta = readQuestionnaireMeta(file);
      const uuid = `sess-full-${meta.id}`;
      await mockSurveyApi(page, {
        sessions: {
          [uuid]: createSessionState({
            uuid,
            questionnaire_id: meta.id,
            file,
            title: meta.title,
          }),
        },
      });
      await page.goto(`/s/${uuid}`);
      await completeQuestionnaire(page, meta.itemCount, {
        id: meta.id,
        testInfo,
        afterAnswer: true,
      });
    });
  }

  test('410 nach Abschluss: Link ungültig', async ({ page }, testInfo) => {
    const uuid = 'sess-done';
    await mockSurveyApi(page, {
      sessions: {
        [uuid]: createSessionState({
          uuid,
          questionnaire_id: 'jipsi',
          file: 'jipsi.v1.json',
          status: 'completed',
          completed: true,
        }),
      },
    });

    await page.goto(`/s/${uuid}`);
    await expect(page.getByRole('heading', { name: 'Link ungültig' })).toBeVisible();
    await expect(page.getByRole('button', { name: 'Weiter' })).toHaveCount(0);
    await captureShot(page, 'flow-link-ungueltig', testInfo);
  });
});

test.describe('Code + Wellen-Übersicht', () => {
  test('ungültiger Code zeigt Fehlermeldung', async ({ page }, testInfo) => {
    await mockSurveyApi(page, { accessErrorStatus: 404 });
    await page.goto('/');
    await page.getByRole('link', { name: 'Code eingeben' }).click();
    await captureShot(page, 'flow-code-eingabe', testInfo);
    await page.getByLabel('Zugangscode').fill('XXXXXXXXXX');
    await page.getByRole('button', { name: 'Weiter' }).click();
    await expect(page.getByText('Code unbekannt. Bitte prüfen Sie die Eingabe.')).toBeVisible();
    await captureShot(page, 'flow-code-fehler', testInfo);
  });

  test('gültiger Code → Fragebogenliste → Session', async ({ page }, testInfo) => {
    const access = waveAccessFixture();
    const jipsiMeta = readQuestionnaireMeta('jipsi.v1.json');
    await mockSurveyApi(page, {
      access,
      sessions: {
        'sess-jipsi': createSessionState({
          uuid: 'sess-jipsi',
          questionnaire_id: 'jipsi',
          file: 'jipsi.v1.json',
          title: jipsiMeta.title,
        }),
        'sess-screening': createSessionState({
          uuid: 'sess-screening',
          questionnaire_id: 'screening',
          file: 'screening.v1.json',
          title: 'Screening',
        }),
      },
    });

    await page.goto('/');
    await page.getByRole('link', { name: 'Code eingeben' }).click();
    await page.getByLabel('Zugangscode').fill(access.access_code);
    await page.getByRole('button', { name: 'Weiter' }).click();

    await expect(page.getByRole('heading', { name: 'Messzeitpunkt 1' })).toBeVisible();
    await expect(page.getByRole('link', { name: 'GIPSY / JIPSI' })).toBeVisible();
    await expect(page.getByRole('link', { name: 'Screening' })).toBeVisible();
    await captureShot(page, 'flow-wellen-liste', testInfo);

    await page.getByRole('link', { name: 'GIPSY / JIPSI' }).click();
    await expectProgress(page, 1, jipsiMeta.itemCount);
    await expect(page.getByRole('heading', { level: 1 })).toHaveText(jipsiMeta.firstLabel);
    await captureShot(page, 'flow-wellen-zu-jipsi', testInfo);
  });

  test('nach Abschluss: Link zurück zu weiteren Fragebögen', async ({ page }, testInfo) => {
    const meta = readQuestionnaireMeta('ebi.v1.json');
    const uuid = 'sess-return';
    const access = waveAccessFixture({ access_code: 'RETURNC0DE' });
    await mockSurveyApi(page, {
      access,
      sessions: {
        [uuid]: createSessionState({
          uuid,
          questionnaire_id: 'ebi',
          file: 'ebi.v1.json',
          title: meta.title,
        }),
      },
    });

    await page.goto(`/s/${uuid}?from=${encodeURIComponent(access.access_code)}`);
    await completeQuestionnaire(page, meta.itemCount, {
      id: 'ebi-return',
      testInfo,
      every: 2,
    });
    await page.getByRole('link', { name: 'Weitere Fragebögen' }).click();
    await expect(page.getByRole('heading', { name: 'Messzeitpunkt 1' })).toBeVisible();
    await captureShot(page, 'flow-zurueck-zur-liste', testInfo);
  });
});
