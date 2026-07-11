/**
 * 共享类型定义 — 供所有组件和 Store 使用
 */

// ============================================================
//  产线指标
// ============================================================

export interface MetricsEntry {
  nodeId: string;
  timestamp: string;
  oee: number;
  throughput: number;
  utilization: number;
  defectRate: number;
  wip: number;
}

// ============================================================
//  告警
// ============================================================

export interface AlertEntry {
  eventId: string;
  type: string;
  source: string;
  severity: 'info' | 'warn' | 'critical';
  summary: string;
  stationId?: string;
  timestamp: string;
  aiProvider?: string;
  aiAnalyzed?: boolean;
  aiModel?: string;
}

// ============================================================
//  瓶颈
// ============================================================

export interface BottleneckInfo {
  stationId: string;
  stationName: string;
  severity: number;
  cause: string;
  summary: string;
  timestamp: string;
  aiProvider?: string;
  aiAnalyzed?: boolean;
  aiModel?: string;
  optimizations?: string[];
}

// ============================================================
//  优化方案
// ============================================================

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

// ============================================================
//  排程任务
// ============================================================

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

// ============================================================
//  策略
// ============================================================

export interface StrategyInfo {
  name: string;
  display_name: string;
  active: boolean;
}

export interface StrategyStatus {
  bottleneck: { active: string; available: StrategyInfo[] };
  scheduling: { active: string; available: StrategyInfo[] };
}

export interface StrategyCompareResult {
  station_count: number;
  bottleneck_comparison: Record<string, {
    display_name: string;
    bottleneck_count: number;
    top_bottleneck: { node_id: string; node_name: string; severity: number; cause: string } | null;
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

// ============================================================
//  事件日志
// ============================================================

export interface EventLogEntry {
  event_id: string;
  event_type: string;
  source: string;
  severity: string;
  occurred_at: string;
  summary: string;
}
