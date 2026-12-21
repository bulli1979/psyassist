import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError, apiFetch } from './client';

describe('apiFetch', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('parses JSON body', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => ({ reply: 'hi' }),
      }),
    );
    const res = await apiFetch<{ reply: string }>('/chat');
    expect(res.reply).toBe('hi');
  });

  it('handles 204 without body', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        status: 204,
        json: async () => {
          throw new Error('no body');
        },
      }),
    );
    await expect(apiFetch<void>('/x', { method: 'DELETE' })).resolves.toBeUndefined();
  });

  it('throws ApiError on failure', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: false,
        status: 502,
        statusText: 'Bad Gateway',
        text: async () => 'upstream down',
      }),
    );
    await expect(apiFetch('/chat')).rejects.toMatchObject({
      status: 502,
      message: 'upstream down',
    });
    await expect(apiFetch('/chat')).rejects.toBeInstanceOf(ApiError);
  });

  it('sends Authorization when token is available', async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({}),
    });
    vi.stubGlobal('fetch', fetchMock);
    await apiFetch('/chat', { method: 'POST', body: '{}' }, async () => 'abc');
    const headers = new Headers((fetchMock.mock.calls[0]?.[1] as RequestInit).headers);
    expect(headers.get('Authorization')).toBe('Bearer abc');
  });
});
