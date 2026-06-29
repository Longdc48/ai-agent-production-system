/**
 * Zustand Store — 排程状态 (Phase 7 新增)
 */

import { create } from 'zustand';

export interface ScheduleTask {
  taskId: string;
  orderId: string;
  orderName: string;
  stationId: string;
  stationName: string;
  quantity: number;
  plannedStart: string;
  plannedEnd: string;
  durationMinutes: number;
  status: string;
}

export interface ScheduleInfo {
  tasks: ScheduleTask[];
  orders: { id: string; name: string; quantity: number }[];
  quality: { on_time_rate: number; load_balance: number; total_makespan_minutes: number; score: number };
  summary: string;
  scheduler: string;
  totalTasks: number;
  timestamp: string;
}

interface ScheduleState {
  current: ScheduleInfo | null;
  updateSchedule: (info: ScheduleInfo) => void;
}

export const useScheduleStore = create<ScheduleState>((set) => ({
  current: null,
  updateSchedule: (info) =>
    set({ current: { ...info, timestamp: info.timestamp || new Date().toISOString() } }),
}));
