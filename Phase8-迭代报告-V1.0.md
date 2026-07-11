# Phase 8 迭代报告 — V1.0 设计模式可演示性增强

**项目名称**：AI Agent 工业生产流程智能优化与调度系统

**开发模式**：Vibe Coding AI 辅助沉浸式迭代开发

**开发核心**：策略模式运行时切换与对比、观察者模式事件总线监控面板、PrioritySchedulingStrategy、StrategyRegistry

**核心目标**：让策略模式和观察者模式在 Dashboard 上"看得见、切得动、比得了"——解决前序 Phase 中这两种模式只有代码实现、缺乏交互演示的问题。

---

## 一、迭代日志

### 8.1 迭代 V8.0 设计模式可演示性增强

**迭代周期**：2026-07-09 ～ 2026-07-10（2 天）

**迭代目标**：
- 实现 StrategyRegistry 统一策略注册与运行时切换
- 实现 PrioritySchedulingStrategy（第二套调度策略，与 FIFO 形成对比）
- 新增策略 REST 端点（状态查询 / 瓶颈策略切换 / 调度策略切换 / 策略对比）
- 实现 EventFlowPanel 事件总线实时监控面板（观察者模式可视化）
- 新增 GET /events/log 端点（事件历史查询）
- 前端添加策略状态栏 + 策略对比面板
- 让三种设计模式都有 Dashboard 可见的交互面板

**本次开发内容**：

#### 1. StrategyRegistry — 策略注册表（~140 行）

| 文件 | 行数 |
|------|------|
| `strategies/registry.py` | ~140 |

**核心设计**：

```
StrategyRegistry
├── _bottleneck_strategies: dict    ← 3 种瓶颈检测策略
├── _scheduling_strategies: dict    ← 2 种调度策略
├── set_active_bottleneck(name)     ← 运行时热切换
├── set_active_scheduling(name)     ← 运行时热切换
├── get_active_bottleneck()         ← 获取当前活跃策略
├── get_active_scheduling()         ← 获取当前活跃策略
└── get_status()                    ← 完整状态（用于前端渲染）
```

**设计要点**：
- 注册时自动设置首个注册策略为默认活跃
- 切换不存在的策略名抛出 `ValueError` 并列出可用策略
- `get_status()` 返回 `{bottleneck: {active, available[]}, scheduling: {active, available[]}}` 供前端渲染

与 AI 适配器的 `/ai/switch` + `/ai/compare` 形成对称设计：
- Adapter 模式 → `/ai/switch` + `/ai/compare`
- Strategy 模式 → `/strategy/*/switch` + `/strategy/compare`

#### 2. PrioritySchedulingStrategy — 优先级排程（~130 行）

| 文件 | 实现接口 | 行数 |
|------|---------|------|
| `strategies/scheduling/priority_strategy.py` | ISchedulingStrategy | ~130 |

**与 FIFO 的对比**（演示策略模式的核心价值——换算法不改架构）：

| 维度 | FIFO | Priority |
|------|------|---------|
| 排序规则 | 按创建时间升序 | 按优先级降序 → 同优先级按数量降序 |
| 首单 | PCB-A100（先到） | PCB-B200（高优先级 priority=1） |
| 质量指标 | 交期+负载+完工时间 | 交期+负载+完工时间+**优先级优先率** |

**排序核心**：
```python
sorted_orders = sorted(orders, key=lambda o: (
    -getattr(o, "priority", 0),    # 优先级降序
    -getattr(o, "quantity", 0),    # 数量降序
))
```

**新增质量维度**：`priority_first_ratio` — 高优先级订单是否真正排在前面（0~1，越高越好）

#### 3. 策略 REST 端点（app.py 新增 4 个端点）

| 端点 | 方法 | 功能 |
|------|------|------|
| `/strategy/status` | GET | 查询当前活跃策略 + 所有可用策略列表 |
| `/strategy/bottleneck/switch` | POST | 运行时切换瓶颈检测策略（无需重启） |
| `/strategy/scheduling/switch` | POST | 运行时切换调度策略 + 触发立即重排程 |
| `/strategy/compare` | POST | 所有瓶颈策略 + 所有调度策略并排对比 |

**切换流程**：
```
前端 Select 选择 "优先级排程"
  → POST /strategy/scheduling/switch {"strategy": "priority"}
  → registry.set_active_scheduling("priority")
  → 更新 ScheduleAgent._scheduling_strategy 引用
  → 触发 schedule_cycle() 立即重排程
  → 前端甘特图更新为首单 PCB-B200
```

**对比返回格式**：
```json
{
  "station_count": 3,
  "bottleneck_comparison": {
    "throughput-detector": {"display_name": "吞吐量检测", "bottleneck_count": 1, "top_bottleneck": {...}, "elapsed_ms": 0.2},
    "queue-length-detector": {...},
    "utilization-detector": {...}
  },
  "scheduling_comparison": {
    "fifo": {"display_name": "先入先出排程", "task_count": 6, "first_order": "PCB-A100", "quality": {...}},
    "priority": {"display_name": "优先级排程", "task_count": 6, "first_order": "PCB-B200", "quality": {...}}
  }
}
```

#### 4. 前端策略面板

**新增文件**：

| 文件 | 行数 | 功能 |
|------|------|------|
| `frontend/src/stores/strategy-store.ts` | ~55 | Zustand 策略状态管理 |
| `frontend/src/components/StrategyPanel.tsx` | ~180 | StrategyStatusBar + StrategyComparePanel |

**StrategyStatusBar**：
- 双栏布局：瓶颈检测 ｜ 调度策略
- 各自带 Select 下拉框 + 可用策略列表
- 切换时自动调用 REST 端点 + 刷新状态

**StrategyComparePanel**：
- "执行策略对比"按钮 → `POST /strategy/compare`
- 瓶颈对比：三栏并排，展示每种策略是否检测到瓶颈 + 根因
- 调度对比：双栏并排，展示 FIFO vs Priority 的首单差异 + Makespan 差异

#### 5. EventFlowPanel — 观察者模式可演示化

**新增文件**：

| 文件 | 行数 | 功能 |
|------|------|------|
| `frontend/src/stores/event-store.ts` | ~50 | Zustand 事件流状态管理 |
| `frontend/src/components/EventFlowPanel.tsx` | ~90 | 事件总线实时监控面板 |
| `GET /events/log`（app.py 新增） | ~35 | 事件历史查询端点 |

**EventFlowPanel 展示内容**：
- 事件类型统计 Tag 行：`📊 Metrics:24 ⚠ Anomaly:5 🔍 Bottleneck:3 💡 Optim:2 📅 Schedule:2`
- 实时事件流（最新 20 条，最新 3 条蓝色高亮 + 🔵闪烁标记）
- 每条事件显示：时间戳 → 类型彩色 Tag → 发布者来源 → 摘要
- "发布者来源"列直接展示 Observer 模式的解耦链路：
  ```
  20:43:45  📊 MetricsCollected        ← ProductionSimulator
  20:43:45  ⚠️ AnomalyDetected         ← monitor-001
  20:43:45  🔍 BottleneckDetected      ← monitor-001
  20:43:45  💡 OptimizationProposed    ← optim-001
  20:43:45  📅 ScheduleChanged         ← sched-001
  ```

**数据加载**：
1. 页面加载 → `GET /events/log?limit=50` → 获取历史事件初始化
2. WebSocket `"*"` 订阅 → 新事件实时推送到面板顶部

#### 6. MetricsCollected 事件摘要优化

**问题**：事件流面板中 MetricsCollected 事件的 summary 字段为空，显示为原始 Python dict。

**修复**（`production_simulator.py`）：
```python
payload={
    "nodeId": snapshot.node_id,
    ...
    "summary": (
        f"{station_name}({snapshot.node_id}) "
        f"OEE={snapshot.oee:.1%} "
        f"产量={snapshot.throughput:.0f}件/h "
        f"不良率={snapshot.defect_rate:.2%}"
    ),
}
```

现在事件流面板中每条 MetricsCollected 显示为：
```
20:43:45  📊 MetricsCollected ← ProductionSimulator  锡膏印刷(ST-01) OEE=92.0% 产量=120件/h 不良率=1.50%
```

#### 7. 测试结果

**82/82 全部通过**（新增 `test_strategy_registry.py` 包含 StrategyRegistry + PrioritySchedulingStrategy + FIFO 对比测试）

端到端验证：
```
Strategy Registry: 3 bottleneck + 2 scheduling strategies registered
Strategy Switch: throughput-detector → queue-length-detector ✓
Priority vs FIFO: same orders, different task order ✓
  FIFO: first=PCB-A100, makespan=8.3min
  Priority: first=PCB-B200, makespan=6.3min
Event Log: 7 events published per cycle ✓
EventFlowPanel: real-time push via WebSocket "*" ✓
```

#### 8. 代码变更统计

| 文件 | 变更 | 行数 |
|------|------|:--:|
| `strategies/registry.py` | 新增 | +140 |
| `strategies/scheduling/priority_strategy.py` | 新增 | +130 |
| `infrastructure/datasource/production_simulator.py` | 修改 | +10 |
| `app.py` | 修改 | +100 |
| `frontend/src/stores/strategy-store.ts` | 新增 | +55 |
| `frontend/src/stores/event-store.ts` | 新增 | +50 |
| `frontend/src/components/StrategyPanel.tsx` | 新增 | +180 |
| `frontend/src/components/EventFlowPanel.tsx` | 新增 | +90 |
| `frontend/src/components/types.ts` | 新增 | +120 |
| `tests/unit/test_strategy_registry.py` | 新增 | +200 |
| **合计** | **10 文件** | **~1,075 行** |

---

## 二、设计模式可演示性对比

| 模式 | Phase 7 之前 | Phase 8 之后 |
|------|-------------|-------------|
| **Adapter** | ✅ 已有 `/ai/switch` + `/ai/compare` + AI 状态栏 | （不变） |
| **Strategy** | ❌ 硬编码在 app.py，无切换能力 | ✅ `/strategy/bottleneck/switch` + `/strategy/scheduling/switch` + `/strategy/compare` + 策略状态栏 |
| **Observer** | ❌ 默默在后台运行，Dashboard 上看不到 | ✅ EventFlowPanel 实时监控 + `/events/log` 历史查询 |

**三种模式都有了 Dashboard 可见的交互面板**：

| 模式 | 面板组件 | 交互能力 |
|------|---------|---------|
| **Adapter** | AI 状态栏 + AI 对比面板 | 运行时切换 + 三方对比 |
| **Strategy** | 策略状态栏 + 策略对比面板 | 运行时切换 + 全部对比 |
| **Observer** | 事件流监控面板 | 实时展示 + 发布者链路追踪 |

---

## 三、选题设计模式 — Phase 8 新增覆盖

| 模式 | Phase 8 新增应用 | 效果 |
|------|-------------|------|
| **Strategy** | `PrioritySchedulingStrategy`（第二套调度策略） | 两套调度策略可运行时切换 + 对比 |
| **Strategy** | `StrategyRegistry`（集中管理 + 热切换） | 策略注册/查询/切换统一入口 |
| **Observer** | `EventFlowPanel` + `GET /events/log` | 事件总线可视化，发布-订阅链路可追踪 |
| **Factory** | `app.py` 中策略工厂逻辑 | 策略创建与配置解耦 |

---

> **Phase 8 完成。三种核心设计模式（Adapter / Strategy / Observer）均具备运行时切换与对比演示能力。**
> **项目从"代码里有设计模式"升级为"Dashboard 上能看到设计模式在工作"。**
