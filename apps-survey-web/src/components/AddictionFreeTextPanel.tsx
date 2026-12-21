import { addictionFreeTextSummary, type AddictionFreeText } from '../lib/addictionFreeText';

export function AddictionFreeTextPanel({ data }: { data: AddictionFreeText | null }) {
  const summary = addictionFreeTextSummary(data);
  if (!summary.show) {
    return null;
  }
  const className =
    summary.emphasis === 'match'
      ? 'addiction-panel addiction-panel-match'
      : 'addiction-panel addiction-panel-neutral';
  return (
    <aside className={className} aria-label={summary.title}>
      <h2 className="addiction-panel-title">{summary.title}</h2>
      {summary.lines.map((line) => (
        <p key={line} className="addiction-panel-line">
          {line}
        </p>
      ))}
      <p className="addiction-panel-note addiction-panel-ki">
        Hinweis: Diese Einschätzung wurde durch KI (automatisierte Auswertung) erstellt und muss
        durch Fachpersonal überprüft werden.
      </p>
    </aside>
  );
}