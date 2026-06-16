"""Observer 模式核心 —— 内存事件总线（~30 行 Python）。

MVP 使用 asyncio + dict 实现发布-订阅解耦。
Post-MVP 扩展: SQLite 持久化 + 死信队列 + 事件重放。

设计要点:
- subscribe() 返回 unsubscribe 回调 —— 防止内存泄漏
- publish() 异步分发 —— asyncio.create_task 不阻塞发布者
- 支持 "*" 通配符 —— 全局审计日志等场景
- 事件类型用字符串匹配 —— 新增事件类型无需修改 EventBus 代码
"""

import asyncio
import logging
from collections.abc import Callable, Awaitable

from domain.events.domain_events import DomainEvent

logger = logging.getLogger(__name__)

EventHandler = Callable[[DomainEvent], Awaitable[None]]


class EventBus:
    """内存事件总线 —— Observer 模式核心。

    使用示例:
        bus = EventBus()
        unsub = bus.subscribe("AnomalyDetected", my_handler)
        await bus.publish(AnomalyDetected(source="monitor", payload={...}))
        unsub()  # 取消订阅
    """

    def __init__(self) -> None:
        self._subscribers: dict[str, list[EventHandler]] = {}
        self._events_store: list[DomainEvent] = []  # MVP 内存事件记录

    # ============================================================
    #  订阅
    # ============================================================

    def subscribe(
        self, event_type: str, handler: EventHandler
    ) -> Callable[[], None]:
        """订阅事件类型，返回 unsubscribe 回调。

        Args:
            event_type: 事件类型字符串，如 "AnomalyDetected"，"*" 匹配所有事件
            handler: async callable，接收 DomainEvent
        Returns:
            无参回调，调用即取消订阅
        """
        if event_type not in self._subscribers:
            self._subscribers[event_type] = []
        self._subscribers[event_type].append(handler)

        def unsubscribe() -> None:
            handlers = self._subscribers.get(event_type, [])
            if handler in handlers:
                handlers.remove(handler)

        return unsubscribe

    # ============================================================
    #  发布
    # ============================================================

    async def publish(self, event: DomainEvent) -> None:
        """异步发布事件。

        1. 追加至内存 events_store（MVP 事件记录）
        2. 匹配 event_type + "*" 通配符订阅者
        3. asyncio.create_task 异步分发，不阻塞发布者
        """
        # MVP: 内存事件记录
        self._events_store.append(event)

        # 匹配订阅者: 精确匹配 + 通配符
        matching = (
            self._subscribers.get(event.event_type, [])
            + self._subscribers.get("*", [])
        )

        if not matching:
            return

        # 异步分发，互不阻塞
        for handler in matching:
            asyncio.create_task(self._deliver(handler, event))

    async def _deliver(self, handler: EventHandler, event: DomainEvent) -> None:
        """投递事件到单个订阅者。MVP: 异常仅记录日志。"""
        try:
            await handler(event)
        except Exception:
            logger.exception("Event delivery failed: %s → %s", event.event_type, handler)

    # ============================================================
    #  MVP: 事件查询
    # ============================================================

    def get_events(
        self, event_type: str | None = None, limit: int = 100
    ) -> list[DomainEvent]:
        """获取最近事件（演示用）。"""
        events = self._events_store
        if event_type:
            events = [e for e in events if e.event_type == event_type]
        return events[-limit:]
