/**
 * 评估指标图表组件
 * 使用 ECharts 展示检索评估指标和 Agent 评估指标
 * 支持雷达图、柱状图等多种可视化方式
 */
import { Typography, Card, Row, Col, Statistic } from 'antd';
import {
  CheckCircleOutlined,
  WarningOutlined,
  ClockCircleOutlined,
  TrophyOutlined,
  AimOutlined,
} from '@ant-design/icons';
import ReactEChartsCore from 'echarts-for-react/lib/core';
import * as echarts from 'echarts/core';
import { RadarChart, BarChart, GaugeChart } from 'echarts/charts';
import { GridComponent, TooltipComponent, LegendComponent } from 'echarts/components';
import { CanvasRenderer } from 'echarts/renderers';
import type { EvaluationData } from '../types';
import { formatPercent } from '../utils/format';

const { Title, Text } = Typography;

// 注册 ECharts 组件
echarts.use([RadarChart, BarChart, GaugeChart, GridComponent, TooltipComponent, LegendComponent, CanvasRenderer]);

interface MetricsChartProps {
  data: EvaluationData;  // 评估数据
}

/**
 * 评估指标图表组件
 * - 雷达图展示检索指标
 * - 仪表盘展示 Agent 核心指标
 * - 统计卡片展示关键数值
 */
export default function MetricsChart({ data }: MetricsChartProps) {
  const { retrieval, agent } = data;

  // 检索指标雷达图配置
  const radarOption = {
    title: { text: '检索指标', left: 'center', textStyle: { color: '#1b4332', fontSize: 14 } },
    tooltip: {},
    radar: {
      indicator: [
        { name: '召回率', max: 1 },
        { name: '精确率', max: 1 },
        { name: 'F1 分数', max: 1 },
        { name: 'MRR', max: 1 },
        { name: 'Top-1 准确率', max: 1 },
      ],
      shape: 'polygon' as const,
      splitArea: { areaStyle: { color: ['#f8f5ef', '#fff', '#f8f5ef', '#fff'] } },
      axisLine: { lineStyle: { color: '#e8e4dc' } },
      splitLine: { lineStyle: { color: '#e8e4dc' } },
    },
    series: [{
      type: 'radar',
      data: [{
        value: [
          retrieval.recall,
          retrieval.precision,
          retrieval.f1Score,
          retrieval.mrr,
          retrieval.topKAccuracy[0] || 0,
        ],
        name: '检索指标',
        areaStyle: { color: 'rgba(45,106,79,0.2)' },
        lineStyle: { color: '#2d6a4f' },
        itemStyle: { color: '#2d6a4f' },
      }],
    }],
  };

  // 任务完成率仪表盘
  const gaugeOption = (value: number, title: string, color: string) => ({
    series: [{
      type: 'gauge',
      startAngle: 200,
      endAngle: -20,
      min: 0,
      max: 1,
      splitNumber: 5,
      pointer: { show: false },
      progress: {
        show: true,
        overlap: false,
        roundCap: true,
        clip: false,
        itemStyle: { color },
      },
      axisLine: { lineStyle: { width: 20, color: [[1, '#e8e4dc']] } },
      axisTick: { show: false },
      splitLine: { show: false },
      axisLabel: { show: false },
      detail: {
        fontSize: 20,
        fontWeight: 600,
        formatter: (v: number) => `${(v * 100).toFixed(1)}%`,
        offsetCenter: [0, 0],
        color,
      },
      title: {
        fontSize: 13,
        offsetCenter: [0, '70%'],
        color: '#6b7c6e',
      },
      data: [{ value, name: title }],
    }],
  });

  return (
    <div>
      {/* 关键指标统计卡片 */}
      <Row gutter={[16, 16]} style={{ marginBottom: 24 }}>
        <Col xs={24} sm={12} lg={6}>
          <Card bordered={false} style={{ borderRadius: 12, boxShadow: '0 2px 8px rgba(0,0,0,0.04)' }}>
            <Statistic
              title="任务完成率"
              value={agent.taskCompletionRate * 100}
              precision={1}
              suffix="%"
              prefix={<TrophyOutlined style={{ color: '#2d6a4f' }} />}
              valueStyle={{ color: '#2d6a4f' }}
            />
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card bordered={false} style={{ borderRadius: 12, boxShadow: '0 2px 8px rgba(0,0,0,0.04)' }}>
            <Statistic
              title="幻觉率"
              value={agent.hallucinationRate * 100}
              precision={1}
              suffix="%"
              prefix={<WarningOutlined style={{ color: agent.hallucinationRate > 0.1 ? '#ff4d4f' : '#52b788' }} />}
              valueStyle={{ color: agent.hallucinationRate > 0.1 ? '#ff4d4f' : '#52b788' }}
            />
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card bordered={false} style={{ borderRadius: 12, boxShadow: '0 2px 8px rgba(0,0,0,0.04)' }}>
            <Statistic
              title="平均响应时间"
              value={agent.avgResponseTime}
              precision={1}
              suffix="秒"
              prefix={<ClockCircleOutlined style={{ color: '#b08d57' }} />}
              valueStyle={{ color: '#b08d57' }}
            />
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card bordered={false} style={{ borderRadius: 12, boxShadow: '0 2px 8px rgba(0,0,0,0.04)' }}>
            <Statistic
              title="准确度评分"
              value={agent.accuracyScore * 100}
              precision={1}
              suffix="%"
              prefix={<AimOutlined style={{ color: '#2d6a4f' }} />}
              valueStyle={{ color: '#2d6a4f' }}
            />
          </Card>
        </Col>
      </Row>

      {/* 图表区域 */}
      <Row gutter={[16, 16]}>
        {/* 检索指标雷达图 */}
        <Col xs={24} lg={12}>
          <Card
            title="📊 检索评估指标"
            bordered={false}
            style={{ borderRadius: 12, boxShadow: '0 2px 8px rgba(0,0,0,0.04)' }}
          >
            <ReactEChartsCore
              echarts={echarts}
              option={radarOption}
              style={{ height: 300 }}
            />
          </Card>
        </Col>

        {/* Agent 指标仪表盘 */}
        <Col xs={24} lg={12}>
          <Card
            title="🤖 Agent 性能指标"
            bordered={false}
            style={{ borderRadius: 12, boxShadow: '0 2px 8px rgba(0,0,0,0.04)' }}
          >
            <Row gutter={8}>
              <Col span={8}>
                <ReactEChartsCore
                  echarts={echarts}
                  option={gaugeOption(agent.taskCompletionRate, '完成率', '#2d6a4f')}
                  style={{ height: 160 }}
                />
              </Col>
              <Col span={8}>
                <ReactEChartsCore
                  echarts={echarts}
                  option={gaugeOption(agent.accuracyScore, '准确度', '#b08d57')}
                  style={{ height: 160 }}
                />
              </Col>
              <Col span={8}>
                <ReactEChartsCore
                  echarts={echarts}
                  option={gaugeOption(agent.userSatisfaction, '满意度', '#52b788')}
                  style={{ height: 160 }}
                />
              </Col>
            </Row>
          </Card>
        </Col>
      </Row>
    </div>
  );
}
