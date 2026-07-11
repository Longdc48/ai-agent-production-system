import { useState } from 'react';
import { Card, Row, Col, Button, Space, Tag, Typography, message } from 'antd';
import { RobotOutlined, ThunderboltOutlined, SettingOutlined } from '@ant-design/icons';

const { Text } = Typography;

export default function AIComparePanel() {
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
      title={<span><RobotOutlined /> AI 模型对比分析（Adapter Pattern）</span>}
      style={{ marginBottom: 16 }}
      extra={
        <Button size="small" type="primary" loading={loading} onClick={handleCompare} icon={<ThunderboltOutlined />}>
          执行对比
        </Button>
      }
    >
      {!results ? (
        <Text type="secondary">点击"执行对比"按钮，查看 Mock / 通义千问 / DeepSeek 对同一数据的分析差异</Text>
      ) : (
        <Row gutter={16}>
          {Object.entries(results).map(([name, info]: [string, any]) => {
            const isAI = info.ai_analyzed;
            const icon = name === 'mock' ? <SettingOutlined /> : <RobotOutlined />;
            const label = name === 'mock' ? '规则引擎' : name === 'tongyi' ? '通义千问' : 'DeepSeek';
            return (
              <Col span={8} key={name}>
                <Card size="small" style={{ background: isAI ? '#f6ffed' : '#fafafa' }}>
                  <Space direction="vertical" style={{ width: '100%' }}>
                    <Space>
                      {icon}
                      <Text strong>{label}</Text>
                      <Tag color={isAI ? 'green' : 'orange'}>{isAI ? 'AI 分析' : '规则降级'}</Tag>
                    </Space>
                    <Tag color={
                      info.overall_status === 'normal' ? 'green'
                      : info.overall_status === 'warn' ? 'orange' : 'red'
                    }>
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
