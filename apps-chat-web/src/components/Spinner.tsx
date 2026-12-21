import type { ReactNode } from 'react';

/** Sichtbarer Ladekringel. Bleibt aus dem Accessible Name, damit Button-Texte gleich bleiben. */
export function Spinner() {
  return <span className="spinner" aria-hidden="true" />;
}

export function LoadingStatus({ children }: { children: ReactNode }) {
  return (
    <p className="muted loading-status" role="status">
      <Spinner />
      {children}
    </p>
  );
}
