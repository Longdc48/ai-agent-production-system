/**
 * Zustand Store — 工位实时指标 (MVP ~10 行)
 *
 * 订阅 MetricsCollected 事件后更新。
 * Post-MVP: 增加 factoryMetrics 聚合数据。
 */

import { create } from 'zustand';

export interface MetricsEntry {
  nodeId: string;
  timestamp: string;
  oee: number;
  throughput: number;
  utilization: number;
  defectRate: number;
  wip: number;
}

interface MetricsState {
  metrics: MetricsEntry[];
  updateMetrics: (snapshot: MetricsEntry) => void;
}

export const useMetricsStore = create<MetricsState>((set) => ({
  metrics: [],
  updateMetrics: (snapshot) =>
    set((state) => ({
      metrics: [
        ...state.metrics.filter((m) => m.nodeId !== snapshot.nodeId),
        snapshot,
      ],
    })),
}));
