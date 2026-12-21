import { afterEach, describe, expect, it } from 'vitest';
import { forgetWaveCode, readWaveCode, rememberWaveCode } from './waveCode';

describe('waveCode', () => {
  afterEach(() => {
    forgetWaveCode();
  });

  it('merkt sich den Code und vergisst ihn wieder', () => {
    expect(readWaveCode()).toBeNull();
    rememberWaveCode('ab3 dk');
    expect(readWaveCode()).toBe('ab3 dk');
    forgetWaveCode();
    expect(readWaveCode()).toBeNull();
  });
});
