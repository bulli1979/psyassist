import { apiFetch } from './client';

export function graphFetch<T>(
  path: string,
  options: RequestInit = {},
  getToken?: () => Promise<string | null>,
): Promise<T> {
  const normalized = path.startsWith('/') ? path : `/${path}`;
  return apiFetch<T>(`/graph${normalized}`, options, getToken);
}
