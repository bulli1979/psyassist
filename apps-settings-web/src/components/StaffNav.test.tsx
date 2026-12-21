import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { StaffNav } from './StaffNav';

describe('StaffNav', () => {
  it('markiert die aktuelle App und verlinkt die anderen', () => {
    render(<StaffNav active="settings" />);
    expect(screen.getByText('Einstellungen')).toHaveAttribute('aria-current', 'page');
    expect(screen.getByRole('link', { name: 'Patienten' })).toHaveAttribute(
      'href',
      'http://localhost:3002',
    );
    expect(screen.getByRole('link', { name: 'Chat' })).toHaveAttribute('href', 'http://localhost:3000');
  });
});
