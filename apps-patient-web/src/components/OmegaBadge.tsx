interface Props {
  count?: number | null;
}

export function OmegaBadge({ count }: Props) {
  if (count == null || count < 1) {
    return null;
  }
  const label = count === 1 ? 'Omega in 1 Soziogramm' : `Omega in ${count} Soziogrammen`;
  return (
    <span className="omega-badge" title={label} aria-label={label}>
      o({count})
    </span>
  );
}
