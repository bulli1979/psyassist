import { expect, test } from '@playwright/test';
import { createSessionState, mockSurveyApi } from './helpers/apiMock';
import {
  QUESTIONNAIRE_CATALOG,
  answerCurrentQuestion,
  expectProgress,
  readQuestionnaireMeta,
} from './helpers/questionnaire';
import { captureShot } from './helpers/screenshots';

for (const entry of QUESTIONNAIRE_CATALOG) {
  test(`lädt ${entry.id} und zeigt erste Frage`, async ({ page }, testInfo) => {
    const meta = readQuestionnaireMeta(entry.file);
    const uuid = `sess-${entry.id}`;
    await mockSurveyApi(page, {
      sessions: {
        [uuid]: createSessionState({
          uuid,
          questionnaire_id: entry.id,
          file: entry.file,
          title: meta.title,
        }),
      },
    });

    await page.goto(`/s/${uuid}`);
    await expectProgress(page, 1, meta.itemCount);
    await expect(page.getByRole('heading', { level: 1 })).toHaveText(meta.firstLabel);
    await captureShot(page, `smoke-${entry.id}-frage-01`, testInfo);

    const choices = page.locator('.yes-no-option, .choice-option, .scale-key, .scale-option, .touch-field');
    // Freitext-Items (Entlassung, Anamnese) haben im MVP noch kein Eingabefeld —
    // dann reicht der sichtbare Fragetitel. Ein Klick auf eine Option geht weiter.
    if ((await choices.count()) > 0) {
      await answerCurrentQuestion(page);
      await captureShot(page, `smoke-${entry.id}-frage-01-antwort`, testInfo);
    }
  });
}
