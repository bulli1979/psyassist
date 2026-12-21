import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { graphFetch } from './graph';

describe('graphFetch', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('prefixes paths with /graph', async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => [],
    });
    vi.stubGlobal('fetch', fetchMock);

    await graphFetch('patients');

    expect(fetchMock.mock.calls[0]?.[0]).toBe('http://localhost:8080/graph/patients');
  });

  it('keeps leading slash when path already has one', async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({}),
    });
    vi.stubGlobal('fetch', fetchMock);

    await graphFetch('/patients/p1');

    expect(fetchMock.mock.calls[0]?.[0]).toBe('http://localhost:8080/graph/patients/p1');
  });
});
