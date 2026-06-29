/**
 * Zustand Store — 产线瓶颈状态 (Phase 3 新增)
 *
 * 订阅 BottleneckDetected 事件后更新。
 * Dashboard 瓶颈卡片消费此状态。
 */

import { create } from 'zustand';

export interface BottleneckInfo {
  stationId: string;
  stationName: string;
  severity: number;      // 0.0 ~ 1.0
  cause: string;
  summary: string;
  timestamp: string;
  // Phase 5: AI 来源 + 优化建议
  aiProvider?: string;
  aiAnalyzed?: boolean;
  aiModel?: string;
  optimizations?: string[];
}

interface BottleneckState {
  current: BottleneckInfo | null;
  updateBottleneck: (info: BottleneckInfo) => void;
  clearBottleneck: () => void;
}

export const useBottleneckStore = create<BottleneckState>((set) => ({
  current: null,
  updateBottleneck: (info) =>
    set({ current: { ...info, timestamp: info.timestamp || new Date().toISOString() } }),
  clearBottleneck: () => set({ current: null }),
}));
