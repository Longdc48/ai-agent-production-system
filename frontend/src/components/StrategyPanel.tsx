import { useState } from 'react';
import { Card, Row, Col, Select, Space, Tag, Button, Typography, message, Divider } from 'antd';
import { NodeIndexOutlined, PartitionOutlined, ScheduleOutlined, SwapOutlined, ThunderboltOutlined } from '@ant-design/icons';
import type { StrategyStatus, StrategyCompareResult } from './types';

const { Text, Title } = Typography;

const BOTTLENECK_OPTIONS = [
  { value: 'throughput-detector', label: '吞吐量检测' },
  { value: 'queue-length-detector', label: '在制品积压检测' },
  { value: 'utilization-detector', label: '利用率检测' },
];

const SCHEDULING_OPTIONS = [
  { value: 'fifo', label: 'FIFO（先到先排）' },
  { value: 'priority', label: '优先级排程' },
];

// ============================================================
//  StrategyStatusBar
// ============================================================

interface StatusBarProps {
  status: StrategyStatus | null;
  onBottleneckSwitch: (name: string) => void;
  onSchedulingSwitch: (name: string) => void;
  switching: boolean;
}

export function StrategyStatusBar({ status, onBottleneckSwitch, onSchedulingSwitch, switching }: StatusBarProps) {
  if (!status) return null;

  const activeBn = status.bottleneck.available.find(s => s.name === status.bottleneck.active);
  const activeSch = status.scheduling.available.find(s => s.name === status.scheduling.active);

  return (
    <Card
      size="small"
      style={{ marginBottom: 16, background: '#f0f5ff' }}
      title={<span><NodeIndexOutlined /> 策略引擎（Strategy Pattern）</span>}
    >
      <Row gutter={24} align="middle">
        <Col span={12}>
          <Space orientation="vertical" style={{ width: '100%' }}>
            <Space>
              <PartitionOutlined style={{ color: '#722ed1' }} />
              <Text strong>瓶颈检测:</Text>
              <Select value={status.bottleneck.active} onChange={onBottleneckSwitch}
                size="small" style={{ width: 160 }} options={BOTTLENECK_OPTIONS} loading={switching} />
            </Space>
            <Text type="secondary" style={{ fontSize: 12, marginLeft: 24 }}>
              活跃: {activeBn?.display_name || status.bottleneck.active}
              &nbsp;|&nbsp;可用: {status.bottleneck.available.map(s => s.display_name).join(' / ')}
            </Text>
          </Space>
        </Col>
        <Col span={12}>
          <Space orientation="vertical" style={{ width: '100%' }}>
            <Space>
              <ScheduleOutlined style={{ color: '#13c2c2' }} />
              <Text strong>调度策略:</Text>
              <Select value={status.scheduling.active} onChange={onSchedulingSwitch}
                size="small" style={{ width: 170 }} options={SCHEDULING_OPTIONS} loading={switching} />
            </Space>
            <Text type="secondary" style={{ fontSize: 12, marginLeft: 24 }}>
              活跃: {activeSch?.display_name || status.scheduling.active}
              &nbsp;|&nbsp;可用: {status.scheduling.available.map(s => s.display_name).join(' / ')}
            </Text>
          </Space>
        </Col>
      </Row>
    </Card>
  );
}

// ============================================================
//  StrategyComparePanel
// ============================================================

export function StrategyComparePanel() {
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<StrategyCompareResult | null>(null);

  const handleCompare = () => {
    setLoading(true);
    fetch('http://localhost:8000/strategy/compare', { method: 'POST' })
      .then(r => r.json())
      .then(data => { setResult(data); })
      .catch(() => message.error('策略对比请求失败'))
      .finally(() => setLoading(false));
  };

  return (
    <Card
      title={<span><SwapOutlined /> 策略对比分析（同一数据 → 不同算法）</span>}
      style={{ marginBottom: 16 }}
      extra={
        <Button size="small" type="primary" loading={loading} onClick={handleCompare} icon={<ThunderboltOutlined />}>
          执行策略对比
        </Button>
      }
    >
      {!result ? (
        <Text type="secondary">点击"执行策略对比"，用当前产线数据同时跑所有瓶颈检测 + 调度策略，对比结果</Text>
      ) : (
        <div>
          {/* 瓶颈检测对比 */}
          <Title level={5} style={{ marginTop: 0 }}>
            <PartitionOutlined style={{ color: '#722ed1', marginRight: 8 }} />
            瓶颈检测对比（{result.station_count} 个工位）
          </Title>
          <Row gutter={16} style={{ marginBottom: 16 }}>
            {Object.entries(result.bottleneck_comparison).map(([name, info]) => {
              const hasBottleneck = info.top_bottleneck !== null;
              return (
                <Col span={8} key={name}>
                  <Card size="small" style={{
                    background: hasBottleneck ? '#fff7e6' : '#f6ffed',
                    borderColor: hasBottleneck ? '#faad14' : '#b7eb8f',
                  }}>
                    <Space orientation="vertical" style={{ width: '100%' }}>
                      <Space>
                        <Tag color="purple">{info.display_name}</Tag>
                        <Tag color={hasBottleneck ? 'orange' : 'green'}>
                          {hasBottleneck ? `发现 ${info.bottleneck_count} 个瓶颈` : '无瓶颈'}
                        </Tag>
                      </Space>
                      {info.top_bottleneck && (
                        <div style={{ fontSize: 12 }}>
                          <Text type="secondary">
                            瓶颈: <Text strong>{info.top_bottleneck.node_name}</Text>
                            &nbsp;严重度: {(info.top_bottleneck.severity * 100).toFixed(1)}%
                          </Text>
                          <br />
                          <Text type="secondary" style={{ fontSize: 11 }}>根因: {info.top_bottleneck.cause}</Text>
                        </div>
                      )}
                      <Text type="secondary" style={{ fontSize: 11 }}>耗时: {info.elapsed_ms}ms</Text>
                    </Space>
                  </Card>
                </Col>
              );
            })}
          </Row>

          <Divider />

          {/* 调度策略对比 */}
          <Title level={5}>
            <ScheduleOutlined style={{ color: '#13c2c2', marginRight: 8 }} />
            调度策略对比
          </Title>
          <Row gutter={16}>
            {Object.entries(result.scheduling_comparison).map(([name, info]) => (
              <Col span={12} key={name}>
                <Card size="small" style={{ background: name === 'fifo' ? '#fafafa' : '#fff0f6' }}>
                  <Space orientation="vertical" style={{ width: '100%' }}>
                    <Space>
                      <Tag color={name === 'fifo' ? 'blue' : 'magenta'}>{info.display_name}</Tag>
                      <Tag>{info.task_count} 个任务</Tag>
                    </Space>
                    <Row gutter={8}>
                      <Col span={8}><Text type="secondary" style={{ fontSize: 12 }}>首单: <Text strong style={{ fontSize: 12 }}>{info.first_order || '-'}</Text></Text></Col>
                      <Col span={8}><Text type="secondary" style={{ fontSize: 12 }}>评分: <Text strong style={{ fontSize: 12 }}>{info.quality?.score?.toFixed(2) || '-'}</Text></Text></Col>
                      <Col span={8}><Text type="secondary" style={{ fontSize: 12 }}>Makespan: <Text strong style={{ fontSize: 12 }}>{info.quality?.total_makespan_minutes?.toFixed(0) || '-'}min</Text></Text></Col>
                    </Row>
                    <Text type="secondary" style={{ fontSize: 11 }}>耗时: {info.elapsed_ms}ms &nbsp;|&nbsp; 负载均衡: {info.quality?.load_balance?.toFixed(2) || '-'}</Text>
                  </Space>
                </Card>
              </Col>
            ))}
          </Row>
        </div>
      )}
    </Card>
  );
}
