/**
 * Dashboard — AI Agent 工业生产优化系统
 *
 * 双页布局:
 *   Tab 1: 📊 产线监控 — 实时数据 + 瓶颈 + 优化 + 甘特图
 *   Tab 2: 🧠 设计模式验证 — Adapter / Strategy / Observer 并排对比
 *
 * Header 常驻: 系统标题 + AI 模型选择器
 */

import { useEffect, useState, useCallback, useMemo } from 'react';
import {
  Layout, Typography, Space, Select, Tag, Tabs, message,
} from 'antd';
import { SyncOutlined, RobotOutlined } from '@ant-design/icons';
import type { TabsProps } from 'antd';

// —— Stores ——
import { useMetricsStore } from './stores/metrics-store';
import type { MetricsEntry } from './stores/metrics-store';
import { useAlertStore } from './stores/alert-store';
import type { AlertEntry } from './stores/alert-store';
import { useBottleneckStore } from './stores/bottleneck-store';
import { useOptimizationStore } from './stores/optimization-store';
import { useScheduleStore } from './stores/schedule-store';
import { useStrategyStore } from './stores/strategy-store';
import type { StrategyStatus } from './stores/strategy-store';
import { useEventStore } from './stores/event-store';
import type { EventLogEntry } from './stores/event-store';

// —— Components ——
import AIStatusBar from './components/AIStatusBar';
import AIComparePanel from './components/AIComparePanel';
import BottleneckCard from './components/BottleneckCard';
import OptimizationCard from './components/OptimizationCard';
import ScheduleGantt from './components/ScheduleGantt';
import EventFlowPanel from './components/EventFlowPanel';
import { StrategyStatusBar, StrategyComparePanel } from './components/StrategyPanel';
import { MetricsTable, AlertTimeline } from './components/MetricsPanel';

// —— Hooks ——
import { useWebSocket } from './hooks/useWebSocket';

const { Header, Content } = Layout;
const { Title, Text } = Typography;

const AI_MODELS = [
  { value: 'mock', label: 'Mock（规则引擎）' },
  { value: 'tongyi', label: '通义千问（Qwen）' },
  { value: 'deepseek', label: 'DeepSeek' },
];

// ============================================================
//  App
// ============================================================

export default function App() {
  // —— 全局状态 ——
  const { metrics, updateMetrics } = useMetricsStore();
  const { alerts, addAlert, dismissAlert } = useAlertStore();
  const { current: bottleneck, updateBottleneck } = useBottleneckStore();
  const { current: optInfo, updateOptimization } = useOptimizationStore();
  const { current: scheduleInfo, updateSchedule } = useScheduleStore();
  const strategyStore = useStrategyStore();
  const eventStore = useEventStore();

  const [aiModel, setAiModel] = useState('mock');
  const [switching, setSwitching] = useState(false);
  const [strategySwitching, setStrategySwitching] = useState(false);

  // AI 来源追踪
  const [aiProvider, setAiProvider] = useState('');
  const [aiAnalyzed, setAiAnalyzed] = useState(false);
  const [optimizations, setOptimizations] = useState<string[]>([]);

  // OEE 趋势追踪
  const [trendMap, setTrendMap] = useState<Record<string, 'up' | 'down' | 'flat'>>({});

  // —— WebSocket ——
  const wsUrl = `ws://${window.location.hostname}:8000/ws`;
  const { subscribe } = useWebSocket(wsUrl);

  useEffect(() => {
    const unsub1 = subscribe('MetricsCollected', (payload) => {
      const entry = payload as unknown as MetricsEntry;
      setTrendMap(prev => {
        const prevOee = (prev as any)[`__oee_${entry.nodeId}`];
        (prev as any)[`__oee_${entry.nodeId}`] = entry.oee;
        const dir = prevOee === undefined ? 'flat'
          : entry.oee > prevOee + 0.02 ? 'up'
          : entry.oee < prevOee - 0.02 ? 'down' : 'flat';
        return { ...prev, [entry.nodeId]: dir };
      });
      updateMetrics(entry);
    });

    const unsub2 = subscribe('AnomalyDetected', (payload) => {
      addAlert(payload as unknown as AlertEntry);
      if ((payload as any).aiProvider) {
        setAiProvider((payload as any).aiProvider);
        setAiAnalyzed(!!(payload as any).aiAnalyzed);
      }
    });

    const unsub3 = subscribe('BottleneckDetected', (payload) => {
      updateBottleneck(payload as unknown as any);
      if ((payload as any).aiProvider) {
        setAiProvider((payload as any).aiProvider);
        setAiAnalyzed(!!(payload as any).aiAnalyzed);
      }
      if ((payload as any).optimizations) {
        setOptimizations((payload as any).optimizations as string[]);
      }
    });

    const unsub4 = subscribe('OptimizationProposed', (payload) => {
      updateOptimization(payload as unknown as any);
    });

    const unsub5 = subscribe('ScheduleChanged', (payload) => {
      updateSchedule(payload as unknown as any);
    });

    const unsub6 = subscribe('*', (payload: any) => {
      eventStore.pushEvent({
        event_id: payload.eventId || payload.event_id || '',
        event_type: payload.type || payload.event_type || payload.eventType || 'Unknown',
        source: payload.source || '',
        severity: payload.severity || 'info',
        occurred_at: payload.timestamp || payload.occured_at || new Date().toISOString(),
        summary: payload.summary || payload.stationName || payload.stationId || JSON.stringify(payload).slice(0, 80),
      } as EventLogEntry);
    });

    return () => { unsub1(); unsub2(); unsub3(); unsub4(); unsub5(); unsub6(); };
  }, [subscribe, updateMetrics, addAlert, updateBottleneck, updateOptimization, updateSchedule, eventStore]);

  // —— 初始数据加载 ——
  useEffect(() => {
    fetch('http://localhost:8000/scenario/status')
      .then(r => r.json())
      .then(data => { if (data.adapter) setAiModel(data.adapter); })
      .catch(() => {});
  }, []);

  useEffect(() => {
    fetch('http://localhost:8000/strategy/status')
      .then(r => r.json())
      .then(data => { if (!data.error) strategyStore.updateStatus(data as StrategyStatus); })
      .catch(() => {});
  }, []);

  useEffect(() => {
    fetch('http://localhost:8000/events/log?limit=50')
      .then(r => r.json())
      .then(data => { if (!data.error) eventStore.initFromServer(data); })
      .catch(() => {});
  }, []);

  // —— AI 模型切换 ——
  const handleModelSwitch = useCallback((value: string) => {
    setSwitching(true);
    setAiModel(value);
    fetch('http://localhost:8000/ai/switch', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ adapter: value }),
    })
      .then(r => r.json())
      .then(data => {
        message.success(`AI 模型已切换至 ${data.adapter_class}（${data.model}）`);
        setAiProvider(data.adapter_class);
        setOptimizations([]);
      })
      .catch(() => message.error('切换失败'))
      .finally(() => setSwitching(false));
  }, []);

  // —— 策略切换 ——
  const handleBottleneckSwitch = useCallback((value: string) => {
    setStrategySwitching(true);
    fetch('http://localhost:8000/strategy/bottleneck/switch', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ strategy: value }),
    })
      .then(r => r.json())
      .then(data => {
        if (data.status === 'switched') {
          message.success(`瓶颈检测已切换至 ${data.display_name}`);
          return fetch('http://localhost:8000/strategy/status');
        }
        throw new Error(data.error || '切换失败');
      })
      .then(r => r?.json())
      .then(status => { if (status && !status.error) strategyStore.updateStatus(status as StrategyStatus); })
      .catch((e) => message.error(`策略切换失败: ${e.message}`))
      .finally(() => setStrategySwitching(false));
  }, [strategyStore]);

  const handleSchedulingSwitch = useCallback((value: string) => {
    setStrategySwitching(true);
    fetch('http://localhost:8000/strategy/scheduling/switch', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ strategy: value }),
    })
      .then(r => r.json())
      .then(data => {
        if (data.status === 'switched') {
          message.success(`调度策略已切换至 ${data.display_name}，已触发重新排程`);
          return fetch('http://localhost:8000/strategy/status');
        }
        throw new Error(data.error || '切换失败');
      })
      .then(r => r?.json())
      .then(status => { if (status && !status.error) strategyStore.updateStatus(status as StrategyStatus); })
      .catch((e) => message.error(`策略切换失败: ${e.message}`))
      .finally(() => setStrategySwitching(false));
  }, [strategyStore]);

  // —— Tab 页签 ——
  const aiModelLabel = aiModel === 'tongyi' ? '通义千问 (Qwen)'
    : aiModel === 'deepseek' ? 'DeepSeek' : 'Mock（规则引擎）';

  const tabItems: TabsProps['items'] = useMemo(() => [
    {
      key: 'monitor',
      label: '📊 产线监控',
      children: (
        <div>
          <AIStatusBar aiModel={aiModelLabel} aiProvider={aiProvider} aiAnalyzed={aiAnalyzed} switching={switching} />

          <div style={{ display: 'grid', gridTemplateColumns: '1fr 360px', gap: 16 }}>
            {/* 左侧 */}
            <div>
              <MetricsTable metrics={metrics} trendMap={trendMap} />
              <OptimizationCard info={optInfo} />
              <ScheduleGantt info={scheduleInfo} />
            </div>

            {/* 右侧 */}
            <div>
              <BottleneckCard info={bottleneck} optimizations={optimizations} />
              <AlertTimeline alerts={alerts} onDismiss={dismissAlert} />
            </div>
          </div>
        </div>
      ),
    },
    {
      key: 'patterns',
      label: '🧠 设计模式验证',
      children: (
        <div>
          <AIComparePanel />

          <StrategyStatusBar
            status={strategyStore.status}
            onBottleneckSwitch={handleBottleneckSwitch}
            onSchedulingSwitch={handleSchedulingSwitch}
            switching={strategySwitching}
          />

          <StrategyComparePanel />

          <EventFlowPanel
            events={eventStore.events}
            typeCounts={eventStore.typeCounts}
            totalPublished={eventStore.totalPublished}
          />
        </div>
      ),
    },
  ], [
    aiModelLabel, aiProvider, aiAnalyzed, switching,
    metrics, trendMap, optInfo, scheduleInfo,
    bottleneck, optimizations, alerts, dismissAlert,
    strategyStore.status, strategySwitching,
    eventStore.events, eventStore.typeCounts, eventStore.totalPublished,
    handleBottleneckSwitch, handleSchedulingSwitch,
  ]);

  // ============================================================
  //  Render
  // ============================================================
  return (
    <Layout style={{ minHeight: '100vh' }}>
      {/* —— Header —— */}
      <Header style={{
        display: 'flex', alignItems: 'center', justifyContent: 'space-between',
        background: '#001529', padding: '0 24px',
      }}>
        <Space>
          <Title level={4} style={{ color: '#fff', margin: 0 }}>🏭 SMT 产线监控系统</Title>
          <Tag color="blue" style={{ marginLeft: 12 }}>v0.7</Tag>
        </Space>

        <Space size="middle">
          <SyncOutlined spin style={{ color: '#52c41a' }} />
          <Text style={{ color: 'rgba(255,255,255,0.65)', fontSize: 13 }}>实时运行中</Text>

          <Space size={4}>
            <RobotOutlined style={{ color: switching ? '#faad14' : '#52c41a', fontSize: 16 }} />
            <Select
              value={aiModel}
              onChange={handleModelSwitch}
              size="small"
              style={{ width: 170 }}
              options={AI_MODELS}
              loading={switching}
              popupMatchSelectWidth={false}
            />
          </Space>
        </Space>
      </Header>

      {/* —— Content —— */}
      <Content style={{ padding: 20 }}>
        <Tabs
          defaultActiveKey="monitor"
          items={tabItems}
          size="large"
          tabBarStyle={{ marginBottom: 16 }}
        />
      </Content>
    </Layout>
  );
}
