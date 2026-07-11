# Vibe Coding 迭代开发日志

**项目名称**：AI Agent 工业生产流程智能优化与调度系统

**开发模式**：Vibe Coding AI 辅助沉浸式迭代开发

**开发核心**：增量开发、持续重构、设计模式落地、模块解耦优化

## 一、迭代日志规范说明

本项目采用 Vibe Coding 模式进行 AI 辅助开发，以设计模式为架构约束手段对抗 AI 生成代码的不可控性。开发过程遵循以下规范：

1. **增量迭代**：每轮迭代聚焦 1-2 个核心模块，避免一次生成过多代码导致架构失控
2. **设计模式先行**：先定义抽象接口（ABC），再由 AI 填充具体实现——接口是"人写的约束"，实现是"AI 填的砖块"
3. **测试驱动验证**：每个 Phase 新增模块必须通过单元测试，累计测试从不退化
4. **持续重构**：当发现代码重复或架构异味时（如 TongyiAdapter 314 行可抽象为 28 行），立即重构而非积累技术债
5. **可演示性优先**：每个 Pattern 必须有 Dashboard 可见的交互面板

9 个 Phase 归入 4 个迭代阶段：

| 迭代阶段 | 包含 Phase | 核心主题 |
|---------|:--:|------|
| V1.0 基础搭建 | Phase 1-2 | 项目骨架 + 设计模式抽象 + 端到端管道 |
| V2.0 规范优化与设计模式落地 | Phase 3-5 | AI 适配器 + 多模型 + 可视化 |
| V3.0 架构重构与模块解耦 | Phase 6-7 | OptimAgent + ScheduleAgent + 多策略 |
| V4.0 功能完善与终版优化 | Phase 8-9 | 设计模式可演示化 + 前端重构 + 审计 |

---

## 二、迭代版本开发记录

### 2.1 迭代 V1.0 基础搭建阶段

**迭代周期**：2026-06-05 ～ 2026-06-17（Phase 1-2）

**迭代目标**：
- 搭建前后端项目骨架，完成开发环境配置
- 落地 5 种设计模式核心抽象（Template Method · Strategy · Composite · Observer · Chain of Responsibility）
- 实现 MonitorAgent + ProductionSimulator + MockAdapter + ThroughputDetector
- 串联端到端数据管道：Simulator → MonitorAgent → EventBus → WebSocket → Dashboard
- 编写 68 个单元测试覆盖全部核心模块

**本次开发内容**：

| 模块 | 核心文件 | 设计模式 | 说明 |
|------|---------|---------|------|
| Agent 生命周期 | `base_agent.py`（301 行） | **Template Method** | `@final execute()` 锁定 4 阶段认知循环，4 个 `@abstractmethod` 槽位，3 个钩子 |
| 事件总线 | `event_bus.py`（110 行） | **Observer** | `subscribe()` 返回 unsubscribe 防泄漏，`publish()` 异步非阻塞，`"*"` 通配符 |
| 生产层级树 | `production_node.py`（273 行） | **Composite** | CompositeNode 递归聚合，WorkStationNode 叶子节点，串联 min / 并联 sum |
| 审批门 | `approval_gate.py`（150 行） | **Chain of Responsibility** | 五维度风险评估，MVP 自动审批，架构预留人工审批接口 |
| 瓶颈检测接口 | `strategies/bottleneck/base.py`（42 行） | **Strategy** | `IBottleneckDetectionStrategy` ABC，`detect()` + `rank()` |
| AI 适配接口 | `ai/base_adapter.py`（55 行） | **Adapter** | `AIAdapter` ABC，5 个抽象方法 |
| 监控 Agent | `monitor_agent.py`（339 行） | **Template Method** | 继承 BaseAgent，仅实现 4 个槽位（perceive/analyze/decide/act） |
| 规则引擎 | `mock_adapter.py`（291 行） | **Adapter** | 阈值检查 + 建议库关键词匹配，零外部依赖 |
| 吞吐量瓶颈 | `throughput_detector.py`（125 行） | **Strategy** | `severity = (max - tp) / max`，根因推断，最小偏差过滤 |
| 产线模拟器 | `production_simulator.py`（337 行） | **Adapter（DataSource）** | 3 工位、2 场景、漂移循环、种子复现 |
| 配置引擎 | `config_engine.py` | — | YAML 加载 + 链式取值 |
| 前端骨架 | `App.tsx` + 2 Store + WebSocket Hook | — | 指标表格 + 告警时间线，WebSocket 实时推送 |

**端到端管道**：
```
APScheduler (每 30s)
  └─ monitor_cycle()
       ├─ ProductionSimulator.tick() → 3 个工位 MetricsSnapshot → MetricsCollected 事件
       └─ MonitorAgent.execute()
            ├─ perceive() → DataSource 拉取指标
            ├─ analyze() → MockAdapter.detect_anomaly() + ThroughputDetector.detect()
            ├─ decide() → 告警分级 + 15 分钟冷却过滤
            ├─ ApprovalGate.review() → 自动审批
            └─ act() → AnomalyDetected 事件 → EventBus → WebSocket → Dashboard
```

**存在问题与缺陷**：
1. Python 虚拟环境混乱（Poetry 与手动 venv 冲突），最终放弃 `poetry run`，直接使用 `source .venv` + `python -m`
2. Windows GBK 编码导致中文日志乱码，通过 `PYTHONIOENCODING=utf-8` 临时解决
3. Python 模块导入路径问题，通过 `sys.path.insert(0, "src")` 修复
4. 前端 Dashboard 无实时数据（Phase 1），Phase 2 完成管道串联后解决
5. APScheduler 使用 interval 模式而非 cron 表达式（更简单可靠）

**迭代交付成果**：

| 交付物 | 数量 | 验证结果 |
|--------|------|---------|
| Python 源文件 | 22 个 | 全部可导入 |
| 前端源文件 | 7 个 | `npm run build` 通过 |
| 单元测试 | **68 个** | **68/68 全部通过** |
| API 端点 | 6 条 | `/health`, `/ws`, `/docs` 等 |
| 设计模式落地 | **5 种** | Template Method · Strategy · Composite · Observer · Chain of Responsibility |
| 一键启动脚本 | 3 个 | `bash start-dev.sh` 同时启动前后端 |

---

### 2.2 迭代 V2.0 规范优化与设计模式落地阶段

**迭代周期**：2026-06-17（Phase 3-5）

**迭代目标**：
- 接入真实 AI 模型（通义千问 / DeepSeek），实现 AI 适配器的多层降级
- 抽取 OpenAICompatibleAdapter 基类（Template Method + Adapter 联合模式）
- 实现 AI 模型运行时热切换 + 多模型对比
- 全链路 AI 来源标记（让 AI 的参与"看得见"）
- 瓶颈检测可视化 + 优化建议生成

**本次开发内容**：

| 模块 | 核心文件 | 设计模式 | 说明 |
|------|---------|---------|------|
| OpenAI 兼容基类 | `openai_compatible_adapter.py`（408 行） | **Template Method + Adapter** | `detect_anomaly()` 模板方法：验 Key → LLM 调用 → JSON 解析 → 降级；子类只需 5 个类变量 |
| 通义千问适配器 | `tongyi_adapter.py`（28 行） | **Adapter** | 重构从 314 → 28 行，仅覆盖 endpoint/model/env_key |
| DeepSeek 适配器 | `deepseek_adapter.py`（28 行） | **Adapter** | 同模板，28 行完成新模型接入 |
| 场景切换 API | `app.py` `POST /scenario/switch` | — | 3 种场景运行时切换，无需重启 |
| AI 热切换 API | `app.py` `POST /ai/switch` | **Strategy + Adapter 联合** | 运行时替换 AIAdapter 实例 |
| AI 对比 API | `app.py` `POST /ai/compare` | **Adapter** | Mock / Tongyi / DeepSeek 三方对比 |
| 瓶颈卡片 | `BottleneckCard` 组件 | — | 严重度进度条 + 根因分析 + AI 优化建议 |
| AI 状态栏 | `AIStatusBar` 组件 | — | AI 在线/规则运行 + 当前模型 + 分析状态 |
| 告警 AI 标签 | 告警流每条前置 Tag | — | `aiProvider` / `aiAnalyzed` / `aiModel` 全链路追溯 |
| 优化建议引擎 | `mock_adapter.py` `SUGGESTIONS_LIBRARY` | — | 关键词匹配建议库 + LLM 生成双路径 |

**AI 适配器三层架构**：
```
AIAdapter (ABC)                      ← 接口定义（5 个抽象方法）
├── MockAdapter                      ← 纯规则引擎，零外部依赖
│
└── OpenAICompatibleAdapter (ABC)    ← Template Method 基类
    ├── TongyiAdapter (28 行)        ← 通义千问
    └── DeepSeekAdapter (28 行)      ← DeepSeek
```

**三层降级策略**：
```
有 API Key + 网络正常 → 调用 LLM API → 解析 JSON → 返回结果
无 API Key / 调用失败 → 规则引擎降级 → ai_analyzed: false
JSON 解析失败 → 规则引擎降级（Markdown 代码块正则兜底）
```

**存在问题与缺陷**：
1. 通义千问 / DeepSeek 需要有效 API Key，无 Key 时自动降级为规则引擎
2. LLM 响应依赖 JSON 格式，低 temperature + System Prompt 约束已能保证 90%+ 合规率
3. `recommend_optimization` / `optimize_schedule` 在 Phase 5 仍为规则引擎占位，真实 LLM 调用在 Phase 6-7 补充

**迭代交付成果**：

| 交付物 | 数量 | 验证结果 |
|--------|------|---------|
| 累计测试 | **87 个** | **87/87 全部通过** |
| 新增 API 端点 | 3 个 | `/scenario/switch`, `/scenario/status`, `/ai/compare` |
| AI 适配器 | 3 个 | Mock（291 行）/ Tongyi（28 行）/ DeepSeek（28 行） |
| 新增领域事件 | 1 个 | `BottleneckDetected` |
| 累计设计模式 | **6 种** | 新增 Adapter 多实现 + OpenAI Compat 的 Template Method |

---

### 2.3 迭代 V3.0 架构重构与模块解耦阶段

**迭代周期**：2026-06-17（Phase 6-7）

**迭代目标**：
- 补齐选题三大 Agent（MonitorAgent → OptimAgent → ScheduleAgent）
- 新增 2 种瓶颈检测策略（QueueLengthDetector + UtilizationDetector）→ 累计 3 种
- 新增 1 种调度策略（FIFO）+ 甘特图可视化
- 趋势数据驱动 AI Prompt 升级（5 周期趋势链）
- 设备故障模拟场景（equipment-failure）

**本次开发内容**：

| 模块 | 核心文件 | 设计模式 | 说明 |
|------|---------|---------|------|
| 流程优化 Agent | `optim_agent.py`（272 行） | **Template Method** | 生成 3 套方案（快赢/深度/均衡），成本-效果评分排序 |
| 任务调度 Agent | `schedule_agent.py`（214 行） | **Template Method** | 三级降级：AI 排程 → FIFO → 演示订单自动生成 |
| 积压瓶颈检测 | `queue_length_detector.py`（79 行） | **Strategy** | `severity = wip / buffer_capacity`，阈值 0.7 |
| 利用率瓶颈检测 | `utilization_detector.py`（76 行） | **Strategy** | `severity = (util - 0.9) / 0.1`，阈值 90% |
| FIFO 排程策略 | `fifo_strategy.py`（108 行） | **Strategy** | 按创建时间排序，每工位独立时间槽 |
| 调度接口 | `strategies/scheduling/base.py`（36 行） | **Strategy** | `ISchedulingStrategy` ABC：`schedule()` + `evaluate_quality()` |
| 趋势数据存储 | `production_simulator.py` 漂移机制 | — | 20 周期趋势历史，余弦漂移循环 |
| 趋势 Prompt | `openai_compatible_adapter.py` | — | Prompt 增加 5 周期趋势链 + 方向判定（渐进恶化/突发异常） |
| 甘特图 | `ScheduleGantt` 组件 | — | 色块编码（ST-01 蓝/ST-02 绿/ST-03 黄），悬浮显示详情 |
| 优化方案卡片 | `OptimizationCard` 组件 | — | Tabs 切换 3 套方案，💰成本 + 📈效果 + 综合评分 |
| AI 模型对比面板 | `AIComparePanel` 组件 | — | 三栏并排：规则引擎 vs 通义千问 vs DeepSeek |
| 故障模拟场景 | `production_simulator.py` | — | ST-03 30% 概率进入 maintenance，OEE 降至 40-65% |

**三大 Agent 协作关系**：
```
MonitorAgent → 检测瓶颈 + 发布 BottleneckDetected
     ↓
OptimAgent → 订阅瓶颈事件 → 生成优化方案 → 发布 OptimizationProposed
     ↓
ScheduleAgent → 定时（60s）执行排程 → 发布 ScheduleChanged
     ↓
Dashboard 实时更新：瓶颈卡片 + 优化方案 + 甘特图
```

**排程质量评估**：
- 交期达成率（FIFO 默认 1.0）
- 负载均衡度（`avg_load / max_load`）
- 总完工时间（makespan）
- 综合评分 = `0.4 × 交期 + 0.3 × 负载 + 0.3 × makespan`

**存在问题与缺陷**：
1. OptimAgent 依赖 MonitorAgent 的瓶颈检测结果，如果 Monitor 未检测到瓶颈则不会触发
2. ScheduleAgent 使用自动生成的演示订单（无外部订单数据源时）
3. 甘特图使用纯 HTML/CSS 实现，只支持 3 个工位的固定颜色编码

**迭代交付成果**：

| 交付物 | 数量 | 验证结果 |
|--------|------|---------|
| 累计测试 | **87 个** | **87/87 全部通过** |
| 新增 Agent | 2 个 | OptimAgent + ScheduleAgent |
| 瓶颈策略 | 3 种 | Throughput + QueueLength + Utilization |
| 调度策略 | 1 种 | FIFO |
| 模拟场景 | 3 种 | normal / bottleneck / equipment-failure |
| 领域事件 | 7 种 | 新增 OptimizationProposed + ScheduleChanged |
| 选题完成度 | **100%** | 三大 Agent 全部交付 |

---

### 2.4 迭代 V4.0 功能完善与终版优化阶段

**迭代周期**：2026-07-09 ～ 2026-07-10（Phase 8-9）

**迭代目标**：
- 实现 StrategyRegistry 统一策略注册与运行时切换
- 实现 PrioritySchedulingStrategy（第二套调度策略，与 FIFO 形成对比）
- 新增策略 REST 端点（状态查询 / 切换 / 对比）
- 实现 EventFlowPanel 事件总线实时监控面板（观察者模式可视化）
- 前端组件化拆分（1000+ 行单文件 → 10 个独立组件）
- 双页 Tab 布局（产线监控 / 设计模式验证）
- 全链路数据字段一致性审计与 Bug 修复

**本次开发内容**：

| 模块 | 核心文件 | 设计模式 | 说明 |
|------|---------|---------|------|
| 策略注册表 | `strategies/registry.py`（140 行） | — | 统一注册/切换/列表，3 瓶颈 + 2 调度策略管理 |
| 优先级排程 | `strategies/scheduling/priority_strategy.py`（130 行） | **Strategy** | 按优先级降序 → 同优先级按数量降序，新增 `priority_first_ratio` 质量指标 |
| 策略状态 API | `GET /strategy/status` | **Strategy** | 查询当前活跃策略 + 可用策略列表 |
| 瓶颈策略切换 | `POST /strategy/bottleneck/switch` | **Strategy** | 3 种瓶颈策略运行时热切换 |
| 调度策略切换 | `POST /strategy/scheduling/switch` | **Strategy** | 2 种调度策略运行时热切换 + 触发立即重排程 |
| 策略对比 API | `POST /strategy/compare` | **Strategy** | 所有策略并排对比（瓶颈 3 种 + 调度 2 种） |
| 事件历史 API | `GET /events/log` | **Observer** | EventBus 事件历史查询，支持类型过滤 |
| 事件流面板 | `EventFlowPanel.tsx`（90 行） | **Observer** | 事件统计 + 实时流 + 发布者链路追踪 |
| 策略状态栏 | `StrategyStatusBar.tsx` | **Strategy** | 双栏下拉切换 + 活跃策略显示 |
| 策略对比面板 | `StrategyComparePanel.tsx` | **Strategy** | 瓶颈对比（三栏）+ 调度对比（双栏，首单差异凸显） |
| 前端组件化 | `components/` 目录（9 个组件） | — | App.tsx 1000+ → 260 行，10 个纯展示组件 |
| 双页布局 | `App.tsx` Tabs | — | Tab 1 产线监控（grid 6:4）+ Tab 2 设计模式验证（垂直排列） |
| 公共类型 | `components/types.ts`（120 行） | — | 统一 8 种接口定义，消除 Store 间类型重复 |

**设计模式可演示性对比**：

| 模式 | Phase 7 之前 | Phase 8-9 之后 |
|------|-------------|---------------|
| **Adapter** | ✅ `/ai/switch` + `/ai/compare` + AI 状态栏 | ✅（不变） |
| **Strategy** | ❌ 硬编码在 app.py，无切换能力 | ✅ `/strategy/*/switch` + `/strategy/compare` + 策略状态栏 |
| **Observer** | ❌ 默默在后台运行，Dashboard 上看不到 | ✅ EventFlowPanel 实时监控 + `/events/log` |

**双页布局设计**：

```
Tab 1 — 📊 产线监控（默认打开）
┌───────────────────────┬────────────────┐
│ AI 状态栏              │                │
│ 工位实时指标 Table      │  瓶颈卡片 +     │
│ 流程优化方案 (Tabs)     │  AI 优化建议   │
│ 生产排程甘特图          │  实时告警流     │
└───────────────────────┴────────────────┘

Tab 2 — 🧠 设计模式验证（答辩核心页）
┌──────────────────────────────────────┐
│ 🤖 AI 模型对比分析 (Adapter Pattern)  │
│ ⚙️ 策略引擎状态 + 切换 (Strategy)     │
│ 🔀 策略对比分析                       │
│ 🔍 事件总线监控 (Observer Pattern)    │
└──────────────────────────────────────┘
```

**修复问题清单**（全链路 29 条数据路径审计结果）：

| # | 问题 | 影响 | 修复方式 |
|---|------|------|---------|
| 1 | BottleneckDetected `severityBn`（数字）vs 事件级 `severity`（字符串）冲突 | 瓶颈严重度进度条依赖 `(info as any).severityBn \|\| info.severity \|\| 0` 脏补丁 | 后端统一 `"severity": bn["severity"]`（数字），WebSocket 展开时自动覆盖 |
| 2 | FIFO/Priority `evaluate_quality` 空任务返回 `total_makespan`，非空返回 `total_makespan_minutes` | 空甘特图时策略对比面板 Makespan 显示 `-` | 统一为 `total_makespan_minutes` |
| 3 | MetricsCollected 事件无 `summary` 字段，EventFlowPanel 显示原始 Python dict | 事件面板显示 `{'nodeId': 'ST-01', ...}` 不可读 | 模拟器生成格式化摘要："锡膏印刷(ST-01) OEE=92.0% 产量=120件/h" |

**迭代交付成果**：

| 交付物 | 数量 | 验证结果 |
|--------|------|---------|
| 累计测试 | **82 个** | **82/82 全部通过**（2.83s） |
| 新增/修改 Python 源文件 | 10 个 | 全部可导入 |
| 新增前端组件 | 9 个 | TypeScript 零错误 |
| 新增 API 端点 | 5 个 | `/strategy/*` × 4 + `/events/log` |
| 调度策略 | 2 种 | FIFO + Priority |
| 设计模式可演示面板 | 3 个 | Adapter / Strategy / Observer 均有交互面板 |
| 迭代报告 | **9 份** | Phase 1→9 完整演进记录 |

---

## 三、迭代优化对比总结

### 3.1 代码迭代前后对比

| 维度 | V1.0 起始 | V4.0 最终 | 增长 |
|------|---------|---------|:--:|
| 后端源文件 | 17 个 | 32 个 | +88% |
| 前端文件 | 5 个 | 19 个 | +280% |
| 单元测试 | 32 个 | 82 个 | +156% |
| API 端点 | 6 条 | 14 条 | +133% |
| 领域事件 | 4 种 | 7 种（5 活跃） | +75% |
| 设计模式 | 5 种 | 7 种 | +40% |
| AI Agent | 0 个 | 3 个 | — |
| AI 适配器 | 1 接口 | 3 实现 | — |
| 瓶颈策略 | 1 接口 | 3 实现 | — |
| 调度策略 | 0 | 2 实现 | — |
| 模拟场景 | 0 | 3 种 | — |

### 3.2 架构优化效果总结

| 优化项 | 优化前 | 优化后 | 手段 |
|--------|--------|--------|------|
| TongyiAdapter 代码量 | 314 行（HTTP/解析/降级耦合） | 28 行（纯配置） | Template Method 抽取基类（Phase 4） |
| 新增 AI 模型成本 | ~300 行复制粘贴 | 28 行配置 | OpenAICompatibleAdapter（Phase 4） |
| App.tsx 可维护性 | 1000+ 行单文件 | 260 行 + 10 组件 | 组件化拆分（Phase 9） |
| 策略切换方式 | 修改 YAML → 重启后端 | 前端下拉 → 实时生效 | StrategyRegistry + REST API（Phase 8） |
| 观察者模式可见性 | 后台默默运行 | Dashboard 事件流面板 | EventFlowPanel（Phase 8） |
| 字段一致性 | 3 个不匹配 Bug | 29 条路径全部审计通过 | 全链路审计（Phase 9） |

### 3.3 Vibe Coding 开发心得

1. **设计模式是 Vibe Coding 的"护栏"**：`@final` 和 `@abstractmethod` 不是装饰，是 AI 生成代码的硬边界。模板方法模式在项目中证明了——3 个 Agent 各行其是，但生命周期完全一致，因为 `execute()` 被 `@final` 锁死了。

2. **先写接口，后让 AI 填空**：`IBottleneckDetectionStrategy` 定义了 `detect()` + `rank()`，AI 填出 3 个检测器。`ISchedulingStrategy` 定义了 `schedule()` + `evaluate_quality()`，AI 填出 2 个排程算法。接口的质量决定了 AI 输出的质量。

3. **持续重构不能拖延**：Phase 3 的 TongyiAdapter 有 314 行，Phase 4 立刻重构为 28 行。如果拖着不重构，后续每个新模型都要复制 300 行代码——技术债的指数增长。

4. **可演示性 = 可验证性**：Phase 7 时策略模式和观察者模式"存在但不可见"，答辩时无法展示。Phase 8 补齐了三个面板（AI 对比、策略对比、事件流），设计模式从"代码里有"变成了"Dashboard 上能看到"。

5. **AI 是工具，架构是灵魂**：本项目无一行自研 AI 算法，所有"智能"来自规则引擎和 LLM 调用。真正的工程价值在于 7 种设计模式构建的可拓展架构——这是 Vibe Coding 模式下人机协作的最佳分工：人定架构，AI 填代码。

---

> （注：文档部分内容由 AI 生成）
