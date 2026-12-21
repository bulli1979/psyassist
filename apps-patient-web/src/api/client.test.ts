import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError, apiFetch } from './client';

describe('apiFetch', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('returns parsed JSON on success', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => ({ id: '1' }),
      }),
    );
    const data = await apiFetch<{ id: string }>('/x');
    expect(data.id).toBe('1');
  });

  it('returns undefined on 204', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        status: 204,
        json: async () => {
          throw new Error('no json');
        },
      }),
    );
    await expect(apiFetch<void>('/del', { method: 'DELETE' })).resolves.toBeUndefined();
  });

  it('throws ApiError with response status', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: false,
        status: 403,
        statusText: 'Forbidden',
        text: async () => 'no access',
      }),
    );
    await expect(apiFetch('/secret')).rejects.toMatchObject({
      name: 'ApiError',
      status: 403,
      message: 'no access',
    });
    await expect(apiFetch('/secret')).rejects.toBeInstanceOf(ApiError);
  });

  it('adds Authorization header when getToken returns a token', async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({}),
    });
    vi.stubGlobal('fetch', fetchMock);

    await apiFetch('/secure', { method: 'GET' }, async () => 'test-jwt');

    const [, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    const headers = new Headers(init.headers);
    expect(headers.get('Authorization')).toBe('Bearer test-jwt');
  });

  it('omits Authorization when getToken returns null', async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({}),
    });
    vi.stubGlobal('fetch', fetchMock);

    await apiFetch('/open', { method: 'GET' }, async () => null);

    const [, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    const headers = new Headers(init.headers);
    expect(headers.has('Authorization')).toBe(false);
  });
});
