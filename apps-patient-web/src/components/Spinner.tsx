import type { ReactNode } from 'react';

/** Sichtbarer Ladekringel. Bleibt aus dem Accessible Name, damit Button-Texte gleich bleiben. */
export function Spinner() {
  return (
    <svg className="spinner" viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">
      <circle cx="12" cy="12" r="8" fill="none" stroke="currentColor" strokeWidth="3" opacity="0.28" />
      <path
        d="M20 12a8 8 0 0 0-8-8"
        fill="none"
        stroke="currentColor"
        strokeWidth="3"
        strokeLinecap="round"
      />
    </svg>
  );
}

export function LoadingStatus({ children }: { children: ReactNode }) {
  return (
    <p className="muted loading-status" role="status">
      <Spinner />
      {children}
    </p>
  );
}
