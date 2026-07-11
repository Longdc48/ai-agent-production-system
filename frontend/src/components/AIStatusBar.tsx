import { Card, Row, Col, Badge, Space, Tag, Typography } from 'antd';
import { RobotOutlined, SettingOutlined, ThunderboltOutlined } from '@ant-design/icons';

const { Text } = Typography;

interface Props {
  aiModel: string;
  aiProvider: string;
  aiAnalyzed: boolean;
  switching: boolean;
}

export default function AIStatusBar({ aiModel, aiProvider, aiAnalyzed, switching }: Props) {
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
