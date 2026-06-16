"""AgentContext —— 每次 Agent 执行时传入的上下文。

Pydantic 模型，类型安全 + 自动校验。
"""

import uuid
from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, Field


class TriggerType(str, Enum):
    CRON = "cron"           # 定时触发 (APScheduler)
    EVENT = "event"         # 事件触发 (EventBus 订阅)
    MANUAL = "manual"       # 手动触发 (Dashboard 按钮)


class AgentContext(BaseModel):
    """Agent 执行上下文。

    由调度器或事件触发时创建，贯穿 execute() 整个生命周期。
    """

    execution_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    agent_id: str = ""
    trigger: TriggerType = TriggerType.CRON
    triggered_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    timeout: float = 60.0           # 总超时（秒）
    metadata: dict = Field(default_factory=dict)

    @property
    def is_event_triggered(self) -> bool:
        return self.trigger == TriggerType.EVENT
