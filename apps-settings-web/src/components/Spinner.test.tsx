import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { LoadingStatus, Spinner } from './Spinner';

describe('Spinner', () => {
  it('meldet den Ladezustand und lässt den Button-Namen frei', () => {
    render(
      <button type="button">
        <Spinner />
        Speichern
      </button>,
    );
    expect(screen.getByRole('button', { name: 'Speichern' })).toBeInTheDocument();
    render(<LoadingStatus>Einstellungen werden geladen…</LoadingStatus>);
    expect(screen.getByRole('status')).toHaveTextContent('Einstellungen werden geladen…');
  });
});
