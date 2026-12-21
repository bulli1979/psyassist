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

export function pickScreeningAddiction(
  sessions: { questionnaire_id?: string | null; metrics?: Record<string, unknown> }[],
): AddictionFreeText | null {
  const screening = sessions.find((s) => s.questionnaire_id === 'screening');
  if (!screening?.metrics) {
    return null;
  }
  const block = screening.metrics.addiction_free_text;
  if (!block || typeof block !== 'object') {
    return null;
  }
  return block as AddictionFreeText;
}

export function formatAddictionCell(data: AddictionFreeText | null | undefined): string {
  if (!data?.raw_text?.trim()) {
    return '—';
  }
  const matches = data.matches ?? [];
  if (matches.length > 0) {
    return matches.map((m) => m.label_de).join(', ');
  }
  if (data.low_risk_only) {
    return 'kein Treffer (Alltag)';
  }
  return 'kein Treffer';
}