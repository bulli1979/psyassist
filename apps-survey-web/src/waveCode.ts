const CODE_KEY = 'prom_wave_code';
const MAX_AGE_SECONDS = 60 * 60 * 24 * 90;

export function rememberWaveCode(code: string) {
  document.cookie = `${CODE_KEY}=${encodeURIComponent(code)}; Path=/; Max-Age=${MAX_AGE_SECONDS}; SameSite=Lax`;
}

export function readWaveCode(): string | null {
  const match = document.cookie.match(/(?:^|; )prom_wave_code=([^;]*)/);
  if (!match) {
    return null;
  }
  return decodeURIComponent(match[1]);
}

export function forgetWaveCode() {
  document.cookie = `${CODE_KEY}=; Path=/; Max-Age=0; SameSite=Lax`;
}
