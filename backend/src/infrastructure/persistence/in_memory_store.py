"""MVP 内存存储 —— 封装 dict 操作，对外暴露 Repository 风格接口。

Post-MVP 切换 SQLAlchemy 时，只需替换此类的实现，
Agent 和 API 层代码无需修改（接口兼容）。

设计要点:
- Generic[T] 泛型，支持不同类型实体
- append_history() 保留最近 1000 条时序记录
- 全局单例: metrics_store, events_store
"""

from collections import defaultdict
from typing import TypeVar, Generic

T = TypeVar("T")


class InMemoryStore(Generic[T]):
    """MVP 内存存储。

    使用示例:
        store = InMemoryStore[MetricsSnapshot]()
        store.save("ST-01", snapshot)
        store.append_history("ST-01", snapshot)
        history = store.get_history("ST-01", limit=100)
    """

    def __init__(self) -> None:
        self._data: dict[str, T] = {}
        self._history: dict[str, list] = defaultdict(list)

    # —— CRUD ——

    def save(self, id: str, item: T) -> T:
        self._data[id] = item
        return item

    def get_by_id(self, id: str) -> T | None:
        return self._data.get(id)

    def get_all(self) -> list[T]:
        return list(self._data.values())

    def delete(self, id: str) -> None:
        self._data.pop(id, None)
        self._history.pop(id, None)

    # —— 时序数据 ——

    def append_history(self, id: str, record) -> None:
        """追加时序记录，保留最近 1000 条。"""
        self._history[id].append(record)
        if len(self._history[id]) > 1000:
            self._history[id] = self._history[id][-1000:]

    def get_history(self, id: str, limit: int = 100) -> list:
        return self._history.get(id, [])[-limit:]

    # —— 生命周期 ——

    def clear(self) -> None:
        self._data.clear()
        self._history.clear()

    def __len__(self) -> int:
        return len(self._data)


# —— 全局单例 ——
# MVP 中 Agent / API 直接使用这些实例
from domain.value_objects.metrics_snapshot import MetricsSnapshot

metrics_store: InMemoryStore[MetricsSnapshot] = InMemoryStore()
