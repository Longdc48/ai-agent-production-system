/**
 * Phase 3 Dashboard — 单页工厂监控面板
 *
 * 功能:
 * - 工位实时指标表格 (Ant Design Table)
 * - 产线瓶颈可视化 (Bottleneck Card)
 * - 实时告警流 (Ant Design Timeline)
 * - WebSocket 实时推送 (useWebSocket hook)
 * - Zustand 状态管理
 */

import { useEffect, useState } from 'react';
import { Table, Timeline, Tag, Card, Typography, Layout, Space, Progress, Row, Col, Select } from 'antd';
import {
  WarningOutlined,
  CheckCircleOutlined,
  CloseCircleOutlined,
  SyncOutlined,
  AlertOutlined,
  DashboardOutlined,
  RobotOutlined,
} from '@ant-design/icons';
import { useMetricsStore } from './stores/metrics-store';
import type { MetricsEntry } from './stores/metrics-store';
import { useAlertStore } from './stores/alert-store';
import type { AlertEntry } from './stores/alert-store';
import { useBottleneckStore } from './stores/bottleneck-store';
import type { BottleneckInfo } from './stores/bottleneck-store';
import { useWebSocket } from './hooks/useWebSocket';

const { Header, Content } = Layout;
const { Title, Text } = Typography;

// ============================================================
//  Columns
// ============================================================

const columns = [
  { title: '工位 ID', dataIndex: 'nodeId', key: 'nodeId', width: 100 },
  {
    title: 'OEE',
    dataIndex: 'oee',
    key: 'oee',
    render: (v: number) => {
      const color = v >= 0.85 ? '#52c41a' : v >= 0.70 ? '#faad14' : '#f5222d';
      return <Tag color={color}>{(v * 100).toFixed(1)}%</Tag>;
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

// ============================================================
//  Severity Icon
// ============================================================

function severityIcon(severity: string) {
  switch (severity) {
    case 'critical':
      return <CloseCircleOutlined style={{ color: '#f5222d' }} />;
    case 'warn':
      return <WarningOutlined style={{ color: '#faad14' }} />;
    default:
      return <CheckCircleOutlined style={{ color: '#1890ff' }} />;
  }
}

function severityColor(severity: string) {
  switch (severity) {
    case 'critical':
      return 'red';
    case 'warn':
      return 'orange';
    default:
      return 'blue';
  }
}

// ============================================================
//  Bottleneck Severity Card
// ============================================================

function bottleneckSeverityColor(severity: number): 'success' | 'normal' | 'exception' {
  if (severity < 0.15) return 'success';
  if (severity < 0.30) return 'normal';
  return 'exception';
}

function BottleneckCard({ info }: { info: BottleneckInfo | null }) {
  if (!info) {
    return (
      <Card title={<span><DashboardOutlined /> 产线瓶颈</span>} style={{ marginBottom: 16 }}>
        <Text type="secondary">暂无瓶颈 — 所有工位产能均衡</Text>
      </Card>
    );
  }

  const severityPercent = Math.round(info.severity * 100);
  const color = bottleneckSeverityColor(info.severity);

  return (
    <Card
      title={<span><AlertOutlined /> 产线瓶颈</span>}
      style={{ marginBottom: 16 }}
      extra={<Tag color={severityPercent > 30 ? 'red' : severityPercent > 15 ? 'orange' : 'green'}>
        {severityPercent > 30 ? '严重' : severityPercent > 15 ? '关注' : '轻微'}
      </Tag>}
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
            status={color}
            format={() => `${severityPercent}%`}
            style={{ marginTop: 4 }}
          />
        </Col>
        <Col span={10}>
          <Text strong>根因分析</Text>
          <br />
          <Text type="secondary" style={{ fontSize: 13 }}>{info.cause}</Text>
        </Col>
      </Row>
    </Card>
  );
}

// ============================================================
//  Dashboard
// ============================================================

// ============================================================
//  AI Model Selector
// ============================================================

const AI_MODELS = [
  { value: 'mock', label: 'Mock (规则引擎)' },
  { value: 'tongyi', label: '通义千问 (Qwen)' },
  { value: 'deepseek', label: 'DeepSeek' },
];

function Dashboard() {
  const { metrics, updateMetrics } = useMetricsStore();
  const { alerts, addAlert, dismissAlert } = useAlertStore();
  const { current: bottleneck, updateBottleneck } = useBottleneckStore();
  const [aiModel, setAiModel] = useState('mock');

  // WebSocket 连接
  const wsUrl = `ws://${window.location.hostname}:8000/ws`;
  const { subscribe } = useWebSocket(wsUrl);

  useEffect(() => {
    const unsub1 = subscribe('MetricsCollected', (payload) => {
      updateMetrics(payload as unknown as MetricsEntry);
    });
    const unsub2 = subscribe('AnomalyDetected', (payload) => {
      addAlert(payload as unknown as AlertEntry);
    });
    const unsub3 = subscribe('BottleneckDetected', (payload) => {
      updateBottleneck(payload as unknown as BottleneckInfo);
    });
    return () => {
      unsub1();
      unsub2();
      unsub3();
    };
  }, [subscribe, updateMetrics, addAlert, updateBottleneck]);

  // 连接状态
  const wsStatus = wsUrl ? 'connected' : 'disconnected';

  // 加载当前 AI 模型状态
  useEffect(() => {
    fetch('http://localhost:8000/scenario/status')
      .then(r => r.json())
      .then(data => {
        if (data.adapter) setAiModel(data.adapter);
      })
      .catch(() => {});
  }, []);

  return (
    <Layout style={{ minHeight: '100vh' }}>
      <Header
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          background: '#001529',
        }}
      >
        <Title level={4} style={{ color: '#fff', margin: 0 }}>
          🏭 SMT 产线监控面板
        </Title>
        <Space size="middle">
          {/* AI 模型选择器 — Phase 4 新增 */}
          <Space size={4}>
            <RobotOutlined style={{ color: '#52c41a' }} />
            <Select
              value={aiModel}
              onChange={setAiModel}
              size="small"
              style={{ width: 160 }}
              options={AI_MODELS}
              popupMatchSelectWidth={false}
            />
          </Space>
          <SyncOutlined spin style={{ color: '#52c41a' }} />
          <Text style={{ color: 'rgba(255,255,255,0.65)', fontSize: 12 }}>
            WS {wsStatus}
          </Text>
        </Space>
      </Header>

      <Content style={{ padding: 24 }}>
        {/* 产线瓶颈可视化 — Phase 3 新增 */}
        <BottleneckCard info={bottleneck} />

        {/* 工位实时指标 */}
        <Card
          title="📊 工位实时指标"
          style={{ marginBottom: 16 }}
          extra={
            <Text type="secondary">
              更新: {new Date().toLocaleTimeString()}
            </Text>
          }
        >
          <Table
            dataSource={metrics}
            columns={columns}
            rowKey="nodeId"
            pagination={false}
            size="middle"
            locale={{ emptyText: '等待数据...' }}
          />
        </Card>

        {/* 实时告警流 */}
        <Card title="🔔 实时告警流">
          {alerts.length === 0 ? (
            <Text type="secondary">暂无告警</Text>
          ) : (
            <Timeline
              items={alerts.map((a) => ({
                dot: severityIcon(a.severity),
                children: (
                  <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                    <span>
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
