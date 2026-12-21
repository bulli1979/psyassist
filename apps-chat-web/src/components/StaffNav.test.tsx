import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { StaffNav } from './StaffNav';

describe('StaffNav', () => {
  it('markiert den Chat und verlinkt die anderen Apps', () => {
    render(<StaffNav active="chat" />);
    expect(screen.getByText('Chat')).toHaveAttribute('aria-current', 'page');
    expect(screen.getByRole('link', { name: 'Patienten' })).toHaveAttribute(
      'href',
      'http://localhost:3002',
    );
    expect(screen.getByRole('link', { name: 'Einstellungen' })).toHaveAttribute(
      'href',
      'http://localhost:3001',
    );
  });
});
