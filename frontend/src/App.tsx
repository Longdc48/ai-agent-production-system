/**
 * Phase 5 Dashboard — AI 增强工厂监控面板
 *
 * 功能:
 * - 工位实时指标表格 (Ant Design Table)
 * - 产线瓶颈可视化 + AI 优化建议 (Bottleneck Card)
 * - 实时告警流 + AI 来源标记 (Ant Design Timeline)
 * - AI 模型实时热切换 (Select → /ai/switch)
 * - AI 状态栏（当前模型 / 分析耗时）
 * - WebSocket 实时推送 (useWebSocket hook)
 * - Zustand 状态管理
 */

import { useEffect, useState, useCallback } from 'react';
import {
  Table, Timeline, Tag, Card, Typography, Layout, Space,
  Progress, Row, Col, Select, List, message, Badge, Tabs, Button,
} from 'antd';
import {
  WarningOutlined,
  CheckCircleOutlined,
  CloseCircleOutlined,
  SyncOutlined,
  AlertOutlined,
  DashboardOutlined,
  RobotOutlined,
  BulbOutlined,
  ThunderboltOutlined,
  SettingOutlined,
  TrophyOutlined,
  ScheduleOutlined,
  ArrowUpOutlined,
  ArrowDownOutlined,
  MinusOutlined,
} from '@ant-design/icons';
import { useMetricsStore } from './stores/metrics-store';
import type { MetricsEntry } from './stores/metrics-store';
import { useAlertStore } from './stores/alert-store';
import type { AlertEntry } from './stores/alert-store';
import { useBottleneckStore } from './stores/bottleneck-store';
import type { BottleneckInfo } from './stores/bottleneck-store';
import { useOptimizationStore } from './stores/optimization-store';
import type { OptimizationInfo, OptimizationScheme } from './stores/optimization-store';
import { useScheduleStore } from './stores/schedule-store';
import type { ScheduleInfo, ScheduleTask } from './stores/schedule-store';
import { useWebSocket } from './hooks/useWebSocket';

const { Header, Content } = Layout;
const { Title, Text } = Typography;

// ============================================================
//  AI Model Selector
// ============================================================

const AI_MODELS = [
  { value: 'mock', label: 'Mock（规则引擎）' },
  { value: 'tongyi', label: '通义千问（Qwen）' },
  { value: 'deepseek', label: 'DeepSeek' },
];

// ============================================================
//  Columns
// ============================================================

function makeColumns(trendMap: Record<string, 'up' | 'down' | 'flat'>) {
  return [
    { title: '工位 ID', dataIndex: 'nodeId', key: 'nodeId', width: 100 },
    {
      title: 'OEE',
      dataIndex: 'oee',
      key: 'oee',
      render: (v: number, record: any) => {
        const color = v >= 0.85 ? '#52c41a' : v >= 0.70 ? '#faad14' : '#f5222d';
        const trend = trendMap[record.nodeId] || 'flat';
        const arrow = trend === 'up' ? <ArrowUpOutlined style={{ color: '#52c41a', marginLeft: 4 }} />
          : trend === 'down' ? <ArrowDownOutlined style={{ color: '#f5222d', marginLeft: 4 }} />
          : <MinusOutlined style={{ color: '#999', marginLeft: 4 }} />;
        return <span><Tag color={color}>{(v * 100).toFixed(1)}%</Tag>{arrow}</span>;
      },
    },
    {
      title: '吞吐量',
      dataIndex: 'throughput',
      key: 'throughput',
      render: (v: number) => `${v.toFixed(0)} 件/h`,
    },
    {
      title: '利用率',
      dataIndex: 'utilization',
      key: 'utilization',
      render: (v: number) => `${(v * 100).toFixed(1)}%`,
    },
    {
      title: '不良率',
      dataIndex: 'defectRate',
      key: 'defectRate',
      render: (v: number) => {
        const color = v <= 0.02 ? 'green' : v <= 0.05 ? 'orange' : 'red';
        return <Tag color={color}>{(v * 100).toFixed(2)}%</Tag>;
      },
    },
    { title: '在制品', dataIndex: 'wip', key: 'wip' },
  ];
}

// ============================================================
//  Severity helpers
// ============================================================

function severityIcon(severity: string) {
  switch (severity) {
    case 'critical': return <CloseCircleOutlined style={{ color: '#f5222d' }} />;
    case 'warn': return <WarningOutlined style={{ color: '#faad14' }} />;
    default: return <CheckCircleOutlined style={{ color: '#1890ff' }} />;
  }
}

function severityColor(severity: string) {
  switch (severity) {
    case 'critical': return 'red';
    case 'warn': return 'orange';
    default: return 'blue';
  }
}

// ============================================================
//  AI Provider Tag
// ============================================================

function aiProviderTag(provider: string | undefined, analyzed: boolean | undefined) {
  if (!provider || provider === 'MockAdapter') {
    return <Tag icon={<SettingOutlined />} color="default">规则引擎</Tag>;
  }
  if (!analyzed) {
    return <Tag icon={<SettingOutlined />} color="warning">规则引擎（降级）</Tag>;
  }
  const color = provider.includes('DeepSeek') ? 'purple' : 'geekblue';
  return <Tag icon={<RobotOutlined />} color={color}>{provider}</Tag>;
}

// ============================================================
//  AI Status Bar
// ============================================================

function AIStatusBar({
  aiModel, aiProvider, aiAnalyzed, switching,
}: {
  aiModel: string;
  aiProvider: string;
  aiAnalyzed: boolean;
  switching: boolean;
}) {
  const isAI = aiProvider && aiProvider !== 'MockAdapter';
  const statusColor = switching ? 'processing' : isAI ? 'success' : 'warning';
  const statusText = switching
    ? '切换中...'
    : isAI && aiAnalyzed
      ? `AI 在线 — ${aiProvider}`
      : '规则引擎运行中';

  return (
    <Card size="small" style={{ marginBottom: 16, background: '#fafafa' }}>
      <Row gutter={16} align="middle">
        <Col>
          <Badge status={statusColor as any} />
          <Space size="middle">
            <Text strong>AI 引擎:</Text>
            <Tag icon={isAI ? <RobotOutlined /> : <SettingOutlined />} color={isAI ? 'blue' : 'default'}>
              {aiModel}
            </Tag>
            <Text type="secondary">{statusText}</Text>
            {isAI && aiAnalyzed && (
              <Tag icon={<ThunderboltOutlined />} color="green">AI 增强分析</Tag>
            )}
            {!isAI && (
              <Text type="secondary" style={{ fontSize: 12 }}>
                设置 API Key 后自动启用 AI 分析
              </Text>
            )}
          </Space>
        </Col>
      </Row>
    </Card>
  );
}

// ============================================================
//  Bottleneck Card with Optimizations
// ============================================================

function BottleneckCard({
  info, optimizations,
}: {
  info: BottleneckInfo | null;
  optimizations?: string[];
}) {
  if (!info) {
    return (
      <Card title={<span><DashboardOutlined /> 产线瓶颈</span>} style={{ marginBottom: 16 }}>
        <Text type="secondary">暂无瓶颈 — 所有工位产能均衡</Text>
      </Card>
    );
  }

  // severityBn = 瓶颈严重度（避免与事件级 severity 字段冲突）
  const bnSeverity = (info as any).severityBn || info.severity || 0;
  const severityPercent = Math.round((typeof bnSeverity === 'number' ? bnSeverity : 0) * 100);
  const sevColor = severityPercent > 30 ? 'exception' : severityPercent > 15 ? 'normal' : 'success';

  return (
    <Card
      title={<span><AlertOutlined /> 产线瓶颈</span>}
      style={{ marginBottom: 16 }}
      extra={
        <Space>
          {info.aiProvider && aiProviderTag(info.aiProvider, info.aiAnalyzed as boolean)}
          <Tag color={severityPercent > 30 ? 'red' : severityPercent > 15 ? 'orange' : 'green'}>
            {severityPercent > 30 ? '严重' : severityPercent > 15 ? '关注' : '轻微'}
          </Tag>
        </Space>
      }
    >
      <Row gutter={24} align="middle">
        <Col span={6}>
          <Text strong>瓶颈工位</Text>
          <br />
          <Tag color="red" style={{ fontSize: 16, padding: '4px 12px', marginTop: 8 }}>
            {info.stationName || info.stationId}
          </Tag>
        </Col>
        <Col span={8}>
          <Text strong>严重程度</Text>
          <Progress
            percent={severityPercent}
            status={sevColor}
            format={() => `${severityPercent}%`}
            style={{ marginTop: 4 }}
          />
        </Col>
        <Col span={10}>
          <Text strong>根因分析</Text>
          <br />
          <Text type="secondary" style={{ fontSize: 13 }}>{info.cause || '未知'}</Text>
        </Col>
      </Row>

      {/* —— AI 优化建议（Phase 5 新增） —— */}
      {optimizations && optimizations.length > 0 && (
        <Card
          size="small"
          title={<span><BulbOutlined style={{ color: '#faad14' }} /> AI 优化建议</span>}
          style={{ marginTop: 16, background: '#fffbe6' }}
        >
          <List
            size="small"
            dataSource={optimizations}
            renderItem={(item: string, idx: number) => (
              <List.Item style={{ border: 'none', padding: '4px 0' }}>
                <Text>{idx + 1}. {item}</Text>
              </List.Item>
            )}
          />
        </Card>
      )}
    </Card>
  );
}

// ============================================================
//  Optimization Schemes Card (Phase 6)
// ============================================================

function OptimizationCard({ info }: { info: OptimizationInfo | null }) {
  if (!info || !info.schemes || info.schemes.length === 0) {
    return null;
  }

  const costColor = (v: number) => v <= 3 ? 'green' : v <= 6 ? 'orange' : 'red';
  const impactColor = (v: number) => v <= 3 ? 'default' : v <= 6 ? 'blue' : 'green';

  const tabItems = info.schemes.map((scheme: OptimizationScheme) => ({
    key: scheme.key,
    label: scheme.label,
    children: (
      <div>
        <Row gutter={16} style={{ marginBottom: 12 }}>
          <Col span={8}>
            <Text type="secondary">方案类型</Text>
            <br />
            <Text strong>{scheme.description}</Text>
          </Col>
          <Col span={4}>
            <Text type="secondary">预估成本</Text>
            <br />
            <Tag color={costColor(scheme.estimated_cost)}>
              {'💰'.repeat(scheme.estimated_cost)}
            </Tag>
          </Col>
          <Col span={4}>
            <Text type="secondary">预估效果</Text>
            <br />
            <Tag color={impactColor(scheme.estimated_impact)}>
              {'📈'.repeat(Math.min(scheme.estimated_impact, 5))}
            </Tag>
          </Col>
          <Col span={4}>
            <Text type="secondary">综合评分</Text>
            <br />
            <Progress
              percent={scheme.score * 10}
              size="small"
              format={() => `${scheme.score}`}
            />
          </Col>
          <Col span={4}>
            <Text type="secondary">来源</Text>
            <br />
            <Tag style={{ fontSize: 11 }}>{scheme.source}</Tag>
          </Col>
        </Row>
        <List
          size="small"
          dataSource={scheme.recommendations}
          renderItem={(item: string, _idx: number) => (
            <List.Item style={{ border: 'none', padding: '2px 0' }}>
              <BulbOutlined style={{ color: '#faad14', marginRight: 8 }} />
              <Text>{item}</Text>
            </List.Item>
          )}
        />
      </div>
    ),
  }));

  return (
    <Card
      title={<span><TrophyOutlined style={{ color: '#faad14' }} /> 流程优化方案对比</span>}
      style={{ marginBottom: 16 }}
      extra={
        <Tag color="blue">共 {info.totalSchemes} 套方案</Tag>
      }
    >
      <Text type="secondary" style={{ marginBottom: 12, display: 'block' }}>
        {info.summary}
      </Text>
      <Tabs items={tabItems} />
    </Card>
  );
}

// ============================================================
//  AI Compare Panel (Phase 8)
// ============================================================

function AIComparePanel() {
  const [loading, setLoading] = useState(false);
  const [results, setResults] = useState<Record<string, any> | null>(null);

  const handleCompare = () => {
    setLoading(true);
    fetch('http://localhost:8000/ai/compare', { method: 'POST' })
      .then(r => r.json())
      .then(data => { setResults(data.results); })
      .catch(() => message.error('对比请求失败'))
      .finally(() => setLoading(false));
  };

  return (
    <Card
      title={<span><RobotOutlined /> AI 模型对比分析</span>}
      style={{ marginBottom: 16 }}
      extra={
        <Button size="small" type="primary" loading={loading} onClick={handleCompare} icon={<ThunderboltOutlined />}>
          执行对比
        </Button>
      }
    >
      {!results ? (
        <Text type="secondary">点击"执行对比"按钮，查看规则引擎与 AI 模型对同一数据的分析差异</Text>
      ) : (
        <Row gutter={16}>
          {Object.entries(results).map(([name, info]: [string, any]) => {
            const isAI = info.ai_analyzed;
            const icon = name === 'mock' ? <SettingOutlined /> : <RobotOutlined />;
            return (
              <Col span={8} key={name}>
                <Card size="small" style={{ background: isAI ? '#f6ffed' : '#fafafa' }}>
                  <Space direction="vertical" style={{ width: '100%' }}>
                    <Space>
                      {icon}
                      <Text strong>{name === 'mock' ? '规则引擎' : name === 'tongyi' ? '通义千问' : 'DeepSeek'}</Text>
                      <Tag color={isAI ? 'green' : 'orange'}>{isAI ? 'AI 分析' : '规则降级'}</Tag>
                    </Space>
                    <Tag color={info.overall_status === 'normal' ? 'green' : info.overall_status === 'warn' ? 'orange' : 'red'}>
                      {info.overall_status}
                    </Tag>
                    <Text type="secondary" style={{ fontSize: 12 }}>异常数: {info.anomaly_count}</Text>
                    <Text type="secondary" style={{ fontSize: 12 }}>耗时: {info.elapsed_ms}ms</Text>
                    <Text style={{ fontSize: 12 }}>{info.summary}</Text>
                  </Space>
                </Card>
              </Col>
            );
          })}
        </Row>
      )}
    </Card>
  );
}

// ============================================================
//  Schedule Gantt (Phase 7)
// ============================================================

function ScheduleGantt({ info }: { info: ScheduleInfo | null }) {
  if (!info || !info.tasks || info.tasks.length === 0) {
    return (
      <Card title={<span><ScheduleOutlined /> 生产排程</span>} style={{ marginBottom: 16 }}>
        <Text type="secondary">等待排程数据...</Text>
      </Card>
    );
  }

  // 计算时间范围用于进度条
  const allStarts = info.tasks.map((t: ScheduleTask) => new Date(t.plannedStart).getTime());
  const allEnds = info.tasks.map((t: ScheduleTask) => new Date(t.plannedEnd).getTime());
  const minTime = Math.min(...allStarts);
  const maxTime = Math.max(...allEnds);
  const totalRange = maxTime - minTime || 1;

  // 按工位分组
  const stationGroups: Record<string, ScheduleTask[]> = {};
  info.tasks.forEach((t: ScheduleTask) => {
    if (!stationGroups[t.stationId]) stationGroups[t.stationId] = [];
    stationGroups[t.stationId].push(t);
  });

  const stationColors: Record<string, string> = {
    'ST-01': '#1890ff', 'ST-02': '#52c41a', 'ST-03': '#faad14',
  };

  return (
    <Card
      title={<span><ScheduleOutlined /> 生产排程甘特图</span>}
      style={{ marginBottom: 16 }}
      extra={
        <Space>
          <Tag color="blue">{info.scheduler}</Tag>
          <Tag>任务: {info.totalTasks}</Tag>
          <Tag color={info.quality?.score > 0.7 ? 'green' : 'orange'}>
            评分: {info.quality?.score?.toFixed(1) || '-'}
          </Tag>
        </Space>
      }
    >
      {Object.entries(stationGroups).map(([stationId, tasks]) => (
        <div key={stationId} style={{ marginBottom: 12 }}>
          <Row gutter={12} align="middle">
            <Col span={2}>
              <Tag color={stationColors[stationId] || '#999'}>{stationId}</Tag>
            </Col>
            <Col span={22}>
              <div style={{ position: 'relative', height: 28, background: '#f5f5f5', borderRadius: 4 }}>
                {tasks.map((t: ScheduleTask, _i: number) => {
                  const start = new Date(t.plannedStart).getTime();
                  const end = new Date(t.plannedEnd).getTime();
                  const left = ((start - minTime) / totalRange) * 100;
                  const width = Math.max(((end - start) / totalRange) * 100, 2);
                  return (
                    <div
                      key={t.taskId}
                      title={`${t.orderName} (${t.quantity}件, ${t.durationMinutes.toFixed(0)}min)`}
                      style={{
                        position: 'absolute',
                        left: `${left}%`,
                        width: `${width}%`,
                        height: '100%',
                        background: stationColors[stationId] || '#999',
                        borderRadius: 3,
                        opacity: 0.85,
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                        overflow: 'hidden',
                      }}
                    >
                      <Text style={{ color: '#fff', fontSize: 10, whiteSpace: 'nowrap' }}>
                        {t.orderId}
                      </Text>
                    </div>
                  );
                })}
              </div>
            </Col>
          </Row>
        </div>
      ))}

      <Row style={{ marginTop: 8 }}>
        <Col span={2} />
        <Col span={22}>
          <Text type="secondary" style={{ fontSize: 11 }}>
            时间轴 →
          </Text>
        </Col>
      </Row>
    </Card>
  );
}

// ============================================================
//  Dashboard
// ============================================================

function Dashboard() {
  const { metrics, updateMetrics } = useMetricsStore();
  const { alerts, addAlert, dismissAlert } = useAlertStore();
  const { current: bottleneck, updateBottleneck } = useBottleneckStore();
  const { current: optInfo, updateOptimization } = useOptimizationStore();
  const { current: scheduleInfo, updateSchedule } = useScheduleStore();

  const [aiModel, setAiModel] = useState('mock');
  const [switching, setSwitching] = useState(false);

  // WebSocket
  const wsUrl = `ws://${window.location.hostname}:8000/ws`;
  const { subscribe } = useWebSocket(wsUrl);

  // 从 WebSocket 事件中提取 AI 状态
  const [aiProvider, setAiProvider] = useState('');
  const [aiAnalyzed, setAiAnalyzed] = useState(false);
  const [optimizations, setOptimizations] = useState<string[]>([]);

  // 趋势追踪（Phase 8）
  const [trendMap, setTrendMap] = useState<Record<string, 'up' | 'down' | 'flat'>>({});

  useEffect(() => {
    const unsub1 = subscribe('MetricsCollected', (payload) => {
      const entry = payload as unknown as MetricsEntry;
      // 追踪 OEE 趋势
      setTrendMap(prev => {
        const prevOee = (prev as any)[`__oee_${entry.nodeId}`];
        (prev as any)[`__oee_${entry.nodeId}`] = entry.oee;
        const dir = prevOee === undefined ? 'flat'
          : entry.oee > prevOee + 0.02 ? 'up'
          : entry.oee < prevOee - 0.02 ? 'down' : 'flat';
        return { ...prev, [entry.nodeId]: dir };
      });
      updateMetrics(entry);
    });
    const unsub2 = subscribe('AnomalyDetected', (payload) => {
      addAlert(payload as unknown as AlertEntry);
      // 从告警中提取 AI 来源信息
      if ((payload as any).aiProvider) {
        setAiProvider((payload as any).aiProvider);
        setAiAnalyzed(!!(payload as any).aiAnalyzed);
      }
    });
    const unsub3 = subscribe('BottleneckDetected', (payload) => {
      updateBottleneck(payload as unknown as BottleneckInfo);
      if ((payload as any).aiProvider) {
        setAiProvider((payload as any).aiProvider);
        setAiAnalyzed(!!(payload as any).aiAnalyzed);
      }
      if ((payload as any).optimizations) {
        setOptimizations((payload as any).optimizations as string[]);
      }
    });
    const unsub4 = subscribe('OptimizationProposed', (payload) => {
      updateOptimization(payload as unknown as OptimizationInfo);
    });
    const unsub5 = subscribe('ScheduleChanged', (payload) => {
      updateSchedule(payload as unknown as ScheduleInfo);
    });
    return () => { unsub1(); unsub2(); unsub3(); unsub4(); unsub5(); };
  }, [subscribe, updateMetrics, addAlert, updateBottleneck, updateOptimization, updateSchedule]);

  // 加载当前 AI 模型
  useEffect(() => {
    fetch('http://localhost:8000/scenario/status')
      .then(r => r.json())
      .then(data => {
        if (data.adapter) setAiModel(data.adapter);
      })
      .catch(() => {});
  }, []);

  // 热切换 AI 模型
  const handleModelSwitch = useCallback((value: string) => {
    setSwitching(true);
    setAiModel(value);
    fetch('http://localhost:8000/ai/switch', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ adapter: value }),
    })
      .then(r => r.json())
      .then(data => {
        message.success(`AI 模型已切换至 ${data.adapter_class}（${data.model}）`);
        setAiProvider(data.adapter_class);
        setOptimizations([]);
      })
      .catch(() => message.error('切换失败'))
      .finally(() => setSwitching(false));
  }, []);

  return (
    <Layout style={{ minHeight: '100vh' }}>
      <Header style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', background: '#001529' }}>
        <Title level={4} style={{ color: '#fff', margin: 0 }}>
          🏭 SMT 产线监控面板
        </Title>
        <Space size="middle">
          {/* AI 模型实时切换 — Phase 5 */}
          <Space size={4}>
            <RobotOutlined style={{ color: switching ? '#faad14' : '#52c41a', fontSize: 16 }} />
            <Select
              value={aiModel}
              onChange={handleModelSwitch}
              size="small"
              style={{ width: 170 }}
              options={AI_MODELS}
              loading={switching}
              popupMatchSelectWidth={false}
            />
          </Space>
          <SyncOutlined spin style={{ color: '#52c41a' }} />
          <Text style={{ color: 'rgba(255,255,255,0.65)', fontSize: 12 }}>
            Phase 7
          </Text>
        </Space>
      </Header>

      <Content style={{ padding: 24 }}>
        {/* AI 状态栏 — Phase 5 新增 */}
        <AIStatusBar
          aiModel={aiModel === 'tongyi' ? '通义千问 (Qwen)' : aiModel === 'deepseek' ? 'DeepSeek' : 'Mock（规则引擎）'}
          aiProvider={aiProvider}
          aiAnalyzed={aiAnalyzed}
          switching={switching}
        />

        {/* AI 模型对比 — Phase 8 */}
        <AIComparePanel />

        {/* 瓶颈卡片 + 优化建议 */}
        <BottleneckCard info={bottleneck} optimizations={optimizations} />

        {/* 优化方案对比 — Phase 6 */}
        <OptimizationCard info={optInfo} />

        {/* 生产排程甘特图 — Phase 7 新增 */}
        <ScheduleGantt info={scheduleInfo} />

        {/* 工位实时指标 */}
        <Card
          title="📊 工位实时指标"
          style={{ marginBottom: 16 }}
          extra={<Text type="secondary">更新: {new Date().toLocaleTimeString()}</Text>}
        >
          <Table
            dataSource={metrics}
            columns={makeColumns(trendMap)}
            rowKey="nodeId"
            pagination={false}
            size="middle"
            locale={{ emptyText: '等待数据...' }}
          />
        </Card>

        {/* 实时告警流（AI 来源标记） */}
        <Card title="🔔 实时告警流（AI 分析）">
          {alerts.length === 0 ? (
            <Text type="secondary">暂无告警</Text>
          ) : (
            <Timeline
              items={alerts.map((a: any) => ({
                dot: severityIcon(a.severity),
                children: (
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <span>
                      {aiProviderTag(a.aiProvider, a.aiAnalyzed)}
                      <Tag color={severityColor(a.severity)}>{a.severity}</Tag>
                      {a.stationId && <Tag>{a.stationId}</Tag>}
                      <Text>{a.summary || `事件: ${a.type}`}</Text>
                    </span>
                    <Text
                      type="secondary"
                      style={{ cursor: 'pointer', marginLeft: 16 }}
                      onClick={() => dismissAlert(a.eventId)}
                    >
                      关闭
                    </Text>
                  </div>
                ),
              }))}
            />
          )}
        </Card>
      </Content>
    </Layout>
  );
}

export default Dashboard;
