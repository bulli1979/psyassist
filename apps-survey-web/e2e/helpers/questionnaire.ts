import { expect, type Page, type TestInfo } from '@playwright/test';
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { captureShot } from './screenshots';

const here = path.dirname(fileURLToPath(import.meta.url));
export const QUESTIONNAIRES_DIR = path.resolve(here, '../../public/questionnaires');

export const QUESTIONNAIRE_CATALOG = [
  { id: 'jipsi', file: 'jipsi.v1.json' },
  { id: 'screening', file: 'screening.v1.json' },
  { id: 'ebi', file: 'ebi.v1.json' },
  { id: 'opd_kf', file: 'opd_kf.v1.json' },
  { id: 'opd_kf36', file: 'opd_kf36.v1.json' },
  { id: 'entlassung', file: 'entlassung.v1.json' },
  { id: 'ace_d', file: 'ace_d.v1.json' },
  { id: 'scl_k9', file: 'scl_k9.v1.json' },
  { id: 'anamnesebogen', file: 'anamnesebogen.v1.json' },
] as const;

export type CatalogEntry = (typeof QUESTIONNAIRE_CATALOG)[number];

export function readQuestionnaireMeta(file: string): { id: string; title: string; itemCount: number; firstLabel: string } {
  const raw = JSON.parse(readFileSync(path.join(QUESTIONNAIRES_DIR, file), 'utf8')) as {
    id: string;
    title: string;
    items: Array<{ label: string }>;
  };
  return {
    id: raw.id,
    title: raw.title,
    itemCount: raw.items.length,
    firstLabel: raw.items[0]?.label ?? '',
  };
}

/**
 * Beantwortet die aktuelle Frage.
 * Ein Tipp auf eine Option speichert und geht weiter.
 * Freitext, Zahl und Datum bleiben stehen, bis Weiter gedrückt wird.
 */
export async function answerCurrentQuestion(page: Page): Promise<boolean> {
  const field = page.locator('.touch-field').first();
  if (await field.count()) {
    const type = await field.getAttribute('type');
    const mode = await field.getAttribute('inputmode');
    if (type === 'date') {
      await field.fill('1990-05-01');
    } else if (type === 'number' || mode === 'decimal') {
      await field.fill('3');
    } else {
      await field.fill('Testantwort');
    }
    return false;
  }
  const option = page.locator('.yes-no-option, .choice-option, .scale-key, .scale-option').first();
  if ((await option.count()) === 0) {
    return false;
  }
  await expect(option).toBeVisible();
  await option.click();
  return true;
}

export async function expectProgress(page: Page, current: number, total: number) {
  await expect(page.getByText(`Frage ${current} von ${total}`)).toBeVisible();
}

export type CompleteOptions = {
  /** Präfix für Screenshot-Dateinamen, z. B. jipsi */
  id?: string;
  testInfo?: TestInfo;
  /** Screenshot jede n-te Frage (1 = alle). Erste und letzte Frage immer. */
  every?: number;
  /** Zusätzlich Screenshot nach Antwortwahl, vor Weiter/Abschliessen */
  afterAnswer?: boolean;
};

function shouldShot(i: number, itemCount: number, every: number): boolean {
  return i === 1 || i === itemCount || i % every === 0;
}

export async function completeQuestionnaire(page: Page, itemCount: number, opts: CompleteOptions = {}) {
  const id = opts.id ?? 'fragebogen';
  const every = opts.every ?? 1;
  const testInfo = opts.testInfo;

  for (let i = 1; i <= itemCount; i += 1) {
    await expectProgress(page, i, itemCount);
    if (shouldShot(i, itemCount, every)) {
      await captureShot(page, `${id}-frage-${String(i).padStart(2, '0')}`, testInfo);
    }
    const advanced = await answerCurrentQuestion(page);
    if (!advanced && opts.afterAnswer && shouldShot(i, itemCount, every)) {
      await captureShot(page, `${id}-frage-${String(i).padStart(2, '0')}-antwort`, testInfo);
    }
    if (!advanced) {
      if (i < itemCount) {
        await page.getByRole('button', { name: 'Weiter' }).click();
      } else {
        await page.getByRole('button', { name: 'Abschliessen' }).click();
      }
    }
  }
  await expect(page.getByRole('heading', { name: 'Vielen Dank' })).toBeVisible();
  await captureShot(page, `${id}-danke`, testInfo);
}
