export interface MeasurementExportRow {
  patient_id: string;
  patient_number?: string | null;
  wave_number?: number | null;
  wave_label?: string | null;
  questionnaire_id?: string | null;
  completed_at?: string | null;
  scores: Record<string, string | number | null>;
}

const FIXED_COLUMNS: { key: keyof MeasurementExportRow; label: string }[] = [
  { key: 'patient_id', label: 'Patienten-ID' },
  { key: 'patient_number', label: 'Patientennummer' },
  { key: 'wave_number', label: 'Messzeitpunkt' },
  { key: 'wave_label', label: 'Bezeichnung' },
  { key: 'questionnaire_id', label: 'Fragebogen' },
  { key: 'completed_at', label: 'Abgeschlossen' },
];

function cell(value: string | number | null | undefined): string {
  if (value == null) {
    return '';
  }
  const text = String(value);
  if (/[;"\n\r]/.test(text)) {
    return `"${text.replaceAll('"', '""')}"`;
  }
  return text;
}

export function measurementsToCsv(rows: MeasurementExportRow[]): string {
  const scoreKeys = [...new Set(rows.flatMap((row) => Object.keys(row.scores ?? {})))].sort(
    (a, b) => a.localeCompare(b, 'de'),
  );
  const header = [...FIXED_COLUMNS.map((column) => column.label), ...scoreKeys];
  const lines = [header.join(';')];
  for (const row of rows) {
    const fixed = FIXED_COLUMNS.map((column) => cell(row[column.key] as string | number | null));
    const scores = scoreKeys.map((key) => cell(row.scores?.[key]));
    lines.push([...fixed, ...scores].join(';'));
  }
  return lines.join('\r\n');
}

export function downloadMeasurementsCsv(rows: MeasurementExportRow[], filename: string): void {
  const csv = `\uFEFF${measurementsToCsv(rows)}`;
  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}
