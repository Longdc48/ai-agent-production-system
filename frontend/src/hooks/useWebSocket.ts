/**
 * WebSocket Hook — 连接后端事件总线 (~30 行)
 *
 * 功能:
 * - 自动连接 WebSocket
 * - subscribe(eventType, handler) 注册回调，返回 unsubscribe
 * - 断线自动重连（指数退避）
 */

import { useEffect, useRef, useCallback } from 'react';

type EventHandler = (payload: Record<string, unknown>) => void;

export function useWebSocket(url: string) {
  const handlersRef = useRef(new Map<string, Set<EventHandler>>());
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const attemptRef = useRef(0);

  const subscribe = useCallback(
    (eventType: string, handler: EventHandler) => {
      const handlers = handlersRef.current;
      if (!handlers.has(eventType)) {
        handlers.set(eventType, new Set());
      }
      handlers.get(eventType)!.add(handler);

      // 返回 unsubscribe 回调
      return () => {
        handlers.get(eventType)?.delete(handler);
      };
    },
    []
  );

  useEffect(() => {
    const connect = () => {
      const ws = new WebSocket(url);
      wsRef.current = ws;

      ws.onmessage = (event: MessageEvent) => {
        try {
          const { type, payload } = JSON.parse(event.data as string);
          const handlers = handlersRef.current;
          // 精确匹配 + 通配符
          [type, '*'].forEach((key) => {
            handlers.get(key)?.forEach((h) => h(payload as Record<string, unknown>));
          });
        } catch {
          // 忽略解析失败的消息
        }
      };

      ws.onopen = () => {
        attemptRef.current = 0; // 重置重连计数
      };

      ws.onclose = () => {
        // 指数退避重连: 1s → 2s → 4s ... → max 30s
        const delay = Math.min(1000 * 2 ** attemptRef.current, 30000);
        attemptRef.current += 1;
        reconnectTimerRef.current = setTimeout(connect, delay);
      };
    };

    connect();

    return () => {
      wsRef.current?.close();
      if (reconnectTimerRef.current) {
        clearTimeout(reconnectTimerRef.current);
      }
    };
  }, [url]);

  return { subscribe };
}
