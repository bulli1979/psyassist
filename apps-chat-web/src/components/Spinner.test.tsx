import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { LoadingStatus, Spinner } from './Spinner';

describe('Spinner', () => {
  it('meldet den Ladezustand und lässt den Button-Namen frei', () => {
    render(
      <button type="button">
        <Spinner />
        Senden
      </button>,
    );
    expect(screen.getByRole('button', { name: 'Senden' })).toBeInTheDocument();
    render(<LoadingStatus>Antwort wird geladen…</LoadingStatus>);
    expect(screen.getByRole('status')).toHaveTextContent('Antwort wird geladen…');
  });
});
