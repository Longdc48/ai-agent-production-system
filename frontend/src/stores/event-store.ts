/**
 * Event Store — 观察者模式在前端的可见性基础设施
 *
 * 追踪 EventBus 上所有发布的事件，
 * Dashboard 上的 EventFlowPanel 通过此 Store 展示
 * "发布者 → EventBus → 订阅者" 的完整链路。
 */
import { create } from 'zustand';

export interface EventLogEntry {
  event_id: string;
  event_type: string;
  source: string;
  severity: string;
  occurred_at: string;
  summary: string;
}

interface EventState {
  /** 事件日志列表（最新在前） */
  events: EventLogEntry[];
  /** 总发布事件数 */
  totalPublished: number;
  /** 各类型事件计数 */
  typeCounts: Record<string, number>;

  /** 用服务端历史事件初始化 */
  initFromServer: (data: { total_published: number; events: EventLogEntry[] }) => void;
  /** WebSocket 实时推送新事件 */
  pushEvent: (entry: EventLogEntry) => void;
}

export const useEventStore = create<EventState>((set) => ({
  events: [],
  totalPublished: 0,
  typeCounts: {},

  initFromServer: (data) => {
    const typeCounts: Record<string, number> = {};
    data.events.forEach((e) => {
      typeCounts[e.event_type] = (typeCounts[e.event_type] || 0) + 1;
    });
    set({
      events: data.events.slice(0, 50),
      totalPublished: data.total_published,
      typeCounts,
    });
  },

  pushEvent: (entry) => {
    set((state) => {
      const newEvents = [entry, ...state.events].slice(0, 50);
      const typeCounts = { ...state.typeCounts };
      typeCounts[entry.event_type] = (typeCounts[entry.event_type] || 0) + 1;
      return {
        events: newEvents,
        totalPublished: state.totalPublished + 1,
        typeCounts,
      };
    });
  },
}));
