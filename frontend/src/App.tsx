/**
 * MVP Dashboard — 单页工厂监控面板
 *
 * 功能:
 * - 工位实时指标表格 (Ant Design Table)
 * - 实时告警流 (Ant Design Timeline)
 * - WebSocket 实时推送 (useWebSocket hook)
 * - Zustand 状态管理
 */

import { useEffect } from 'react';
import { Table, Timeline, Tag, Card, Typography, Layout, Space } from 'antd';
import {
  WarningOutlined,
  CheckCircleOutlined,
  CloseCircleOutlined,
  SyncOutlined,
} from '@ant-design/icons';
import { useMetricsStore } from './stores/metrics-store';
import type { MetricsEntry } from './stores/metrics-store';
import { useAlertStore } from './stores/alert-store';
import type { AlertEntry } from './stores/alert-store';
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
//  Dashboard
// ============================================================

function Dashboard() {
  const { metrics, updateMetrics } = useMetricsStore();
  const { alerts, addAlert, dismissAlert } = useAlertStore();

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
    return () => {
      unsub1();
      unsub2();
    };
  }, [subscribe, updateMetrics, addAlert]);

  // 连接状态
  const wsStatus = wsUrl ? 'connected' : 'disconnected';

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
        <Space>
          <SyncOutlined spin style={{ color: '#52c41a' }} />
          <Text style={{ color: 'rgba(255,255,255,0.65)', fontSize: 12 }}>
            WebSocket {wsStatus}
          </Text>
        </Space>
      </Header>

      <Content style={{ padding: 24 }}>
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
