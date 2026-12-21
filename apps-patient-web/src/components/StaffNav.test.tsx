import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it } from 'vitest';
import { StaffNav } from './StaffNav';

describe('StaffNav', () => {
  it('markiert die Patientenliste und verlinkt den Chat', () => {
    render(
      <MemoryRouter>
        <StaffNav active="patients" />
      </MemoryRouter>,
    );
    expect(screen.getByRole('link', { name: 'Patienten' })).toHaveAttribute('aria-current', 'page');
    expect(screen.getByRole('link', { name: 'Chat' })).toHaveAttribute('href', '/chat');
    expect(screen.getByRole('link', { name: 'Einstellungen' })).toHaveAttribute('href');
  });
});
