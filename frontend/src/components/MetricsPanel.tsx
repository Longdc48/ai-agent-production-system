import { Card, Table, Tag, Timeline, Typography } from 'antd';
import {
  ArrowUpOutlined, ArrowDownOutlined, MinusOutlined,
  CloseCircleOutlined, WarningOutlined, CheckCircleOutlined,
  SettingOutlined, RobotOutlined,
} from '@ant-design/icons';
import type { MetricsEntry, AlertEntry } from './types';

const { Text } = Typography;

// ============================================================
//  Metrics Table
// ============================================================

interface MetricsTableProps {
  metrics: MetricsEntry[];
  trendMap: Record<string, 'up' | 'down' | 'flat'>;
}

export function MetricsTable({ metrics, trendMap }: MetricsTableProps) {
  const columns = [
    { title: '工位 ID', dataIndex: 'nodeId', key: 'nodeId', width: 100 },
    {
      title: 'OEE',
      dataIndex: 'oee',
      key: 'oee',
      render: (v: number, record: MetricsEntry) => {
        const color = v >= 0.85 ? '#52c41a' : v >= 0.70 ? '#faad14' : '#f5222d';
        const trend = trendMap[record.nodeId] || 'flat';
        const arrow = trend === 'up'
          ? <ArrowUpOutlined style={{ color: '#52c41a', marginLeft: 4 }} />
          : trend === 'down'
            ? <ArrowDownOutlined style={{ color: '#f5222d', marginLeft: 4 }} />
            : <MinusOutlined style={{ color: '#999', marginLeft: 4 }} />;
        return <span><Tag color={color}>{(v * 100).toFixed(1)}%</Tag>{arrow}</span>;
      },
    },
    { title: '吞吐量', dataIndex: 'throughput', key: 'throughput', render: (v: number) => `${v.toFixed(0)} 件/h` },
    { title: '利用率', dataIndex: 'utilization', key: 'utilization', render: (v: number) => `${(v * 100).toFixed(1)}%` },
    {
      title: '不良率', dataIndex: 'defectRate', key: 'defectRate',
      render: (v: number) => {
        const color = v <= 0.02 ? 'green' : v <= 0.05 ? 'orange' : 'red';
        return <Tag color={color}>{(v * 100).toFixed(2)}%</Tag>;
      },
    },
    { title: '在制品', dataIndex: 'wip', key: 'wip' },
  ];

  return (
    <Card
      title="📊 工位实时指标"
      style={{ marginBottom: 16 }}
      extra={<Text type="secondary">更新: {new Date().toLocaleTimeString()}</Text>}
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
  );
}

// ============================================================
//  Alert Timeline
// ============================================================

function sevIcon(severity: string) {
  switch (severity) {
    case 'critical': return <CloseCircleOutlined style={{ color: '#f5222d' }} />;
    case 'warn': return <WarningOutlined style={{ color: '#faad14' }} />;
    default: return <CheckCircleOutlined style={{ color: '#1890ff' }} />;
  }
}

function sevColor(severity: string) {
  switch (severity) {
    case 'critical': return 'red';
    case 'warn': return 'orange';
    default: return 'blue';
  }
}

function aiTag(provider: string | undefined, analyzed: boolean | undefined) {
  if (!provider || provider === 'MockAdapter') {
    return <Tag icon={<SettingOutlined />} color="default">规则引擎</Tag>;
  }
  if (!analyzed) {
    return <Tag icon={<SettingOutlined />} color="warning">规则引擎（降级）</Tag>;
  }
  const color = provider.includes('DeepSeek') ? 'purple' : 'geekblue';
  return <Tag icon={<RobotOutlined />} color={color}>{provider}</Tag>;
}

interface AlertTimelineProps {
  alerts: AlertEntry[];
  onDismiss: (eventId: string) => void;
}

export function AlertTimeline({ alerts, onDismiss }: AlertTimelineProps) {
  return (
    <Card title="🔔 实时告警流（AI 分析）">
      {alerts.length === 0 ? (
        <Text type="secondary">暂无告警</Text>
      ) : (
        <Timeline
          items={alerts.slice(0, 8).map((a: AlertEntry) => ({
            icon: sevIcon(a.severity),
            content: (
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <span>
                  {aiTag(a.aiProvider, a.aiAnalyzed)}
                  <Tag color={sevColor(a.severity)}>{a.severity}</Tag>
                  {a.stationId && <Tag>{a.stationId}</Tag>}
                  <Text>{a.summary || `事件: ${a.type}`}</Text>
                </span>
                <Text type="secondary" style={{ cursor: 'pointer', marginLeft: 16 }}
                  onClick={() => onDismiss(a.eventId)}>关闭</Text>
              </div>
            ),
          }))}
        />
      )}
    </Card>
  );
}
