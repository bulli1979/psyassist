import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { OmegaBadge } from './OmegaBadge';

describe('OmegaBadge', () => {
  it('nennt die Anzahl der Soziogramme', () => {
    const { rerender } = render(<OmegaBadge count={1} />);
    expect(screen.getByLabelText('Omega in 1 Soziogramm')).toHaveTextContent('o(1)');
    rerender(<OmegaBadge count={2} />);
    expect(screen.getByLabelText('Omega in 2 Soziogrammen')).toBeInTheDocument();
    rerender(<OmegaBadge count={0} />);
    expect(screen.queryByText(/Omega/)).not.toBeInTheDocument();
  });
});
