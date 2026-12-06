import { useQuery } from '@tanstack/react-query';
import { useEffect, useState } from 'react';
import { api } from './api';
import type { DeliveryWindow } from './types';

/** Giờ chốt kế tiếp và ngày giao của đơn đặt bây giờ (do backend tính). Tự tải lại khi qua giờ chốt. */
export function useDeliveryWindow() {
  const q = useQuery({
    queryKey: ['delivery-window'],
    queryFn: () => api.get<DeliveryWindow>('/orders/delivery-window'),
    staleTime: 60_000,
  });
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), 30_000);
    return () => clearInterval(t);
  }, []);
  const cutoffAt = q.data ? new Date(q.data.cutoffAt).getTime() : null;
  const { refetch } = q;
  useEffect(() => {
    if (cutoffAt !== null && now >= cutoffAt) void refetch();
  }, [now, cutoffAt, refetch]);
  return { window: q.data, now, isError: q.isError };
}
