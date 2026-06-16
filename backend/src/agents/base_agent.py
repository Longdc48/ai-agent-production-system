"""Template Method 模式 —— Agent 生命周期骨架。

这是对抗 Vibe Coding 的核心约束手段:
- execute() 是 @final，子类不可覆写生命周期流程
- 4 个抽象方法 (perceive/analyze/decide/act) 是子类必须填充的"槽位"
- 3 个钩子方法 (validate_preconditions/reflect/on_error) 可选覆写
- 内建特性: 重试策略、动态超时、审批门、审计记录

新增 Agent 只需实现 4 个抽象方法 + 最多 3 个钩子（< 50 行代码）。
"""

import asyncio
import logging
import time
from abc import ABC, abstractmethod
from typing import final

from agents.agent_context import AgentContext
from agents.approval_gate import ApprovalGate, ApprovalResult

logger = logging.getLogger(__name__)


# ============================================================
#  RetryPolicy
# ============================================================

class RetryPolicy:
    """指数退避重试策略。

    仅对可恢复错误重试: TimeoutError, ConnectionError, 429, 5xx
    """

    def __init__(
        self,
        max_retries: int = 2,
        base_delay: float = 1.0,
        backoff_factor: float = 2.0,
        max_delay: float = 30.0,
    ):
        self.max_retries = max_retries
        self.base_delay = base_delay
        self.backoff_factor = backoff_factor
        self.max_delay = max_delay

    def delay_for_attempt(self, attempt: int) -> float:
        """计算第 attempt 次重试的等待时间。"""
        delay = self.base_delay * (self.backoff_factor ** attempt)
        return min(delay, self.max_delay)


# ============================================================
#  审计日志
# ============================================================

class AuditTrail:
    """每次 Agent 执行的审计记录。"""

    def __init__(self, execution_id: str):
        self.execution_id = execution_id
        self.records: list[dict] = []

    def record(self, phase: str, status: str, detail: str = "", elapsed_ms: float = 0.0):
        self.records.append({
            "execution_id": self.execution_id,
            "phase": phase,
            "status": status,       # started | completed | failed | cancelled | blocked
            "detail": detail,
            "elapsed_ms": round(elapsed_ms, 1),
            "timestamp": time.time(),
        })

    def to_dicts(self) -> list[dict]:
        return self.records


# ============================================================
#  决策结果（领域层数据结构）
# ============================================================

class DecisionResult:
    """Agent 执行结果 —— execute() 返回值。"""

    def __init__(
        self,
        execution_id: str,
        success: bool,
        decision: dict | None = None,
        error: str | None = None,
        audit: AuditTrail | None = None,
    ):
        self.execution_id = execution_id
        self.success = success
        self.decision = decision or {}
        self.error = error
        self.audit = audit


# ============================================================
#  BaseAgent
# ============================================================

class BaseAgent(ABC):
    """Agent 生命周期骨架 —— Template Method 核心。

    子类示例:
        class MonitorAgent(BaseAgent):
            async def perceive(self, ctx): ...
            async def analyze(self, data): ...
            async def decide(self, analysis): ...
            async def act(self, decision): ...
    """

    def __init__(
        self,
        agent_id: str,
        timeout: float = 60.0,
        retry_policy: RetryPolicy | None = None,
        approval_gate: ApprovalGate | None = None,
    ):
        self.agent_id = agent_id
        self._timeout = timeout
        self._retry_policy = retry_policy or RetryPolicy()
        self._approval_gate = approval_gate or ApprovalGate()

    # ============================================================
    #  ★ @final 模板方法 —— 子类不可覆写
    # ============================================================

    @final
    async def execute(self, context: AgentContext) -> DecisionResult:
        """模板方法: 完整认知循环。

        流程:
            perceive() → [审计] → analyze() → [审计+重试]
            → decide() → [审计+重试] → ApprovalGate.review() → act() → [审计]
            → reflect()

        子类不可覆写此方法 —— 这是架构约束的核心。
        """
        audit = AuditTrail(context.execution_id)
        start_time = time.monotonic()

        try:
            # ------ Phase 0: 前置校验 ------
            t0 = time.monotonic()
            await asyncio.wait_for(
                self.validate_preconditions(context),
                timeout=self._remaining_timeout(context, start_time),
            )
            audit.record("validate", "completed", elapsed_ms=(time.monotonic() - t0) * 1000)

            # ------ Phase 1: perceive ------
            t1 = time.monotonic()
            raw_data = await asyncio.wait_for(
                self.perceive(context),
                timeout=self._remaining_timeout(context, start_time),
            )
            audit.record("perceive", "completed", elapsed_ms=(time.monotonic() - t1) * 1000)

            # ------ Phase 2: analyze (with retry) ------
            analysis = await self._with_retry(
                lambda: self.analyze(raw_data),
                context, start_time, audit, "analyze",
            )
            if analysis is None:
                return DecisionResult(
                    context.execution_id, success=False,
                    error="Analysis failed after all retries", audit=audit,
                )

            # ------ Phase 3: decide (with retry) ------
            decision = await self._with_retry(
                lambda: self.decide(analysis),
                context, start_time, audit, "decide",
            )
            if decision is None:
                return DecisionResult(
                    context.execution_id, success=False,
                    error="Decision failed after all retries", audit=audit,
                )

            # ------ Phase 3.5: 审批门 ★ 不可绕过 ------
            approval = await self._approval_gate.review(decision)
            if approval.result == "blocked":
                audit.record("approval", "blocked", detail=approval.reason)
                return DecisionResult(
                    context.execution_id, success=False,
                    decision=decision,
                    error=f"Blocked by ApprovalGate: {approval.reason}",
                    audit=audit,
                )
            audit.record("approval", approval.result)

            # ------ Phase 4: act ------
            t4 = time.monotonic()
            action_result = await asyncio.wait_for(
                self.act(decision),
                timeout=self._remaining_timeout(context, start_time),
            )
            audit.record("act", "completed", elapsed_ms=(time.monotonic() - t4) * 1000)

            # ------ Phase 5: reflect ------
            t5 = time.monotonic()
            await self.reflect(decision, action_result)
            audit.record("reflect", "completed", elapsed_ms=(time.monotonic() - t5) * 1000)

            return DecisionResult(
                context.execution_id, success=True,
                decision=decision, audit=audit,
            )

        except asyncio.CancelledError:
            audit.record("execute", "cancelled")
            logger.warning("[%s] Cancelled", context.execution_id)
            raise

        except Exception as e:
            audit.record("execute", "failed", detail=str(e))
            await self.on_error(e)
            return DecisionResult(
                context.execution_id, success=False,
                error=str(e), audit=audit,
            )

    # ============================================================
    #  @abstractmethod —— 子类必须实现的 4 个槽位
    # ============================================================

    @abstractmethod
    async def perceive(self, context: AgentContext) -> dict:
        """Phase 1: 感知 —— 采集数据。"""
        ...

    @abstractmethod
    async def analyze(self, data: dict) -> dict:
        """Phase 2: 分析 —— 调用 AI / 策略。"""
        ...

    @abstractmethod
    async def decide(self, analysis: dict) -> dict:
        """Phase 3: 决策 —— 分级/评估/排序。"""
        ...

    @abstractmethod
    async def act(self, decision: dict) -> dict:
        """Phase 4: 执行 —— 发布事件/持久化/通知。"""
        ...

    # ============================================================
    #  钩子方法 —— 子类可选覆写
    # ============================================================

    async def validate_preconditions(self, context: AgentContext) -> None:
        """前置校验 —— 检查依赖是否就绪。失败抛异常。"""

    async def reflect(self, decision: dict, result: dict) -> None:
        """反思 —— 回写效果评分、更新模型权重。"""

    async def on_error(self, error: Exception) -> None:
        """错误处理 —— 记录日志、发送告警。"""
        logger.error("[%s] Agent error: %s", self.agent_id, error)

    # ============================================================
    #  内建能力
    # ============================================================

    async def _with_retry(self, fn, context, start_time, audit, phase):
        """带重试和动态超时的 AI 调用阶段。"""
        for attempt in range(self._retry_policy.max_retries + 1):
            try:
                t = time.monotonic()
                result = await asyncio.wait_for(
                    fn(),
                    timeout=self._remaining_timeout(context, start_time),
                )
                audit.record(phase, "completed",
                    detail=f"attempt={attempt + 1}",
                    elapsed_ms=(time.monotonic() - t) * 1000)
                return result
            except (TimeoutError, ConnectionError, OSError) as e:
                if attempt < self._retry_policy.max_retries:
                    delay = self._retry_policy.delay_for_attempt(attempt)
                    logger.warning(
                        "[%s] %s attempt %d failed: %s. Retrying in %.1fs...",
                        context.execution_id, phase, attempt + 1, e, delay,
                    )
                    await asyncio.sleep(delay)
                else:
                    audit.record(phase, "failed", detail=str(e))
                    return None
            except Exception as e:
                audit.record(phase, "failed", detail=str(e))
                raise

    def _remaining_timeout(self, context: AgentContext, start_time: float) -> float:
        """动态计算剩余超时时间（至少 1 秒）。"""
        elapsed = time.monotonic() - start_time
        remaining = context.timeout - elapsed
        return max(remaining, 1.0)
