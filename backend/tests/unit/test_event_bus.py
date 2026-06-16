"""EventBus 单元测试 —— Observer 模式。

测试要点:
1. 同步发布/订阅
2. unsubscribe 取消订阅
3. "*" 通配符订阅
4. 事件追加至 events_store
5. 多个订阅者独立接收
6. 订阅者异常不影响其他订阅者
"""

import asyncio
import pytest

from domain.events.domain_events import (
    DomainEvent, MetricsCollected, AnomalyDetected,
)
from infrastructure.event_bus.event_bus import EventBus


@pytest.fixture
def event_bus() -> EventBus:
    return EventBus()


class TestEventBus:
    """EventBus 核心功能测试。"""

    @pytest.mark.asyncio
    async def test_basic_publish_subscribe(self, event_bus: EventBus):
        """基本发布-订阅: 订阅者收到事件。"""
        received = []

        async def handler(event: DomainEvent):
            received.append(event)

        event_bus.subscribe("AnomalyDetected", handler)
        event = AnomalyDetected(source="monitor", payload={"station": "ST-01"})

        await event_bus.publish(event)
        # 等待异步分发完成
        await asyncio.sleep(0.01)

        assert len(received) == 1
        assert received[0].event_type == "AnomalyDetected"
        assert received[0].source == "monitor"

    @pytest.mark.asyncio
    async def test_unsubscribe(self, event_bus: EventBus):
        """取消订阅后不再收到事件。"""
        received = []

        async def handler(event: DomainEvent):
            received.append(event)

        unsub = event_bus.subscribe("AnomalyDetected", handler)
        unsub()  # 取消订阅

        await event_bus.publish(AnomalyDetected(source="monitor"))
        await asyncio.sleep(0.01)

        assert len(received) == 0

    @pytest.mark.asyncio
    async def test_wildcard_subscriber(self, event_bus: EventBus):
        """通配符 '*' 匹配所有事件类型。"""
        received = []

        async def catch_all(event: DomainEvent):
            received.append(event.event_type)

        event_bus.subscribe("*", catch_all)
        await event_bus.publish(MetricsCollected())
        await event_bus.publish(AnomalyDetected())
        await asyncio.sleep(0.01)

        assert received == ["MetricsCollected", "AnomalyDetected"]

    @pytest.mark.asyncio
    async def test_multiple_subscribers(self, event_bus: EventBus):
        """多个订阅者独立接收同一事件。"""
        r1, r2 = [], []

        async def h1(e): r1.append(e)
        async def h2(e): r2.append(e)

        event_bus.subscribe("AnomalyDetected", h1)
        event_bus.subscribe("AnomalyDetected", h2)

        await event_bus.publish(AnomalyDetected())
        await asyncio.sleep(0.01)

        assert len(r1) == 1
        assert len(r2) == 1

    @pytest.mark.asyncio
    async def test_subscriber_error_isolation(self, event_bus: EventBus):
        """一个订阅者抛异常不影响其他订阅者。"""
        r2 = []

        async def failing_handler(e):
            raise RuntimeError("订阅者崩溃")

        async def good_handler(e):
            r2.append(e)

        event_bus.subscribe("AnomalyDetected", failing_handler)
        event_bus.subscribe("AnomalyDetected", good_handler)

        await event_bus.publish(AnomalyDetected())
        await asyncio.sleep(0.01)

        assert len(r2) == 1  # good_handler 正常收到事件

    @pytest.mark.asyncio
    async def test_events_store(self, event_bus: EventBus):
        """发布的事件追加到内存 events_store。"""
        await event_bus.publish(MetricsCollected(source="simulator"))
        await event_bus.publish(AnomalyDetected(source="monitor"))

        events = event_bus.get_events()
        assert len(events) == 2
        assert events[0].event_type == "MetricsCollected"
        assert events[1].event_type == "AnomalyDetected"

    @pytest.mark.asyncio
    async def test_get_events_by_type(self, event_bus: EventBus):
        """按事件类型过滤查询。"""
        await event_bus.publish(MetricsCollected())
        await event_bus.publish(MetricsCollected())
        await event_bus.publish(AnomalyDetected())

        metrics_events = event_bus.get_events(event_type="MetricsCollected")
        assert len(metrics_events) == 2

    @pytest.mark.asyncio
    async def test_no_subscribers_no_error(self, event_bus: EventBus):
        """没有订阅者时发布事件不报错。"""
        await event_bus.publish(AnomalyDetected())
        # 不抛异常即通过
