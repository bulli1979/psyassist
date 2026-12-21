import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError, apiFetch } from './client';

describe('apiFetch', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('returns JSON on 200', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => ({ ok: true }),
      }),
    );
    await expect(apiFetch('/settings')).resolves.toEqual({ ok: true });
  });

  it('returns undefined on 204', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        status: 204,
        json: async () => {
          throw new Error('empty');
        },
      }),
    );
    await expect(apiFetch<void>('/settings', { method: 'DELETE' })).resolves.toBeUndefined();
  });

  it('throws ApiError with status', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: false,
        status: 400,
        statusText: 'Bad Request',
        text: async () => 'invalid patch',
      }),
    );
    await expect(apiFetch('/settings')).rejects.toMatchObject({
      status: 400,
      message: 'invalid patch',
    });
    await expect(apiFetch('/settings')).rejects.toBeInstanceOf(ApiError);
  });

  it('attaches bearer token via getToken', async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({}),
    });
    vi.stubGlobal('fetch', fetchMock);
    await apiFetch('/settings', {}, async () => 'settings-token');
    const headers = new Headers((fetchMock.mock.calls[0]?.[1] as RequestInit).headers);
    expect(headers.get('Authorization')).toBe('Bearer settings-token');
  });
});
