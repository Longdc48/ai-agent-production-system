/**
 * Strategy Store — 策略模式在前端的可见性基础设施
 *
 * 追踪当前活跃的瓶颈检测策略和调度策略，
 * 支持运行时切换和策略对比结果展示。
 */
import { create } from 'zustand';

export interface StrategyInfo {
  name: string;
  display_name: string;
  active: boolean;
}

export interface StrategyStatus {
  bottleneck: {
    active: string;
    available: StrategyInfo[];
  };
  scheduling: {
    active: string;
    available: StrategyInfo[];
  };
}

export interface StrategyCompareResult {
  station_count: number;
  bottleneck_comparison: Record<string, {
    display_name: string;
    bottleneck_count: number;
    top_bottleneck: {
      node_id: string;
      node_name: string;
      severity: number;
      cause: string;
    } | null;
    elapsed_ms: number;
  }>;
  scheduling_comparison: Record<string, {
    display_name: string;
    task_count: number;
    quality: Record<string, number>;
    first_order: string | null;
    elapsed_ms: number;
  }>;
}

interface StrategyState {
  /** 当前策略状态 */
  status: StrategyStatus | null;
  /** 策略对比结果 */
  compareResult: StrategyCompareResult | null;
  /** 加载状态 */
  loading: boolean;

  /** 更新策略状态 */
  updateStatus: (status: StrategyStatus) => void;
  /** 更新对比结果 */
  setCompareResult: (result: StrategyCompareResult | null) => void;
  /** 设置加载状态 */
  setLoading: (v: boolean) => void;
}

export const useStrategyStore = create<StrategyState>((set) => ({
  status: null,
  compareResult: null,
  loading: false,

  updateStatus: (status) => set({ status }),
  setCompareResult: (result) => set({ compareResult: result }),
  setLoading: (v) => set({ loading: v }),
}));
