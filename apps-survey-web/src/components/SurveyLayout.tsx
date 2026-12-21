import type { ReactNode } from 'react';
import { BrandFooter, BrandLoginHero } from './brand/PsyAssistBrand';

export function SurveyLayout({
  children,
  hero = false,
  footer = true,
}: {
  children: ReactNode;
  /** Grössere Marke wie auf dem Klinik-Login (Startseiten). */
  hero?: boolean;
  /** Footer ausblenden z. B. während Vollbild-Fragebogen. */
  footer?: boolean;
}) {
  return (
    <div className="survey-layout">
      {hero ? (
        <div className="survey-brand-hero">
          <BrandLoginHero />
        </div>
      ) : null}
      {children}
      {footer ? <BrandFooter /> : null}
    </div>
  );
}