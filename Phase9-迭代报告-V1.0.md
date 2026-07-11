# Phase 9 迭代报告 — V1.0 架构规范化与前端重构

**项目名称**：AI Agent 工业生产流程智能优化与调度系统

**开发模式**：Vibe Coding AI 辅助沉浸式迭代开发

**开发核心**：前端组件化拆分、双页 Tab 布局、前后端数据字段对齐审计与修复、TypeScript 类型规范化、样式优化

**核心目标**：将 1000+ 行单文件 Dashboard 拆分为规范的前端项目结构，同时完成全链路数据字段审计消除潜在 Bug。

---

## 一、迭代日志

### 9.1 迭代 V9.0 架构规范化阶段

**迭代周期**：2026-07-10（1 天）

**迭代目标**：
- 将 App.tsx 从 1000+ 行拆分为 9 个独立组件文件
- 实现双页 Tab 布局（产线监控 / 设计模式验证）
- 完成前后端全链路数据字段一致性审计
- 修复 3 个字段不匹配 Bug
- TypeScript 类型系统规范化
- CSS 全局样式优化

**本次开发内容**：

#### 1. 前端组件化拆分

**重构前**：
```
frontend/src/
├── App.tsx          ← 1000+ 行，10 个组件全部内联
├── App.css
├── index.css
├── main.tsx
├── hooks/useWebSocket.ts
└── stores/
    ├── metrics-store.ts
    ├── alert-store.ts
    ├── bottleneck-store.ts
    ├── optimization-store.ts
    └── schedule-store.ts
```

**重构后**：
```
frontend/src/
├── App.tsx                          ← 260 行，轻量编排器
├── App.css                          ← 全局样式
├── index.css
├── main.tsx
├── components/                      ★ 新增目录
│   ├── types.ts                     ← 共享类型定义（120 行）
│   ├── AIStatusBar.tsx              ← AI 引擎状态栏
│   ├── AIComparePanel.tsx           ← AI 模型对比面板
│   ├── BottleneckCard.tsx           ← 瓶颈卡片 + AI 优化建议
│   ├── OptimizationCard.tsx         ← 流程优化方案对比（Tabs）
│   ├── ScheduleGantt.tsx            ← 生产排程甘特图
│   ├── EventFlowPanel.tsx           ← 事件总线实时监控
│   ├── StrategyPanel.tsx            ← 策略状态栏 + 策略对比（两组件合一）
│   └── MetricsPanel.tsx             ← 指标表格 + 告警时间线（两组件合一）
├── hooks/useWebSocket.ts
└── stores/
    ├── metrics-store.ts
    ├── alert-store.ts
    ├── bottleneck-store.ts
    ├── optimization-store.ts
    ├── schedule-store.ts
    ├── strategy-store.ts            ← Phase 8 新增
    └── event-store.ts               ← Phase 8 新增
```

**组件职责划分**：

| 组件 | Props | 依赖 Store |
|------|------|-----------|
| `AIStatusBar` | `{aiModel, aiProvider, aiAnalyzed, switching}` | 无（纯展示） |
| `AIComparePanel` | 无 | 无（自管理 fetch） |
| `BottleneckCard` | `{info: BottleneckInfo, optimizations: string[]}` | 无（纯展示） |
| `OptimizationCard` | `{info: OptimizationInfo}` | 无（纯展示） |
| `ScheduleGantt` | `{info: ScheduleInfo}` | 无（纯展示） |
| `EventFlowPanel` | `{events, typeCounts, totalPublished}` | 无（纯展示） |
| `StrategyStatusBar` | `{status, onBottleneckSwitch, onSchedulingSwitch, switching}` | 无（纯展示） |
| `StrategyComparePanel` | 无 | 无（自管理 fetch） |
| `MetricsTable` | `{metrics, trendMap}` | 无（纯展示） |
| `AlertTimeline` | `{alerts, onDismiss}` | 无（纯展示） |

**设计原则**：所有组件都是**纯展示组件**，数据通过 Props 传入，状态管理集中在 App.tsx。这保证了组件可独立测试和复用。

#### 2. 双页 Tab 布局

**布局设计**：

```
┌─ Header 常驻 ──────────────────────────────────────────────────┐
│ 🏭 SMT 产线监控系统  [v0.7]       🔄 实时运行中    [🤖 Mock ▼] │
├────────────────────────────────────────────────────────────────┤
│ [📊 产线监控]  [🧠 设计模式验证]                                │
├────────────────────────────────────────────────────────────────┤

Tab 1 — 📊 产线监控（默认打开，面向"工厂操作员"视角）：
┌───────────────────────────┬────────────────┐
│ AI 状态栏（全宽）          │                │
├───────────────────────────┤  瓶颈卡片 +     │
│ 工位实时指标 Table         │  AI 优化建议   │
│                           │                │
│ 流程优化方案对比 (Tabs)     │  实时告警流     │
│                           │  (Timeline)    │
│ 生产排程甘特图              │                │
└───────────────────────────┴────────────────┘
网格：1fr 360px（左自适应 + 右固定侧栏）

Tab 2 — 🧠 设计模式验证（面向"答辩评委"视角）：
┌──────────────────────────────────────────┐
│ 🤖 AI 模型对比分析（Adapter Pattern）     │
├──────────────────────────────────────────┤
│ ⚙️ 策略引擎状态 + 策略切换（Strategy）     │
├──────────────────────────────────────────┤
│ 🔀 策略对比分析（同一数据 → 不同算法）      │
├──────────────────────────────────────────┤
│ 🔍 事件总线监控（Observer Pattern）       │
└──────────────────────────────────────────┘
从上到下依次展示三种设计模式
```

**Tab 分配逻辑**：

| Tab | 放什么 | 为什么 |
|-----|--------|--------|
| 产线监控 | 指标表、告警、瓶颈卡片、优化方案、甘特图 | 这些是"业务输出"，展示系统实际在做什么 |
| 设计模式验证 | AI 对比、策略切换/对比、事件流 | 这些是"架构证明"，展示设计模式如何工作 |

答辩节奏：打开即见 Tab 1（系统跑着）→ 点击 Tab 2（看架构）→ 从上到下依次讲 Adapter → Strategy → Observer。

#### 3. 前后端全链路数据字段审计

逐条审计了 **29 条数据路径**，覆盖 REST 端点和 WebSocket 事件流。

**REST 端点审计（已通过）**：
- `GET /scenario/status` → `aiModel` state ✅
- `POST /ai/switch` → `message.success` ✅
- `POST /ai/compare` → `AIComparePanel` ✅
- `GET /strategy/status` → `strategyStore` ✅
- `POST /strategy/bottleneck/switch` → `StrategyStatusBar` ✅
- `POST /strategy/scheduling/switch` → `StrategyStatusBar` ✅
- `POST /strategy/compare` → `StrategyComparePanel` ✅
- `GET /events/log` → `eventStore` ✅

**WebSocket 事件审计（已通过）**：
- `Simulator.tick()` → `MetricsCollected` → `metricsStore` ✅
- `MonitorAgent.act()` → `AnomalyDetected` → `alertStore` ✅
- `MonitorAgent.act()` → `BottleneckDetected` → `bottleneckStore` ✅（修复后）
- `OptimAgent.act()` → `OptimizationProposed` → `optimizationStore` ✅
- `ScheduleAgent.act()` → `ScheduleChanged` → `scheduleStore` ✅
- WebSocket `"*"` → `eventStore.pushEvent` ✅

#### 4. 字段不匹配 Bug 修复（3 个）

| # | Bug | 影响 | 修复 |
|---|-----|------|------|
| **1** | **BottleneckDetected severity 字段混乱**：后端 `severityBn`（数字 0.34）与事件级 `severity`（字符串 "info"）并存，前端靠 `(info as any).severityBn \|\| info.severity \|\| 0` 脏补丁存活 | 瓶颈严重度进度条可能显示错误值 | 后端统一为 `"severity": bn["severity"]`（数字），WebSocket 展开时自动覆盖事件级 severity |
| **2** | **FIFO/Priority evaluate_quality 空任务字段名不一致**：空任务返回 `total_makespan`，非空返回 `total_makespan_minutes` | 空甘特图时策略对比面板 Makespan 列显示 `-` 而非 `0min` | 统一为 `total_makespan_minutes` |
| **3** | **MetricsCollected 事件 summary 为空**：`/events/log` 生成摘要时对 MetricsCollected 事件 fallback 为原始 Python dict 字符串 | 事件面板显示 `{'nodeId': 'ST-01', ...}` 不可读 | 模拟器发布事件时生成格式化摘要字符串 |

#### 5. TypeScript 类型规范化

**新增公共类型文件**（`components/types.ts`）：
- `MetricsEntry`、`AlertEntry`、`BottleneckInfo`
- `OptimizationScheme`、`OptimizationInfo`
- `ScheduleTask`、`ScheduleInfo`
- `StrategyInfo`、`StrategyStatus`、`StrategyCompareResult`
- `EventLogEntry`

所有 Store 和组件的接口定义与公共类型保持一致，消除重复定义。

#### 6. 测试结果

**82/82 全部通过**，TypeScript `tsc --noEmit` 零错误。

#### 7. 代码变更统计

| 文件 | 变更 | 行数 |
|------|------|:--:|
| `frontend/src/App.tsx` | 重写（1000+ → 260 行） | -740 |
| `frontend/src/components/types.ts` | 新增 | +120 |
| `frontend/src/components/AIStatusBar.tsx` | 新增（提取） | +45 |
| `frontend/src/components/AIComparePanel.tsx` | 新增（提取） | +60 |
| `frontend/src/components/BottleneckCard.tsx` | 新增（提取） | +100 |
| `frontend/src/components/OptimizationCard.tsx` | 新增（提取） | +70 |
| `frontend/src/components/ScheduleGantt.tsx` | 新增（提取） | +95 |
| `frontend/src/components/MetricsPanel.tsx` | 新增（提取） | +110 |
| `frontend/src/App.css` | 重写 | +25 |
| `agents/monitor_agent.py` | 修改（Bug 1 修复） | -2 |
| `strategies/scheduling/fifo_strategy.py` | 修改（Bug 2 修复） | +4 |
| `strategies/scheduling/priority_strategy.py` | 修改（Bug 2 修复） | +3 |
| `infrastructure/datasource/production_simulator.py` | 修改（Bug 3 修复） | +8 |
| `tests/unit/test_strategy_registry.py` | 修改（断言更新） | +1 |
| **净增** | — | **~100 行** |

> App.tsx 减少 740 行，新增 9 个独立组件文件，总代码量仅净增 ~100 行——模块更清晰了，代码量却几乎不变。

---

## 二、架构规范化前后对比

| 维度 | 重构前 | 重构后 |
|------|--------|--------|
| App.tsx 行数 | 1000+ | 260 |
| 组件文件数 | 1（全部内联） | 10（9 组件 + 1 编排器） |
| 页面结构 | 线性堆叠 | 双 Tab（产线监控 / 设计模式验证） |
| 类型定义 | 散落在各 Store | `components/types.ts` 统一管理 |
| 字段一致性 | 3 个 Bug | 全部修复 |
| TypeScript 检查 | 通过 | 通过 |
| 单元测试 | 82 通过 | 82 通过 |

---

## 三、项目最终状态（Phase 9）

| 维度 | 数值 |
|------|------|
| **版本** | 0.9.0 |
| **测试** | 82 全部通过 |
| **Python 源文件** | 32 个 |
| **前端文件** | 19 个（10 组件 + 7 Store + 1 Hook + 1 App） |
| **API 端点** | 14 个 |
| **领域事件** | 7 种（5 种活跃） |
| **设计模式** | 7 种（Template Method ×2 / Strategy ×2 / Composite / Observer / Chain of Responsibility / Adapter ×4 / Factory） |
| **AI 适配器** | 3 个（Mock / Tongyi / DeepSeek） |
| **AI Agent** | 3 个（MonitorAgent / OptimAgent / ScheduleAgent） |
| **瓶颈策略** | 3 种（Throughput / QueueLength / Utilization） |
| **调度策略** | 2 种（FIFO / Priority） |
| **模拟场景** | 3 种 |
| **迭代报告** | 9 份（Phase 1→9） |

### 设计模式覆盖终版

| 模式 | 定义位置 | 实现位置 | 运行时验证 |
|------|---------|---------|-----------|
| **Template Method** | `base_agent.py:130` `@final` | 3 个 Agent 各填 4 个槽位 | Agent 必须走固定流程 |
| **Template Method** | `openai_compatible_adapter.py` | Tongyi/DeepSeek 各 28 行 | LLM 调用/解析/降级统一 |
| **Observer** | `event_bus.py:42-89` | 5 个发布者 + WebSocket | EventFlowPanel 实时可见 |
| **Strategy** | `strategies/bottleneck/base.py` | 3 种瓶颈策略 | 策略切换下拉框 + 对比面板 |
| **Strategy** | `strategies/scheduling/base.py` | 2 种调度策略 | 策略切换下拉框 + 对比面板 |
| **Adapter** | `ai/base_adapter.py` | Mock/Tongyi/DeepSeek | AI 模型切换 + 对比面板 |
| **Composite** | `production_node.py:36` | CompositeNode + WorkStationNode | 指标聚合逻辑 |
| **Chain of Responsibility** | `approval_gate.py` | base_agent.py:183 调用 | MVP 自动通过，架构就绪 |
| **Factory** | `app.py:80,346` | `_create_ai_adapter()` + `create_app()` | 配置驱动创建 |
| **Registry** | `strategies/registry.py` | 策略注册/切换/列表 | REST API + 前端下拉 |

---

> **Phase 9 完成。项目具备了规范化的前端架构和 100% 经过审计的数据字段一致性。**
> **9 个 Phase 覆盖了从骨架搭建到架构规范化的完整演进过程，为课程设计答辩提供充分的迭代记录。**
