import { Card, Row, Col, Tag, Progress, Space, Typography } from 'antd';
import { AlertOutlined, DashboardOutlined, BulbOutlined, SettingOutlined, RobotOutlined } from '@ant-design/icons';
import type { BottleneckInfo } from './types';

const { Text } = Typography;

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

interface Props {
  info: BottleneckInfo | null;
  optimizations?: string[];
}

export default function BottleneckCard({ info, optimizations }: Props) {
  if (!info) {
    return (
      <Card title={<span><DashboardOutlined /> 产线瓶颈</span>} style={{ marginBottom: 16 }}>
        <Text type="secondary">暂无瓶颈 — 所有工位产能均衡</Text>
      </Card>
    );
  }

  const severityPercent = Math.round((typeof info.severity === 'number' ? info.severity : 0) * 100);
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

      {optimizations && optimizations.length > 0 && (
        <Card
          size="small"
          title={<span><BulbOutlined style={{ color: '#faad14' }} /> AI 优化建议</span>}
          style={{ marginTop: 16, background: '#fffbe6' }}
        >
          <div>
            {optimizations.map((item, idx) => (
              <div key={idx} style={{ padding: '4px 0' }}>
                <Text>{idx + 1}. {item}</Text>
              </div>
            ))}
          </div>
        </Card>
      )}
    </Card>
  );
}
