import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { CARE_LABEL, CareSettingOptions, careRank } from './careSettings';

describe('careSettings', () => {
  it('ordnet bekannte Aufenthaltsformen vor unbekannten', () => {
    expect(careRank('stationaer')).toBeLessThan(careRank('ambulant'));
    expect(careRank('unbekannt')).toBeGreaterThan(careRank('ambulant'));
    expect(CARE_LABEL.tagesklinik_tk).toBe('Tagesklinik (TK)');
  });

  it('bietet die drei Aufenthaltsformen als Optionen', () => {
    render(
      <select aria-label="Aufenthaltsform">
        <CareSettingOptions />
      </select>,
    );
    expect(screen.getByRole('option', { name: 'Stationär' })).toBeInTheDocument();
    expect(screen.getByRole('option', { name: 'Ambulant' })).toBeInTheDocument();
  });
});
