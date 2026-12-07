import { useQuery } from '@tanstack/react-query';
import { useEffect, useState } from 'react';
import { api } from '../lib/api';
import type { DeliveryWindow } from '../types';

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

function hoursInTz(ms: number, tz: string): number {
  const p = Object.fromEntries(
    new Intl.DateTimeFormat('en-US', { timeZone: tz, hour: '2-digit', minute: '2-digit', hourCycle: 'h23' })
      .formatToParts(new Date(ms))
      .map((x) => [x.type, x.value]),
  );
  return Number(p.hour) + Number(p.minute) / 60;
}

/** Phần ngày đã trôi tới giờ chốt (0–1); qua giờ chốt thì tính tới giờ chốt hôm sau. */
export function cutoffProgress(w: DeliveryWindow, now: number): number {
  const [ch, cm] = w.cutoff.split(':').map(Number);
  const cut = ch + cm / 60;
  const h = hoursInTz(now, w.timezone);
  return w.beforeCutoff ? Math.min(1, h / cut) : Math.min(1, (h - cut) / 24);
}
