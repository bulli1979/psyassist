import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it } from 'vitest';
import { forgetWaveCode, rememberWaveCode } from '../waveCode';
import { OverviewPage } from './OverviewPage';

describe('OverviewPage', () => {
  beforeEach(() => {
    forgetWaveCode();
  });

  it('zeigt die Code-Eingabe und bei gemerktem Code den Weiter-Link', () => {
    const { unmount } = render(
      <MemoryRouter>
        <OverviewPage />
      </MemoryRouter>,
    );
    expect(screen.getByRole('link', { name: 'Code eingeben' })).toHaveAttribute('href', '/code');
    expect(
      screen.queryByRole('link', { name: 'Weiter zu meinen Fragebögen' }),
    ).not.toBeInTheDocument();
    unmount();

    rememberWaveCode('ABCDEFGHJK');
    render(
      <MemoryRouter>
        <OverviewPage />
      </MemoryRouter>,
    );
    expect(screen.getByRole('link', { name: 'Weiter zu meinen Fragebögen' })).toHaveAttribute(
      'href',
      '/meine',
    );
  });
});
