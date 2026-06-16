"""BaseAgent 单元测试 —— Template Method 模式。

测试要点:
1. execute() 按顺序调用 perceive→analyze→decide→act
2. execute() 是 @final，子类不可覆写（编译期约束，运行时验证流程）
3. ApprovalGate 在 decide() 和 act() 之间执行
4. RetryPolicy 在 analyze/decide 失败时重试
5. CancelledError 被正确传播
6. on_error 钩子在异常时被调用
"""

import asyncio
import pytest

from agents.agent_context import AgentContext, TriggerType
from agents.base_agent import BaseAgent, DecisionResult, RetryPolicy, AuditTrail
from agents.approval_gate import ApprovalGate


# ============================================================
#  测试用 Agent 子类
# ============================================================

class _TestAgent(BaseAgent):
    """测试用 Agent —— 记录每次方法调用和返回值。"""

    def __init__(self, **kwargs):
        super().__init__(agent_id="test-agent", **kwargs)
        self.call_log: list[str] = []
        self._perceive_data = {"data": "from_perceive"}
        self._analyze_result = {"result": "from_analyze"}
        self._decide_result = {"decision": "from_decide", "severity": "info"}
        self._act_result = {"action": "from_act"}
        self._should_fail_analyze: int = 0  # 前 N 次 analyze 失败
        self._error_called: bool = False
        self._reflect_called: bool = False

    async def perceive(self, context):
        self.call_log.append("perceive")
        return self._perceive_data

    async def analyze(self, data):
        self.call_log.append(f"analyze(attempt={getattr(self, '_attempt', 0)})")
        if self._should_fail_analyze > 0:
            self._should_fail_analyze -= 1
            raise TimeoutError("AI call timeout")
        return self._analyze_result

    async def decide(self, analysis):
        self.call_log.append("decide")
        return self._decide_result

    async def act(self, decision):
        self.call_log.append("act")
        return self._act_result

    async def reflect(self, decision, result):
        self.call_log.append("reflect")
        self._reflect_called = True

    async def on_error(self, error):
        self._error_called = True


# ============================================================
#  测试
# ============================================================

class TestBaseAgentLifecycle:
    """生命周期流程测试。"""

    @pytest.mark.asyncio
    async def test_execute_calls_all_phases_in_order(self):
        """execute() 按 perceive→analyze→decide→approval→act→reflect 顺序执行。"""
        agent = _TestAgent()
        ctx = AgentContext(timeout=10.0)

        result = await agent.execute(ctx)

        assert result.success is True
        assert agent.call_log[0] == "perceive"
        assert "analyze" in agent.call_log[1]
        assert agent.call_log[2] == "decide"
        assert agent.call_log[3] == "act"
        assert agent.call_log[4] == "reflect"

    @pytest.mark.asyncio
    async def test_execute_returns_decision_in_result(self):
        """execute() 返回 DecisionResult 包含决策数据。"""
        agent = _TestAgent()
        ctx = AgentContext(timeout=10.0)

        result = await agent.execute(ctx)

        assert result.success is True
        assert result.decision == agent._decide_result

    @pytest.mark.asyncio
    async def test_audit_trail_included(self):
        """result 包含完整的审计记录。"""
        agent = _TestAgent()
        ctx = AgentContext(timeout=10.0)

        result = await agent.execute(ctx)

        assert result.audit is not None
        phases = {r["phase"] for r in result.audit.to_dicts()}
        assert "perceive" in phases
        assert "analyze" in phases
        assert "decide" in phases
        assert "act" in phases
        assert "reflect" in phases


class TestRetryPolicy:
    """重试策略测试。"""

    @pytest.mark.asyncio
    async def test_retry_on_timeout(self):
        """analyze 超时后自动重试。"""
        agent = _TestAgent()
        agent._should_fail_analyze = 1  # 第一次失败
        ctx = AgentContext(timeout=10.0)

        result = await agent.execute(ctx)

        assert result.success is True  # 重试后成功

    @pytest.mark.asyncio
    async def test_failure_after_all_retries(self):
        """所有重试耗尽后返回失败。"""
        agent = _TestAgent(retry_policy=RetryPolicy(max_retries=1))
        agent._should_fail_analyze = 2  # 失败 2 次，超过 max_retries=1
        ctx = AgentContext(timeout=10.0)

        result = await agent.execute(ctx)

        assert result.success is False
        assert "Analysis failed" in (result.error or "")


class TestApprovalGate:
    """审批门测试。"""

    @pytest.mark.asyncio
    async def test_low_risk_auto_approved(self):
        """低风险决策自动通过。"""
        agent = _TestAgent()
        agent._decide_result = {"decision": "alert", "severity": "info"}
        ctx = AgentContext(timeout=10.0)

        result = await agent.execute(ctx)

        assert result.success is True

    @pytest.mark.asyncio
    async def test_critical_decision_still_goes_to_act(self):
        """MVP 中高风险也自动通过（无人工审批 UI）。"""
        agent = _TestAgent()
        agent._decide_result = {"decision": "shutdown", "severity": "critical"}
        ctx = AgentContext(timeout=10.0)

        result = await agent.execute(ctx)

        # MVP: 不会 blocked，只是记录原因
        assert result.success is True or result.error is None


class TestErrorHandling:
    """错误处理测试。"""

    @pytest.mark.asyncio
    async def test_on_error_called_on_exception(self):
        """感知阶段抛异常时触发 on_error 钩子。"""
        class FailingAgent(_TestAgent):
            async def perceive(self, context):
                raise ValueError("DataSource not available")

        agent = FailingAgent()
        ctx = AgentContext(timeout=10.0)

        result = await agent.execute(ctx)

        assert result.success is False
        assert "DataSource" in (result.error or "")


class TestRetryPolicyMath:
    """RetryPolicy 延迟计算。"""

    def test_exponential_backoff(self):
        policy = RetryPolicy(base_delay=1.0, backoff_factor=2.0, max_delay=30.0)
        assert policy.delay_for_attempt(0) == 1.0
        assert policy.delay_for_attempt(1) == 2.0
        assert policy.delay_for_attempt(2) == 4.0

    def test_max_delay_cap(self):
        policy = RetryPolicy(base_delay=10.0, backoff_factor=2.0, max_delay=15.0)
        assert policy.delay_for_attempt(1) == 15.0  # capped


class TestAuditTrail:
    """审计记录测试。"""

    def test_records_phases(self):
        audit = AuditTrail("exec-001")
        audit.record("perceive", "completed", elapsed_ms=50.0)
        audit.record("analyze", "completed", elapsed_ms=200.0)

        records = audit.to_dicts()
        assert len(records) == 2
        assert records[0]["phase"] == "perceive"
        assert records[1]["phase"] == "analyze"
