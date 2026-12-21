interface Props {
  score?: number | null;
}

export function emiTone(score: number): 'mid' | 'high' | 'low' {
  if (score >= 5) {
    return 'high';
  }
  if (score >= 4) {
    return 'mid';
  }
  return 'low';
}

export function EmiMark({ score }: Props) {
  if (score == null || Number.isNaN(score)) {
    return null;
  }
  const tone = emiTone(score);
  return (
    <span
      className={`emi-mark emi-mark-${tone}`}
      title={`EMI ${score}`}
      aria-label={`EMI-Wert ${score}`}
    >
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <circle cx="12" cy="8" r="4" />
        <path d="M5 20c1.4-3.2 3.8-4.8 7-4.8s5.6 1.6 7 4.8" />
      </svg>
    </span>
  );
}
