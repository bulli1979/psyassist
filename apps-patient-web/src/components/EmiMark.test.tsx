import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { EmiMark, emiTone } from './EmiMark';

describe('EmiMark', () => {
  it('färbt ab 4 gelb und ab 5 rot', () => {
    expect(emiTone(3)).toBe('low');
    expect(emiTone(4)).toBe('mid');
    expect(emiTone(5)).toBe('high');
  });

  it('zeigt den Wert und lässt leere Scores weg', () => {
    const { rerender } = render(<EmiMark score={5} />);
    expect(screen.getByLabelText('EMI-Wert 5')).toHaveClass('emi-mark-high');
    rerender(<EmiMark score={null} />);
    expect(screen.queryByLabelText(/EMI-Wert/)).not.toBeInTheDocument();
  });
});
