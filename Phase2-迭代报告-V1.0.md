# Phase 2 迭代报告 — V1.0 监控闭环阶段

**项目名称**：AI Agent 工业生产流程智能优化与调度系统

**开发模式**：Vibe Coding AI 辅助沉浸式迭代开发

**开发核心**：端到端数据管道、MonitorAgent 实现、AI Adapter 对接、生产模拟器

**特别注意**：前后端数据格式不匹配问题
---

## 一、迭代日志

### 3.1 迭代 V2.0 监控闭环阶段

**迭代周期**：2026-06-17（1 天）

**迭代目标**：
- 实现 ProductionSimulator 产线数据模拟器（替代真实 MES/SCADA）
- 实现 MockAdapter（AI 适配器的 MVP 实现）
- 实现 ThroughputDetector（Strategy 模式首个具体策略）
- 实现 MonitorAgent（继承 BaseAgent，填充 4 个抽象槽位）
- 串联端到端数据管道：Simulator → MonitorAgent → EventBus → WebSocket → Dashboard
- 编写单元测试覆盖全部新增模块
- 确保后端可运行、前端可构建、一键脚本可启动

**本次开发内容**：

#### 1. 开发环境重建（前置工作）
- 安装 Node.js 24.16.0 LTS（`winget install OpenJS.NodeJS.LTS`）
- 创建 backend/.venv 虚拟环境（Python 3.14.6）
- 安装全部后端依赖：FastAPI 0.137.1、Uvicorn 0.49.0、PyYAML 6.0.3、Pydantic 2.13.4、APScheduler 3.11.2
- 安装开发依赖：pytest 9.1.0、pytest-asyncio 1.4.0、structlog 26.1.0
- 安装前端依赖：npm install（216 packages, 0 vulnerabilities）
- 配置 `~/.bashrc`（Node.js PATH + 项目便捷别名）
- 配置 `.vscode/settings.json`（终端集成、Python 解释器、pytest）
- 修复 `pyproject.toml`：添加 `[tool.pytest.ini_options] pythonpath = ["src"]`
- 修复 `start-dev.sh`：添加 Node.js PATH 自动注入

#### 2. ProductionSimulator 实现（221 行）

| 文件 | 实现接口 | 行数 |
|------|---------|------|
| `infrastructure/datasource/production_simulator.py` | DataSource | ~220 |

**核心设计**：
- 实现 DataSource 接口的 3 个抽象方法（get_latest_metrics / get_all_metrics / get_historical_metrics）
- 每 `tick()` 调用生成一轮工位 MetricsSnapshot 数据
- 支持 2 种演示场景（YAML 配置切换，无需改代码）：
  - `normal-operation`：所有工位正常运行（OEE 85%~98%，不良率 0.5%~2.5%）
  - `bottleneck-scenario`：ST-02（高速贴片）性能下降（OEE 55%~72%，吞吐量降至 60%，不良率 3%~8%）
- 设备状态概率分布：95% running / 3% idle / 2% maintenance
- 可复现随机（seed 参数），保证测试一致性
- 每 tick 自动发布 `MetricsCollected` 事件到 EventBus
- 指标写入全局 `metrics_store`（InMemoryStore 单例）

#### 3. MockAdapter 实现（231 行）

| 文件 | 实现接口 | 行数 |
|------|---------|------|
| `infrastructure/ai/mock_adapter.py` | AIAdapter | ~230 |

**核心设计**：
- 实现 AIAdapter 的 5 个抽象方法，MVP 聚焦 `detect_anomaly`
- 基于阈值的规则引擎（非真实 LLM 调用）：
  - OEE 检查：< critical 阈值 → critical 告警，< warn 阈值 → warn 告警
  - 不良率检查：> critical 阈值 → critical 告警，> warn 阈值 → warn 告警
  - 在制品检查：WIP > 8 件 → info 告警
  - 设备状态检查：maintenance → critical，idle → warn
- 阈值从 YAML 配置读取，支持热切换
- `overall_status` 取所有异常中最高严重级别
- Post-MVP 方法（recommend_optimization / optimize_schedule / analyze_metrics / chat）返回占位结果

#### 4. ThroughputDetector 实现（125 行）

| 文件 | 实现接口 | 行数 |
|------|---------|------|
| `strategies/bottleneck/throughput_detector.py` | IBottleneckDetectionStrategy | ~125 |

**核心设计**：
- 实现 Strategy 模式的首个具体策略
- 瓶颈判定：找出产线中吞吐量最低的工位
- 严重度公式：`severity = (max_throughput - station_throughput) / max_throughput`
- `min_severity_threshold` 参数过滤微小差异（默认 5%）
- 根因推断（`_diagnose_cause`）：基于 OEE / 利用率 / 不良率 / 设备状态自动描述
- `rank()` 按严重度降序排列

#### 5. MonitorAgent 实现（295 行）

| 文件 | 继承父类 | 行数 |
|------|---------|------|
| `agents/monitor_agent.py` | BaseAgent（Template Method） | ~295 |

**核心设计**：
- 继承 BaseAgent，仅实现 4 个抽象槽位 + 1 个钩子方法
- 生命周期由 `@final execute()` 管理，无需关心流程控制

| 槽位 | 功能 | 输入 | 输出 |
|------|------|------|------|
| `perceive()` | 从 DataSource 拉取工位指标 | AgentContext | `{"stations": [MetricsSnapshot], ...}` |
| `analyze()` | 调用 MockAdapter 异常检测 + ThroughputDetector 瓶颈检测 | perceive 输出 | `{"anomaly_report": dict, "bottlenecks": [...]}` |
| `decide()` | 告警分级 + 冷却过滤 + 生成决策摘要 | analyze 输出 | `{"severity": str, "alerts": [...], "bottlenecks": [...]}` |
| `act()` | 通过 EventBus 发布 AnomalyDetected 事件 | decide 输出 | `{"published_events": int, "event_ids": [...]}` |

**内建能力**：
- **告警冷却**：同一工位同一指标 15 分钟内不重复告警（可配置 `cooldown_seconds`）
- **双维度分析**：AI 阈值检查 + Strategy 瓶颈检测并行
- **优雅降级**：EventBus 为空时不崩溃，仅记录警告日志
- **审计追踪**：BaseAgent 自动记录每次执行的完整审计链

#### 6. 端到端管道串联（app.py 重写）

**数据流**：
```
APScheduler (每 30s)
  └─ monitor_cycle()
       ├─ ProductionSimulator.tick()
       │    ├─ 生成 3 个工位的 MetricsSnapshot
       │    ├─ 写入 metrics_store
       │    └─ 发布 MetricsCollected 事件
       └─ MonitorAgent.execute(context)
            ├─ perceive() → 从 DataSource 拉取指标
            ├─ analyze() → MockAdapter.detect_anomaly() + ThroughputDetector.detect()
            ├─ decide() → 告警分级 + 冷却过滤
            ├─ ApprovalGate.review() → 自动审批（低风险）
            └─ act() → 发布 AnomalyDetected 事件
                 └─ EventBus → WebSocket → Dashboard 实时更新
```

**Lifespan 管理**：
- 加载 YAML 配置 → 创建所有组件 → 启动 APScheduler → 立即执行首次 cycle
- 关闭时优雅停止 Scheduler

#### 7. 单元测试（36 个新测试）

| 测试文件 | 测试数 | 覆盖范围 |
|---------|--------|---------|
| `test_production_simulator.py` | 10 | tick 生成、指标范围、场景切换、种子复现、DataSource 接口 |
| `test_mock_adapter.py` | 10 | 正常/临界/预警阈值、多异常聚合、设备状态、摘要生成、Post-MVP 占位 |
| `test_throughput_detector.py` | 8 | 瓶颈检测、无瓶颈场景、微小差异过滤、空输入、零吞吐量、排序、根因诊断 |
| `test_monitor_agent.py` | 9 | 完整生命周期、4 槽位独立测试、事件发布、无 EventBus 降级、冷却机制、审计追踪 |

**测试结果**：**68/68 全部通过**（Phase 1: 32 + Phase 2: 36），执行时间 2.53s

#### 8. 前端保持兼容
- Dashboard 无需修改（WebSocket 协议不变）
- `MetricsCollected` 和 `AnomalyDetected` 事件格式与前端 Zustand store 接口完全匹配
- 前端构建验证通过（`npm run build` 成功，dist/ 输出正常）

**存在问题与缺陷**：

1. **Windows 控制台 GBK 编码问题**
   - Python print 输出中文时 `UnicodeEncodeError: 'gbk' codec can't encode character`
   - 不影响系统运行逻辑，仅影响终端日志显示
   - **临时方案**：使用英文日志或设置 `PYTHONIOENCODING=utf-8`

2. **全局 metrics_store 单例污染**
   - `InMemoryStore` 是模块级单例，多个测试间共享状态
   - **解决方案**：在 test fixture 中调用 `metrics_store.clear()` 重置

3. **APScheduler 使用 interval 模式**
   - 配置文件中 cron 表达式 `*/30 * * * * *` 未直接使用
   - 实际使用 `interval seconds=tick_interval`（从 YAML 读取，默认 30s）
   - **原因**：APScheduler CronTrigger 语法与标准 cron 略有差异，interval 更简单可靠

4. **MonitorAgent 的 perceive 依赖 DataSource 已填充数据**
   - 如果 Simulator 先于 MonitorAgent 启动但尚未执行首次 tick，perceive 返回零值快照
   - 当前通过 lifespan 中立即执行首次 `monitor_cycle()` 解决

5. **MockAdapter 是纯规则引擎**
   - 不调用真实大模型，阈值检查逻辑较简单
   - 演示用途充分，但真正的 AI 异常检测能力需 TongyiAdapter 实现

**迭代交付成果**：

| 交付物 | 数量 | 验证结果 |
|--------|------|---------|
| 新增 Python 源文件 | 4 个 | 全部可导入、可运行 |
| 重写 Python 源文件 | 1 个（app.py） | 应用工厂正常启动 |
| 新增单元测试 | 36 个 | **36/36 全部通过** |
| 累计单元测试 | **68 个** | **68/68 全部通过**（2.53s）|
| 端到端验证 | 1 条管道 | Simulator → Agent → EventBus 完整链路跑通 |
| 设计模式新增应用 | 3 处 | Strategy (ThroughputDetector) · Adapter (MockAdapter) · Template Method (MonitorAgent) |
| 配置文件修改 | 2 个 | pyproject.toml（pytest pythonpath）· start-dev.sh（Node.js PATH）|
| 新增环境配置 | 3 个 | ~/.bashrc · .vscode/settings.json · npm cache |

**Phase 2 新增代码量**：

| 类别 | 文件数 | 总行数 |
|------|--------|--------|
| 生产代码 | 5 | ~1,116 行 |
| 测试代码 | 4 | ~714 行 |
| **合计** | **9** | **~1,830 行** |

**设计模式覆盖矩阵（Phase 2 新增）**：

| 模式 | 应用位置 | 关键约束 | 代码行数 |
|------|---------|---------|---------|
| **Template Method** | `agents/monitor_agent.py` | 继承 BaseAgent，仅实现 4 个抽象槽位 | ~295 |
| **Strategy** | `strategies/bottleneck/throughput_detector.py` | IBottleneckDetectionStrategy 首个具体实现 | ~125 |
| **Adapter** | `infrastructure/ai/mock_adapter.py` | AIAdapter 接口的 Mock 实现 | ~230 |
| **Adapter** | `infrastructure/datasource/production_simulator.py` | DataSource 接口的模拟器实现 | ~220 |
| **Observer** | `app.py`（事件管道） | Simulator/MonitorAgent → EventBus → WebSocket | ~244 |

**累计设计模式覆盖（Phase 1 + Phase 2）**：

| 模式 | 应用位置 | 状态 |
|------|---------|:--:|
| Template Method | `base_agent.py` + `monitor_agent.py` | ✅ 接口 + 实现 |
| Strategy | `strategies/bottleneck/` + `throughput_detector.py` | ✅ 接口 + 首个策略 |
| Composite | `domain/nodes/production_node.py` | ✅ 完整 |
| Observer | `infrastructure/event_bus/event_bus.py` + `app.py` 管道 | ✅ 完整 |
| Chain of Responsibility | `agents/approval_gate.py` | ✅ 完整（MVP 自动审批）|
| Adapter | `base_adapter.py` + `mock_adapter.py` + `datasource/base.py` + `production_simulator.py` | ✅ 接口 + 实现 |

**验证命令**：
```bash
# 单元测试
cd backend && source .venv/Scripts/activate && pytest tests/unit/ -v

# 后端启动（含数据管道）
cd backend && source .venv/Scripts/activate && python -m uvicorn src.main:app --reload --host 0.0.0.0 --port 8000

# 前端构建
cd frontend && npm run build

# 一键启动
bash start-dev.sh
```

**启动后验证**：
- 访问 `http://localhost:8000/health` → `{"status":"ok","version":"0.2.0","phase":"Phase 2"}`
- 访问 `http://localhost:5173` → Dashboard 显示实时工位指标和告警流
- WebSocket 连接 `ws://localhost:8000/ws` → 接收 AnomalyDetected 事件推送

---

> **下一步**：进入 Phase 3（可选扩展），实现 TongyiAdapter（通义千问）真实 AI 调用、normal-operation 场景演示、Dashboard 瓶颈可视化增强。或直接进入课程设计报告撰写阶段。
