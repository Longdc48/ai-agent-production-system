import { Card, Row, Col, Tag, Space, Typography } from 'antd';
import { ScheduleOutlined } from '@ant-design/icons';
import type { ScheduleInfo, ScheduleTask } from './types';

const { Text } = Typography;

const stationColors: Record<string, string> = {
  'ST-01': '#1890ff', 'ST-02': '#52c41a', 'ST-03': '#faad14',
};

interface Props {
  info: ScheduleInfo | null;
}

export default function ScheduleGantt({ info }: Props) {
  if (!info || !info.tasks || info.tasks.length === 0) {
    return (
      <Card title={<span><ScheduleOutlined /> 生产排程</span>} style={{ marginBottom: 16 }}>
        <Text type="secondary">等待排程数据...</Text>
      </Card>
    );
  }

  const allStarts = info.tasks.map((t: ScheduleTask) => new Date(t.plannedStart).getTime());
  const allEnds = info.tasks.map((t: ScheduleTask) => new Date(t.plannedEnd).getTime());
  const minTime = Math.min(...allStarts);
  const maxTime = Math.max(...allEnds);
  const totalRange = maxTime - minTime || 1;

  const groups: Record<string, ScheduleTask[]> = {};
  info.tasks.forEach((t: ScheduleTask) => {
    if (!groups[t.stationId]) groups[t.stationId] = [];
    groups[t.stationId].push(t);
  });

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
      {Object.entries(groups).map(([stationId, tasks]) => (
        <div key={stationId} style={{ marginBottom: 12 }}>
          <Row gutter={12} align="middle">
            <Col span={2}>
              <Tag color={stationColors[stationId] || '#999'}>{stationId}</Tag>
            </Col>
            <Col span={22}>
              <div style={{ position: 'relative', height: 28, background: '#f5f5f5', borderRadius: 4 }}>
                {tasks.map((t: ScheduleTask) => {
                  const start = new Date(t.plannedStart).getTime();
                  const end = new Date(t.plannedEnd).getTime();
                  const left = ((start - minTime) / totalRange) * 100;
                  const width = Math.max(((end - start) / totalRange) * 100, 2);
                  return (
                    <div
                      key={t.taskId}
                      title={`${t.orderName} (${t.quantity}件, ${t.durationMinutes.toFixed(0)}min)`}
                      style={{
                        position: 'absolute', left: `${left}%`, width: `${width}%`,
                        height: '100%', background: stationColors[stationId] || '#999',
                        borderRadius: 3, opacity: 0.85,
                        display: 'flex', alignItems: 'center', justifyContent: 'center', overflow: 'hidden',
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
          <Text type="secondary" style={{ fontSize: 11 }}>时间轴 →</Text>
        </Col>
      </Row>
    </Card>
  );
}
