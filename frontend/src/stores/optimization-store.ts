/**
 * Zustand Store — 优化方案状态 (Phase 6 新增)
 *
 * 订阅 OptimizationProposed 事件后更新。
 * Dashboard 优化方案卡片消费此状态。
 */

import { create } from 'zustand';

export interface OptimizationScheme {
  key: string;
  label: string;
  description: string;
  recommendations: string[];
  source: string;
  estimated_cost: number;
  estimated_impact: number;
  score: number;
}

export interface OptimizationInfo {
  stationId: string;
  stationName: string;
  schemes: OptimizationScheme[];
  summary: string;
  totalSchemes: number;
  timestamp: string;
}

interface OptimizationState {
  current: OptimizationInfo | null;
  updateOptimization: (info: OptimizationInfo) => void;
  clearOptimization: () => void;
}

export const useOptimizationStore = create<OptimizationState>((set) => ({
  current: null,
  updateOptimization: (info) =>
    set({ current: { ...info, timestamp: info.timestamp || new Date().toISOString() } }),
  clearOptimization: () => set({ current: null }),
}));
