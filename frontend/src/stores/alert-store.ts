/**
 * Zustand Store — 实时告警流 (MVP ~10 行)
 *
 * 订阅 AnomalyDetected 事件后追加告警。
 * Post-MVP: 增加确认/关闭动作。
 */

import { create } from 'zustand';

export interface AlertEntry {
  eventId: string;
  type: string;
  source: string;
  severity: 'info' | 'warn' | 'critical';
  summary: string;
  stationId?: string;
  timestamp: string;
  // Phase 5: AI 来源标记
  aiProvider?: string;
  aiAnalyzed?: boolean;
  aiModel?: string;
}

interface AlertState {
  alerts: AlertEntry[];
  addAlert: (alert: AlertEntry) => void;
  dismissAlert: (eventId: string) => void;
}

export const useAlertStore = create<AlertState>((set) => ({
  alerts: [],
  addAlert: (alert) =>
    set((state) => ({
      alerts: [alert, ...state.alerts].slice(0, 100),
    })),
  dismissAlert: (eventId) =>
    set((state) => ({
      alerts: state.alerts.filter((a) => a.eventId !== eventId),
    })),
}));
