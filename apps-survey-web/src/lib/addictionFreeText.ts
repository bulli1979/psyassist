export interface AddictionFreeTextMatch {
  id: string;
  label_de: string;
  kind?: string;
}

export interface AddictionFreeText {
  item_id?: string;
  raw_text?: string;
  matches?: AddictionFreeTextMatch[];
  low_risk_only?: boolean;
  confidence?: string;
}

export function addictionFreeTextSummary(data: AddictionFreeText | null | undefined): {
  show: boolean;
  title: string;
  lines: string[];
  emphasis: 'none' | 'hint' | 'match';
} {
  if (!data?.raw_text?.trim()) {
    return { show: false, title: '', lines: [], emphasis: 'none' };
  }
  const matches = data.matches ?? [];
  if (matches.length > 0) {
    return {
      show: true,
      title: 'Auswertung Ihrer Medien-Angabe',
      lines: [
        `Ihre Antwort: „${data.raw_text.trim()}“`,
        `Automatischer Abgleich (Hinweis für das Team, keine Diagnose): ${matches
          .map((m) => m.label_de)
          .join(', ')}`,
      ],
      emphasis: 'match',
    };
  }
  if (data.low_risk_only) {
    return {
      show: true,
      title: 'Auswertung Ihrer Medien-Angabe',
      lines: [
        `Ihre Antwort: „${data.raw_text.trim()}“`,
        'Im Katalog wurde kein suchtspezifischer Bezug erkannt (alltägliche Aktivität).',
      ],
      emphasis: 'hint',
    };
  }
  return {
    show: true,
    title: 'Auswertung Ihrer Medien-Angabe',
    lines: [
      `Ihre Antwort: „${data.raw_text.trim()}“`,
      'Im Katalog wurde kein passender Hinweis gefunden.',
    ],
    emphasis: 'hint',
  };
}