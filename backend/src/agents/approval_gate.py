"""ApprovalGate —— 审批门中间层（Chain of Responsibility 模式）。

嵌入在 BaseAgent.execute() 的 decide() 和 act() 之间，不可绕过。
MVP: 低风险自动通过，Post-MVP 扩展责任链 + 人工审批。
"""

from dataclasses import dataclass, field
from enum import Enum


class RiskLevel(str, Enum):
    NONE = "none"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass(kw_only=True)
class RiskAssessment:
    """五维度风险评估结果。"""

    level: RiskLevel = RiskLevel.LOW
    total_score: float = 0.0
    impact_score: float = 0.0       # 影响范围
    reversibility_score: float = 0.0  # 可逆性
    urgency_score: float = 0.0       # 紧急度
    benefit_score: float = 0.0       # 预估收益
    cost_score: float = 0.0          # 改造成本


@dataclass(kw_only=True)
class ApprovalResult:
    """审批结果。"""

    result: str = "auto_approved"   # auto_approved | needs_human | blocked
    reason: str = ""
    ticket_id: str = ""


# ============================================================
#  RiskAssessor
# ============================================================

class RiskAssessor:
    """五维度风险评分器。

    评分矩阵:
        影响范围: 单工位=1, 单产线=3, 跨产线/全厂=5
        可逆性: 立即可逆=1, 可回滚=3, 不可逆=5
        紧急度: 非紧急=1, 2h内=3, <30min=5
        预估收益: <5%=1, 5-20%=3, >20%=5
        改造成本: <5000=1, 5000-50000=3, >50000=5

    总分 → 等级: <4=low, 4-6=medium, >=7=high
    """

    def assess(self, decision: dict) -> RiskAssessment:
        """对决策进行五维度风险评分。

        MVP: MonitorAgent 告警默认 low 风险（仅通知，不执行变更）。
        Post-MVP: 根据决策内容动态评分。
        """
        # MVP 简化: 所有决策默认 low 风险
        impact = self._score_impact(decision)
        reversibility = self._score_reversibility(decision)
        urgency = self._score_urgency(decision)
        benefit = self._score_benefit(decision)
        cost = self._score_cost(decision)

        total = impact + reversibility + urgency + benefit + cost

        # 总分映射等级
        if total < 4:
            level = RiskLevel.LOW
        elif total < 7:
            level = RiskLevel.MEDIUM
        else:
            level = RiskLevel.HIGH

        return RiskAssessment(
            level=level,
            total_score=total,
            impact_score=impact,
            reversibility_score=reversibility,
            urgency_score=urgency,
            benefit_score=benefit,
            cost_score=cost,
        )

    def _score_impact(self, decision: dict) -> float:
        """影响范围评分。"""
        severity = decision.get("severity", "info")
        if severity == "critical":
            return 4.0
        elif severity == "warn":
            return 2.0
        return 1.0

    def _score_reversibility(self, decision: dict) -> float:
        """可逆性评分 —— MVP 告警总是可逆的（仅通知）。"""
        return 1.0

    def _score_urgency(self, decision: dict) -> float:
        """紧急度评分。"""
        severity = decision.get("severity", "info")
        if severity == "critical":
            return 4.0
        elif severity == "warn":
            return 2.0
        return 1.0

    def _score_benefit(self, decision: dict) -> float:
        """预估收益评分 —— MVP 告警无直接收益变化。"""
        return 1.0

    def _score_cost(self, decision: dict) -> float:
        """改造成本评分 —— MVP 告警零成本。"""
        return 0.0


# ============================================================
#  ApprovalGate
# ============================================================

class ApprovalGate:
    """审批门 —— Chain of Responsibility 模式。

    MVP: 自动审批所有 low 风险决策。
    Post-MVP: 遍历责任链 rules[]，低风险自动通过，中风险规则匹配，
              高风险人工审批。
    """

    def __init__(self, risk_assessor: RiskAssessor | None = None):
        self._risk_assessor = risk_assessor or RiskAssessor()
        self._rules: list = []  # Post-MVP: ApprovalRule[]

    # def add_rule(self, rule) -> None:
    #     """Post-MVP: 添加审批规则到责任链。"""
    #     self._rules.append(rule)

    async def review(self, decision: dict) -> ApprovalResult:
        """审查决策并返回审批结果。

        MVP 行为: 所有决策自动通过。
        Post-MVP: risk.low 自动通过, risk.high 人工审批。
        """
        assessment = self._risk_assessor.assess(decision)

        if assessment.level in (RiskLevel.NONE, RiskLevel.LOW):
            return ApprovalResult(
                result="auto_approved",
                reason=f"Risk level {assessment.level.value} (score={assessment.total_score})",
            )

        if assessment.level == RiskLevel.MEDIUM:
            # Post-MVP: 遍历责任链 rules[]
            return ApprovalResult(
                result="auto_approved",
                reason="Medium risk — auto-approved in MVP (no human approval UI)",
            )

        # high / critical
        # MVP: 高风险也自动通过（无人工审批 UI），但记录原因
        return ApprovalResult(
            result="auto_approved",
            reason=(
                f"Risk level {assessment.level.value} (score={assessment.total_score}) — "
                "auto-approved in MVP (human approval UI pending)"
            ),
        )
