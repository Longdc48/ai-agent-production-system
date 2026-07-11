import { Card, Tag, Badge, Space, Typography } from 'antd';
import type { EventLogEntry } from './types';

const { Text } = Typography;

const EVENT_TYPE_META: Record<string, { color: string; icon: string }> = {
  MetricsCollected: { color: 'blue', icon: '📊' },
  AnomalyDetected: { color: 'red', icon: '⚠' },
  BottleneckDetected: { color: 'orange', icon: '🔍' },
  OptimizationProposed: { color: 'purple', icon: '💡' },
  ScheduleChanged: { color: 'cyan', icon: '📅' },
  StrategySwitched: { color: 'green', icon: '🔀' },
};

interface Props {
  events: EventLogEntry[];
  typeCounts: Record<string, number>;
  totalPublished: number;
}

export default function EventFlowPanel({ events, typeCounts, totalPublished }: Props) {
  const recent = events.slice(0, 20);

  return (
    <Card
      size="small"
      style={{ marginBottom: 16, background: '#fafafa' }}
      title={
        <Space>
          <span>🔍 事件总线实时监控（Observer Pattern）</span>
          <Tag color="geekblue">共 {totalPublished} 条</Tag>
        </Space>
      }
      extra={
        <Space size={4} wrap>
          {Object.entries(EVENT_TYPE_META).map(([type, meta]) => {
            const count = typeCounts[type] || 0;
            return (
              <Tag key={type} color={meta.color} style={{ fontSize: 11 }}>
                {meta.icon} {type.replace(/([A-Z])/g, ' $1').trim()}: {count}
              </Tag>
            );
          })}
        </Space>
      }
    >
      <div style={{ maxHeight: 280, overflowY: 'auto', fontSize: 13 }}>
        {recent.length === 0 ? (
          <Text type="secondary">等待事件推送...</Text>
        ) : (
          recent.map((e, i) => {
            const meta = EVENT_TYPE_META[e.event_type] || { color: 'default', icon: '📌' };
            const time = new Date(e.occurred_at).toLocaleTimeString();
            const isNew = i < 3;
            return (
              <div
                key={e.event_id}
                style={{
                  display: 'flex', alignItems: 'flex-start', padding: '4px 0',
                  borderBottom: '1px solid #f0f0f0', opacity: isNew ? 1 : 0.7,
                  background: isNew ? '#e6f7ff' : 'transparent', borderRadius: 4, paddingLeft: 6,
                }}
              >
                <Text type="secondary" style={{ fontSize: 11, minWidth: 64, marginRight: 8 }}>{time}</Text>
                <Tag color={meta.color} style={{ fontSize: 11, marginRight: 6, minWidth: 90, textAlign: 'center' as const }}>
                  {meta.icon} {e.event_type}
                </Tag>
                <Text type="secondary" style={{ fontSize: 11, minWidth: 70, marginRight: 8 }}>
                  ← {e.source || 'system'}
                </Text>
                <Text style={{ fontSize: 12, flex: 1 }} ellipsis={{ tooltip: e.summary }}>
                  {e.summary || '—'}
                </Text>
                {isNew && <Badge status="processing" style={{ marginLeft: 4 }} />}
              </div>
            );
          })
        )}
      </div>
    </Card>
  );
}
