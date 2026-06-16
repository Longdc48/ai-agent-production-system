# AI Agent 工业生产流程智能优化与调度系统 — 架构设计文档

> **版本**: v3.0 (课程设计版)
> **日期**: 2026-06-04
> **状态**: 面向课程设计评审，聚焦 MVP 可演示闭环。AI 后端适配国产平台（通义千问/文心/Coze），Post-MVP 内容折叠为扩展展望。
> **设计模式**: Template Method · Strategy · Composite · Observer · Chain of Responsibility（共 5 种）

---

## 目录

1. [项目概述与设计目标](#1-项目概述与设计目标)
   - [1.4 MVP 最小可行演示范围](#14-mvp-最小可行演示范围-v30)
   - [1.5 系统需求分析](#15-系统需求分析)
2. [领域模型](#2-领域模型)
3. [系统分层架构](#3-系统分层架构)
4. [设计模式详细设计](#4-设计模式详细设计)
   - [4.1 Template Method](#41-template-method--agent-生命周期骨架)
   - [4.2 Strategy](#42-strategy--可插拔算法族)
   - [4.3 Composite](#43-composite--生产层级树)
   - [4.4 Observer](#44-observer--事件总线驱动)
   - [4.5 ApprovalGate](#45-approvalgate--审批门中间层)
   - [4.6 设计模式选型论证 ★ 课程核心](#46-设计模式选型论证--课程核心)
5. [AI Adapter 模块设计](#5-ai-adapter-模块设计)
6. [配置驱动设计](#6-配置驱动设计)
7. [事件总线设计 (Observer 模式)](#7-事件总线设计-observer-模式)
8. [ProductionSimulator 模拟器](#8-productionsimulator-模拟器)
9. [分阶段实施计划](#9-分阶段实施计划)
10. [迭代重构记录](#10-迭代重构记录)
11. [架构决策记录 (ADR)](#11-架构决策记录-adr)
12. [前端架构设计](#12-前端架构设计)
13. [数据存储设计](#13-数据存储设计)
14. [Post-MVP 扩展展望](#14-post-mvp-扩展展望)

---

## 1. 项目概述与设计目标

### 1.1 项目定位

面向工厂流水线生产场景的 AI Agent 智能优化与调度系统。**本项目为课程设计作品**，不接入真实 MES/SCADA，通过 `ProductionSimulator` 生成虚拟产线数据完成演示。

核心原则：

- **无自研算法**：AI 模块定位为国产大模型适配层（通义千问/文心/Coze），不实现数学优化算法
- **架构规范化**：通过 5 种经典设计模式前置约束迭代方向，防止 Vibe Coding 导致的架构腐化——这是课程设计的核心考核点
- **配置驱动**：YAML 配置文件驱动产线拓扑、策略选择、告警阈值，无需修改代码即可适配不同演示场景
- **先架构、后编码**：严格遵循「架构设计 → AI 增量迭代 → 重构优化」的标准化流程

### 1.2 核心功能

| 功能 | 说明 | 课程实现范围 |
|------|------|------------|
| 生产监控 | 实时采集工序产能、损耗、进度数据，AI 驱动的异常检测与分级告警 | ✅ MVP 核心 |
| 流程优化 | 智能识别生产瓶颈，生成多方案对比，辅助决策 | ⬜ Post-MVP 扩展 |
| 任务调度 | 动态资源调度、智能排期、插单处理 | ⬜ Post-MVP 扩展 |
| 模拟仿真 | 无真实 MES 时的产线数据模拟，支持多种故障/波动场景 | ✅ MVP 核心（2 种场景） |

### 1.3 已确认的架构决策

| # | 决策 | 方式 |
|---|------|------|
| ADR-001 | Agent 执行节奏 | **混合模式**: 常规指标定时采集(cron) + 异常事件即时响应(event) |
| ADR-002 | 人工确认环节 | **ApprovalGate 责任链**: 低风险自动通过，高风险人工确认 |
| ADR-003 | 策略热切换 | **StrategyRegistry + YAML 配置**: MVP 重启切换，Post-MVP ConfigWatcher 热加载 |
| ADR-004 | 模拟数据 | **ProductionSimulator 独立模块**: 可配置的产线数据发生器（替代真实 MES） |
| ADR-005 | 事件总线 | **内存 EventBus (~30 行 Python)**: MVP 发布-订阅解耦，Post-MVP + SQLite 持久化 |
| ADR-006 | AI 模块 | **Adapter 模式**: 通义千问Adapter / 文心Adapter / MockAdapter（国产平台） |
| ADR-007 | 后端语言 | **Python 3.12+**: AI/LLM 生态最完善，FastAPI 异步性能优秀 |
| ADR-008 | Web 框架 | **FastAPI**: 异步原生、Pydantic 集成、自动 OpenAPI 文档 |
| ADR-009 | 数据存储 | **InMemoryStore (dict 封装, ~20 行)**: MVP 内存存储，Post-MVP SQLAlchemy 2.0 + SQLite |
| ADR-010 | 前端技术栈 | **React 19 + TypeScript + Vite + Ant Design 5 + Zustand + ECharts** |
| ADR-011 | 类型桥接 | **Pydantic → openapi-typescript → TypeScript**: 端到端类型安全 |
| ADR-012 | MVP 范围 | **MonitorAgent + MockAdapter + 单页 Dashboard + Simulator**: 可演示闭环 |

---

### 1.4 MVP 最小可行演示范围 (v3.0 课程设计版)

> **决策**: 采用路线 C — 先交付最小可用闭环，验证架构可行性后再扩展。

#### MVP 核心原则

1. **纵向切片**: 不做"先搭完所有基础设施再堆功能"，而是"搭一条完整链路 → 跑通 → 加第二条"
2. **AI 调用可控**: MVP 首选 MockAdapter（返回预设数据），TongyiAdapter（通义千问） 仅在演示时切换
3. **前端极简**: 一个 Dashboard 页面展示核心能力，不做多层下钻
4. **配置驱动从第一天开始**: YAML 配置完整但只加载 MVP 需要的部分

#### MVP 范围矩阵

| 模块 | MVP 范围 | 后续扩展 (Post-MVP) |
|------|---------|-------------------|
| **Agent** | ✅ MonitorAgent (异常检测 + 告警分级) | OptimAgent, ScheduleAgent |
| **AI Adapter** | ✅ MockAdapter + TongyiAdapter（通义千问） | WenxinAdapter（文心） |
| **策略层** | ✅ 1 种瓶颈策略 (ThroughputDetector) | 其余 4 种检测策略 + 全部优化/排程策略 |
| **事件总线** | ✅ 内存 EventBus (~30 行 Python) | SQLite 持久化 + 死信队列 + 事件重放 |
| **审批门** | ✅ 自动审批（MonitorAgent 风险低） | 人工审批 UI + 完整责任链 |
| **模拟器** | ✅ ProductionSimulator (2 种场景) | 其余 4 种场景 |
| **Dashboard** | ✅ 单页: 工位指标表格 + 告警流 (WebSocket + Zustand, ~200-300 行 TS) | 甘特图、审批中心、多级下钻 |
| **数据存储** | ✅ InMemoryStore (dict 封装, ~20 行 Python) | SQLAlchemy 2.0 + SQLite (8 张表) |
| **配置** | ✅ 单文件 demo_config.yaml (yaml.safe_load, ~40 行) | 分层 YAML + ConfigWatcher + Pydantic 校验 |
| **API** | ✅ 3 个 REST 端点 + WebSocket 推送 | 完整 CRUD |

#### MVP 不做的

- ❌ OptimAgent（优化建议生成）
- ❌ ScheduleAgent（排程计算）
- ❌ 人工审批 UI（ApprovalCenter 组件）
- ❌ 甘特图（ScheduleGantt 组件）
- ❌ 多层 Dashboard 下钻（WorkshopDetail, LineDetail, StationDetail）
- ❌ WenxinAdapter（文心）（远程 AI 备选）
- ❌ 策略热切换的完整 UI
- ❌ 用户登录/鉴权
- ❌ 数据库迁移工具（直接脚本重建）

#### MVP 核心数据流

```mermaid
flowchart TD
    SIM["ProductionSimulator<br/>(每30s 生成虚拟指标)"] --> DS["DataSource<br/>(适配层)"]
    DS --> MA["MonitorAgent<br/>perceive(): 拉取指标快照<br/>analyze(): MockAdapter 返回预设异常<br/>decide(): 异常分级 INFO/WARN/CRITICAL<br/>act(): publish(AnomalyDetected)"]
    MA --> EB["EventBus<br/>(内存, 异步分发)"]
    EB --> AF["AlertFeed<br/>(WebSocket推送)"]
    EB --> DASH["Dashboard<br/>(指标更新)"]
    EB --> MR["Metrics Recorder<br/>(持久化存储)"]
```

#### MVP 验收标准

| # | 标准 | 验证方式 |
|---|------|---------|
| 1 | 模拟器持续产出 2 种场景的工位指标数据 | 日志输出 + 内存存储查询 |
| 2 | MonitorAgent 每 30s 执行完整 perceive→analyze→decide→act 生命周期 | 审计日志 |
| 3 | MockAdapter 返回合理的异常/正常判定 | 单元测试断言 |
| 4 | 异常事件通过 EventBus 发布并被订阅者接收 | events_store 列表验证 |
| 5 | WebSocket 将事件实时推送到前端 Dashboard | 浏览器 DevTools |
| 6 | Dashboard 显示厂区拓扑、实时指标、告警列表 | 截图 |
| 7 | 切换 MockAdapter → TongyiAdapter（通义千问） 仅改 1 行 YAML 配置 | 配置热加载验证 |

---

### 1.5 系统需求分析

> 本章从功能性需求、非功能性需求和业务流程三个维度，对 AI Agent 工业生产流程智能优化与调度系统进行全面的需求分析。需求分析结论直接指导后续领域模型设计、架构分层、设计模式选型和分阶段实施计划。

---

#### 1.5.1 功能性需求

按照系统模块划分，逐一梳理核心功能的输入、输出、执行逻辑与业务作用。

---

##### 1.5.1.1 生产监控模块 (MonitorAgent)

| # | 功能名称 | 输入 | 输出 | 执行逻辑 | 业务作用 |
|---|---------|------|------|---------|---------|
| F-MON-001 | **产线指标实时采集** | DataSource 提供的工位级指标原始数据（OEE、吞吐量、不良率、在制品积压、设备状态、循环时间） | 结构化 `RawData` 对象，包含所有工位当前时刻指标快照 | `MonitorAgent.perceive()` → 通过 `DataSource.get_latest_metrics()` 拉取所有监控节点的最新指标数据 → 组装为 `RawData` | 为异常检测提供数据基础，是 MonitorAgent 认知循环的起点 |
| F-MON-002 | **AI 异常检测** | F-MON-001 输出的 `RawData` + 历史基线 `MetricsBaseline`（过去24h OEE均值/标准差、吞吐量均值、不良率P95） | `AnomalyReport`：包含 `overallStatus`（normal/warning/critical）、`anomalies[]` 异常列表（每条含 stationId、type、severity、rootCause、confidence、evidence、suggestedAction）、`summary` 中文总结 | `MonitorAgent.analyze()` → 调用 `AIAdapter.detect_anomaly(station_metrics, baseline)` → AI 模型根据阈值规则和历史基线判断异常 → 结构化输出解析 | AI 替代人工巡检，自动识别设备性能退化、质量漂移、节拍失衡、物料短缺、产能过载、在制品异常积压六类异常模式 |
| F-MON-003 | **异常分级判定** | F-MON-002 输出的 `AnomalyReport` | `Decision` 对象：包含分级后的异常列表（severity: info/warn/critical）、置信度过滤（低于60%标记为 uncertain）、建议措施 | `MonitorAgent.decide()` → 根据异常严重程度 + 置信度 + 告警阈值配置 → 分级为 INFO（仅记录）/ WARN（通知 Dashboard + 触发 targeted_scan）/ CRITICAL（即时推送 + 触发 OptimAgent）| 避免告警风暴：低风险自动记录不打扰，高风险精准推送，配合冷却期（cooldown）防止重复告警 |
| F-MON-004 | **告警发布与推送** | F-MON-003 输出的 `Decision` | 通过 EventBus 发布 `AnomalyDetected` 事件 → WebSocket 推送至前端 → AlertFeed 组件实时渲染 | `MonitorAgent.act()` → `EventBus.publish(AnomalyDetected)` → AlertManager 订阅处理 → WebSocket 桥接推送 Dashboard | 实现从数据采集到前端告警展示的端到端闭环，操作人员可在 30s 内感知产线异常 |
| F-MON-005 | **告警准确率反思** | 决策 `Decision` + 执行结果 `ActionResult` | 更新告警准确率统计指标（回写至 `_metrics` 收集器） | `MonitorAgent.reflect()` → 对比告警判定与实际结果 → 记录误报/漏报 → 为后续阈值调优和 Prompt 优化提供数据支撑 | 持续提升 AI 告警质量，形成"检测→反馈→优化"的闭环改进机制 |

---

##### 1.5.1.2 瓶颈检测模块 (Bottleneck Detection)

| # | 功能名称 | 输入 | 输出 | 执行逻辑 | 业务作用 |
|---|---------|------|------|---------|---------|
| F-BN-001 | **吞吐量瓶颈检测** (ThroughputDetector, MVP) | 产线所有工位的 `MetricsSnapshot`（throughput 字段） | `Bottleneck` 对象列表：node（瓶颈工位引用）、type（throughput）、severity（严重度评分）、cause（根因描述）、metrics（支撑指标数据） | `ThroughputDetector.detect()` → 遍历产线所有工位 → 找到 throughput 最小的工位 → 计算偏离度（当前 throughput / 线体平均 throughput）→ severity = 1 - 偏离度 → 若偏离度 < 阈值标记为瓶颈 | 定位产线产能短板，为优化 Agent 提供明确的干预目标。MVP 阶段使用最简单的"最慢工位=瓶颈"检测逻辑 |
| F-BN-002 | **在制品积压检测** (QueueLengthDetector, Post-MVP) | 所有工位 `MetricsSnapshot`（wip + bufferCapacity 字段） | 按 WIP/缓冲区容量比排序的瓶颈列表 | 计算每工位 `wip / bufferCapacity` 比值 → 比值最高的工位标记为瓶颈（上游产出过快或下游消耗过慢） | 发现隐性瓶颈——即使工位自身吞吐正常，但上游积压说明整体流不畅 |
| F-BN-003 | **设备利用率检测** (UtilizationDetector, Post-MVP) | 所有工位 `MetricsSnapshot`（utilization 字段） | 按利用率降序排列的瓶颈列表 | 利用率 > 90% 且持续超过评估窗口（如 15min）→ 标记为瓶颈（设备已无余量应对波动） | 预防性识别：设备虽未降速但已满负荷，插单或波动将导致全线停滞 |
| F-BN-004 | **综合瓶颈评估** (TOCCompositeDetector, Post-MVP) | 所有工位多维指标（throughput + wip + utilization + cycleTime） | 加权综合瓶颈评分及排序 | 约束理论（TOC）多维度加权：throughput 权重 0.35 + wip 权重 0.25 + utilization 权重 0.25 + cycleTime 权重 0.15 → 综合评分排序 | 避免单维度误判：某工位 throughput 低可能是上游供料不足而非自身瓶颈 |
| F-BN-005 | **瓶颈自动排序** | 瓶颈检测输出的 `Bottleneck[]` | 按严重度降序排列的瓶颈列表 | `IBottleneckDetectionStrategy.rank()` → 多维度加权排序算法 → 返回优先级最高的瓶颈 | 确保有限资源首先投向影响最大的瓶颈 |

---

##### 1.5.1.3 流程优化模块 (OptimAgent, Post-MVP)

| # | 功能名称 | 输入 | 输出 | 执行逻辑 | 业务作用 |
|---|---------|------|------|---------|---------|
| F-OPT-001 | **优化方案生成** | 当前瓶颈 `Bottleneck` + 生产上下文 `ProductionContext`（产线类型、约束条件、历史优化记录） | `OptimizationPlan[]`：多套可选优化方案，每套含方案描述、预估成本 `CostEstimate`、预估效果 `ImpactEstimate`、实施步骤、回滚方案 | `OptimAgent.analyze()` → `AIAdapter.recommend_optimization(bottleneck, context)` → AI 生成 2-3 套对比方案 | 为生产决策者提供数据驱动的多方案对比，避免"拍脑袋"决策 |
| F-OPT-002 | **方案代价评估** | `OptimizationPlan` | `CostEstimate`：改造成本（元）、时间成本（小时）、人力成本（人时）、停产损失（元） | `IOptimizationStrategy.estimate_cost()` → 基于产线配置中的成本参数计算 | 量化优化代价，辅助 ROI 评估 |
| F-OPT-003 | **方案效果预估** | `OptimizationPlan` | `ImpactEstimate`：预计 throughput 提升百分比、OEE 改善幅度、瓶颈消除概率 | `IOptimizationStrategy.estimate_impact()` → 基于历史相似场景效果数据 + AI 预估 | 为审批门风险评估提供"预估收益"维度的量化输入 |
| F-OPT-004 | **方案发布** | 经审批通过的 `OptimizationPlan` | `OptimizationProposed` 事件 → 通知 ScheduleAgent 重排程 | `OptimAgent.act()` → `EventBus.publish(OptimizationProposed)` | 驱动后续排程调整，形成"检测→优化→排程"的联动闭环 |
| F-OPT-005 | **效果回写** | 方案执行后的实际指标变化 | 更新策略效果评分 → 影响 Few-Shot 示例选择 | `OptimAgent.reflect()` → 对比预估 vs 实际效果 → 回写评分 | 持续学习：效果好则强化该策略在相似场景的推荐权重 |

---

##### 1.5.1.4 任务调度模块 (ScheduleAgent, Post-MVP)

| # | 功能名称 | 输入 | 输出 | 执行逻辑 | 业务作用 |
|---|---------|------|------|---------|---------|
| F-SCH-001 | **订单排程计算** | 待排产 `Order[]` + 可用产线 `ProductionLine[]` + 排程约束 `SchedulingConstraints` | `ScheduleResult`：包含 Task 列表（每任务含 plannedStart、plannedEnd、stationId、orderId）、甘特图数据、综合评分 | `ScheduleAgent.analyze()` → `AIAdapter.optimize_schedule(orders, lines, constraints)` → 调用当前激活的 `ISchedulingStrategy.schedule()` | 将人工排程经验转化为可复用的算法策略，支持 FIFO/优先级/交期驱动/混合多目标四种模式 |
| F-SCH-002 | **插单动态处理** | 新紧急订单 + 当前执行中排程 | 更新后的 `ScheduleResult`，含受影响的 Task 变更列表 | 检测到插单事件 → 评估当前排程受影响范围 → 若允许抢占（preemption），暂停低优先级任务 → 重新计算排程 | 应对紧急订单场景，优先级驱动的抢占式调度配合防饥饿机制（低优先级最长等待 24h） |
| F-SCH-003 | **排程方案评估** | `ScheduleResult` | `QualityScore`：包含交期达成率、换线次数、负载均衡度、综合评分 | `ISchedulingStrategy.evaluate_quality()` → 多维度加权评分 | 提供排程质量的量化度量，支持不同策略效果对比 |
| F-SCH-004 | **排程发布与通知** | 最终确认的排程方案 | `ScheduleChanged` 事件 → 持久化至 schedules 表 + tasks 表 → WebSocket 推送 Dashboard 甘特图更新 | `ScheduleAgent.act()` → 持久化 Schedule → `EventBus.publish(ScheduleChanged)` → Dashboard 订阅刷新甘特图 | 排程变更即时通知所有相关方（操作工、班组长、Dashboard） |

---

##### 1.5.1.5 模拟仿真模块 (ProductionSimulator)

| # | 功能名称 | 输入 | 输出 | 执行逻辑 | 业务作用 |
|---|---------|------|------|---------|---------|
| F-SIM-001 | **产线正常运行模拟** | `SimulationProfile`（场景名: normal-operation，Duration: 8h，seed: 42，OEE mean: 0.92/std: 0.03） | 每 30s 产出各工位 `MetricsSnapshot`（OEE、throughput、defectRate、wip、cycleTime），指标在配置范围内正态波动 | `SimulatedDataSource._generate_steady()` → Box-Muller 变换生成正态分布随机数 → 组装为 `MetricsSnapshot` → 通过 `on_metrics` 回调输出 | 在无真实 MES/SCADA 接入时提供逼真的产线运行数据，支撑开发和演示 |
| F-SIM-002 | **瓶颈场景模拟** | 瓶颈场景 profile（stationId: ST-02，startAt: 1h，cycleTime drift rate: 0.02/period，OEE drift rate: -0.01/period，max OEE drop to 0.65） | ST-02 工位指标逐步恶化（OEE 从 0.92 降至 0.65，循环时间偏差从 0% 漂移至 50%），其他工位正常 | `SimulatedDataSource._generate_drift()` → 基于模拟经过时间计算漂移量 → OEE = max(0, base.oee - drift_factor) | 验证 MonitorAgent 能否在瓶颈形成过程中及时发现并分级告警 |
| F-SIM-003 | **设备故障场景模拟** (Post-MVP) | 故障场景 profile（stationId: ST-03，at: 1h30m，machineStatus: down，duration: 25min，recovery: gradual 5min） | 故障期间该工位 OEE=0、throughput=0；恢复期指标逐渐回升 | `SimulatedDataSource._apply_event()` → 模拟时间进入故障窗口时输出停机指标 → 超出 duration 后按 recoveryProfile 逐渐恢复正常 | 验证系统对突发故障的响应能力——故障检测→告警→恢复追踪 |
| F-SIM-004 | **模拟生命周期控制** | start/pause/resume/stop 控制指令 | 模拟器状态变更（running/paused/stopped） | `ProductionSimulator.start()` → 启动定时器循环生成数据；`pause()` → 暂停定时器保持状态；`resume()` → 恢复；`stop()` → 停止并清理 | 支持演示场景下的灵活控制：暂停讲解、加速模拟、重置重来 |
| F-SIM-005 | **故障注入** | `SimulatedEvent`（类型: machine_down/quality_spike/material_shortage，target: stationId，at: 模拟时间） | 被注入工位指标突变 | `ProductionSimulator.inject_event()` → 将事件加入事件队列 → 模拟时间到达触发时刻时应用事件效果 | 手动注入故障验证系统响应，支持演示中的"意外"场景制造 |

---

##### 1.5.1.6 事件总线模块 (EventBus)

| # | 功能名称 | 输入 | 输出 | 执行逻辑 | 业务作用 |
|---|---------|------|------|---------|---------|
| F-EVT-001 | **事件发布与订阅** (MVP) | `DomainEvent`（含 eventId、eventType、source、payload、severity） | 事件被异步分发至所有匹配订阅者；`subscribe()` 返回 `unsubscribe` 回调 | `EventBus.publish()` → 匹配 `event_type` + `"*"` 订阅者 → `asyncio.create_task` 异步分发 | 松耦合 Agent 间通信：MonitorAgent 发布异常事件，Dashboard 订阅刷新——发布者不感知消费者 |
| F-EVT-002 | **事件记录** (MVP) | `DomainEvent` 对象 | 追加至内存 `events_store` 列表（保留最近 1000 条） | `events_store.append(event)` → 超过 1000 条则截断 | 内存事件时间线，支持演示时回溯最近事件 |
| F-EVT-003 | **事件持久化** (Post-MVP) | `DomainEvent` 对象 | SQLite events 表 + 索引优化 | `EventStore.save()` → INSERT INTO events → 异步分发 | 事件溯源：持久化历史事件，支持审计和复盘 |
| F-EVT-004 | **死信队列** (Post-MVP) | 投递失败超过最大重试次数的事件 | DeadLetterEntry 入死信队列 | 指数退避重试（最多 3 次）→ 仍失败入死信 | 保证事件不丢失，可后续手动重试 |
| F-EVT-005 | **事件重放** (Post-MVP) | ReplayFilter（eventTypes、timeRange、limit） | 历史事件按时间顺序重新发布 | `EventBus.replay()` → `EventStore.query()` → 逐条重新发布 | 调试：新 Agent 上线时回放历史事件验证行为 |

---

##### 1.5.1.7 审批门模块 (ApprovalGate)

| # | 功能名称 | 输入 | 输出 | 执行逻辑 | 业务作用 |
|---|---------|------|------|---------|---------|
| F-APR-001 | **风险自动评估** | Agent 的 `Decision`（含影响范围、可逆性、紧急度、预估收益、改造成本） | `RiskAssessment`（level: none/low/medium/high/critical + 各维度评分 breakdown） | `RiskAssessor.assess()` → 五维度评分矩阵（每维 0-5 分）→ 总分映射风险等级（<4 low, <7 medium, ≥7 high） | 量化 AI 决策风险，为自动审批/人工审批分流提供依据 |
| F-APR-002 | **低风险自动审批** | risk.level ∈ {none, low} 的决策 | `ApprovalResult.auto_approved()` + 审计日志记录 | `ApprovalGate.review()` → 匹配 risk.level → low/none 直接放行 → 记录审计日志（自动审批原因） | 减少人工审批负担：80% 以上的常规告警和低风险优化建议无需人工介入 |
| F-APR-003 | **中风险责任链审批** | risk.level = medium 的决策 | 匹配的 `ApprovalRule` 逐条评估 → 任一规则匹配即自动通过 → 无匹配则升级为人工审批 | `ApprovalGate.review()` → 遍历 `_rules[]` → `rule.matches(decision)` → `rule.evaluate(decision)` → 无规则匹配则 `_request_human_approval()` | 灵活配置审批策略：工作时间自动通过、有回滚方案自动通过、预算内自动通过——避免一刀切的人工审批 |
| F-APR-004 | **高风险人工审批** | risk.level ∈ {high, critical} 的决策 | 创建 `ApprovalTicket` → 发布 `ApprovalRequested` 事件 → WebSocket 推送审批通知至 Dashboard → 等待人工响应（超时 30min） | `ApprovalGate._request_human_approval()` → 创建审批工单 → `EventBus.publish(ApprovalRequested)` → `_wait_for_human_response(ticket.id, timeout)` | 安全红线：高风险操作（如停机建议、跨产线调整）必须经人工确认方可执行 |
| F-APR-005 | **审批超时升级** | 超过 `escalationTimeout`（15min）未处理的人工审批 | 审批工单自动升级至上一级审批人（班组长→生产经理→厂长） | 审批配置中 `humanApproval.escalationTimeout` 触发 → 更新 ticket.approver 为上一级 → 重新推送通知 | 防止审批卡顿导致生产延误 |

---

##### 1.5.1.8 配置管理模块 (ConfigEngine)

| # | 功能名称 | 输入 | 输出 | 执行逻辑 | 业务作用 |
|---|---------|------|------|---------|---------|
| F-CFG-001 | **YAML 配置加载与校验** | YAML 配置文件（factory.yaml、产线模板、策略配置、Agent 配置等） | Pydantic v2 模型实例（类型安全、字段校验通过） | `ConfigEngine.load()` → pyyaml 解析 → Pydantic `model_validate()` 校验 → 返回结构化配置对象 | 配置即文档：产线拓扑、策略参数、告警阈值全部配置化，运维人员无需改代码 |
| F-CFG-002 | **策略切换** | 新策略名称 + 目标领域 | 修改 YAML → 重启应用 → `StrategyRegistry` 加载新策略 | 修改 `demo_config.yaml` 中策略字段 → 重启 → 新策略生效 | MVP 重启切换（~3 秒）；Post-MVP ConfigWatcher 热加载 |
| F-CFG-003 | **配置覆写（Override）** | 产线模板 + 实例级覆写参数 | 合并后的最终配置 | 模板引用（`ref: "lines/smt-line.yaml"`）+ 实例覆写（`overrides: {...}`）→ 深度合并 → 实例化配置 | 复用产线模板：SMT-01 和 SMT-02 共用模板，仅覆写差异部分（如多一台备机、加大缓冲区） |

---

##### 1.5.1.9 AI 适配模块 (AI Adapter)

| # | 功能名称 | 输入 | 输出 | 执行逻辑 | 业务作用 |
|---|---------|------|------|---------|---------|
| F-AI-001 | **多后端 LLM 调用** | `AIAdapter` 接口定义的标准化请求（detect_anomaly / chat 等） | 结构化 `AnomalyReport` 等 | 各实现类（TongyiAdapter → 通义千问 API / WenxinAdapter → 文心 API / MockAdapter → 预设数据）自行实现接口方法 | 适配器模式解耦 AI 后端：开发测试用 MockAdapter（零成本），演示切换国产平台，一行 YAML 切换 |
| F-AI-002 | **分层 Prompt 构建** | `AgentContext`（产线上下文 + 历史基线 + 实时指标） | 组装完成的 `Prompt`（system + domain + task 三层 + Few-Shot 示例 + output_schema） | `PromptBuilder.build()` → 加载模板 → 填充 system/domain/task → 动态选择 Few-Shot 示例（基于产线类型 + 指标模式相似度）→ 组装 messages 序列 | 分层 Prompt 架构确保 AI 输出质量：system 层定义角色和约束，domain 层注入产线上下文，task 层提供实时数据 |
| F-AI-003 | **AI 响应解析与容错** | LLM 原始文本输出 | 经过校验的 Pydantic 结构化对象 | `AIResponseParser.parse()` → 预处理（修复 trailing commas + unquoted keys）→ 策略1: 直接 JSON 解析 → 策略2: Markdown 代码块提取 → 策略3: 正则提取 → Pydantic 校验 → 失败则重试（最多 1 次，含错误反馈） | 处理 LLM 输出不确定性：多层容错机制确保即使 LLM 输出格式略有偏差也能正确解析 |
| F-AI-004 | **Few-Shot 动态选择** | 当前任务类型 + 产线类型 + 指标模式 | 最相似的 2 个历史示例 | `FewShotStore.query(task_type)` → 按产线类型过滤 → 按指标模式相似度（>0.7）过滤 → 按相似度排序取 top-2 | 控制 token 消耗的同时提供最相关的示例参考，提升 AI 输出准确度 |

---

##### 1.5.1.10 Dashboard 可视化模块 (Frontend)

| # | 功能名称 | 输入 | 输出 | 执行逻辑 | 业务作用 |
|---|---------|------|------|---------|---------|
| F-DB-001 | **工厂拓扑总览** (MVP) | WebSocket 推送的 `MetricsCollected` 事件 + Zustand metrics-store | 工厂→车间→产线树形面板 + 各层级关键指标（OEE/Throughput/Utilization） | `FactoryTreePanel` 组件 → 从 `useMetricsStore` 读取 `factoryMetrics` → 递归渲染 Composite 树 → 每个节点展示聚合指标 | 一屏纵览全厂生产状态，支持逐级展开查看 |
| F-DB-002 | **实时告警流** (MVP) | WebSocket 推送的 `AnomalyDetected` 事件 + Zustand alert-store | AlertFeed 组件：按时间倒序展示告警卡片（severity 着色、工位定位、根因描述、建议措施） | `AppBridge` → WebSocket 订阅 → `addAlert()` 更新 store → `AlertFeed` 消费 `activeAlerts` → 支持确认/关闭 | 操作人员实时感知异常，每条告警含可操作的根因推断和建议措施 |
| F-DB-003 | **产线甘特图** (Post-MVP) | REST API 获取 Schedule + ECharts 渲染 | 工位为纵轴、时间为横轴的甘特图，每个色块代表一个生产任务 | `ScheduleGantt` 组件 → `ReactECharts` custom series → `renderItem` 绘制矩形 → 运行中任务蓝色高亮，等待中灰色 | 直观展示排程执行进度，快速发现任务堆积和资源空闲 |
| F-DB-004 | **多层下钻** (Post-MVP) | React Router 路由参数（workshop/:id, line/:id, station/:id） | WorkshopDetail → LineDetail → StationDetail 逐级细化视图 | 路由驱动组件切换 → 每级 Detail 组件从 store 按 ID 过滤数据 → 展示本级专属指标和子级列表 | 从宏观到微观的逐级诊断：全厂异常→车间定位→产线分析→工位根因 |
| F-DB-005 | **审批中心** (Post-MVP) | WebSocket 推送的 `ApprovalRequested` 事件 + Zustand approval-store | ApprovalCenter 组件：待审批列表 + 批准/拒绝按钮 + 风险评分展示 + 超时倒计时 | `AppBridge` 订阅 → `submitTicket()` → `ApprovalCenter` 渲染 `AntList` → 点击批准/拒绝调用 REST API → store 移除 | 人工审批入口：决策者无需登录多系统，在 Dashboard 内完成审批闭环 |

---

##### 1.5.1.11 数据存储模块 (InMemoryStore)

| # | 功能名称 | 输入 | 输出 | 执行逻辑 | 业务作用 |
|---|---------|------|------|---------|---------|
| F-DB-001 | **产线拓扑加载** (MVP) | YAML 配置（demo_config.yaml） | 内存中的产线节点字典（按 id 索引） | `yaml.safe_load()` 解析 → 遍历 `stations[]` → 构建 `dict[str, WorkStationNode]` | 启动时从配置构建拓扑，供 Composite 树和 Agent 使用 |
| F-DB-002 | **指标快照记录** (MVP) | 每 30s 采集的 `MetricsSnapshot` | 追加至 `metrics_store`（按 node_id 分组，保留最近 1000 条） | `metrics_store.append_history(node_id, snapshot)` | 构建内存时序数据，支撑历史基线计算和 Dashboard 展示 |
| F-DB-003 | **事件记录** (MVP) | 每个 `DomainEvent` | 追加至 `events_store` 列表 | `events_store.append(event)` | 内存事件时间线，支持演示时回溯 |
| F-DB-004 | **Post-MVP: SQL 持久化** | 同 F-DB-001~003 | SQLite 8 张表 + selectinload 防 N+1 | `InMemoryStore` 替换为 `SQLAlchemyRepository`，Agent/API 接口不变 | 生产级持久化：事件溯源、关联查询性能可控 |

---

##### 1.5.1.12 功能需求矩阵总览

| 模块 | MVP 功能数 | Post-MVP 功能数 | 核心价值 |
|------|----------|---------------|---------|
| 生产监控 (MonitorAgent) | 5 | 0 | 代替人工巡检，30s 级异常发现 |
| 瓶颈检测 (Bottleneck) | 1 | 3 | 从单维度到多维度综合定位产能短板 |
| 流程优化 (OptimAgent) | 0 | 5 | AI 驱动的多方案对比优化建议 |
| 任务调度 (ScheduleAgent) | 0 | 4 | 自动化排程 + 动态插单处理 |
| 模拟仿真 (Simulator) | 2 | 1 | 无 MES 环境下逼真产线数据 |
| 事件总线 (EventBus) | 3 | 2 | Agent 间松耦合通信基础设施 |
| 审批门 (ApprovalGate) | 1 | 2 | 低风险自动 + 高风险人工的决策安全网 |
| 配置管理 | 1 | 2 | MVP 扁平 YAML + yaml.safe_load |
| AI 适配 (AIAdapter) | 4 | 0 | 多 LLM 后端可插拔 |
| Dashboard | 2 | 3 | 单页总览 + WebSocket + Zustand (~120 行 TS) |
| 数据存储 | 3 | 1 | MVP InMemoryStore (~20 行 Python) |
| **合计** | **27** | **18** | **MVP 27 个核心功能，Post-MVP 扩展 18 个** |

---

#### 1.5.2 非功能性需求

从性能、稳定性、可扩展性、可维护性、易用性、安全性、可移植性七个维度，阐述系统的非功能性需求，并结合设计模式与架构优化说明需求达成的技术路径。

---

##### 1.5.2.1 性能需求 (Performance)

| 指标 | 目标值 | 达成路径 |
|------|--------|---------|
| **Agent 执行周期** | MonitorAgent 每 30s 完成一次完整认知循环（perceive→analyze→decide→act） | APScheduler cron 触发器精确控制执行间隔；`BaseAgent._with_timeout_check()` 动态超时分配确保各阶段不超预算 |
| **AI 调用延迟** | MockAdapter < 10ms；TongyiAdapter（通义千问） < 5s（含重试） | MockAdapter 本地返回预设数据零网络开销；TongyiAdapter（通义千问） 指数退避重试（base 1s, factor 2x, max 30s）防止雪崩 |
| **事件分发延迟** | 事件发布到订阅者接收 < 100ms（P95） | 进程内 EventBus 无网络开销；异步分发（`asyncio.create_task`）不阻塞发布者；订阅者按 priority 排序，高优先级先执行 |
| **Dashboard 刷新延迟** | 指标变更到 UI 更新 < 500ms | WebSocket 推送（非轮询）+ Zustand selector 精确渲染（仅受影响组件重渲染） |
| **内存读写性能** | 指标查询 < 1ms（dict 内存操作） | `InMemoryStore` 基于 Python dict，O(1) 查询 |
| **事件分发吞吐** | MVP 30s × N 个工位，毫秒级完成 | 内存 `asyncio.create_task` 异步分发，不阻塞发布者 |

**设计模式贡献**:
- **Template Method 模式**: `BaseAgent.execute()` 内的 `_with_timeout_check()` 为每个阶段动态分配剩余时间，避免某阶段吃光全部超时预算
- **Observer 模式**: EventBus 异步分发 + throttle/debounce 控制，防止高频事件（如 MetricsCollected 每 30s × N 个工位）淹没消费者

---

##### 1.5.2.2 稳定性需求 (Stability / Reliability)

| 指标 | 目标值 | 达成路径 |
|------|--------|---------|
| **Agent 容错** | 单次 AI 调用失败不中断 Agent 运行（重试 2 次后降级） | `RetryPolicy`（max_retries=2, exponential backoff）+ MockAdapter fallback 机制 |
| **事件不丢失** | 事件先持久化再分发（Event Sourcing 模式），宕机恢复后可重放 | `EventBus.publish()` 中 `await self._event_store.save(event)` 在分发之前执行 |
| **死信兜底** | 投递失败事件进入死信队列，支持手动重试 | `EventBus._dead_letter_queue` + `retry_dead_letters()` |
| **Agent 任务取消保护** | `asyncio.CancelledError` 被捕获并记录审计日志，不静默丢失 | `BaseAgent.execute()` 中 `except asyncio.CancelledError` → 记录 cancelled 审计 → raise（让调度器感知） |
| **审批超时保护** | 人工审批 30min 超时自动拒绝 + 15min 升级通知 | `ApprovalGate._wait_for_human_response(ticket.id, timeout)` + `escalationTimeout` |
| **数据库事务安全** | 请求级事务：FastAPI Depends 注入 AsyncSession，异常自动 rollback | `get_db()` 中 `try: yield session; commit()` / `except: rollback()` |

**设计模式贡献**:
- **ApprovalGate 责任链模式**: 多条审批规则逐条尝试，任一匹配即放行——避免单点规则故障导致审批阻塞
- **Template Method 模式**: `RetryPolicy` + 动态超时 + CancelledError 处理都在 BaseAgent 层面统一实现，子类无需关心容错逻辑，杜绝遗漏

---

##### 1.5.2.3 可扩展性需求 (Scalability / Extensibility)

| 指标 | 目标值 | 达成路径 |
|------|--------|---------|
| **新增 Agent 类型** | < 50 行代码实现新 Agent（仅需实现 4 个抽象方法 + 可选 3 个钩子） | **Template Method 模式**: `BaseAgent` 定义了完整的生命周期骨架，子类只需填充 perceive/analyze/decide/act 四个槽位 |
| **新增策略算法** | 实现 `IStrategy` 接口 → YAML 注册 → 重启后可用 | **Strategy 模式**: `StrategyRegistry.register()` + YAML 配置追加（MVP 重启生效，Post-MVP ConfigWatcher 热加载） |
| **新增 AI 后端** | 实现 `AIAdapter` 接口（6 个抽象方法）→ YAML 切换 `adapter: "new-backend"` | **Adapter 模式**: AIAdapter ABC 定义统一接口，新增后端仅需实现接口，不影响现有 Agent 和策略代码 |
| **新增事件类型** | 定义 `DomainEvent` 子类 → 发布即自动持久化 + 订阅者匹配 | **Observer 模式**: EventBus 按 `event_type` 字符串匹配订阅者，新增事件类型不修改 EventBus 源码 |
| **Dashboard 下钻扩展** | Route + Component + Store selector 三步添加新页面 | React Router 嵌套路由 + Zustand selector 精确订阅 + Composite 树统一接口（`get_metrics_snapshot()` 所有层级调用一致） |
| **存储切换** | InMemoryStore → SQLAlchemy 接口不变 | `InMemoryStore` 对外暴露 Repository 风格接口，切换时 Agent/API 代码无需修改 |

**设计模式贡献**:
- **Strategy + Adapter 双模式**: 算法族和 AI 后端的可插拔架构，新增能力 = 新增实现类 + 一行配置，符合开闭原则（对扩展开放，对修改关闭）
- **Composite 模式**: 树形层级统一接口（`get_metrics_snapshot()` / `find_bottleneck()`），新增层级（如"工段"介于产线和工位之间）无需修改现有聚合逻辑

---

##### 1.5.2.4 可维护性需求 (Maintainability)

| 指标 | 目标值 | 达成路径 |
|------|--------|---------|
| **架构约束** | 新增代码必须遵循既有分层架构和设计模式，防止架构腐化 | **Template Method (final 方法)**: `BaseAgent.execute()` 标记 `@final`，子类不可覆写生命周期流程——从根本上杜绝 Vibe Coding 导致的流程变形 |
| **配置即文档** | 产线拓扑、策略参数、告警阈值全部 YAML 配置化，运维人员无需阅读 Python 代码 | 配置驱动 DSL（第 6 章）：`factory.yaml` → `lines/*.yaml` → `strategies/*.yaml` → `agents/*.yaml` 分层清晰 |
| **审计追踪** | 每次 Agent 执行记录完整的审计日志（executionId + phase + timestamp + success/failure） | `BaseAgent._audit.record()` 在每个阶段（perceive/analyze/decide/act/blocked/cancelled）记录 |
| **类型安全** | 后端 Pydantic v2 + 前端 TypeScript，端到端类型一致 | **ADR-011**: FastAPI openapi.json → `openapi-typescript` → 前端 `api-types.ts`；后端修改模型 → 运行脚本 → 前端类型自动同步 |
| **测试覆盖** | 领域层单元测试覆盖率 > 80% | pytest + pytest-asyncio：`test_composite_node`（指标聚合正确性）、`test_event_bus`（发布订阅+持久化+重放）、`test_base_agent`（生命周期+重试+超时） |
| **数据访问抽象** | Post-MVP 切换数据存储时接口不变 | `InMemoryStore` → `SQLAlchemyRepository` 均实现相同方法签名 |
| **代码可读性** | 设计模式与文档伪代码 1:1 映射 | Python 实现 Template Method / Strategy / Observer / Composite / Adapter 与文档中的类图和示例代码结构一致 |

**设计模式贡献**:
- **Template Method 的 `@final` 约束**: 这是对抗 Vibe Coding 的核心手段——无论 AI 或开发者如何修改 Agent 子类，生命周期骨架不可篡改
- **Observer 松耦合**: Agent 间通过事件通信，修改 MonitorAgent 不影响 OptimAgent，新增消费者不修改生产者代码
- **访问者模式 (Visitor)**: `ProductionNode.accept(visitor)` 将操作（报告生成、指标导出）与数据结构分离——新增操作 = 新增 Visitor 实现，不修改 Composite 树代码

---

##### 1.5.2.5 易用性需求 (Usability)

| 指标 | 目标值 | 达成路径 |
|------|--------|---------|
| **一键环境启动** | 单条命令启动完整开发环境 | `make dev`（启动 backend + frontend，零外部依赖） |
| **配置文件修改** | 修改 YAML → 重启应用 → 新配置生效 | MVP 重启即生效；Post-MVP ConfigWatcher 热加载 |
| **Dashboard 信息层次** | 工厂总览（1 屏）→ 产线下钻（2 屏）→ 工位详情（3 屏），逐级深入 | Composite 组件树 + React Router 嵌套路由：`/` → `/workshop/:id` → `/line/:id` → `/station/:id` |
| **告警可操作性** | 每条告警包含：工位定位 → 异常类型 → 根因推断 → 建议措施 → 置信度 | MonitorAgent Prompt 模板要求 AI 输出完整的 `anomalies[]` 字段（type/rootCause/suggestedAction/confidence） |
| **策略切换可视** | Dashboard 显示当前激活策略 + 切换历史 | `StrategySwitched` 事件 → Dashboard 策略指示器更新 |
| **演示友好** | 模拟器支持 pause/resume/加速/故障注入，Demo 脚本可编排 | `ProductionSimulator.pause()` / `set_speed(2x)` / `inject_event()` |

---

##### 1.5.2.6 安全性需求 (Security)

| 指标 | 目标值 | 达成路径 |
|------|--------|---------|
| **AI 决策安全红线** | AI 不得建议停机（除非安全问题） | Prompt 模板 `constraints` 部分明确约束："不要建议停机，除非安全问题" |
| **高风险操作人工确认** | risk ∈ {high, critical} 的决策必须经人工审批方可执行 | **ApprovalGate 模式**: 嵌入 `BaseAgent.execute()` 的 `decide()` 和 `act()` 之间——不可绕过 |
| **审批责任链** | 按角色分级审批：班组长（≤medium）→ 生产经理（≤high）→ 厂长（≤critical） | 审批配置 `humanApproval.approvers[]` 按 role + maxRisk 定义审批权限 |
| **表达式求值安全** | 配置中 DSL 表达式（如 `bufferCapacity * 0.8`）仅支持数学运算，禁止任意代码执行 | `TemplateEngine._safe_eval()` 白名单 AST 节点：仅 `Constant/Name/BinOp/UnaryOp/Compare`，`_SAFE_OPS` 仅含算术运算符 |
| **私有属性访问保护** | 模板变量路径解析禁止访问 `_` 开头的私有/魔术属性 | `TemplateEngine._resolve_path()` 中 `if part.startswith("_"): raise ValueError("Access denied")` |
| **数据安全** | 内存存储无持久化泄漏风险 | MVP 全内存，进程退出数据即清空；Post-MVP SQLite 参数化查询 |

**设计模式贡献**:
- **ApprovalGate 作为 Template Method 的内嵌步骤**: 不是可选的钩子，而是 final 方法中的强制步骤——任何 Agent 执行 `act()` 前必经审批门，无法绕过
- **责任链模式 (Chain of Responsibility)**: 多条安全规则（TimeWindowRule / RollbackRule / BudgetRule）逐条检查，形成多层安全防护

---

##### 1.5.2.7 可移植性需求 (Portability)

| 指标 | 目标值 | 达成路径 |
|------|--------|---------|
| **操作系统** | Windows / macOS / Linux 均可运行 | Python 3.12+ 跨平台 + Node.js 跨平台 |
| **存储** | 内存存储 → SQLite → PostgreSQL 无缝切换 | `InMemoryStore` 接口兼容，切换存储后端不修改 Agent/API 代码 |
| **AI 后端** | 通义千问 → 文心 → Mock 无缝切换 | **Adapter 模式**: `AIAdapter` 接口统一，YAML 配置 `adapter: "tongyi"` / `"wenxin"` / `"mock"` |
| **部署方式** | 本地开发 → Docker 容器 → 云服务器 | FastAPI + Vite 标准部署模式，无专有依赖 |
| **前端构建** | Vite 输出纯静态文件，可部署至任意 CDN / Nginx | `vite build` → `dist/` 目录 → Nginx 静态文件服务 |
| **零外部服务依赖** (MVP) | 内存存储 + 内存 EventBus + MockAdapter | 全程无数据库、无消息队列、无外部 API 调用 |

---

##### 1.5.2.8 非功能性需求达成总结

| 维度 | 关键设计决策 | 核心设计模式 | 验证方式 |
|------|------------|------------|---------|
| 性能 | Agent 30s 周期、事件分发 <100ms、Dashboard <500ms | Template Method + Observer (throttle/debounce) | MVP 验收标准 #1-5 |
| 稳定性 | Event Sourcing 先持久化后分发、死信队列、CancelledError 保护 | Observer + Template Method (RetryPolicy) | 单元测试 + 集成测试 |
| 可扩展性 | 新增 Agent <50 行、策略热切换、多 AI 后端 | Strategy + Adapter + Template Method | Post-MVP Phase 5-6 扩展验证 |
| 可维护性 | `@final` 生命周期约束、配置驱动、类型安全 | Template Method + Composite + Visitor | Code Review Checklist |
| 易用性 | 一键启动、YAML 配置修改、告警可操作 | 配置驱动 + Composite (统一接口) | MVP 演示验收 |
| 安全性 | AI 安全红线、人工审批不可绕过、表达式白名单 | ApprovalGate + Template Method (final) | 安全测试用例 |
| 可移植性 | 零外部依赖、AI Adapter 可插拔、跨平台 | Adapter 模式 | 三平台验证 |

---

#### 1.5.3 业务流程分析

本节梳理项目核心业务的完整执行流程，涵盖"产线监控与异常告警"、"瓶颈发现与优化建议"、"订单排程与动态调整"三条核心业务链路，明确用户操作、系统响应、模块调用的完整过程及各模块的业务协作关系。

---

##### 1.5.3.1 核心业务流程一：产线监控与异常告警 (MVP 完整闭环)

**业务场景**: 生产模拟器持续产出产线指标数据 → MonitorAgent 定时感知分析 → 发现异常 → 分级告警推送 Dashboard → 操作人员查看并处理。

**业务流程描述**:

```mermaid
sequenceDiagram
    participant CRON as APScheduler
    participant MA as MonitorAgent
    participant DS as DataSource
    participant AI as AIAdapter
    participant AG as ApprovalGate
    participant EB as EventBus
    participant WS as WebSocket
    participant UI as Dashboard

    CRON->>MA: 每30s触发 execute()
    MA->>DS: perceive() → get_latest_metrics()
    DS-->>MA: RawData (所有工位指标快照)
    MA->>AI: analyze() → detect_anomaly(metrics, baseline)
    AI-->>MA: AnomalyReport (overallStatus + anomalies[])
    MA->>MA: decide() → 异常分级 (INFO/WARN/CRITICAL)
    MA->>AG: review(decision)
    AG-->>MA: approved (low=auto / high=human)
    MA->>EB: act() → publish(AnomalyDetected)
    EB->>WS: asyncio.create_task 异步分发
    WS->>UI: WebSocket push event
    UI->>UI: Zustand store → AlertFeed 渲染
```

**关键说明**:
- **Phase 1 (perceive)**: DataSource 可从 ProductionSimulator(模拟) 读取
- **Phase 2 (analyze)**: MVP 用 MockAdapter 返回预设结果, Post-MVP 切换通义千问/文心调用真实 LLM
- **Phase 3.5 (审批门)**: MonitorAgent 告警通常 risk=low, 自动通过; 高风险建议才需人工审批
- **Phase 4 (act)**: 异步分发至 Dashboard，事件同时追加至 `events_store` 内存列表

**步骤详解**:

| 步骤 | 执行者 | 操作 | 输入/输出 | 说明 |
|------|--------|------|----------|------|
| ① 定时触发 | APScheduler | 按 cron `*/30 * * * * *` 触发 MonitorAgent.execute() | 输出: AgentContext（execution_id, trigger="cron"） | 混合模式下也可由 `BottleneckDetected` 事件触发 targeted_scan |
| ② 数据采集 | MonitorAgent.perceive() | 调用 DataSource.get_latest_metrics() 拉取所有监控工位的最新指标 | 输入: AgentContext → 输出: RawData（含所有工位当前 OEE/throughput/defectRate/wip/cycleTime） | DataSource 可以是 ProductionSimulator 或 MES/SCADA 适配器 |
| ③ AI 分析 | MonitorAgent.analyze() | 调用 AIAdapter.detect_anomaly(stationMetrics, baseline) | 输入: RawData + MetricsBaseline → 输出: AnomalyReport（overallStatus + anomalies[] + summary） | MVP 阶段 MockAdapter 基于预定义阈值规则返回结果；Post-MVP TongyiAdapter（通义千问） 调用真实 LLM |
| ④ 决策分级 | MonitorAgent.decide() | 解析 AnomalyReport → 按 severity + confidence 分级 → 生成 Decision | 输入: AnomalyReport → 输出: Decision（含分级后的异常列表 + 建议措施） | INFO 级仅记录日志；WARN 级推送 Dashboard；CRITICAL 级也触发 OptimAgent |
| ⑤ 审批门 | ApprovalGate.review() | RiskAssessor 五维度评估 → low 自动通过 / high 创建审批工单 | 输入: Decision → 输出: ApprovalResult（auto_approved / needs_human / blocked） | MonitorAgent 的告警通常为 low 风险（仅通知不执行变更），MVP 阶段自动通过 |
| ⑥ 发布事件 | MonitorAgent.act() | EventBus.publish(AnomalyDetected) | 输入: Decision → 输出: AnomalyDetected 事件 | 事件异步分发至 Dashboard，同时追加至 events_store 内存列表 |
| ⑦ 事件分发 | EventBus | 匹配订阅者 → 按 priority 排序 → 异步分发 | Dashboard 刷新、AlertManager 推送、MetricsRecorder 持久化 | 订阅者独立执行，互不阻塞 |
| ⑧ 前端推送 | WebSocket Handler | 将 AnomalyDetected 事件桥接至 WebSocket 通道 | 前端 AppBridge 接收 → subscribe 回调 → updateMetrics/addAlert | 自动重连 + 指数退避（1s→2s→4s...→30s max） |
| ⑨ 用户响应 | 操作人员 | 在 Dashboard 查看告警列表 → 查看详情（工位/根因/建议）→ 确认或关闭告警 | 确认: acknowledgeAlert(id) → unreadCount-1；关闭: dismissAlert(id) → 从 activeAlerts 移除 | 冷却期（cooldown: 15min）内同一工位同类型告警不重复推送 |

**模块协作关系**:
- `APScheduler` → `MonitorAgent`: 定时触发关系
- `MonitorAgent` → `DataSource` → `ProductionSimulator`: 数据依赖关系（MonitorAgent 依赖 DataSource 提供数据，DataSource 可对接 Simulator 或真实 MES）
- `MonitorAgent` → `AIAdapter` → `MockAdapter/TongyiAdapter（通义千问）`: AI 调用关系（策略模式的可插拔 AI 后端）
- `MonitorAgent` → `ApprovalGate` → `RiskAssessor`: 安全审查关系（Template Method 中的强制步骤）
- `MonitorAgent` → `EventBus` → `AlertManager/Dashboard/MetricsRecorder`: 事件发布-订阅关系（Observer 模式）
- `EventBus` → `WebSocket` → `AppBridge` → `Zustand Store` → `React Components`: 前后端数据流关系

---

##### 1.5.3.2 核心业务流程二：瓶颈发现与优化建议 (Post-MVP)

**业务场景**: 生产过程中某工位逐渐成为瓶颈 → 瓶颈检测策略识别 → OptimAgent 生成优化方案 → 审批通过 → 通知 ScheduleAgent 重排程。

**业务流程描述**:

```mermaid
flowchart TD
    E1["MonitorAgent 发布 AnomalyDetected<br/>(异常类型: pace_imbalance / capacity_overload)"] --> TRIGGER["触发 BottleneckDetected 事件"]
    TRIGGER --> OA_P["OptimAgent.perceive()<br/>读取瓶颈指标+上下游+历史30天+产线约束+激活策略"]
    OA_P --> OA_A["OptimAgent.analyze()<br/>AIAdapter.recommend_optimization()<br/>生成 2-3 套可选方案"]
    OA_A --> OA_D["OptimAgent.decide()<br/>并行评估: estimate_cost() + estimate_impact()<br/>综合评分排序 → 推荐最佳方案"]
    OA_D --> AG_R["ApprovalGate.review()<br/>RiskAssessor 五维度评估"]
    AG_R -->|low/medium| AUTO["自动通过"]
    AG_R -->|high/critical| HUMAN["人工审批 → ApprovalRequested → Dashboard → 等待确认"]
    AUTO --> OA_ACT["OptimAgent.act()<br/>EventBus.publish(OptimizationProposed)"]
    HUMAN -->|批准| OA_ACT
    HUMAN -->|拒绝| END_REJ["记录拒绝原因, 流程终止"]
    OA_ACT --> SA_TRIG["ScheduleAgent 订阅 OptimizationApproved<br/>→ 读取新约束 → 重排程"]
    SA_TRIG --> REFLECT["OptimAgent.reflect()<br/>24h后对比预估 vs 实际效果<br/>→ 回写评分 → 偏差>20% 触发 Review"]
```

**模块协作关系**:
- `MonitorAgent` → `OptimAgent`: 事件触发关系（AnomalyDetected 触发 OptimAgent）
- `OptimAgent` → `StrategyRegistry` → `IOptimizationStrategy[]`: 策略调用关系（根据生产上下文选择优化策略族）
- `OptimAgent` → `AIAdapter`: AI 推理关系（生成多方案 + 对比评估）
- `OptimAgent` → `ApprovalGate` → `人工审批`: 安全审查关系（高风险优化需人工确认）
- `OptimAgent` → `ScheduleAgent`: 上下游联动关系（优化方案通过后触发重排程）
- `OptimAgent.reflect()` → 效果回写: 持续学习反馈闭环

---

##### 1.5.3.3 核心业务流程三：订单排程与动态插单 (Post-MVP)

**业务场景**: 生产计划员收到一批订单 → ScheduleAgent 根据当前产线状态和激活策略计算排程 → 排程执行中突然插入紧急订单 → 抢占式重排 → 更新甘特图。

**业务流程描述**:

```mermaid
flowchart TD
    TRIGGER["排程触发 (三选一)<br/>● 定时: 每日08:00<br/>● 事件: OptimizationApproved<br/>● 手动: Dashboard 重新排程"]

    SA_P["ScheduleAgent.perceive()<br/>● 查询待排产订单 (pending+scheduled)<br/>● 查询可用产线 (active+非维护窗口)<br/>● 读取 constraints + 激活策略"]

    SA_A["ScheduleAgent.analyze()<br/>ISchedulingStrategy.schedule()<br/>例: DeadlineDriven → 按deadline排序<br/>→ 分配工位时段 → 15%安全缓冲<br/>→ priorityBoost(距交期<3天) → 合并同产品"]

    SA_D["ScheduleAgent.decide()<br/>evaluate_quality()<br/>● 交期达成率 ● 换线次数 ● 负载均衡度<br/>→ 综合评分 → <阈值则尝试alternative"]

    SA_ACT["ScheduleAgent.act()<br/>● 持久化 Schedule + Tasks<br/>● 更新 Order 状态 pending→scheduled<br/>● EventBus.publish(ScheduleChanged)"]

    DASH["Dashboard 更新<br/>→ ScheduleGantt 甘特图<br/>→ OrderBoard 订单状态<br/>→ StationMetricsTable 排班计划"]

    TRIGGER --> SA_P --> SA_A --> SA_D --> SA_ACT --> DASH

    subgraph INSERT["★ 动态插单分支"]
        RUSH["计划员创建紧急订单<br/>priority=urgent, deadline=+4h"] --> EVENT["EventBus.publish(NewOrderCreated)"]
        EVENT --> RERUN["ScheduleAgent 重排程(抢占模式)<br/>PriorityScheduling: allowPreemption=true<br/>● 紧急订单排最前<br/>● 低优先级平移<br/>● ★防饥饿: maxWaitTime<24h<br/>→ 发布更新后 ScheduleChanged"]
        RERUN --> IMPACT["Dashboard 影响通知<br/>受影响订单数/延迟/交期达成率变化"]
    end

    SA_ACT -.->|插单触发| RUSH
```

**关键参数**: safetyBuffer=15% | priorityBoostDays=3 | changeoverTime=15min | starvation maxWaitTime=24h

**模块协作关系**:
- `OrderBoard (前端)` → `FastAPI POST /api/orders` → `OrderRepository` → `EventBus.publish(NewOrderCreated)`: 订单创建链路
- `ScheduleAgent` → `StrategyRegistry.get_active("scheduling")` → `ISchedulingStrategy`: 策略多态调用
- `ScheduleAgent` → `AIAdapter` (可选): AI 精排增强
- `ScheduleAgent` → `ScheduleRepository/TaskRepository`: 持久化排程结果
- `ScheduleAgent` → `EventBus.publish(ScheduleChanged)` → `WebSocket` → `Dashboard`: 排程结果广播
- `ScheduleAgent` ↔ `ApprovalGate`: 排程方案审批（如影响较大）

---

##### 1.5.3.4 跨模块业务协作全景图

```mermaid
flowchart TD
    User["用户 / 操作人员<br/>(Dashboard 交互 + 人工审批)"]
    API["表示层<br/>REST + WebSocket"]
    ApprovalUI["审批中心<br/>ApprovalCenter"]
    User --> API
    User --> ApprovalUI

    subgraph AgentLayer["Agent 调度层"]
        MA["MonitorAgent<br/>★ cron触发<br/>perceive→analyze→decide→act"]
        OA["OptimAgent<br/>★ 事件触发<br/>perceive→analyze→decide→act"]
        SA["ScheduleAgent<br/>★ cron/事件/手动<br/>perceive→analyze→decide→act"]
    end

    subgraph StrategyLayer["策略层"]
        SR["StrategyRegistry (热切换)<br/>BottleneckDetection / Optimization / Scheduling"]
    end

    subgraph DomainLayer["领域层"]
        PN["ProductionNode (Composite)"]
        EB2["EventBus (Observer)"]
        AG2["ApprovalGate (Chain)"]
        Entities["Order / Task / Schedule / Metrics"]
    end

    subgraph InfraLayer["基础设施层"]
        AIAdapter["AIAdapter<br/>(通义千问/文心/Mock)"]
        DataSource["DataSource<br/>(Simulator)"]
        DB["InMemoryStore<br/>(MVP: dict, Post-MVP: SQLite)"]
        Config["ConfigEngine<br/>(YAML+Pydantic)"]
    end

    API --> AgentLayer
    ApprovalUI --> AG2
    AgentLayer --> StrategyLayer
    AgentLayer --> DomainLayer
    StrategyLayer --> DomainLayer
    DomainLayer --> InfraLayer
    MA --> EB2
    OA --> EB2
    SA --> EB2
    EB2 --> API
```

**数据流方向**: ──► 同步调用 (Agent→Strategy→Domain→Infrastructure) | - -► 异步事件 (Agent→EventBus→Dashboard) | ◄──► 双向 (WebSocket+REST)

**核心协作关系总结**:

| 业务场景 | 触发条件 | 涉及 Agent | 协作模块 | 最终产出 |
|---------|---------|-----------|---------|---------|
| **产线监控告警** | 每 30s 定时 + 异常事件 | MonitorAgent | DataSource → AIAdapter → ApprovalGate → EventBus → Dashboard | 实时告警 + 审计日志 |
| **瓶颈发现优化** | AnomalyDetected 事件 | MonitorAgent → OptimAgent | StrategyRegistry → AIAdapter → ApprovalGate → ScheduleAgent | 多方案优化建议 |
| **订单排程** | 定时/事件/手动 | ScheduleAgent | StrategyRegistry → AIAdapter → OrderRepo/TaskRepo → Dashboard | 排程方案 + 甘特图 |
| **动态插单** | 计划员创建紧急订单 | ScheduleAgent | PriorityStrategy → 抢占式重排 → Dashboard 影响通知 | 更新后排程 + 影响摘要 |
| **策略切换** | YAML 配置变更 / 班次切换 | (不涉及具体 Agent) | 修改配置 → 重启 → StrategyRegistry 加载新策略 → Dashboard 指示器更新 | MVP 重启切换；Post-MVP ConfigWatcher 热加载 |

---

## 2. 领域模型

### 2.1 核心领域对象

```
┌─────────────────────────────────────────────────────┐
│                    工厂 (Factory)                     │
│  ├── 车间 (Workshop)                                 │
│  │   ├── 生产线 (ProductionLine)                      │
│  │   │   ├── 工位/工序 (WorkStation)                   │
│  │   │   │   ├── 设备 (Machine)                       │
│  │   │   │   ├── 人员 (Worker)                        │
│  │   │   │   └── 物料 (Material)                      │
│  │   │   └── ...                                     │
│  │   └── ...                                         │
│  └── ...                                             │
├── 订单 (Order) ─── 排程 (Schedule) ─── 任务 (Task)     │
└── 指标 (Metrics): OEE / 产能 / 损耗 / 进度              │
```

### 2.2 关键领域实体

| 对象 | 说明 | 关键属性 |
|------|------|---------|
| **Factory** | 工厂 | id, name, workshops[] |
| **Workshop** | 车间 | id, name, lines[], type |
| **ProductionLine** | 生产线 | id, type, takt, stations[], status, constraints |
| **WorkStation** | 工位/工序 | id, name, index, machine, standardCycleTime, bufferCapacity, upstream, downstream |
| **Order** | 生产订单 | id, product, quantity, deadline, priority, routing, status |
| **Task** | 生产任务 | id, orderId, stationId, plannedStart, plannedEnd, actualStart, actualEnd, status |
| **Schedule** | 排程方案 | id, tasks[], ganttData, generatedAt, strategy, score |
| **MetricsSnapshot** | 指标快照 | timestamp, nodeId, oee, throughput, utilization, defectRate, wip |
| **Product** | 产品 (配置驱动，非持久化实体) | id, name, routing, qualityStandard, estimatedCycleTime |
| **Bottleneck** | 瓶颈点 (计算派生，非持久化实体) | node, type, severity, cause, detectedAt, metrics |

### 2.3 状态机

```mermaid
stateDiagram-v2
    [*] --> PENDING: Order创建
    PENDING --> SCHEDULED: 排程完成
    PENDING --> REJECTED: 产能不足
    SCHEDULED --> IN_PROGRESS: 开始生产
    IN_PROGRESS --> PAUSED: 暂停
    IN_PROGRESS --> COMPLETED: 生产完成
    PAUSED --> IN_PROGRESS: 恢复
    PENDING --> CANCELLED: 取消
```

```mermaid
stateDiagram-v2
    [*] --> IDLE: Machine就绪
    IDLE --> RUNNING: 开始加工
    RUNNING --> IDLE: 加工完成
    IDLE --> MAINTENANCE: 计划维护
    MAINTENANCE --> IDLE: 维护完成
    RUNNING --> DOWN: 故障
    DOWN --> REPAIRING: 开始维修
    REPAIRING --> IDLE: 修复完成
```

---

## 3. 系统分层架构

```mermaid
block-beta
    columns 1
    block:presentation["表示层 / API 层"]
        columns 4
        A["FastAPI REST API"]
        B["WebSocket"]
        C["Dashboard 看板"]
        D["管理后台"]
    end
    space
    block:agent["Agent 调度层 (编排)"]
        columns 3
        E["MonitorAgent<br/>(Template Method)"]
        F["OptimAgent<br/>(Template Method)"]
        G["ScheduleAgent<br/>(Template Method)"]
    end
    space
    block:strategy["策略层"]
        columns 1
        H["StrategyRegistry (热切换)<br/>BottleneckDetection / Optimization / Scheduling"]
    end
    space
    block:domain["领域层 (Domain)"]
        columns 4
        I["Order / Task / Schedule / Metrics"]
        J["ProductionNode (Composite)"]
        K["EventBus (Observer)"]
        L["ApprovalGate"]
    end
    space
    block:infra["基础设施层 (Infrastructure)"]
        columns 3
        M["AIAdapter<br/>(通义千问 / 文心 / Mock)"]
        N["DataSource<br/>(MES / SCADA / Simulator)"]
        O["SQLAlchemy / ConfigEngine<br/>APScheduler / EventStore"]
    end
```

**层次职责**：

| 层 | 职责 | 核心组件 | 依赖方向 |
|----|------|---------|---------|
| 表示层 | REST API (FastAPI), WebSocket 推送, Dashboard 渲染 | FastAPI Routes, WebSocket Handler, React SPA | → Agent 层 |
| Agent 层 | 编排 perceive→analyze→decide→act 流程 | BaseAgent, MonitorAgent, OptimAgent, ScheduleAgent | → 策略层 + 领域层 |
| 策略层 | 可插拔算法的注册、切换、执行 | StrategyRegistry, ISchedulingStrategy 等 | → 领域层 (只读) |
| 领域层 | 实体、值对象、领域事件、业务规则 | ProductionNode, Order, Task, EventBus, ApprovalGate | → 基础设施层 (接口) |
| 基础设施层 | AI 适配、数据源、ORM、持久化、配置、调度 | AIAdapter, SQLAlchemy, APScheduler, ConfigEngine | 无外部依赖 |

---

## 4. 设计模式详细设计

### 4.1 Template Method — Agent 生命周期骨架

#### 设计意图

定义 Agent 认知循环的**不变骨架**，将变化部分推迟到子类。这是约束 Vibe Coding 乱象的核心手段——新增 Agent 必须遵循既定生命周期。

#### 类图

```mermaid
classDiagram
    class BaseAgent {
        <<abstract>>
        +execute(context) DecisionResult$ "★ @final - 不可覆写"
        +validate_preconditions(context)*
        +perceive(context) RawData*
        +analyze(data) Analysis*
        +decide(analysis) Decision*
        +act(decision) ActionResult*
        +reflect(decision, result)
        +on_error(error)
        -audit: AuditTrail
        -metrics: MetricsCollector
        -approval_gate: ApprovalGate
        -retry_policy: RetryPolicy
        -timeout: float
    }
    class MonitorAgent {
        +perceive() → DataSource 拉取产线实时指标
        +analyze() → AIAdapter.detect_anomaly()
        +decide() → 异常分级: INFO/WARN/CRITICAL
        +act() → EventBus.publish(AnomalyDetected)
        +reflect() → 记录告警准确率
    }
    class OptimizeAgent {
        +perceive() → MetricsRepo 读取瓶颈快照+历史
        +analyze() → AIAdapter.recommend_optimization()
        +decide() → 多方案对比, 选最优(含代价评估)
        +act() → EventBus.publish(OptimizationProposed)
        +reflect() → 回写效果评分
    }
    class ScheduleAgent {
        +perceive() → 读取待排订单+产线状态+约束
        +analyze() → AIAdapter.optimize_schedule()
        +decide() → 生成排程方案, 计算关键指标
        +act() → 持久化+EventBus.publish(ScheduleChanged)
        +reflect() → 对比计划 vs 实际执行偏差
    }
    BaseAgent <|-- MonitorAgent : MVP
    BaseAgent <|-- OptimizeAgent : Post-MVP
    BaseAgent <|-- ScheduleAgent : Post-MVP
```

> **图例**: `$` = `@final` (模板方法, 子类不可覆写) | `*` = `@abstractmethod` (子类必须实现) | 无标记 = 钩子方法 (可选覆写)

**生命周期骨架** (Template Method — `execute()` 内部固定流程):

```
perceive() → [审计] → analyze() → [审计+重试] → decide() → [审计+重试]
→ ApprovalGate.review() → act() → [审计] → reflect() → emit_metrics()
```

#### 抽象方法签名

```python
from abc import ABC, abstractmethod
from typing import final

class BaseAgent(ABC):
    """Agent 生命周期骨架 —— Template Method 核心。"""

    @final
    async def execute(self, context: AgentContext) -> DecisionResult:
        """模板方法: 完整认知循环。内置超时控制、重试策略、审计追踪、
        审批门、指标埋点。子类不可覆写。"""
        ...

    # —— 抽象方法 (子类必须实现) ——
    @abstractmethod
    async def perceive(self, context: AgentContext) -> RawData: ...
    @abstractmethod
    async def analyze(self, data: RawData) -> Analysis: ...
    @abstractmethod
    async def decide(self, analysis: Analysis) -> Decision: ...
    @abstractmethod
    async def act(self, decision: Decision) -> ActionResult: ...

    # —— 钩子方法 (子类可选覆写) ——
    async def validate_preconditions(self, context: AgentContext) -> None: ...
    async def reflect(self, decision: Decision, result: ActionResult) -> None: ...
    async def on_error(self, error: Exception) -> None: ...
```

**内建能力** (BaseAgent 统一提供, 子类无需关心):
- **重试策略**: `RetryPolicy(max_retries=2, base_delay=1s, backoff_factor=2x, max_delay=30s)` —— 作用于 `analyze()` 和 `decide()` (AI 调用阶段), 仅对可恢复错误(TimeoutError/ConnectionError/429/5xx)重试
- **动态超时**: 根据剩余时间动态分配给后续阶段, 非固定均分 `_timeout/4`
- **审批门**: `ApprovalGate.review()` 嵌入在 `decide()` 和 `act()` 之间, 不可绕过
- **CancelledError 保护**: 任务取消时保留审计记录后再 raise
- **审计追踪**: 每个阶段 (perceive/analyze/decide/act/blocked/cancelled) 记录

#### AgentContext 最终版 (含 Pydantic 序列化)

---

### 4.2 Strategy — 可插拔算法族

#### 设计意图

不同产线类型、不同订单场景需要不同的调度/检测/优化算法。策略模式将"算法选择"从代码分支变为配置项。

#### 策略接口与注册表

```mermaid
classDiagram
    class ISchedulingStrategy {
        <<interface>>
        +name: str
        +display_name: str
        +applicable_scenarios: list[str]
        +priority: int
        +schedule(orders, lines, constraints) ScheduleResult*
        +evaluate_quality(schedule) QualityScore*
    }
    class IBottleneckDetectionStrategy {
        <<interface>>
        +name: str
        +detect(nodes, metrics_history) list~Bottleneck~*
        +rank(bottlenecks) list~Bottleneck~*
    }
    class IOptimizationStrategy {
        <<interface>>
        +name: str
        +generate_alternatives(bottleneck, context) list~OptimizationPlan~*
        +estimate_cost(plan) CostEstimate*
        +estimate_impact(plan) ImpactEstimate*
    }
    class StrategyRegistry {
        -strategies: dict
        -active: dict
        -event_bus: EventBus
        +register(strategy)
        +get(name) strategy
        +get_active(domain) strategy?
        +switch_strategy(domain, name) ★热切换
        +recommend_strategy(domain, context) str
        +unregister(name)
    }
    StrategyRegistry --> ISchedulingStrategy : manages
    StrategyRegistry --> IBottleneckDetectionStrategy : manages
    StrategyRegistry --> IOptimizationStrategy : manages
```

**接口职责**:
- `ISchedulingStrategy`: 排程计算 + 方案质量评估 → ScheduleAgent 调用
- `IBottleneckDetectionStrategy`: 瓶颈检测 + 严重度排序 → MonitorAgent/OptimAgent 调用
- `IOptimizationStrategy`: 优化方案生成 + 成本/效果预估 → OptimAgent 调用

#### 具体策略族

| 领域 | 策略 (MVP 加粗) | 适用场景 |
|------|----------------|---------|
| **瓶颈检测** | **ThroughputDetector** / QueueLengthDetector / UtilizationDetector / CycleTimeDetector / TOCCompositeDetector | 单维度快速检测 → 多维度综合评估 |
| **排程** (Post-MVP) | FIFOScheduling / PriorityScheduling / DeadlineDrivenScheduling / HybridScheduling | 标准化生产 / 紧急订单 / 交期优先 / 多目标加权 |
| **优化** (Post-MVP) | LoadBalancing / BottleneckRelief / BatchOptimization / BufferOptimization / EnergySaving | 负荷均衡 / 瓶颈突破 / 批次合并 / 缓冲调整 / 错峰降本 |

#### 热切换流程

```mermaid
flowchart TD
    A["修改 YAML 配置 (MVP: 重启生效)"] --> B["StrategyRegistry 加载新策略"]
    B --> C["EventBus.publish(StrategySwitched)"]
    C --> D["Dashboard → UI 更新策略指示器"]
    C --> E["AuditLog → 切换审计"]
    C --> F["Agent → 下次 execute() 使用新策略"]

    note: Post-MVP ConfigWatcher 监听文件变更 → 自动热切换
```

#### 策略组合示例

```yaml
# 场景: 高峰期混合策略
scheduling:
  strategy: "hybrid"
  weights:
    deadlineAdherence: 0.5
    minimizeChangeover: 0.3
    loadBalance: 0.2

optimization:
  strategies:                    # ★ 多个优化策略组合执行
    - name: "bottleneck-relief"
      priority: 1
    - name: "load-balancing"
      priority: 2
    - name: "batch-merge"
      priority: 3
      config:
        minBatchSize: 100
        maxMergeDistance: 4h     # 只合并4小时以内的同产品订单
```

---

### 4.3 Composite — 生产层级树

#### 设计意图

产线→工位→工序是天然的树形结构。Composite 用统一接口操作任意层级，指标自动汇总。

#### 类图

```mermaid
classDiagram
    class ProductionNode {
        <<abstract>>
        +id: str
        +name: str
        +type: NodeType
        +parent: ProductionNode?
        +get_metrics_snapshot() MetricsSnapshot*
        +get_historical_metrics(range) list~MetricsSeries~*
        +find_bottleneck() Bottleneck?*
        +is_bottleneck() bool*
        +get_oee() float
        +get_throughput() float
        +get_utilization() float
        +get_children() list~ProductionNode~*
        +add_child(node)*
        +remove_child(id)*
        +find_node(id) ProductionNode?*
        +accept(visitor) T*
    }
    class CompositeNode {
        -children: dict~string, ProductionNode~
        +get_metrics_snapshot() → 子节点聚合
        +find_bottleneck() → 递归取 max(severity)
        +is_bottleneck() → 永远返回 false
        +add_child(node)
        +accept(visitor) → visitor.visit_composite(this)
    }
    class WorkStationNode {
        +machine: Machine
        +standard_cycle_time: float
        +buffer_capacity: int
        +upstream: WorkStationNode?
        +downstream: WorkStationNode?
        -data_source: DataSource
        -bottleneck_detector: BottleneckDetector
        +get_metrics_snapshot() → DataSource.get_latest_metrics()
        +find_bottleneck() → detector.detect_single()
        +add_child() → TypeError (叶子节点)
    }
    ProductionNode <|-- CompositeNode
    ProductionNode <|-- WorkStationNode
```

**指标聚合规则** (CompositeNode 关键行为):

| 指标 | 产线(LINE)聚合 | 车间/工厂聚合 | 说明 |
|------|-------------|-------------|------|
| Throughput | **min** (串联: 最慢工位=瓶颈) | **sum** (并联: 各路产能之和) | 串联产线产能由瓶颈决定 |
| OEE | avg | avg | 简单算术平均 |
| Utilization | weighted_avg (by throughput) | weighted_avg | 按产能加权 |
| Defect Rate | weighted_avg (by throughput) | weighted_avg | 产量大的工位不良率权重更高 |
| WIP | sum | sum | 在制品总量 |

#### 实例化层次

```mermaid
flowchart TD
    Factory["Factory (CompositeNode)"]
    Factory --> SMT["Workshop 'SMT车间'"]
    Factory --> ASM["Workshop '装配车间'"]
    SMT --> L1["Line 'LINE-SMT-01'"]
    SMT --> L2["Line 'LINE-SMT-02'"]
    L1 --> WS1["锡膏印刷 (WorkStationNode)"]
    L1 --> WS2["高速贴片 (WorkStationNode)"]
    L1 --> WS3["回流焊 (WorkStationNode)"]
    L2 --> WS4["锡膏印刷"]
    L2 --> WS5["高速贴片"]
    L2 --> WS6["回流焊"]
    ASM --> L3["Line 'LINE-ASM-01'"]
    L3 --> WS7["插件 (WorkStationNode)"]
    L3 --> WS8["波峰焊 (WorkStationNode)"]
    L3 --> WS9["测试 (WorkStationNode)"]
```

**访问者模式 (Visitor)**: `ProductionNode.accept(visitor)` 使用双分派, 将操作 (报告生成/指标导出) 与数据结构解耦 —— 新增操作 = 新增 Visitor 实现, 不修改 Composite 树代码。示例: `factory.accept(CapacityReportVisitor())` → 递归生成产能报告。

---

### 4.4 Observer — 事件总线驱动

_详细设计见 [第 7 章 事件总线设计](#7-事件总线设计)。_

设计要点：事件源不需要知道有哪些消费者；新增观察者不改事件源代码；事件日志天然形成审计追踪；Agent 间通过事件松耦合。

```mermaid
flowchart LR
    subgraph Publishers["发布者 (Agent)"]
        MA[MonitorAgent]
        OA[OptimAgent]
        SA[ScheduleAgent]
    end
    subgraph Events["领域事件"]
        E1[AnomalyDetected]
        E2[OptimizationProposed]
        E3[ScheduleChanged]
    end
    subgraph Subscribers["订阅者"]
        AM[AlertManager]
        DASH[Dashboard]
        OPT[OptimAgent]
        AG[ApprovalGate]
        SCH[ScheduleAgent]
        LC[LineController]
        MON[MonitorAgent]
    end
    MA --> E1
    E1 --> AM
    E1 --> DASH
    E1 --> OPT
    OA --> E2
    E2 --> AG
    E2 --> SCH
    SA --> E3
    E3 --> LC
    E3 --> DASH
    E3 --> MON
```

---

### 4.5 ApprovalGate — 审批门中间层

#### 设计意图

嵌入在 `BaseAgent.execute()` 模板方法中的责任链。低风险决策自动通过，高风险决策必须人工确认。

#### 类图

```mermaid
classDiagram
    class ApprovalGate {
        -rules: list~ApprovalRule~
        -risk_assessor: RiskAssessor
        -audit_log: AuditLog
        -event_bus: EventBus
        +add_rule(rule)
        +review(decision) ApprovalResult
        -request_human_approval(decision) ApprovalResult
    }
    class RiskAssessor {
        +assess(decision) RiskAssessment
        -score_impact(decision) float
        -score_reversibility() float
        -score_urgency(decision) float
        -score_benefit(decision) float
    }
    class ApprovalRule {
        <<abstract>>
        +name: str
        +matches(decision) bool*
        +evaluate(decision) ApprovalResult*
    }
    class TimeWindowRule {
        +matches() → risk=='medium'
        +evaluate() → 工作时段自动通过
    }
    class RollbackRule {
        +matches() → has_rollback_plan
        +evaluate() → 有回滚方案自动通过
    }
    class BudgetRule {
        +matches() → has estimated_cost
        +evaluate() → <5000自动通过
    }
    ApprovalRule <|-- TimeWindowRule
    ApprovalRule <|-- RollbackRule
    ApprovalRule <|-- BudgetRule
    ApprovalGate --> RiskAssessor
    ApprovalGate --> ApprovalRule : chains
```

**决策流程**: `review()` → RiskAssessor 五维度评分 → `match` risk.level:
- `none` / `low` → 自动通过
- `medium` → 遍历责任链 (`rules[]`), 任一匹配即通过, 无匹配则升级人工
- `high` / `critical` → 强制人工审批 (创建 ApprovalTicket → 发布 ApprovalRequested → 等待响应 30min → 15min 超时升级)

#### 风险评分矩阵

| 风险维度 | 低 (0-1分) | 中 (2-3分) | 高 (4-5分) |
|---------|-----------|-----------|-----------|
| 影响范围 | 单工位 | 单产线 | 跨产线/全厂 |
| 可逆性 | 立即可逆 | 可回滚(<2h) | 不可逆 |
| 时间敏感性 | 非紧急 | 2小时内 | <30分钟 |
| 预估收益 | <5% | 5%-20% | >20% |
| 改造成本 | <5000元 | 5000-50000元 | >50000元 |

**总分 → 等级**: `<4` = low (自动通过) | `4-6` = medium (责任链) | `≥7` = high (人工审批)

#### 审批配置化

```yaml
# config/approval/approval-rules.yaml
rules:
  - name: "business-hours-auto"
    type: "time-window"
    config:
      startHour: 8
      endHour: 18
      timezone: "Asia/Shanghai"

  - name: "small-impact-auto"
    type: "impact-threshold"
    config:
      maxAffectedStations: 3
      maxProductionImpact: "5%"

  - name: "rollback-safe-auto"
    type: "rollback-check"
    config:
      requireRollbackPlan: true

  - name: "budget-limit"
    type: "cost-threshold"
    config:
      autoApproveLimit: 5000
      needsManagerAbove: 50000

humanApproval:
  timeout: 30min                     # 审批超时
  escalationTimeout: 15min           # 升级超时
  channels: ["dashboard", "wechat"]  # 通知渠道
  approvers:
    - role: "shift-leader"
      maxRisk: "medium"
    - role: "production-manager"
      maxRisk: "high"
    - role: "factory-director"
      maxRisk: "critical"
```

---

### 4.6 设计模式选型论证 ★ 课程核心

> 本节阐述每种设计模式「为什么选」「解决什么问题」「不用会怎样」，是课程设计报告中「设计模式治理 Vibe Coding 乱象」章节的核心内容。

#### 4.6.1 选型总览

| 模式 | 应用位置 | 解决的 Vibe Coding 问题 | 关键约束手段 |
|------|---------|----------------------|------------|
| **Template Method** | BaseAgent 生命周期 | AI 生成 Agent 时随意修改执行流程、遗漏审计/超时/审批 | `@final` 锁定骨架，子类只能填充槽位 |
| **Strategy** | 瓶颈检测/排程/优化算法 | 算法选择散落在 if-else 分支，新增算法需改核心代码 | 接口抽象 + 注册表 + YAML 配置热切换 |
| **Composite** | 产线拓扑树 (Factory→Station) | 不同层级指标查询接口不一致，聚合逻辑硬编码 | 统一接口 `get_metrics_snapshot()`，递归聚合 |
| **Observer** | EventBus 事件驱动 | Agent 间直接调用导致强耦合，新增消费者需改发布者 | 发布-订阅解耦，事件持久化支持重放 |
| **Chain of Responsibility** | ApprovalGate 审批门 | 审批逻辑分散在各 Agent 中，风险分级不统一 | 责任链逐条评估，低风险自动 + 高风险人工 |

#### 4.6.2 Template Method —— 为什么是核心约束手段？

**问题场景**：Vibe Coding 下，AI 生成新 Agent（如 `OptimAgent`）时可能：
- 跳过 `perceive()` 直接调 AI（无数据基础）
- 忘记 `ApprovalGate.review()`（高风险决策无人确认）
- 不记录审计日志（迭代痕迹丢失）

**选型理由**：Template Method 将认知循环的**不变骨架**固化为 `@final` 方法，子类只能实现 `perceive/analyze/decide/act` 四个抽象槽位。这是对抗 Vibe Coding 的**强制性约束**——不是"建议遵循"，而是"无法覆写"。

**备选方案对比**：
- ~~简单 ABC 接口~~：无法保证执行顺序，AI 可能只实现部分方法
- ~~装饰器模式~~：只能增强单个方法，无法约束跨方法的生命周期流程

#### 4.6.3 Strategy —— 为什么不用 if-else？

**问题场景**：瓶颈检测需要支持多种算法（吞吐量/队列长度/利用率/循环时间/综合），如果不用策略模式：

```python
# ❌ Vibe Coding 典型产物
def detect_bottleneck(metrics, method="throughput"):
    if method == "throughput":
        return min(metrics, key=lambda m: m.throughput)
    elif method == "queue_length":
        return max(metrics, key=lambda m: m.wip)
    elif method == "utilization":
        return max(metrics, key=lambda m: m.utilization)
    # ... 每加一种算法，这里就多一个 elif
```

**选型理由**：策略模式将算法封装为独立类，新增策略 = 新增文件 + YAML 注册，不修改调用方代码。配合 `StrategyRegistry` 实现运行时热切换。

#### 4.6.4 Composite —— 为什么不用平铺循环？

**问题场景**：产线层级树（Factory→Workshop→Line→Station）的指标聚合规则因层级而异。如果用平铺循环：
- 串联产线的 throughput 取 `min`（瓶颈决定），并联车间取 `sum`
- 不良率需按产量加权平均，OEE 简单平均
- 这些规则散落在各处，极易不一致

**选型理由**：Composite 用统一接口 `get_metrics_snapshot()` 屏蔽层级差异。`CompositeNode` 内部封装聚合规则，调用方无需关心是叶子还是组合节点。

#### 4.6.5 Observer —— 为什么不用直接调用？

**问题场景**：MonitorAgent 发现异常后需要通知 Dashboard、AlertManager 和 OptimAgent。如果直接调用：
- MonitorAgent 需要持有所有下游引用（强耦合）
- 新增消费者（如 MetricsRecorder）必须修改 MonitorAgent 代码
- 下游故障会影响上游（无隔离）

**选型理由**：EventBus 将发布者与订阅者解耦。MonitorAgent 只发布事件，不知道谁在监听。新增订阅者无需修改任何发布者代码。事件先持久化再分发，保证可追溯。

#### 4.6.6 Chain of Responsibility —— 为什么不用简单 if-else？

**问题场景**：审批逻辑需要支持多条规则（工作时间自动通过/有回滚方案自动通过/预算内自动通过/...），规则之间不是互斥的而是逐条尝试的。

**选型理由**：责任链模式让每条规则独立封装，`ApprovalGate` 按顺序尝试。任一规则匹配即通过，全不匹配则升级人工。新增规则 = 新增一个 Rule 类 + YAML 注册。

#### 4.6.7 设计模式协同关系

```mermaid
flowchart TD
    TM["Template Method<br/>★ 核心骨架"] -->|"嵌入"| AGATE["ApprovalGate<br/>Chain of Responsibility"]
    TM -->|"调用"| STRAT["Strategy<br/>可插拔算法"]
    TM -->|"发布事件到"| OBS["EventBus<br/>Observer"]
    STRAT -->|"注册于"| REG["StrategyRegistry"]
    OBS -->|"通知"| AGENT2["其他 Agent"]
    COMP["Composite<br/>统一层级接口"] -->|"数据来源"| AGENT2
    AGENT2 -->|"实现自"| TM
```

**协同说明**：Template Method 是骨架，其他四种模式各司其职——Strategy 提供算法灵活性，Observer 解耦模块通信，Composite 统一数据结构，Chain of Responsibility 嵌入安全审查。五者形成「骨架+插件+通信+数据+安全」的完整架构约束体系。

---

## 5. AI Adapter 模块设计

### 5.1 分层 Prompt 架构

```mermaid
flowchart TD
    subgraph SYSTEM["System Prompt (系统级)"]
        S1["角色定义: 工业生产优化专家"]
        S2["领域知识: OEE / TOC / 精益生产"]
        S3["约束规则: 安全红线 / 合规要求"]
        S4["输出格式: 必须返回结构化 JSON"]
    end
    subgraph DOMAIN["Domain Prompt (领域级)"]
        D1["当前场景: 瓶颈分析 / 排程优化 / 异常诊断"]
        D2["产线上下文: 类型/工位/节拍/约束"]
        D3["历史基准: 过去30天指标基线"]
    end
    subgraph TASK["Task Prompt (任务级)"]
        T1["具体数据: 当前时刻的指标快照"]
        T2["明确问题: 要回答什么问题"]
        T3["输出约束: 必须使用的 Schema"]
        T4["Few-Shot 示例: 动态匹配的相似案例"]
    end
    SYSTEM --> DOMAIN --> TASK
```

### 5.2 AIAdapter 接口

```mermaid
classDiagram
    class AIAdapter {
        <<abstract>>
        +name: str
        +model: str
        +analyze_metrics(metrics, context) AnalysisReport*
        +detect_anomaly(station_metrics, baseline) AnomalyReport*
        +recommend_optimization(bottleneck, context) OptimizationReport*
        +optimize_schedule(orders, lines, constraints) ScheduleReport*
        +chat(messages, output_schema?) StructuredOutput*
    }
    class TongyiAdapter {
        +name = "tongyi"
        +model = "qwen-max"
        调用阿里通义千问 API
    }
    class WenxinAdapter {
        +name = "wenxin"
        +model = "ernie-bot"
        调用百度文心 API
    }
    class MockAdapter {
        +name = "mock"
        返回预设数据, 支持 scenario 切换
    }
    AIAdapter <|-- TongyiAdapter
    AIAdapter <|-- WenxinAdapter
    AIAdapter <|-- MockAdapter
```

**5 个核心方法**: `analyze_metrics` (通用指标分析) / `detect_anomaly` (异常检测, MonitorAgent 调用) / `recommend_optimization` (优化建议, OptimAgent 调用) / `optimize_schedule` (排程优化, ScheduleAgent 调用) / `chat` (通用扩展)

#### 实现类

| 实现 | 说明 | 适用场景 | MVP |
|------|------|---------|-----|
| `TongyiAdapter` | 阿里通义千问 API (qwen-max) | 高质量推理 | ✅ 演示切换 |
| `WenxinAdapter` | 百度文心 API (ernie-bot) | 备选对比 | ✅ 演示切换 |
| `MockAdapter` | 返回预设数据 | 开发测试 / Demo | ✅ MVP 默认 |
| `LocalLLMAdapter` | Ollama / vLLM 本地部署 | 离线/低延迟 | ⬜ 扩展方向 |

---

### 5.3 Prompt 模板结构 (以 MonitorAgent 为例)

**分层 Prompt 架构** (三层 + Few-Shot):

| 层 | 内容 | 关键变量 |
|----|------|---------|
| **System** | 角色定义(工业生产监控专家)、核心能力、约束规则(不过度告警/不停机/必须输出JSON)、输出 Schema | (静态) |
| **Domain** | 产线上下文、24h 历史基线(OEE 均值/标准差、吞吐量均值、不良率 P95)、告警阈值配置 | `{line.name}`, `{baseline.oee.*}`, `{thresholds.*}` |
| **Task** | 实时指标快照(循环遍历 stations)、明确分析任务、输出约束 | `{timestamp}`, `{#each stations}...{/each}` |

**异常类型枚举**: `equipment_degradation` / `quality_drift` / `pace_imbalance` / `material_shortage` / `capacity_overload` / `abnormal_wip`

**输出 Schema**: `{ overallStatus: "normal"|"warning"|"critical", anomalies: [{ stationId, type, severity, rootCause, confidence, evidence, suggestedAction }], summary: string }`

**安全约束**: 置信度 < 60% → `uncertain` / 不停机(除非安全) / 指标持续偏离超评估窗口才告警

---

### 5.4 Few-Shot 策略

```mermaid
flowchart TD
    CTX[AgentContext + task_type] --> LOAD[TemplateLoader.load(task_type)]
    LOAD --> QUERY[FewShotStore.query(task_type)]
    QUERY --> FILTER1["filter: line_type == context.line_type"]
    FILTER1 --> FILTER2["filter: similarity_score > 0.7"]
    FILTER2 --> SORT["sort by similarity_score desc"]
    SORT --> TOP2["take top 2 (控制 token 消耗)"]
    TOP2 --> BUILD["组装 messages:<br/>for each example: user/assistant pair<br/>最终: domain_prompt + task_prompt"]
    BUILD --> PROMPT[Prompt: system + messages + output_schema]
```

**Prompt 构建流程**: 加载模板 → 按产线类型+指标模式相似度筛选 Few-Shot 示例(上限2个) → 填充 system/domain/task 三层模板 → 组装 messages 序列 → 附加 output_schema 用于 structured output

---

### 5.5 输出解析与容错

```mermaid
flowchart TD
    RAW[LLM 原始文本] --> PREPROCESS["_preprocess_json()<br/>修复: trailing commas / unquoted keys<br/>/ single-quoted strings"]
    PREPROCESS --> S1["策略1: json.loads() 直接解析"]
    S1 -->|成功| VALIDATE["Pydantic model_validate()"]
    S1 -->|失败| S2["策略2: 从 Markdown ```json 代码块提取"]
    S2 -->|成功| VALIDATE
    S2 -->|失败| S3["策略3: 非贪婪正则提取 JSON 对象"]
    S3 -->|成功| VALIDATE
    S3 -->|失败| RETRY{"retry_fn?<br/>attempt < max_retries?"}
    RETRY -->|是| FEEDBACK["反馈错误给 LLM<br/>'Fix JSON format issues...'"]
    FEEDBACK --> PREPROCESS
    RETRY -->|否| FAIL[ParseResult.success=false]
    VALIDATE -->|通过| SUCCESS[ParseResult.success=true]
    VALIDATE -->|校验失败| RETRY
```

**容错机制**: 三层解析策略级联回退 → 最多 1 次 LLM 重试(含错误反馈) → Pydantic 校验确保类型安全

---

### 5.6 Prompt 模板引擎

```mermaid
flowchart TD
    RENDER["render(template, context)"] --> LOOPS["① _render_loops<br/>{#each items}...{/each}"]
    LOOPS --> COND["② _render_conditionals<br/>{#if condition}...{/if}"]
    COND --> EXPR["③ _render_expressions<br/>{buffer_capacity * 0.8}"]
    EXPR --> VARS["④ _render_variables<br/>{variable.path}"]
    VARS --> RESULT[渲染后字符串]
```

**支持的语法**:

| 语法 | 示例 | 说明 |
|------|------|------|
| 变量 | `{line.name}`, `{baseline.oee.avg}` | `.` 分隔路径取值，保持原始类型 |
| 循环 | `{#each stations}...{/each}` | 遍历列表，支持嵌套变量替换 |
| 条件 | `{#if condition}...{/if}` | 安全表达式求值 |
| 表达式 | `{buffer_capacity * 0.8}` | AST 白名单: 仅 `+-*/%` + 比较 |

**安全设计**: (1) 表达式求值使用 AST 白名单 (`_SAFE_OPS`)，禁止函数调用/属性访问 (2) 路径解析拒绝 `_` 前缀的私有属性 (3) 保持变量原始类型(int/float/bool)，而非全部 str 化

---

## 6. 配置驱动设计

### 6.1 MVP: 扁平 YAML 配置

> **决策**: MVP 使用单个扁平 YAML 文件，`yaml.safe_load()` 直接加载为 Python dict。不做模板引用（`ref`）、不做实例覆写（`overrides`）、不做热加载（`ConfigWatcher`）、不做 Pydantic 校验。Post-MVP 引入分层配置架构。

**`config/demo_config.yaml`** (MVP 完整配置，~40 行):

```yaml
# —— 产线拓扑 ——
factory:
  name: "SMT示范产线"
  stations:
    - id: "ST-01"
      name: "锡膏印刷"
      standard_cycle_time: 25    # 秒
      buffer_capacity: 10
    - id: "ST-02"
      name: "高速贴片"
      standard_cycle_time: 30
      buffer_capacity: 5
    - id: "ST-03"
      name: "回流焊"
      standard_cycle_time: 28
      buffer_capacity: 8

# —— 监控配置 ——
monitor:
  cron: "*/30 * * * * *"         # 每 30 秒
  thresholds:
    oee_warn: 0.85
    oee_critical: 0.70
    defect_rate_warn: 0.02
    defect_rate_critical: 0.05
    wip_ratio_warn: 0.8          # 在制品 / 缓冲区容量

# —— 模拟器配置 ——
simulator:
  profile: "bottleneck-scenario"  # normal-operation | bottleneck-scenario
  seed: 42
  tick_interval: 30               # 数据生成间隔（秒）

# —— AI 适配器 ——
ai:
  adapter: "mock"                 # mock | tongyi | wenxin
```

**加载方式**（一行代码）:

```python
import yaml
config = yaml.safe_load(open("config/demo_config.yaml"))
```

**设计要点**:
- **即改即生效**: 修改 YAML → 重启应用 → 新配置生效（MVP 不追求热加载）
- **零依赖**: 仅需标准库 `pyyaml`，无 Pydantic、无 watchfiles
- **演示友好**: 切换场景只需改 `simulator.profile` 字段，无需读 Python 代码

### 6.2 Post-MVP: 分层配置架构

<details>
<summary>展开查看 Post-MVP 配置架构</summary>

- **分层目录**: `config/factory.yaml` + `lines/*.yaml` + `strategies/*.yaml` + `agents/*.yaml`
- **模板引用**: `ref: "lines/smt-line.yaml"` + `overrides` 实例级覆写
- **ConfigWatcher**: watchfiles 监听 YAML 变更 → 自动 `StrategyRegistry.switchStrategy()`
- **Pydantic 校验**: `BaseModel.model_validate()` 启动时校验配置完整性
- **DSL 表达式**: 支持 `bufferCapacity * 0.8` 等动态阈值计算（AST 白名单安全求值）

</details>

---

## 7. 事件总线设计 (Observer 模式)

### 7.1 架构选择

| 方案 | 优点 | 缺点 | 适用场景 |
|------|------|------|---------|
| **内存 EventBus** | 零依赖，~30 行代码，即写即用 | 重启丢失历史事件 | ★ MVP 课程设计 |
| In-Process Bus + SQLite | 持久化、可重放 | 实现成本高（~250 行） | Post-MVP 扩展 |
| Redis Pub/Sub | 高性能，跨进程 | 需额外部署 | 中等规模生产 |
| Kafka/RabbitMQ | 企业级可靠性 | 过重 | 大规模生产 |

**MVP 选择**: 内存 EventBus（Python dict + asyncio），~30 行代码体现 Observer 模式核心——发布-订阅解耦。

### 7.2 事件类型层级

```mermaid
classDiagram
    class DomainEvent {
        +event_id: str "UUID"
        +event_type: str
        +occurred_at: datetime
        +source: EventSource
        +payload: dict
        +severity: "info"|"warn"|"critical"
        +trace_id: str
        +causation_id: str?
    }
    class EventSource {
        +agent_id: str?
        +node_id: str?
        +trigger: "cron"|"event"|"manual"?
    }
    DomainEvent --> EventSource

    class MonitoringEvent {
        MetricsCollected: nodeId+metrics+timestamp
        AnomalyDetected: type+severity+stationId+description
    }
    class SystemEvent {
        StrategySwitched: domain+from+to
        AgentExecutionFailed: agentId+error
    }
    DomainEvent <|-- MonitoringEvent
    DomainEvent <|-- SystemEvent
```

> Post-MVP 扩展更多事件类型: BottleneckEvent、OptimizationEvent、SchedulingEvent 等。

### 7.3 MVP 核心实现

```python
import asyncio
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from collections.abc import Callable, Awaitable

# —— 事件基类 ——
@dataclass(kw_only=True)
class DomainEvent:
    event_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    event_type: str
    occurred_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    source: str = ""          # agent_id
    payload: dict = field(default_factory=dict)
    severity: str = "info"

# —— 内存 EventBus（~30 行）——
EventHandler = Callable[["DomainEvent"], Awaitable[None]]

class EventBus:
    """Observer 模式核心 —— 发布-订阅解耦。MVP 使用内存 dict 存储订阅关系。"""

    def __init__(self):
        self._subscribers: dict[str, list[EventHandler]] = {}

    def subscribe(self, event_type: str, handler: EventHandler) -> Callable[[], None]:
        """订阅事件，返回 unsubscribe 回调。"""
        self._subscribers.setdefault(event_type, []).append(handler)
        def unsubscribe() -> None:
            self._subscribers.get(event_type, []).remove(handler)
        return unsubscribe

    async def publish(self, event: "DomainEvent") -> None:
        """异步分发事件。匹配 event_type + '*' 通配符订阅者。"""
        matching = (
            self._subscribers.get(event.event_type, [])
            + self._subscribers.get("*", [])
        )
        # asyncio.create_task 异步分发，不阻塞发布者
        for handler in matching:
            asyncio.create_task(self._deliver(handler, event))

    async def _deliver(self, handler: EventHandler, event: "DomainEvent") -> None:
        try:
            await handler(event)
        except Exception as e:
            # MVP: 简单日志记录，Post-MVP 引入重试+死信队列
            import logging
            logging.getLogger(__name__).error(f"Event delivery failed: {e}")
```

**设计要点**:
- `subscribe()` 返回 `unsubscribe` 回调 —— 订阅者可随时取消，不泄漏内存
- `publish()` 异步分发 —— `asyncio.create_task` 确保发布者不被慢订阅者阻塞
- 支持 `"*"` 通配符 —— 审计日志等全局监听场景
- 事件类型用字符串匹配 —— 新增事件类型无需修改 EventBus 代码

<details>
<summary>Post-MVP 扩展: SQLite 持久化 + 死信队列 + 事件重放</summary>

- **EventStore (SQLite)**: `events` 表 + `event_deliveries` 表，先持久化再分发
- **死信队列**: 投递失败 ≥3 次的事件入 `DeadLetterEntry`，支持手动重试
- **事件重放**: `replay(filter)` 查询历史事件重新发布，用于调试和新 Agent 验证
- **高级特性**: `throttle_ms` 节流、`debounce_ms` 防抖、`priority` 优先级排序

详见 ER 图: `events ||--o{ event_deliveries : event_id`

</details>

---

### 7.4 MVP 订阅配置

| 订阅者 | 监听事件 | 说明 |
|--------|---------|------|
| dashboard-refresher | MetricsCollected, AnomalyDetected | 前端 Dashboard 实时刷新 |
| alert-manager | AnomalyDetected | WebSocket 推送告警 |
| metrics-recorder | `*` (全事件) | 内存日志记录（Post-MVP: 持久化） |

### 7.5 同步 vs 异步分发策略

| 事件类型 | 分发方式 | 理由 |
|---------|---------|------|
| `AnomalyDetected` | 异步 | 短时间内可能大量触发 |
| `MetricsCollected` | 异步 + 批量 | 高频数据，30s × N 个工位 |
| `ConfigChanged` (Post-MVP) | 同步 | 配置必须先于其他处理器加载 |

---

## 8. ProductionSimulator 模拟器

### 8.1 模块定位

独立的产线数据生成器，在无真实 MES/SCADA 系统接入时提供逼真的产线运行数据。

### 8.2 接口定义

```mermaid
classDiagram
    class ProductionSimulator {
        <<abstract>>
        +load_profile(profile: SimulationProfile)
        +start()
        +pause()
        +resume()
        +stop()
        +reset()
        +inject_event(event: SimulatedEvent)
        +set_speed(speed_factor: float)
        +get_elapsed_time() float
        +get_current_state() SimulatorState
        +on_metrics(callback) 注册指标回调
        +on_event(callback) 注册事件回调
    }
```

**接口分组**:
- **生命周期** (5): `load_profile` → `start` / `pause` / `resume` / `stop` / `reset`
- **运行时控制** (4): `inject_event` (故障注入) / `set_speed` (加速模拟) / `get_elapsed_time` / `get_current_state`
- **数据输出** (2): `on_metrics(callback)` / `on_event(callback)` —— 观察者模式注册回调，模拟器不主动推送

---

### 8.3 模拟配置

6 种预定义仿真场景，通过 `config/simulator/simulation-profiles.yaml` 配置:

| 场景 (Profile) | 触发模式 | 关键行为 | MVP |
|---------------|---------|---------|-----|
| `normal-operation` | steady (所有工位) | OEE mean=0.92 std=0.03, throughput mean=120, 正态分布波动 | ✅ |
| `bottleneck-scenario` | drift (ST-02, startAt 1h) | OEE 逐步从 0.92 降至 0.65, 循环时间偏差漂移至 50% | ✅ |
| `machine-failure` | event (ST-03, at 1h30m) | 设备停机 25min → gradual 恢复 5min | Post-MVP |
| `rush-order` | trigger (at 2h) | 插入 urgent 订单 PROD-B qty=500 deadline=+4h | Post-MVP |
| `quality-drift` | drift (ST-01, startAt 30m) | 不良率逐步从 1% 升至 6% | Post-MVP |
| `shift-change` | trigger (at 4h) | 班次交接, 全线 OEE 暂时下降 5%, 15min 线性恢复 | Post-MVP |

**种子可复现**: `seed: 42` 保证相同 profile 产生相同数据序列，便于调试和演示。

---

### 8.4 数据生成算法

```mermaid
flowchart TD
    GEN[generate_metrics<br/>station, pattern] --> MATCH{match pattern.type}
    MATCH -->|steady| STEADY["_generate_steady()<br/>Box-Muller 正态分布<br/>→ OEE/throughput/defectRate"]
    MATCH -->|drift| DRIFT["_generate_drift()<br/>base(steady) + 线性漂移<br/>OEE -= rate × elapsed"]
    MATCH -->|event| EVENT["_apply_event()<br/>故障窗口内:<br/>OEE=0, throughput=0<br/>窗口外: 恢复 steady"]
    MATCH -->|seasonal| SEASON["_generate_seasonal()<br/>正弦波调制<br/>sin(2π×t/period)×amplitude"]
    STEADY --> SNAP[MetricsSnapshot]
    DRIFT --> SNAP
    EVENT --> SNAP
    SEASON --> SNAP
    SNAP --> CALLBACK["on_metrics 回调<br/>→ DataSource<br/>→ MonitorAgent.perceive()"]
```

**数学方法**:
- **正态分布**: Box-Muller 变换 (`sqrt(-2ln(U1)) × cos(2πU2)`)
- **漂移**: `value = base ± drift_rate × elapsed / period`，封顶 `max/min`
- **季节性**: `value = base + sin(2π × elapsed / period) × amplitude`
- **事件**: 故障窗口内强制归零，恢复期按 `recoveryProfile` 渐变

---

## 9. 分阶段实施计划 (v2.1 — MVP 优先)

> **策略**: 先交付最小可用闭环（MVP Phase 1-3），验证可行后再扩展。

### MVP 阶段总览

| 阶段 | 目标 | 核心产出 | 预估时间 |
|------|------|---------|---------|
| **Phase 1** | 基础架构骨架 | 领域实体、BaseAgent、EventBus、Composite 树、ConfigEngine、SQLite | **1.5 周** |
| **Phase 2** | 监控 Agent + 模拟器 | MonitorAgent、MockAdapter、1 种策略、ProductionSimulator | **1.5 周** |
| **Phase 3** | Dashboard + 集成 | 单页 Dashboard、WebSocket、端到端闭环演示 | **1 周** |
| **MVP 合计** | | | **~4 周** |

### Post-MVP 扩展阶段

| 阶段 | 目标 | 核心产出 | 预估时间 |
|------|------|---------|---------|
| **Phase 4** | AI 适配 + 真实 LLM | TongyiAdapter（通义千问）、Prompt 模板引擎、Few-Shot | **1.5 周** |
| **Phase 5** | 优化 + 调度 Agent | OptimAgent、ScheduleAgent、全策略族、StrategyRegistry | **2 周** |
| **Phase 6** | 审批 + 高级 UI | 审批门、甘特图、多层下钻、完整 Dashboard | **1.5 周** |
| **Post-MVP 合计** | | | **~5 周** |

---

### Phase 1 详细任务清单 (MVP — 基础架构)

> 目标: 搭好骨架，所有核心抽象就位，单元测试通过

- [ ] 初始化 `backend/` 项目 (Poetry/pyproject.toml: FastAPI, SQLAlchemy 2.0, Pydantic v2, pytest, aiosqlite)
- [ ] 初始化 `frontend/` 项目 (Vite + React 19 + TypeScript + Tailwind + Ant Design 5 + Zustand)
- [ ] 实现领域实体 (Order, Task, MetricsSnapshot — 仅 MVP 需要的)
- [ ] 实现 `ProductionNode` → `CompositeNode` + `WorkStationNode` (ABC + Composite 模式)
- [ ] 实现 `BaseAgent` 抽象类 (Template Method + RetryPolicy + 动态超时)
- [ ] 实现 `EventBus` 核心 (asyncio publish/subscribe + SQLite EventStore)
- [ ] 实现 SQLAlchemy 2.0 MVP 模型 (**4 张表**: `production_nodes`, `metrics_snapshots`, `events`, `event_deliveries`)
- [ ] 实现 `ConfigEngine` (pyyaml + Pydantic v2: 加载 `factory.yaml` + `monitor-agent.yaml`)
- [ ] 搭建 FastAPI 骨架 (CORS, WebSocket endpoint, structlog, lifespan)
- [ ] 搭建 React 前端骨架 (AppLayout + 路由)
- [ ] 编写领域层单元测试 (pytest + pytest-asyncio: `test_composite_node`, `test_event_bus`, `test_base_agent`)

### Phase 2 详细任务清单 (MVP — 监控 Agent)

> 目标: 跑通 MonitorAgent 完整生命周期，模拟器产出数据，MockAdapter 返回预设结果

- [ ] 实现 `DataSource` 接口 + `ProductionSimulator` (2 种 MVP 场景: normal-operation, bottleneck-scenario)
- [ ] 实现 `MonitorAgent` (perceive → analyze → decide → act)
- [ ] 实现 `ThroughputDetector` (唯一瓶颈检测策略)
- [ ] 实现 `MockAdapter` (返回预设 AnalysisReport，支持 scenario 切换)
- [ ] 实现 `ApprovalGate` (MVP: 自动审批，风险 < medium 一律通过)
- [ ] 配置 `config/agents/monitor-agent.yaml` + `config/simulator/simulation-profiles.yaml`
- [ ] 编写 MonitorAgent 集成测试 (`test_monitor_agent_flow.py`)

### Phase 3 详细任务清单 (MVP — 前后端集成)

> 目标: Dashboard 展示实时数据，端到端演示可用

- [ ] 实现 FastAPI REST 端点 (`GET /api/v1/metrics/:id`, `GET /api/v1/events`)
- [ ] 实现 WebSocket Handler (`/ws` → EventBus 事件桥接)
- [ ] 生成前端类型 (`openapi-typescript` 从 FastAPI openapi.json)
- [ ] 实现 Dashboard 页面 (FactoryOverview: 拓扑面板 + 实时指标 + AlertFeed)
- [ ] 实现 Zustand stores (metrics-store, alert-store)
- [ ] 实现 `useWebSocket` hook (连接 + 事件分发 + 自动重连)
- [ ] 端到端集成测试 (`test_e2e_monitor.py`: 模拟器 → Agent → EventBus → WebSocket → 前端)
- [ ] Demo 准备 (2 分钟演示脚本: 正常 → 注入瓶颈 → Dashboard 告警)

---

### Post-MVP 详细任务清单 (Phase 4-6)

<details>
<summary>Phase 4: AI 适配 + 真实 LLM (1.5 周)</summary>

- [ ] 实现 TongyiAdapter（通义千问） (DashScope SDK)
- [ ] 实现 PromptBuilder (分层 Prompt + Few-Shot)
- [ ] 实现 TemplateEngine (含 v2.1 类型安全修复)
- [ ] 实现 AIResponseParser (含 v2.1 容错修复)
- [ ] 编写 Prompt 模板 (anomaly-detection.yaml)
- [ ] AI 调用集成测试 + API 限流处理
</details>

<details>
<summary>Phase 5: 优化 + 调度 Agent (2 周)</summary>

- [ ] 实现 OptimAgent + ScheduleAgent
- [ ] 实现完整策略族 (15 个策略)
- [ ] 实现 StrategyRegistry (热切换)
- [ ] 实现 ConfigWatcher (watchfiles)
- [ ] 扩展 SQLAlchemy 模型 (orders, tasks, schedules, approval_tickets)
- [ ] Post-MVP ORM 性能优化 (foreign key indexes, N+1 防护验证)
</details>

<details>
<summary>Phase 6: 审批 + 高级 UI (1.5 周)</summary>

- [ ] 实现完整 ApprovalGate (责任链 + 人工审批)
- [ ] 实现甘特图组件 (ScheduleGantt)
- [ ] 实现多层 Dashboard 下钻 (WorkshopDetail, LineDetail)
- [ ] 实现审批中心 (ApprovalCenter)
- [ ] 前端 E2E 测试 (Playwright)
- [ ] 完善文档 + ADR
</details>

---

### MVP 风险与缓解

| 风险 | 概率 | 缓解措施 |
|------|------|---------|
| SQLite 异步写锁冲突 | 中 | MVP 下 MonitorAgent 单 Agent，并发低；Phase 5 升级为 WAL 模式 + 重试 |
| MockAdapter 数据不够逼真 | 低 | MockAdapter 基于真实产线基线数据模板，非完全随机 |
| Dashboard 类型生成失败 | 低 | 同时维护手动 `.d.ts` 文件作为 fallback |
| 4 周不够 | 中 | 砍 Dashboard 精细化样式，先功能后美观 |

---

## 10. 迭代重构记录

> 课程设计要求「留存完整迭代与重构痕迹」。本章记录架构设计从 v1.0 到 v3.0（课程设计版）的关键决策变更与重构过程。

### v1.0 → v2.0: 技术栈切换与架构规范化

**变更背景**: 初始方案为 Node.js/TypeScript 全栈，经技术评估后切换为 Python 后端 + TypeScript 前端。

| 变更项 | v1.0 | v2.0 | 理由 |
|--------|------|------|------|
| 后端语言 | TypeScript/Node.js | Python 3.12+ | AI/LLM SDK 生态（ADR-007） |
| Web 框架 | Express | FastAPI | 异步原生 + Pydantic 集成（ADR-008） |
| ORM | Prisma | SQLAlchemy 2.0 | N+1 防护 + 异步 Session（ADR-009） |
| 前端状态 | Redux | Zustand | 极简 API，减少样板代码（ADR-010） |

**重构影响**: 领域实体、设计模式类图、API 路由全部重写，约 3000 行代码重构。

### v2.0 → v2.1: MVP 聚焦与实现修复

**变更背景**: v2.0 6 周全量计划低估了工作量。改为 MVP 优先策略（ADR-012）。

| 变更项 | v2.0 | v2.1 | 理由 |
|--------|------|------|------|
| 范围 | 全量 3 个 Agent | MVP 仅 MonitorAgent | 纵向切片，先跑通闭环 |
| 策略数 | 15 个策略族 | MVP 1 个 (ThroughputDetector) | 验证架构可行性后再扩展 |
| AI 后端 | 直接接入国外 LLM API | 默认 MockAdapter | AI 调用完全可控 |
| Dashboard | 多级下钻 + 甘特图 | 单页工厂总览 | 先功能后美观 |

**实现修复**:
- `RetryPolicy` 修复: v2.0 声明但未在 `BaseAgent.execute()` 中使用 → v2.1 将重试逻辑嵌入 `analyze()` 和 `decide()` 阶段
- 动态超时修复: v2.0 固定均分 `_timeout/4` → v2.1 按剩余时间动态分配
- `CancelledError` 保护: v2.1 新增任务取消时的审计记录保留
- JSON 解析修复: v2.1 新增 `_preprocess_json()` 处理 LLM 输出的 trailing commas 等常见错误
- 模板引擎修复: v2.0 变量解析全部 `str()` 化 → v2.1 保留原始类型(int/float/bool)

### v2.1 → v3.0: 课程设计适配

**变更背景**: 为满足课程设计考核要求，进行以下适配调整。

| 变更项 | v2.1 | v3.0 | 理由 |
|--------|------|------|------|
| AI 平台 | 国外 LLM | 通义千问/文心/Coze | 课程要求国产 AI 平台 |
| 文档定位 | 生产级架构设计 | 课程设计报告核心章节 | 增加选型论证、迭代记录 |
| 范围标注 | MVP/Post-MVP 混合 | MVP 突出 + Post-MVP 折叠 | 明确可演示范围 |
| 新增章节 | — | §4.6 设计模式选型论证 | 课程核心考核点 |
| 新增章节 | — | §10 迭代重构记录 | 满足过程性考核要求 |
| 新增章节 | — | §14 Post-MVP 扩展展望 | 架构前瞻性展示 |

---

## 11. 架构决策记录 (ADR)

### ADR-001: Agent 执行节奏 — 混合模式

- **状态**: 已确认
- **决策**: 常规指标定时采集 (cron) + 异常事件即时响应 (event-driven)
- **理由**:
  - 纯定时采集浪费资源 (无异常时不需要高频扫描)
  - 纯事件驱动可能漏掉渐变性问题 (无明确事件触发)
  - 混合模式兼顾效率与及时性
- **实现**: Agent 配置中 `schedule.mode = "cron+event"`

### ADR-002: 人工确认环节 — ApprovalGate 中间层

- **状态**: 已确认
- **决策**: 嵌入 BaseAgent 模板方法的审批门，低风险自动通过，高风险人工确认
- **理由**:
  - 生产环境中 AI 决策不能完全自动化
  - 审批逻辑集中管理，避免每个 Agent 重复实现
  - 责任链模式支持灵活的审批规则编排
- **实现**: `ApprovalGate.review()` 在 `BaseAgent.execute()` 的 `decide()` 和 `act()` 之间执行

### ADR-003: 策略热切换 — StrategyRegistry + YAML 配置

- **状态**: 已确认 (v3.0 修订)
- **决策**: MVP 通过修改 YAML → 重启切换策略；Post-MVP ConfigWatcher 实现热加载
- **理由**:
  - 策略模式的核心是「算法可插拔」，MVP 重启切换已充分体现
  - MVP 演示只需展示 1 种瓶颈检测策略，切换场景非核心功能
- **实现**: `StrategyRegistry.switchStrategy()` 在启动时根据 YAML 加载对应策略；Post-MVP 增加 ConfigWatcher 文件系统监听

### ADR-004: 模拟数据 — ProductionSimulator 独立模块

- **状态**: 已确认
- **决策**: 独立的可配置产线数据模拟器
- **理由**:
  - 课程设计无真实 MES/SCADA 接入
  - 可复现的随机种子便于调试和演示
  - 多场景模拟 (正常运行、瓶颈、故障、插单) 覆盖完整功能验证
- **实现**: 独立 `ProductionSimulator` 类，通过 `DataSource` 接口与系统对接

### ADR-005: 事件总线 — MVP 内存版

- **状态**: 已确认 (v3.0 修订)
- **决策**: MVP 使用内存 EventBus（Python dict + asyncio，~30 行），Post-MVP 引入 SQLite 持久化
- **理由**:
  - Observer 模式的核心是「发布-订阅解耦」，内存版完全能体现，且代码量极小
  - MVP 只需展示事件被发布、被订阅，不需要持久化和重放
  - 节省约 2 天开发时间（内存版 ~30 行 vs SQLite 版 ~250 行）
- **实现**: `EventBus` 类，`subscribe()` 返回 `unsubscribe` 回调，`publish()` 异步分发

### ADR-006: AI 模块 — Adapter 模式

- **状态**: 已确认
- **决策**: AI 能力通过 Adapter 抽象，支持多种后端切换
- **理由**:
  - 无自研算法，依赖外部 LLM
  - 适配器模式方便对比不同模型效果
  - MockAdapter 支持无 API 环境下的开发和演示
- **实现**: `AIAdapter` 接口 → `TongyiAdapter（通义千问）` / `WenxinAdapter（文心）` / `MockAdapter`

### ADR-007: 后端语言 — Python 3.12+

- **状态**: 已确认
- **决策**: 使用 Python 3.12+ 作为后端语言，FastAPI 作为 Web 框架
- **备选方案评估**:
  - **TypeScript / Node.js**: 全栈统一语言，但 AI/LLM SDK 生态不如 Python（国产 AI 平台 Python SDK 生态完善），asyncio 事件循环更适合 CPU 密集型编排任务，且 Node.js Event Loop 的单线程模型在处理长时间运行的 AI 调用链时需要额外注意
  - **Java / Spring Boot**: 类型系统强但 AI SDK 生态薄弱、样板代码多、课程周期不足以消化框架复杂度
- **选择理由**:
  - AI/LLM 生态全球最完善 — 国产 AI 平台 SDK 生态完善
  - FastAPI 异步原生支持，Pydantic 集成优良，自动生成 OpenAPI 文档
  - `async/await` 语法优雅处理 AI 调用链（perceive→analyze→decide→act 每一步都是异步 LLM 调用）
  - Python 3.12 的 `match/case` 模式匹配、`TypeVar` 改进、`PEP 695` 类型参数语法简化泛型代码
  - SQLAlchemy 2.0 异步 Session + selectinload 天然防 N+1
  - 设计模式（Template Method、Strategy、Observer、Composite）的 Python 实现与文档伪代码几乎 1:1 映射
- **前端独立**: React + TypeScript 前端通过 OpenAPI 类型生成保持端到端类型安全（详见 ADR-011）

### ADR-008: Web 框架 — FastAPI

- **状态**: 已确认
- **决策**: 使用 FastAPI 作为 HTTP 框架，starlette 提供 WebSocket 支持
- **备选方案评估**:
  - **Fastify (Node.js)**: 性能优秀，但已被 ADR-007 排除
  - **Django + DRF**: 功能全面但同步模型与 async/await AI 调用链不匹配，ORM 迁移成本高
  - **Flask**: 极简但缺少原生异步支持，需要额外插件生态
- **选择理由**:
  - 异步原生 — 所有路由处理函数可以是 `async def`，不阻塞事件循环
  - Pydantic v2 深度集成 — 请求体/响应体/查询参数自动校验与序列化
  - 自动生成 OpenAPI (Swagger) 文档 — 前端可直接消费 openapi.json 生成 TypeScript 类型
  - 依赖注入系统 (Depends) — Repository、EventBus、ConfigEngine 等基础设施组件优雅注入
  - WebSocket 原生支持 — 通过 starlette 的 WebSocket 端点实现实时推送
  - 生命周期管理 — `lifespan` 上下文管理器处理启动/关闭逻辑（APScheduler、SQLAlchemy engine）

### ADR-009: 数据存储 — MVP 内存版

- **状态**: 已确认 (v3.0 修订)
- **决策**: MVP 使用 `InMemoryStore`（dict 封装，~20 行），Post-MVP 切换 SQLAlchemy 2.0 + SQLite
- **理由**:
  - MVP 数据量极小（几个工位 × 30s 采集），dict + list 完全够用
  - ORM 代码量可能占 Phase 1 的 40%，但对演示无可见贡献
  - `InMemoryStore` 对外暴露 Repository 风格接口，Post-MVP 切换时接口不变
- **备选方案**:
  - **SQLAlchemy 2.0 + SQLite**: 功能完整但 MVP 实现成本过高 → 推迟至 Post-MVP
  - **JSON 文件存储**: 序列化/反序列化开销、并发写入问题 → 不如 dict 简单
- **实现**: `InMemoryStore[ModelT]` 泛型类，提供 `save/get_by_id/get_all/append_history/get_history`

### ADR-010: 前端技术栈 — React 19 + TypeScript + Vite + Ant Design 5

- **状态**: 已确认
- **决策**: React 19 + TypeScript + Vite + Ant Design 5 + Zustand + ECharts
- **备选方案评估**:
  - **Vue 3**: 上手简单但 TypeScript 支持不如 React（JSX 类型推导更好），工业组件库选择较少
  - **Next.js**: SSR 对 Dashboard 类应用无额外收益，增加复杂度和部署限制
  - **Redux / MobX**: 样板代码多，对课程设计过度
- **选择理由**:
  - React 19 Hooks 思维与 Agent 生命周期（perceive→analyze→decide→act）自然契合
  - Ant Design 5 的 Table / Timeline / Statistic / Progress 组件专为工业后台设计
  - Zustand 极简状态管理（一个 store < 20 行），支持 subscribe 监听 + selector 精确渲染
  - ECharts 甘特图/仪表盘/折线图开箱即用，中文文档完善
  - Vite 毫秒级 HMR，开发体验极致
  - 后端 Pydantic 模型通过 openapi-typescript 自动生成前端 TypeScript 类型（详见 ADR-011）

### ADR-011: 类型桥接 — Pydantic → openapi-typescript → TypeScript

- **状态**: 已确认
- **决策**: 后端 Pydantic v2 模型作为单一事实源 (Single Source of Truth)，通过 FastAPI 自动生成的 OpenAPI schema，使用 openapi-typescript 工具生成前端 TypeScript 类型定义
- **备选方案评估**:
  - **手工维护两份类型定义**: 随项目增长会不同步，维护成本高
  - **pnpm monorepo 共享 types/ 包 (Node.js 全栈)**: 已被 ADR-007 排除，前后端分属不同语言
  - **protobuf / gRPC**: 对课程设计过度，学习曲线陡峭
  - **GraphQL + CodeGen**: 引入额外复杂度，对 Dashboard 类应用无显著优势
- **选择理由**:
  - FastAPI 自动从 Pydantic 模型生成 OpenAPI 3.1 schema（运行时无额外配置）
  - openapi-typescript 从 openapi.json 生成零依赖的 TypeScript 类型文件
  - 单一事实源 — 后端修改模型后运行 `generate-types.sh` 即可同步前端类型
  - CI 可集成自动检测类型漂移（schema diff）
- **实现**: 详见第 12 章前端架构设计

### ADR-012: MVP 优先策略 — 最小可行演示闭环

- **状态**: 已确认 (v2.1)
- **决策**: 采用路线 C — 先交付 MonitorAgent + MockAdapter + 单页 Dashboard + ProductionSimulator 的最小闭环，验证架构可行性后再扩展 OptimAgent、ScheduleAgent 等模块
- **理由**:
  - 原始 6 周计划低估了工作量（Phase 1 实际 ~3 周 vs 估计 1 周）
  - 全量实现风险高 —— LLM 响应不可靠、SQLite 并发限制、AI API 成本
  - 纵向切片优于横向分层 —— 先跑通一条完整链路比先搭完所有基础设施更有价值
  - MockAdapter 让 AI 调用完全可控，消除外部依赖风险
- **实现**: 详见第 1.4 节 MVP 范围矩阵 + 第 9 章 MVP 三阶段计划
- **Post-MVP 扩展原则**:
  - 每个 Post-MVP 阶段独立可测试，不耦合
  - Phase 4 (真实 LLM) 可在 Phase 5/6 之前单独验证
  - 扩展时优先复用 MVP 已验证的抽象（Template Method, EventBus, 策略接口）

---

## 12. 前端架构设计

### 12.1 MVP: 单页 Dashboard + WebSocket + Zustand

> **决策**: MVP 前端使用**单个 React 组件** + **WebSocket 实时推送** + **Zustand 轻量状态管理**。不做路由、不做甘特图、不做审批中心。Post-MVP 扩展为多级下钻 Dashboard。

#### 组件结构

```mermaid
flowchart TD
    APP["App.tsx (单文件, ~80 行)"]
    APP --> TOPO["FactoryTreePanel<br/>产线拓扑 + 指标表格<br/>(Ant Design Table)"]
    APP --> ALERT["AlertFeed<br/>实时告警流<br/>(Ant Design Timeline)"]
    APP --> WS["useWebSocket Hook<br/>~25 行, 浏览器原生 WebSocket"]
    
    WS --> STORE["Zustand Stores<br/>metricsStore + alertStore"]
    STORE --> TOPO
    STORE --> ALERT
```

#### 核心代码

**`App.tsx`** (单文件组件):

```tsx
import { useEffect } from 'react';
import { Table, Timeline, Tag, Card, Typography } from 'antd';
import { useMetricsStore, useAlertStore } from './stores';
import { useWebSocket } from './useWebSocket';

export default function Dashboard() {
  const { metrics, updateMetrics } = useMetricsStore();
  const { alerts, addAlert } = useAlertStore();
  const { subscribe } = useWebSocket('ws://localhost:8000/ws');

  useEffect(() => {
    const unsub1 = subscribe('MetricsCollected', (p) => updateMetrics(p));
    const unsub2 = subscribe('AnomalyDetected', (p) => addAlert(p));
    return () => { unsub1(); unsub2(); };
  }, []);

  return (
    <div style={{ padding: 24 }}>
      <Typography.Title level={3}>🏭 SMT 产线监控面板</Typography.Title>
      <Card title="工位实时指标">
        <Table dataSource={metrics} columns={columns} />
      </Card>
      <Card title="告警流" style={{ marginTop: 16 }}>
        <Timeline items={alerts.map(a => ({
          color: a.severity === 'critical' ? 'red' : a.severity === 'warn' ? 'orange' : 'blue',
          children: <span><Tag>{a.severity}</Tag> [{a.stationId}] {a.summary}</span>
        }))} />
      </Card>
    </div>
  );
}
```

**`useWebSocket.ts`** (~25 行):

```typescript
import { useEffect, useRef } from 'react';

export function useWebSocket(url: string) {
  const handlers = useRef(new Map<string, Set<(p: any) => void>>());

  const subscribe = (type: string, handler: (p: any) => void) => {
    handlers.current.set(type, (handlers.current.get(type) || new Set()).add(handler));
    return () => handlers.current.get(type)?.delete(handler);  // unsubscribe
  };

  useEffect(() => {
    const ws = new WebSocket(url);
    ws.onmessage = (e) => {
      const { type, payload } = JSON.parse(e.data);
      handlers.current.get(type)?.forEach(h => h(payload));
    };
    ws.onclose = () => setTimeout(() => { /* 重连 */ }, 2000);
    return () => ws.close();
  }, [url]);

  return { subscribe };
}
```

**`stores.ts`** (Zustand, ~20 行):

```typescript
import { create } from 'zustand';

export const useMetricsStore = create((set) => ({
  metrics: [],
  updateMetrics: (snapshot) => set((s) => ({
    metrics: [...s.metrics.filter(m => m.nodeId !== snapshot.nodeId), snapshot]
  }))
}));

export const useAlertStore = create((set) => ({
  alerts: [],
  addAlert: (alert) => set((s) => ({ alerts: [alert, ...s.alerts].slice(0, 100) }))
}));
```

**MVP 前端代码总量**: ~120 行 TypeScript（1 个组件 + 1 个 Hook + 2 个 Store）

### 12.2 Post-MVP: 多级下钻 + 甘特图 + 审批中心

<details>
<summary>展开查看 Post-MVP 前端扩展设计</summary>

- **React Router**: Factory(`/`) → Workshop(`:id`) → Line(`:id`) → Station(`:id`) 三级路由
- **ECharts 甘特图**: `ScheduleGantt` 组件，custom series 渲染排程时间线
- **审批中心**: `ApprovalCenter` 组件，Ant Design List + 批准/拒绝按钮
- **类型生成**: FastAPI openapi.json → `openapi-typescript` → 前端 `api-types.ts`

</details>

---

## 13. 数据存储设计

### 13.1 MVP: 内存存储 (InMemoryStore)

> **决策**: MVP 阶段数据量极小（几个工位 × 30s 采集），不使用任何数据库。用 `dict` + `list` 实现内存存储，封装为 `InMemoryStore` 类对外暴露统一接口。Post-MVP 切换到 SQLAlchemy 2.0 时接口不变。

```python
from collections import defaultdict
from typing import TypeVar, Generic

T = TypeVar("T")

class InMemoryStore(Generic[T]):
    """MVP 内存存储 —— 封装 dict 操作，对外暴露 Repository 风格接口。

    Post-MVP 切换 SQLAlchemy 时，只需替换此类的实现，
    Agent 和 API 层代码无需修改（接口兼容）。
    """

    def __init__(self):
        self._data: dict[str, T] = {}
        self._history: dict[str, list] = defaultdict(list)

    def save(self, id: str, item: T) -> T:
        self._data[id] = item
        return item

    def get_by_id(self, id: str) -> T | None:
        return self._data.get(id)

    def get_all(self) -> list[T]:
        return list(self._data.values())

    def append_history(self, id: str, record) -> None:
        """追加时序记录（如指标快照），保留最近 1000 条。"""
        self._history[id].append(record)
        if len(self._history[id]) > 1000:
            self._history[id] = self._history[id][-1000:]

    def get_history(self, id: str, limit: int = 100) -> list:
        return self._history.get(id, [])[-limit:]

    def clear(self) -> None:
        self._data.clear()
        self._history.clear()


# —— 全局单例 ——
metrics_store: InMemoryStore = InMemoryStore()   # 指标快照存储
events_store: list = []                            # 事件时间线（简单列表）
```

**使用示例**:

```python
# MonitorAgent.perceive() 后保存指标
metrics_store.append_history("ST-01", metrics_snapshot)

# API 端点查询最新指标
latest = metrics_store.get_history("ST-01", limit=1)

# EventBus.publish() 后记录事件
events_store.append(event)
```

### 13.2 Post-MVP: SQLAlchemy 2.0 + SQLite

<details>
<summary>展开查看 Post-MVP ORM 设计</summary>

**切换方案**: 将 `InMemoryStore` 替换为 `SQLAlchemyRepository`，Agent 和 API 层代码无需修改（接口兼容）。

**核心设计**:
- **8 张表**: production_nodes, orders, tasks, schedules, metrics_snapshots, events, event_deliveries, approval_tickets
- **N+1 防护**: `relationship(lazy="raise")` 强制显式 `selectinload()` 声明加载策略
- **请求级事务**: FastAPI `Depends(get_db)` 注入 `AsyncSession`

详见 ER 图: 自引用树 production_nodes、orders→tasks、schedules→tasks、events→event_deliveries。

</details>

---

## 14. Post-MVP 扩展展望

> 以下内容为课程设计的架构前瞻性展示，**不在本次课程设计的实现范围内**。各扩展点已通过设计模式预留插槽，后续只需新增实现类 + YAML 注册即可扩展。

### 14.1 OptimAgent — 流程优化 Agent

<details>
<summary>展开查看 OptimAgent 扩展设计</summary>

- **触发条件**: 订阅 `BottleneckDetected` 事件
- **核心流程**: perceive(读取瓶颈+上下游+历史30天) → analyze(AI 生成2-3套方案) → decide(并行评估 cost/impact) → ApprovalGate.review() → act(发布 OptimizationProposed)
- **新增工作量**: 实现 `IOptimizationStrategy` 接口的 5 个策略类 + YAML 注册

</details>

### 14.2 ScheduleAgent — 任务调度 Agent

<details>
<summary>展开查看 ScheduleAgent 扩展设计</summary>

- **触发条件**: 定时(每日08:00) / 事件(OptimizationApproved) / 手动(Dashboard)
- **核心流程**: perceive(读取待排订单+产线约束+激活策略) → analyze(ISchedulingStrategy.schedule()) → decide(evaluate_quality) → act(持久化 Schedule+发布 ScheduleChanged)
- **动态插单**: PriorityScheduling 抢占模式 + 防饥饿(maxWaitTime=24h)
- **新增工作量**: 实现 `ISchedulingStrategy` 接口的 4 个策略类 + orders/tasks/schedules 三张表

</details>

### 14.3 完整策略族（共 14 个策略）

<details>
<summary>展开查看策略扩展清单</summary>

| 领域 | MVP 已有 | Post-MVP 扩展 |
|------|---------|--------------|
| 瓶颈检测 | ThroughputDetector | QueueLengthDetector, UtilizationDetector, CycleTimeDetector, TOCCompositeDetector |
| 排程 | — | FIFOScheduling, PriorityScheduling, DeadlineDrivenScheduling, HybridScheduling |
| 优化 | — | LoadBalancing, BottleneckRelief, BatchOptimization, BufferOptimization, EnergySaving |

</details>

### 14.4 高级 Dashboard 功能

<details>
<summary>展开查看前端扩展清单</summary>

- **多层下钻**: WorkshopDetail → LineDetail → StationDetail 三级路由
- **甘特图**: ECharts custom series 渲染排程时间线
- **审批中心**: 人工审批 UI（批准/拒绝 + 超时升级）
- **WebSocket 扩展事件**: `ScheduleChanged`, `BottleneckDetected`, `OptimizationProposed`

</details>

### 14.5 扩展原则

1. **开闭原则**: 扩展新功能 = 新增实现类 + YAML 配置，不修改现有代码
2. **复用 MVP 抽象**: Template Method 骨架、EventBus、StrategyRegistry、Composite 树均无需修改
3. **独立可测**: 每个 Post-MVP 阶段独立可测试，不与其他阶段耦合
4. **渐进式**: Phase 4（真实 AI）→ Phase 5（优化+调度）→ Phase 6（审批+高级 UI）

---

## 附录 A: 技术栈总览 (已确认)

### A.1 后端技术栈

| 类别 | 方案 | 版本 | 选择理由 |
|------|------|------|---------|
| 语言 | **Python** | 3.12+ | AI/LLM 生态全球最完善，`match/case` 模式匹配、`PEP 695` 泛型语法精简 |
| 异步运行时 | **asyncio** (标准库) | — | 原生协程，`async/await` 优雅处理 AI 调用链 |
| 包管理 | **Poetry** / **uv** | — | 现代依赖管理，pyproject.toml 标准化 |
| Web 框架 | **FastAPI** | 0.115+ | 异步原生、Pydantic v2 深度集成、自动 OpenAPI 文档 |
| WebSocket | **starlette** (FastAPI 内置) | — | 与 FastAPI 同一框架，WebSocket 端点即 FastAPI 路由 |
| 数据库引擎 | **aiosqlite** | — | SQLite 异步驱动，零部署，课程设计最佳选择 |
| ORM | **SQLAlchemy** | 2.0+ | 异步 Session 原生支持，`selectinload` 防 N+1，声明式模型 + 类型提示 |
| 数据校验 | **Pydantic** | 2.x | FastAPI 深度集成，自动生成 JSON Schema / OpenAPI 规范 |
| 配置解析 | **pyyaml** + **Pydantic** | — | YAML 编写友好，Pydantic 提供运行时类型校验 + Python 类型推导 |
| AI SDK (主) | **阿里通义千问** | — | DashScope SDK，支持 prompt 优化、tool use |
| AI SDK (备) | **百度文心** | — | 文心千帆 SDK，ERNIE Bot API 调用 |
| 定时任务 | **APScheduler** | 4.x | 支持 cron/cron-like 触发器，异步 Scheduler 与 FastAPI 集成 |
| 文件监听 | **watchfiles** | — | ConfigWatcher 依赖，监听 YAML 配置文件变更 |
| UUID | **uuid** (标准库) | — | 无需额外依赖，用于 eventId、traceId、executionId |
| 日志 | **logging** (标准库) + **structlog** | — | 结构化日志，与 FastAPI 集成 |
| 测试 | **pytest** + **pytest-asyncio** | — | Python 生态标准测试框架，异步测试原生支持 |
| HTTP 服务器 | **uvicorn** | — | ASGI 服务器，FastAPI 官方推荐 |
| HTTP 客户端 | **httpx** | — | 异步 HTTP 客户端，用于外部 API 调用 |
| 模拟数据 | **内置 random 模块** | — | 可复现随机数引擎（Box-Muller 变换自研） |

### A.2 前端技术栈

| 类别 | 方案 | 版本 | 选择理由 |
|------|------|------|---------|
| 框架 | **React** | 19 | 生态最大，TypeScript 支持成熟，Hooks 思维与 Agent 生命周期契合 |
| 类型 | **TypeScript** | 5.x | 通过 openapi-typescript 从 Pydantic 生成类型，端到端类型安全 |
| 类型生成 | **openapi-typescript** | — | 从 FastAPI openapi.json 生成零依赖 TypeScript 类型文件 |
| 构建工具 | **Vite** | 6.x | 毫秒级 HMR，TypeScript 原生支持 |
| UI 组件库 | **Ant Design** | 5.x | 工业后台场景最匹配：Table/Timeline/Statistic/Form 组件齐全 |
| 图表库 | **ECharts** + **echarts-for-react** | — | 甘特图/仪表盘/折线图原生支持，中文文档完善 |
| 状态管理 | **Zustand** | 5.x | 极简 API，无样板代码，支持 subscribe + selector 模式 |
| HTTP 客户端 | **ky** 或 **fetch** | — | 轻量，TypeScript 友好 |
| WebSocket | **native WebSocket** + reconnection wrapper | — | 浏览器原生支持，无需额外依赖 |
| CSS | **Tailwind CSS** | 4.x | 原子化 CSS，快速布局，与 Ant Design 互补 |
| 路由 | **React Router** | 7.x | 标准选择 |
| 日期处理 | **dayjs** | — | 2KB 替代 moment.js，Ant Design 内置依赖 |

### A.3 为什么不选其他方案

| 排除方案 | 排除理由 |
|---------|---------|
| Java / Spring Boot | 样板代码多，AI SDK 生态弱，前后端语言割裂，课程6周时间不够 |
| Node.js / TypeScript 后端 | AI/LLM SDK 功能不如 Python 版完善；单线程 Event Loop 处理长链路 AI 调用需额外注意阻塞问题；前后端统一语言的类型共享优势被 openapi-typescript 方案消除 |
| Express / Fastify | 已被 ADR-007 排除（语言决策） |
| Django + DRF | 同步模型与 async/await AI 调用链不匹配；ORM 迁移成本高 |
| Prisma ORM | 隐式 N+1 问题严重，Schema 文件需额外学习；Python 生态中无直接等价物 |
| SQLModel | SQLAlchemy + Pydantic 融合，但抽象层增加调试难度，社区不如 SQLAlchemy 成熟 |
| Redux | 样板代码过多，对课程设计过度 |
| Next.js | SSR 对 Dashboard 类应用无额外收益，增加复杂度 |
| LangChain | 抽象过度，黑盒太多，不适合精确控制的工业生产场景 |
| Socket.IO | 对简单 WebSocket 推送过重，自定义协议难以调试 |

## 附录 B: 项目目录结构 (Python Monorepo)

```
ai-agent-production-system/
├── architecture-design.md          # 本文档
├── .gitignore
├── .env.example                    # 环境变量模板
│
├── backend/                        # ★ Python FastAPI 后端
│   ├── pyproject.toml              # Poetry/uv 项目配置 + 依赖声明
│   ├── README.md
│   ├── alembic.ini                 # 数据库迁移配置 (可选)
│   ├── src/
│   │   ├── main.py                 # FastAPI 入口 + 启动引导 + lifespan
│   │   ├── app.py                  # FastAPI 应用工厂 (create_app)
│   │   ├── domain/                 # 领域层
│   │   │   ├── __init__.py
│   │   │   ├── entities/           # Order, Task, Schedule, Machine...
│   │   │   │   ├── __init__.py
│   │   │   │   ├── order.py
│   │   │   │   ├── task.py
│   │   │   │   └── schedule.py
│   │   │   ├── nodes/              # ProductionNode, CompositeNode, WorkStationNode (ABC)
│   │   │   │   ├── __init__.py
│   │   │   │   ├── production_node.py
│   │   │   │   ├── composite_node.py
│   │   │   │   └── workstation_node.py
│   │   │   ├── events/             # DomainEvent 及子类 (dataclass)
│   │   │   │   ├── __init__.py
│   │   │   │   └── domain_events.py
│   │   │   ├── metrics/            # MetricsSnapshot, MetricsBaseline, MetricsSeries
│   │   │   │   ├── __init__.py
│   │   │   │   └── metrics.py
│   │   │   └── value_objects/      # CycleTime, BufferCapacity, DateRange...
│   │   │       ├── __init__.py
│   │   │       └── value_objects.py
│   │   ├── agents/                 # Agent 层
│   │   │   ├── __init__.py
│   │   │   ├── base_agent.py       # BaseAgent 抽象类 (Template Method)
│   │   │   ├── monitor_agent.py
│   │   │   ├── optimize_agent.py
│   │   │   ├── schedule_agent.py
│   │   │   ├── agent_context.py    # AgentContext (Pydantic)
│   │   │   └── approval_gate.py    # ApprovalGate + ApprovalRule
│   │   ├── strategies/             # 策略层
│   │   │   ├── __init__.py
│   │   │   ├── registry.py         # StrategyRegistry
│   │   │   ├── scheduling/         # ISchedulingStrategy 实现
│   │   │   │   ├── __init__.py
│   │   │   │   ├── base.py         # ISchedulingStrategy (ABC)
│   │   │   │   ├── fifo.py
│   │   │   │   ├── deadline_driven.py
│   │   │   │   ├── priority.py
│   │   │   │   └── hybrid.py
│   │   │   ├── bottleneck/         # IBottleneckDetectionStrategy 实现
│   │   │   │   ├── __init__.py
│   │   │   │   ├── base.py
│   │   │   │   ├── throughput_detector.py
│   │   │   │   ├── queue_length_detector.py
│   │   │   │   └── toc_composite.py
│   │   │   └── optimization/       # IOptimizationStrategy 实现
│   │   │       ├── __init__.py
│   │   │       ├── base.py
│   │   │       ├── load_balancing.py
│   │   │       ├── bottleneck_relief.py
│   │   │       └── batch_optimization.py
│   │   ├── infrastructure/         # 基础设施层
│   │   │   ├── __init__.py
│   │   │   ├── persistence/        # SQLAlchemy 模型 + Repository
│   │   │   │   ├── __init__.py
│   │   │   │   ├── models.py       # SQLAlchemy 2.0 声明式模型
│   │   │   │   ├── database.py     # async engine + session factory + get_db
│   │   │   │   └── repositories/
│   │   │   │       ├── __init__.py
│   │   │   │       ├── base.py
│   │   │   │       ├── order_repository.py
│   │   │   │       ├── task_repository.py
│   │   │   │       ├── metrics_repository.py
│   │   │   │       └── approval_repository.py
│   │   │   ├── config/             # ConfigEngine, ConfigWatcher
│   │   │   │   ├── __init__.py
│   │   │   │   ├── config_engine.py
│   │   │   │   └── config_watcher.py
│   │   │   ├── event_bus/          # EventBus, EventStore
│   │   │   │   ├── __init__.py
│   │   │   │   ├── event_bus.py
│   │   │   │   └── event_store.py
│   │   │   ├── ai/                 # AIAdapter, PromptBuilder, TemplateEngine
│   │   │   │   ├── __init__.py
│   │   │   │   ├── base_adapter.py     # AIAdapter (ABC)
│   │   │   │   ├── claude_adapter.py
│   │   │   │   ├── openai_adapter.py
│   │   │   │   ├── mock_adapter.py
│   │   │   │   ├── prompt_builder.py
│   │   │   │   ├── response_parser.py
│   │   │   │   └── template_engine.py
│   │   │   └── datasource/         # DataSource 接口 + ProductionSimulator
│   │   │       ├── __init__.py
│   │   │       ├── base.py         # DataSource (ABC)
│   │   │       └── simulator.py    # ProductionSimulator
│   │   ├── api/                    # 表示层 (FastAPI)
│   │   │   ├── __init__.py
│   │   │   ├── dependencies.py     # FastAPI Depends 注入
│   │   │   ├── routes/
│   │   │   │   ├── __init__.py
│   │   │   │   ├── health.py
│   │   │   │   ├── orders.py
│   │   │   │   ├── tasks.py
│   │   │   │   ├── metrics.py
│   │   │   │   └── approvals.py
│   │   │   ├── websocket/
│   │   │   │   ├── __init__.py
│   │   │   │   └── ws_handler.py   # WebSocket 端点 + 事件桥接
│   │   │   ├── schemas/            # Pydantic Schema (请求/响应 DTO)
│   │   │   │   ├── __init__.py
│   │   │   │   ├── order_schema.py
│   │   │   │   ├── task_schema.py
│   │   │   │   ├── metrics_schema.py
│   │   │   │   └── ws_message.py
│   │   │   └── middleware/         # 中间件
│   │   │       ├── __init__.py
│   │   │       ├── error_handler.py
│   │   │       └── request_logger.py
│   │   └── utils/                  # 工具函数
│   │       ├── __init__.py
│   │       ├── uuid_utils.py
│   │       └── datetime_utils.py
│   └── tests/
│       ├── __init__.py
│       ├── conftest.py             # pytest fixtures (session, event_bus, ...)
│       ├── unit/
│       │   ├── test_base_agent.py
│       │   ├── test_event_bus.py
│       │   ├── test_composite_node.py
│       │   └── test_template_engine.py
│       ├── integration/
│       │   ├── test_order_api.py
│       │   ├── test_metrics_api.py
│       │   └── test_websocket.py
│       └── fixtures/               # 测试 fixtures
│           ├── factory.yaml
│           └── sample_metrics.json
│
├── frontend/                       # ★ React + TypeScript 前端
│   ├── package.json
│   ├── tsconfig.json
│   ├── vite.config.ts
│   ├── tailwind.config.ts
│   ├── index.html
│   └── src/
│       ├── main.tsx                # React 入口
│       ├── App.tsx                  # 路由 + Layout
│       ├── types/
│       │   ├── api-types.ts        # ★ openapi-typescript 自动生成
│       │   └── ws-types.ts         # WebSocket 消息类型
│       ├── components/
│       │   ├── dashboard/          # 仪表盘组件
│       │   │   ├── FactoryOverview.tsx
│       │   │   ├── FactoryTreePanel.tsx
│       │   │   ├── WorkshopDetail.tsx
│       │   │   ├── LineDetail.tsx
│       │   │   ├── StationMetricsTable.tsx
│       │   │   ├── ScheduleGantt.tsx
│       │   │   ├── OEEGauge.tsx
│       │   │   ├── MetricsPanel.tsx
│       │   │   └── AlertFeed.tsx
│       │   ├── approval/          # 审批组件
│       │   │   ├── ApprovalCenter.tsx
│       │   │   ├── ApprovalDialog.tsx
│       │   │   └── RiskBadge.tsx
│       │   ├── orders/            # 订单管理
│       │   │   └── OrderBoard.tsx
│       │   └── layout/            # 布局组件
│       │       ├── AppLayout.tsx
│       │       └── SiderMenu.tsx
│       ├── hooks/
│       │   ├── useWebSocket.ts
│       │   ├── useMetrics.ts
│       │   └── useApproval.ts
│       ├── stores/                # Zustand Stores
│       │   ├── metrics-store.ts
│       │   ├── alert-store.ts
│       │   ├── approval-store.ts
│       │   └── order-store.ts
│       ├── adapters/              # 后端通信适配
│       │   ├── rest-client.ts     # ky 封装
│       │   └── ws-adapter.ts      # WebSocket 适配器
│       └── styles/
│           └── globals.css
│
├── config/                         # 配置文件 (详见第6章，语言无关)
│   ├── factory.yaml
│   ├── lines/
│   ├── products/
│   ├── strategies/
│   ├── agents/
│   ├── approval/
│   ├── ai/
│   ├── simulator/
│   ├── alerts/
│   └── event-subscribers.yaml
│
├── docs/
│   ├── adr/                        # 架构决策记录
│   ├── api/                        # API 文档
│   └── demo/                       # 演示场景
│
└── scripts/
    └── generate-types.sh           # openapi-typescript 类型生成脚本
```

---

> **下一步**: 确认本文档内容后，开始 Phase 1 的编码工作。如有需要调整的架构设计，在此文档上直接修订，版本号递增。
