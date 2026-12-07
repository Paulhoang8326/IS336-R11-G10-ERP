import { useQuery } from '@tanstack/react-query';
import { api, ApiError } from './api';
import type { Me } from '../types';

export const ME_KEY = ['me'] as const;

/** Phiên đăng nhập: null khi chưa đăng nhập (401). */
export function useMe() {
  return useQuery({
    queryKey: ME_KEY,
    queryFn: async () => {
      try {
        return await api.get<Me>('/auth/me');
      } catch (e) {
        if (e instanceof ApiError && e.status === 401) return null;
        throw e;
      }
    },
    staleTime: 5 * 60_000,
  });
}
