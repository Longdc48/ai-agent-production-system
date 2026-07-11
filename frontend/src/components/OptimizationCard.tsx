import { Card, Row, Col, Tag, Progress, Tabs, Typography } from 'antd';
import { TrophyOutlined, BulbOutlined } from '@ant-design/icons';
import type { OptimizationInfo, OptimizationScheme } from './types';

const { Text } = Typography;

interface Props {
  info: OptimizationInfo | null;
}

export default function OptimizationCard({ info }: Props) {
  if (!info || !info.schemes || info.schemes.length === 0) return null;

  const costColor = (v: number) => v <= 3 ? 'green' : v <= 6 ? 'orange' : 'red';
  const impactColor = (v: number) => v <= 3 ? 'default' : v <= 6 ? 'blue' : 'green';

  const tabItems = info.schemes.map((scheme: OptimizationScheme) => ({
    key: scheme.key,
    label: scheme.label,
    children: (
      <div>
        <Row gutter={16} style={{ marginBottom: 12 }}>
          <Col span={8}>
            <Text type="secondary">方案类型</Text><br />
            <Text strong>{scheme.description}</Text>
          </Col>
          <Col span={4}>
            <Text type="secondary">预估成本</Text><br />
            <Tag color={costColor(scheme.estimated_cost)}>{'💰'.repeat(scheme.estimated_cost)}</Tag>
          </Col>
          <Col span={4}>
            <Text type="secondary">预估效果</Text><br />
            <Tag color={impactColor(scheme.estimated_impact)}>{'📈'.repeat(Math.min(scheme.estimated_impact, 5))}</Tag>
          </Col>
          <Col span={4}>
            <Text type="secondary">综合评分</Text><br />
            <Progress percent={scheme.score * 10} size="small" format={() => `${scheme.score}`} />
          </Col>
          <Col span={4}>
            <Text type="secondary">来源</Text><br />
            <Tag style={{ fontSize: 11 }}>{scheme.source}</Tag>
          </Col>
        </Row>
        {scheme.recommendations.map((item, idx) => (
          <div key={idx} style={{ padding: '2px 0' }}>
            <BulbOutlined style={{ color: '#faad14', marginRight: 8 }} />
            <Text>{item}</Text>
          </div>
        ))}
      </div>
    ),
  }));

  return (
    <Card
      title={<span><TrophyOutlined style={{ color: '#faad14' }} /> 流程优化方案对比</span>}
      style={{ marginBottom: 16 }}
      extra={<Tag color="blue">共 {info.totalSchemes} 套方案</Tag>}
    >
      <Text type="secondary" style={{ marginBottom: 12, display: 'block' }}>{info.summary}</Text>
      <Tabs items={tabItems} />
    </Card>
  );
}
