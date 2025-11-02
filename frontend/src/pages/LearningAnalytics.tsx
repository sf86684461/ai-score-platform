import React, { useState, useEffect, useRef, useLayoutEffect } from 'react';
import {
  Card,
  Row,
  Col,
  Statistic,
  Progress,
  Table,
  Tag,
  Divider,
  Space,
  Typography,
  Spin,
  message,
  Button,
  DatePicker,
  Select,
  Tabs,
  List,
  Avatar,
  Alert
} from 'antd';
import {
  BarChartOutlined,
  TrophyOutlined,
  BookOutlined,
  ClockCircleOutlined,
  CheckCircleOutlined,
  ExclamationCircleOutlined,
  LineChartOutlined,
  PieChartOutlined,
  ReloadOutlined,
  BulbOutlined,
  CalendarOutlined
} from '@ant-design/icons';
import dayjs, { Dayjs } from 'dayjs';
import api from '../services/api';
import { analyticsApi } from '../services/api';
import SparkLine from '../components/charts/SparkLine';
import { Segmented } from 'antd';

const { Title, Text, Paragraph } = Typography;
const { RangePicker } = DatePicker;
const { Option } = Select;
const { TabPane } = Tabs;

// 是否启用本地Mock
const USE_MOCK = true;

// Mock：概览
const mockDashboard: DashboardSummary = {
  total_study_time: 185, // 分钟
  total_questions: 320,
  accuracy_rate: 86.3,
  knowledge_points_mastered: 42,
  weak_points_count: 3,
  recent_performance: {
    trend: 'stable',
    change_rate: 5.0
  }
};

// Mock：学习进度
const mockProgress: LearningProgress = {
  subject_progress: [
    { subject_name: '语文', progress: 0.62, total_time: 380, mastery_rate: 0.58 },
    { subject_name: '数学', progress: 0.71, total_time: 420, mastery_rate: 0.64 },
    { subject_name: '英语', progress: 0.55, total_time: 300, mastery_rate: 0.52 },
    { subject_name: '物理', progress: 0.48, total_time: 240, mastery_rate: 0.45 },
    { subject_name: '化学', progress: 0.51, total_time: 260, mastery_rate: 0.47 },
    { subject_name: '生物', progress: 0.44, total_time: 220, mastery_rate: 0.43 },
    { subject_name: '政治', progress: 0.36, total_time: 180, mastery_rate: 0.39 },
    { subject_name: '历史', progress: 0.42, total_time: 210, mastery_rate: 0.41 },
    { subject_name: '地理', progress: 0.49, total_time: 230, mastery_rate: 0.46 }
  ],
  weekly_progress: [
    { week: '第1周', study_time: 310, questions_count: 120, accuracy: 0.82 },
    { week: '第2周', study_time: 340, questions_count: 130, accuracy: 0.84 },
    { week: '第3周', study_time: 360, questions_count: 135, accuracy: 0.85 },
    { week: '第4周', study_time: 390, questions_count: 140, accuracy: 0.86 }
  ],
  overall_trend: 'stable'
};

// Mock：知识掌握
const mockMastery: KnowledgeMastery = {
  mastered_points: [
    { knowledge_point: '函数与图像', mastery_level: 0.82, practice_count: 18, last_practiced: '2025-10-29' },
    { knowledge_point: '古诗文阅读', mastery_level: 0.76, practice_count: 12, last_practiced: '2025-10-28' },
    { knowledge_point: '完形填空', mastery_level: 0.71, practice_count: 15, last_practiced: '2025-10-26' },
    { knowledge_point: '电学基础', mastery_level: 0.69, practice_count: 10, last_practiced: '2025-10-25' },
    { knowledge_point: '有机化学基础', mastery_level: 0.67, practice_count: 9, last_practiced: '2025-10-24' }
  ],
  weak_points: [
    { knowledge_point: '解析几何', mastery_level: 0.38, error_count: 7, suggestions: ['复盘易错题', '进行针对性练习', '安排间隔复习'] },
    { knowledge_point: '长句翻译', mastery_level: 0.41, error_count: 6, suggestions: ['分句断词', '背诵高频短语'] },
    { knowledge_point: '化学方程式配平', mastery_level: 0.36, error_count: 8, suggestions: ['回顾基本原则', '强化练习'] }
  ],
  mastery_distribution: { excellent: 12, good: 18, average: 9, poor: 5 }
};

// Mock：学习建议
const mockRecommendations: LearningRecommendations = (() => {
  const topics = [
    '解析几何·直线与圆', '电学·欧姆定律', '完形填空·逻辑一致性', '古诗文阅读', '函数与图像',
    '化学方程式配平', '长句翻译', '力学·牛顿定律', '世界近代史', '细胞呼吸与光合作用'
  ];
  const durations = [30, 45, 60, 75];

  const shuffle = (arr: any[]) => [...arr].sort(() => Math.random() - 0.5);

  return {
    priority_topics: [
      { topic: '解析几何·直线与圆', priority_score: 4.5, reason: '高错率且不稳定', estimated_time: 45 },
      { topic: '电学·欧姆定律', priority_score: 4.0, reason: '近期掌握度下滑', estimated_time: 30 },
      { topic: '完形填空·逻辑一致性', priority_score: 3.8, reason: '正确率偏低', estimated_time: 40 }
    ],
    study_plan: Array.from({ length: 14 }).map((_, i) => {
      const numTopics = Math.floor(Math.random() * 3) + 1; // 1-3个主题
      return {
        date: dayjs().add(i, 'day').format('YYYY-MM-DD'),
        recommended_topics: shuffle(topics).slice(0, numTopics),
        estimated_duration: durations[Math.floor(Math.random() * durations.length)]
      };
    }),
    learning_resources: [
      { topic: '函数与图像', resource_type: '视频', resource_name: '函数大题拆解', difficulty_level: 3 },
      { topic: '古诗文阅读', resource_type: '讲义', resource_name: '文言虚词用法', difficulty_level: 2 },
      { topic: '完形填空', resource_type: '题集', resource_name: '完形500题', difficulty_level: 4 }
    ]
  };
})();

// Mock：趋势（7/15/30天）
const mockTrendMap: Record<number, Array<{ date: string; value: number }>> = {
  7: Array.from({ length: 7 }).map((_, i) => ({
    date: dayjs().subtract(6 - i, 'day').format('MM-DD'),
    value: 70 + Math.round(Math.sin(i / 2) * 8 + i * 1.5)
  })),
  15: Array.from({ length: 15 }).map((_, i) => ({
    date: dayjs().subtract(14 - i, 'day').format('MM-DD'),
    value: 65 + Math.round(Math.cos(i / 3) * 6 + i * 0.8)
  })),
  30: Array.from({ length: 30 }).map((_, i) => ({
    date: dayjs().subtract(29 - i, 'day').format('MM-DD'),
    value: 60 + Math.round(Math.sin(i / 4) * 5 + i * 0.5)
  }))
};

// Mock：学习热力图（近 90 天）
const mockHeatmap: Array<{ date: string; value: number }> = Array.from({ length: 90 }).map((_, i) => {
  const d = dayjs().subtract(89 - i, 'day');
  // 根据星期与简易噪声生成活跃度：0~5
  const base = [0, 1, 2, 3, 2, 1, 0][d.day()];
  const noise = Math.max(0, Math.round(base + (Math.sin(i / 3) + Math.random() * 1.5)));
  return { date: d.format('YYYY-MM-DD'), value: Math.min(5, noise) };
});

// 计算连续学习天数（基于热力图或趋势数据）
function calcStreak(dates: Array<{ date: string; value: number }>): { current: number; best: number } {
  if (!dates.length) return { current: 0, best: 0 };
  // 按日期升序
  const arr = [...dates].sort((a, b) => dayjs(a.date).valueOf() - dayjs(b.date).valueOf());
  // 计算 best streak
  let best = 0;
  let cur = 0;
  let prev = dayjs(arr[0].date).subtract(1, 'day');
  arr.forEach(item => {
    const d = dayjs(item.date);
    if (item.value > 0 && d.diff(prev, 'day') === 1) {
      cur += 1;
    } else if (item.value > 0) {
      cur = 1;
    } else {
      cur = 0;
    }
    prev = d;
    best = Math.max(best, cur);
  });
  // 计算当前 streak（从今天往前倒推）
  let current = 0;
  let cursor = dayjs().startOf('day');
  const map = new Map(arr.map(i => [dayjs(i.date).format('YYYY-MM-DD'), i.value]));
  while (true) {
    const key = cursor.format('YYYY-MM-DD');
    const v = map.get(key) || 0;
    if (v > 0) {
      current += 1;
      cursor = cursor.subtract(1, 'day');
    } else {
      break;
    }
  }
  return { current, best };
}

// 数据接口定义
interface DashboardSummary {
  total_study_time: number;
  total_questions: number;
  accuracy_rate: number;
  knowledge_points_mastered: number;
  weak_points_count: number;
  recent_performance: {
    trend: 'improving' | 'stable' | 'declining';
    change_rate: number;
  };
}

interface LearningProgress {
  subject_progress: Array<{
    subject_name: string;
    progress: number;
    total_time: number;
    mastery_rate: number;
  }>;
  weekly_progress: Array<{
    week: string;
    study_time: number;
    questions_count: number;
    accuracy: number;
  }>;
  overall_trend: 'improving' | 'stable' | 'declining';
}

interface KnowledgeMastery {
  mastered_points: Array<{
    knowledge_point: string;
    mastery_level: number;
    practice_count: number;
    last_practiced: string;
  }>;
  weak_points: Array<{
    knowledge_point: string;
    mastery_level: number;
    error_count: number;
    suggestions: string[];
  }>;
  mastery_distribution: {
    excellent: number;
    good: number;
    average: number;
    poor: number;
  };
}

interface PerformanceTrends {
  accuracy_trend: Array<{
    date: string;
    accuracy: number;
    questions_count: number;
  }>;
  efficiency_trend: Array<{
    date: string;
    avg_time_per_question: number;
    total_questions: number;
  }>;
  subject_performance: Array<{
    subject_name: string;
    accuracy_trend: number;
    efficiency_trend: number;
    recent_accuracy: number;
  }>;
}

interface StudyStatistics {
  daily_stats: Array<{
    date: string;
    study_time: number;
    questions_count: number;
    accuracy: number;
  }>;
  subject_distribution: Array<{
    subject_name: string;
    time_spent: number;
    percentage: number;
  }>;
  peak_hours: Array<{
    hour: number;
    activity_level: number;
  }>;
}

interface LearningRecommendations {
  priority_topics: Array<{
    topic: string;
    priority_score: number;
    reason: string;
    estimated_time: number;
  }>;
  study_plan: Array<{
    date: string;
    recommended_topics: string[];
    estimated_duration: number;
  }>;
  learning_resources: Array<{
    topic: string;
    resource_type: string;
    resource_name: string;
    difficulty_level: number;
  }>;
}

const LearningAnalytics: React.FC = () => {
  const [loading, setLoading] = useState(false);
  const [activeTab, setActiveTab] = useState('dashboard');
  const [dashboardData, setDashboardData] = useState<DashboardSummary | null>(USE_MOCK ? mockDashboard : null);
  const [progressData, setProgressData] = useState<LearningProgress | null>(USE_MOCK ? mockProgress : null);
  const [masteryData, setMasteryData] = useState<KnowledgeMastery | null>(USE_MOCK ? mockMastery : null);
  const [trendsData, setTrendsData] = useState<PerformanceTrends | null>(null);
  const [statisticsData, setStatisticsData] = useState<StudyStatistics | null>(null);
  const [recommendationsData, setRecommendationsData] = useState<LearningRecommendations | null>(USE_MOCK ? mockRecommendations : null);

  // 热力图与连续学习天数
  const [heatmapData, setHeatmapData] = useState<Array<{ date: string; value: number }>>(USE_MOCK ? mockHeatmap : []);
  const [{ current: streakCurrent, best: streakBest }, setStreak] = useState<{ current: number; best: number }>(
    USE_MOCK ? calcStreak(mockHeatmap) : { current: 0, best: 0 }
  );

  // 学习趋势（7/15/30 天）
  const [trendDays, setTrendDays] = useState<number>(7);
  const [trendLoading, setTrendLoading] = useState<boolean>(false);
  const [trendSeries, setTrendSeries] = useState<Array<{ date: string; value: number }>>([]);
  const chartRef = useRef<HTMLDivElement>(null);
  const [chartWidth, setChartWidth] = useState<number>(560);
  useLayoutEffect(() => {
    if (!chartRef.current) return;
    const ro = new ResizeObserver(entries => {
      for (const entry of entries) {
        const w = Math.floor((entry.contentRect?.width || (entry.target as HTMLElement).clientWidth) - 32);
        if (w > 0) setChartWidth(w);
      }
    });
    ro.observe(chartRef.current);
    return () => ro.disconnect();
  }, []);

  // 热力图自适应
  const heatmapRef = useRef<HTMLDivElement>(null);
  const [heatmapWidth, setHeatmapWidth] = useState<number>(0);
  useLayoutEffect(() => {
    if (!heatmapRef.current) return;
    const ro = new ResizeObserver(entries => {
      for (const entry of entries) {
        const w = Math.floor(entry.contentRect?.width || (entry.target as HTMLElement).clientWidth);
        if (w > 0) setHeatmapWidth(w);
      }
    });
    ro.observe(heatmapRef.current);
    return () => ro.disconnect();
  }, []);

  // 雷达图自适应
  const radarRef = useRef<HTMLDivElement>(null);
  const [radarSize, setRadarSize] = useState<number>(260);
  useLayoutEffect(() => {
    if (!radarRef.current) return;
    const ro = new ResizeObserver(entries => {
      for (const entry of entries) {
        const w = Math.floor((entry.contentRect?.width || (entry.target as HTMLElement).clientWidth));
        // 留出左右内边距，限制最大值
        const s = Math.max(220, Math.min(340, w - 56));
        if (s > 0) setRadarSize(s);
      }
    });
    ro.observe(radarRef.current);
    return () => ro.disconnect();
  }, []);

  // 获取仪表板摘要数据
  const fetchDashboardSummary = async () => {
    if (USE_MOCK) {
      setDashboardData(mockDashboard);
      return;
    }
    try {
      const response: any = await api.get('/learning-analytics/dashboard-summary');
      if (response.success) {
        setDashboardData(response.data);
      }
    } catch (error) {
      console.error('获取仪表板数据失败:', error);
      message.error('获取仪表板数据失败');
    }
  };

  // 获取学习进度数据
  const fetchLearningProgress = async () => {
    if (USE_MOCK) {
      setProgressData(mockProgress);
      return;
    }
    try {
      const response: any = await api.get('/learning-analytics/progress');
      if (response.success) {
        setProgressData(response.data);
      }
    } catch (error) {
      console.error('获取学习进度数据失败:', error);
      message.error('获取学习进度数据失败');
    }
  };

  // 获取知识点掌握情况
  const fetchKnowledgeMastery = async () => {
    if (USE_MOCK) {
      setMasteryData(mockMastery);
      return;
    }
    try {
      const response: any = await api.get('/learning-analytics/knowledge-mastery');
      if (response.success) {
        setMasteryData(response.data);
      }
    } catch (error) {
      console.error('获取知识点掌握数据失败:', error);
      message.error('获取知识点掌握数据失败');
    }
  };

  // 获取学习建议
  const fetchRecommendations = async () => {
    if (USE_MOCK) {
      setRecommendationsData(mockRecommendations);
      return;
    }
    try {
      const response: any = await api.get('/learning-analytics/learning-recommendations');
      if (response.success) {
        setRecommendationsData(response.data);
      }
    } catch (error) {
      console.error('获取学习建议失败:', error);
      message.error('获取学习建议失败');
    }
  };

  // 获取学习统计
  const fetchStudyStatistics = async () => {
    if (USE_MOCK) {
      // 可按需补充统计Mock，这里先沿用进度中的subject分布与周统计
      setStatisticsData({
        daily_stats: mockTrendMap[30].map(d => ({
          date: dayjs(d.date, 'MM-DD').format('YYYY-MM-DD'),
          study_time: 30 + Math.round(Math.random() * 40),
          questions_count: 10 + Math.round(Math.random() * 20),
          accuracy: 0.7 + Math.random() * 0.2
        })),
        subject_distribution: mockProgress.subject_progress.map(s => ({
          subject_name: s.subject_name,
          time_spent: s.total_time,
          percentage: Number((s.total_time / mockProgress.subject_progress.reduce((acc, v) => acc + v.total_time, 0)) * 100).toFixed(1) as any
        })),
        peak_hours: Array.from({ length: 12 }).map((_, i) => ({
          hour: 8 + i,
          activity_level: Math.round(30 + Math.random() * 70)
        }))
      });
      return;
    }
    try {
      const response: any = await api.get('/learning-analytics/study-statistics');
      if (response.success) {
        setStatisticsData(response.data);
      }
    } catch (error) {
      console.error('获取学习统计失败:', error);
      message.error('获取学习统计失败');
    }
  };

  // 初始化数据
  useEffect(() => {
    fetchDashboardSummary();
    if (USE_MOCK) {
      setHeatmapData(mockHeatmap);
      setStreak(calcStreak(mockHeatmap));
    }
  }, []);

  // 拉取学习趋势
  const fetchTrend = async (days: number) => {
    if (USE_MOCK) {
      setTrendLoading(true);
      setTimeout(() => {
        setTrendSeries(mockTrendMap[days] || []);
        setTrendLoading(false);
      }, 300);
      return;
    }
    try {
      setTrendLoading(true);
      const res: any = await analyticsApi.getOverview('1', days);
      const trend =
        res?.data?.trend ||
        res?.trend ||
        res?.data?.overview?.trend ||
        res?.overview?.trend ||
        [];
      const normalized = Array.isArray(trend)
        ? trend.map((d: any) => ({
            date: d.date || d.day || d.ds || '',
            value: Number(d.value ?? d.accuracy ?? d.questions ?? d.score ?? 0)
          }))
        : [];
      setTrendSeries(normalized);
    } catch (e) {
      console.error('加载学习趋势失败', e);
      setTrendSeries([]);
    } finally {
      setTrendLoading(false);
    }
  };

  // 切换 tab 或天数时加载趋势
  useEffect(() => {
    if (activeTab === 'dashboard') {
      fetchTrend(trendDays);
    }
  }, [activeTab, trendDays]);

  // 根据活跃标签页加载对应数据
  useEffect(() => {
    switch (activeTab) {
      case 'progress':
        if (!progressData) fetchLearningProgress();
        break;
      case 'mastery':
        if (!masteryData) fetchKnowledgeMastery();
        break;
      case 'statistics':
        if (!statisticsData) fetchStudyStatistics();
        break;
      case 'recommendations':
        if (!recommendationsData) fetchRecommendations();
        break;
    }
  }, [activeTab]);

  // 格式化时间
  const formatTime = (minutes: number) => {
    const hours = Math.floor(minutes / 60);
    const mins = minutes % 60;
    return hours > 0 ? `${hours}小时${mins}分钟` : `${mins}分钟`;
  };

  // 获取趋势颜色和图标
  const getTrendDisplay = (trend: string, changeRate?: number) => {
    const rate = changeRate || 0;
    switch (trend) {
      case 'improving':
        return { color: '#52c41a', text: '上升', icon: '↗️' };
      case 'declining':
        return { color: '#ff4d4f', text: '下降', icon: '↘️' };
      default:
        return { color: '#1890ff', text: '稳定', icon: '→' };
    }
  };

  // 获取掌握程度颜色
  const getMasteryColor = (level: number) => {
    if (level >= 0.8) return '#52c41a';
    if (level >= 0.6) return '#faad14';
    if (level >= 0.4) return '#fa8c16';
    return '#ff4d4f';
  };

  // 获取掌握程度文本
  const getMasteryText = (level: number) => {
    if (level >= 0.8) return '优秀';
    if (level >= 0.6) return '良好';
    if (level >= 0.4) return '一般';
    return '待提高';
  };

  // 渲染仪表板概览
  const renderDashboard = () => {
    if (!dashboardData) {
      return <Spin size="large" style={{ display: 'block', textAlign: 'center', padding: '50px' }} />;
    }

    const trendDisplay = getTrendDisplay(dashboardData.recent_performance.trend, dashboardData.recent_performance.change_rate);

    return (
      <div>
        <Row gutter={[16, 16]} style={{ marginBottom: 24 }}>
          <Col span={6}>
            <Card>
              <Statistic
                title="总学习时长"
                value={formatTime(dashboardData.total_study_time)}
                prefix={<ClockCircleOutlined />}
                valueStyle={{ color: '#1890ff' }}
              />
            </Card>
          </Col>
          <Col span={6}>
            <Card>
              <Statistic
                title="答题总数"
                value={dashboardData.total_questions}
                prefix={<BookOutlined />}
                valueStyle={{ color: '#52c41a' }}
              />
            </Card>
          </Col>
          <Col span={6}>
            <Card>
              <Statistic
                title="正确率"
                value={dashboardData.accuracy_rate}
                suffix="%"
                prefix={<CheckCircleOutlined />}
                valueStyle={{ color: '#faad14' }}
                precision={1}
              />
            </Card>
          </Col>
          <Col span={6}>
            <Card>
              <Statistic
                title="掌握知识点"
                value={dashboardData.knowledge_points_mastered}
                prefix={<TrophyOutlined />}
                valueStyle={{ color: '#722ed1' }}
              />
            </Card>
          </Col>
        </Row>

        <Row gutter={[16, 16]} align="stretch">
          <Col span={12}>
            <Card
              style={{ height: '100%' }}
              title="学习趋势"
              extra={
                <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
                  <Tag color={trendDisplay.color} style={{ margin: 0 }}>
                    {trendDisplay.icon} {trendDisplay.text}
                  </Tag>
                  <Segmented
                    size="small"
                    value={trendDays}
                    onChange={(v) => setTrendDays(Number(v))}
                    options={[
                      { label: '7天', value: 7 },
                      { label: '15天', value: 15 },
                      { label: '30天', value: 30 }
                    ]}
                  />
                </div>
              }
              styles={{ body: { paddingBottom: 12 } }}
            >
              <div style={{ padding: '4px 0' }} ref={chartRef}>
                {trendLoading ? (
                  <Spin />
                ) : (
                  <SparkLine
                    width={chartWidth}
                    height={220}
                    data={trendSeries}
                    lineColor="#5b8ff9"
                    fillColor="rgba(91,143,249,0.18)"
                    strokeWidth={2}
                    showAxes
                    yLabel="分钟"
                    xLabel="天数"
                    showLastValue={false}
                  />
                )}

              </div>
            </Card>
          </Col>
          <Col span={12}>
            <Card
              style={{ height: '100%' }}
              title="薄弱环节"
              extra={<Tag color="gold">{dashboardData.weak_points_count} 个</Tag>}
              styles={{ body: { display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center' } }}
            >
              <div style={{ textAlign: 'center', padding: '12px 20px 20px' }}>
                <ExclamationCircleOutlined style={{ fontSize: 36, color: '#faad14', marginBottom: 8 }} />
                <div style={{ marginBottom: 12 }}>
                  <Text type="secondary">发现 {dashboardData.weak_points_count} 个需要重点关注的知识点</Text>
                </div>
                <Space>
                  <Button type="primary" size="small" onClick={() => setActiveTab('mastery')}>查看详情</Button>
                  <Button size="small">生成练习</Button>
                </Space>
              </div>
            </Card>
          </Col>
        </Row>

        {/* 学习热力图 + 能力雷达图 */}
        <Row gutter={[24, 24]} style={{ marginTop: 24 }} align="stretch">
          <Col xs={24} sm={24} md={12}>
            <Card
              style={{ height: '100%' }}
              title={
                <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                  <span>学习热力图</span>
                  <Tag color="blue" style={{ marginLeft: 4 }}>近90天</Tag>
                </div>
              }
              extra={<Text type="secondary">颜色越深活跃度越高</Text>}
              styles={{ body: { minHeight: 280, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center' } }}
            >
              <div ref={heatmapRef} style={{ width: '100%' }}>
                <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 16 }}>
                  <div style={{ display: 'flex', alignItems: 'flex-start', gap: 12 }}>
                    {/* 星期标注 */}
                    <div style={{ display: 'grid', gridTemplateRows: 'repeat(7, 18px)', rowGap: 8, paddingTop: 2 }}>
                      {['日', '一', '二', '三', '四', '五', '六'].map((w) => (
                        <Text key={w} type="secondary" style={{ fontSize: 12 }}>{w}</Text>
                      ))}
                    </div>
                    {/* 自适应列数的 7xN 网格 */}
                    <div style={{ display: 'grid', gridTemplateRows: 'repeat(7, 18px)', gridAutoFlow: 'column', columnGap: 8, rowGap: 8 }}>
                      {(() => {
                        const cell = 18; // 单元格宽度
                        const gapX = 8;
                        const labelW = 26; // 左侧星期列预估宽
                        const usable = Math.max(0, (heatmapWidth || 0) - labelW);
                        const perCol = cell + gapX;
                        const maxCols = perCol > 0 ? Math.max(1, Math.floor(usable / perCol)) : 1;
                        // 取最近 maxCols*7 天（周对齐）
                        const arr = [...heatmapData].sort((a, b) => dayjs(a.date).valueOf() - dayjs(b.date).valueOf());
                        const need = maxCols * 7;
                        const last = arr.slice(-need);
                        // 对齐到从周日开始
                        const startOffset = dayjs(last[0]?.date || dayjs()).day();
                        const padded = [
                          ...Array.from({ length: startOffset }).map(() => ({ date: '', value: -1 })),
                          ...last
                        ];
                        return padded.map((item, idx) => {
                          const v = item.value ?? -1;
                          const color = v < 0
                            ? 'transparent'
                            : v === 0 ? '#eef3f8'
                            : v === 1 ? '#c6e48b'
                            : v === 2 ? '#7bc96f'
                            : v === 3 ? '#239a3b'
                            : v >= 4 ? '#196127' : '#eef3f8';
                          return (
                            <div
                              key={idx}
                              title={item.date ? `${item.date} · 活跃 ${v}` : ''}
                              style={{ width: cell, height: cell, borderRadius: 3, background: color, border: '1px solid #eef3f8' }}
                            />
                          );
                        });
                      })()}
                    </div>
                  </div>
                  {/* 图例 */}
                  <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                    <Text type="secondary" style={{ fontSize: 12 }}>少</Text>
                    {['#eef3f8','#c6e48b','#7bc96f','#239a3b','#196127'].map((c, i) => (
                      <div key={i} style={{ width: 16, height: 16, borderRadius: 3, background: c, border: '1px solid #eef3f8' }} />
                    ))}
                    <Text type="secondary" style={{ fontSize: 12 }}>多</Text>
                  </div>
                </div>
              </div>
            </Card>
          </Col>

          <Col xs={24} sm={24} md={12}>
            <Card
              style={{ height: '100%' }}
              title="能力雷达图"
              extra={<Tag color="blue">九大学科</Tag>}
              styles={{ body: { minHeight: 280, display: 'flex', alignItems: 'center', justifyContent: 'center' } }}
            >
              <div ref={radarRef} style={{ width: '100%', display: 'flex', justifyContent: 'center' }}>
                {(() => {
                  const subj = (USE_MOCK ? mockProgress : progressData)?.subject_progress || [];
                  if (!subj.length) return <Spin />;
                  const size = radarSize;
                  const cx = size / 2;
                  const cy = size / 2;
                  const radius = Math.max(90, size / 2 - 24);
                  const n = subj.length; // 期望9
                  const angle = (i: number) => (-Math.PI / 2) + (2 * Math.PI * i) / n;
                  const valAt = (i: number) => Math.max(0, Math.min(1, subj[i].mastery_rate ?? subj[i].progress ?? 0));
                  const pt = (i: number, rScale = 1) => {
                    const a = angle(i);
                    const r = radius * rScale * (valAt(i) || 0);
                    return { x: cx + r * Math.cos(a), y: cy + r * Math.sin(a) };
                  };
                  const axisEnd = (i: number) => {
                    const a = angle(i);
                    return { x: cx + radius * Math.cos(a), y: cy + radius * Math.sin(a) };
                  };
                  // 网格圈
                  const rings = [0.4, 0.7, 1];
                  // 多边形路径
                  const pathD = subj.map((_, i) => {
                    const p = pt(i, 1);
                    return `${i === 0 ? 'M' : 'L'} ${p.x},${p.y}`;
                  }).join(' ') + ' Z';

                  return (
                    <svg width={size} height={size} role="img" aria-label="subject radar">
                      {/* 网格圈 */}
                      {rings.map((rs, idx) => (
                        <circle key={idx} cx={cx} cy={cy} r={radius * rs} fill="none" stroke="#eef3f8" />
                      ))}
                      {/* 轴线与标签 */}
                      {subj.map((s, i) => {
                        const end = axisEnd(i);
                        const lblR = radius + 12;
                        const a = angle(i);
                        const lx = cx + lblR * Math.cos(a);
                        const ly = cy + lblR * Math.sin(a);
                        return (
                          <g key={s.subject_name}>
                            <line x1={cx} y1={cy} x2={end.x} y2={end.y} stroke="#d9d9d9" />
                            <text x={lx} y={ly} fontSize={12} fill="#8c8c8c" textAnchor={Math.cos(a) > 0.2 ? 'start' : Math.cos(a) < -0.2 ? 'end' : 'middle'} dy={Math.sin(a) > 0.2 ? 12 : Math.sin(a) < -0.2 ? -4 : 4}>
                              {s.subject_name}
                            </text>
                          </g>
                        );
                      })}
                      {/* 能力多边形 */}
                      <path d={pathD} fill="rgba(91,143,249,0.18)" stroke="#5b8ff9" strokeWidth={2} />
                      {/* 顶点圆点 */}
                      {subj.map((_, i) => {
                        const p = pt(i, 1);
                        return <circle key={i} cx={p.x} cy={p.y} r={3} fill="#5b8ff9" />;
                      })}
                    </svg>
                  );
                })()}
              </div>
            </Card>
          </Col>
        </Row>
      </div>
    );
  };

  // 渲染学习进度
  const renderProgress = () => {
    if (!progressData) {
      return <Spin size="large" style={{ display: 'block', textAlign: 'center', padding: '50px' }} />;
    }

    const subjectColumns = [
      {
        title: '学科',
        dataIndex: 'subject_name',
        key: 'subject_name',
      },
      {
        title: '学习进度',
        dataIndex: 'progress',
        key: 'progress',
        render: (progress: number) => (
          <Progress percent={Math.round(progress * 100)} size="small" />
        ),
      },
      {
        title: '学习时长',
        dataIndex: 'total_time',
        key: 'total_time',
        align: 'center',
        render: (time: number) => formatTime(time),
      },
      {
        title: '掌握率',
        dataIndex: 'mastery_rate',
        key: 'mastery_rate',
        align: 'center',
        render: (rate: number) => (
          <Tag color={getMasteryColor(rate)}>
            {(rate * 100).toFixed(1)}%
          </Tag>
        ),
      },
    ];

    return (
      <div>
        <Card title="学科学习进度" style={{ marginBottom: 24 }}>
          <Table
            columns={subjectColumns}
            dataSource={progressData.subject_progress}
            rowKey="subject_name"
            pagination={false}
            size="small"
          />
        </Card>

        <Card title="周学习统计">
          <Table
            columns={[
              { title: '周期', dataIndex: 'week', key: 'week' },
              { title: '学习时长', dataIndex: 'study_time', key: 'study_time', render: (time: number) => formatTime(time) },
              { title: '答题数量', dataIndex: 'questions_count', key: 'questions_count' },
              { title: '正确率', dataIndex: 'accuracy', key: 'accuracy', render: (acc: number) => `${(acc * 100).toFixed(1)}%` },
            ]}
            dataSource={progressData.weekly_progress}
            rowKey="week"
            pagination={false}
            size="small"
          />
        </Card>
      </div>
    );
  };

  // 渲染知识点掌握情况
  const renderMastery = () => {
    if (!masteryData) {
      return <Spin size="large" style={{ display: 'block', textAlign: 'center', padding: '50px' }} />;
    }

    return (
      <div>
        <Row gutter={[16, 16]} style={{ marginBottom: 24 }}>
          <Col span={6}>
            <Card>
              <Statistic
                title="优秀"
                value={masteryData.mastery_distribution.excellent}
                valueStyle={{ color: '#52c41a' }}
                suffix="个"
              />
            </Card>
          </Col>
          <Col span={6}>
            <Card>
              <Statistic
                title="良好"
                value={masteryData.mastery_distribution.good}
                valueStyle={{ color: '#faad14' }}
                suffix="个"
              />
            </Card>
          </Col>
          <Col span={6}>
            <Card>
              <Statistic
                title="一般"
                value={masteryData.mastery_distribution.average}
                valueStyle={{ color: '#fa8c16' }}
                suffix="个"
              />
            </Card>
          </Col>
          <Col span={6}>
            <Card>
              <Statistic
                title="待提高"
                value={masteryData.mastery_distribution.poor}
                valueStyle={{ color: '#ff4d4f' }}
                suffix="个"
              />
            </Card>
          </Col>
        </Row>

        <Row gutter={[16, 16]} align="stretch">
          <Col span={12}>
            <Card title="已掌握知识点" extra={<Tag color="green">{masteryData.mastered_points.length} 个</Tag>} style={{ height: '100%' }}>
              <List
                size="small"
                dataSource={masteryData.mastered_points.slice(0, 5)}
                renderItem={(item) => (
                  <List.Item>
                    <List.Item.Meta
                      avatar={<Avatar style={{ backgroundColor: getMasteryColor(item.mastery_level) }}>{getMasteryText(item.mastery_level)[0]}</Avatar>}
                      title={item.knowledge_point}
                      description={`练习 ${item.practice_count} 次 · 掌握度 ${(item.mastery_level * 100).toFixed(0)}%`}
                    />
                  </List.Item>
                )}
              />
            </Card>
          </Col>
          <Col span={12}>
            <Card title="薄弱知识点" extra={<Tag color="orange">{masteryData.weak_points.length} 个</Tag>} style={{ height: '100%' }}>
              <List
                size="small"
                dataSource={masteryData.weak_points.slice(0, 5)}
                renderItem={(item) => (
                  <List.Item>
                    <List.Item.Meta
                      avatar={<Avatar style={{ backgroundColor: getMasteryColor(item.mastery_level) }}>{getMasteryText(item.mastery_level)[0]}</Avatar>}
                      title={item.knowledge_point}
                      description={`错误 ${item.error_count} 次 · 掌握度 ${(item.mastery_level * 100).toFixed(0)}%`}
                    />
                    <div>
                      {item.suggestions.slice(0, 2).map((suggestion, index) => (
                        <Tag key={index}>{suggestion}</Tag>
                      ))}
                    </div>
                  </List.Item>
                )}
              />
            </Card>
          </Col>
        </Row>
      </div>
    );
  };

  // 渲染学习建议
  const renderRecommendations = () => {
    if (!recommendationsData) {
      return <Spin size="large" style={{ display: 'block', textAlign: 'center', padding: '50px' }} />;
    }

    return (
      <div>
        <Card title="优先学习主题" style={{ marginBottom: 24 }}>
          <List
            dataSource={recommendationsData.priority_topics}
            renderItem={(item) => (
              <List.Item
                actions={[
                  <div style={{ width: 120, textAlign: 'right' }}>
                    <Progress percent={item.priority_score * 20} size="small" showInfo={false} />
                    <Text type="secondary" style={{ fontSize: '12px' }}>优先级: {item.priority_score}/5</Text>
                  </div>,
                  <Text type="secondary" style={{ width: 80, textAlign: 'center' }}>{item.estimated_time}分钟</Text>,
                  <Button type="primary" size="small">开始学习</Button>
                ]}
              >
                <List.Item.Meta
                  avatar={<Avatar style={{ backgroundColor: '#1890ff' }}><BulbOutlined /></Avatar>}
                  title={item.topic}
                  description={item.reason}
                />
              </List.Item>
            )}
          />
        </Card>

        <Card title="学习计划建议">
          <List
            dataSource={recommendationsData.study_plan.slice(0, 7)}
            renderItem={(item) => (
              <List.Item>
                <List.Item.Meta
                  avatar={<Avatar style={{ backgroundColor: '#52c41a' }}><CalendarOutlined /></Avatar>}
                  title={dayjs(item.date).format('MM月DD日')}
                  description={
                    <div>
                      <div>推荐主题: {item.recommended_topics.join(', ')}</div>
                      <Text type="secondary">预计时长: {item.estimated_duration}分钟</Text>
                    </div>
                  }
                />
              </List.Item>
            )}
          />
        </Card>
      </div>
    );
  };

  return (
    <div style={{ padding: 24 }}>
      <div style={{ marginBottom: 24 }}>
        <Title level={2}>
          <BarChartOutlined style={{ marginRight: 12 }} />
          学习分析
        </Title>
        <Text type="secondary">
          基于AI分析您的学习数据，提供个性化的学习洞察和建议
        </Text>
      </div>

      <Tabs
        activeKey={activeTab}
        onChange={setActiveTab}
        items={[
          {
            key: 'dashboard',
            label: (
              <span>
                <BarChartOutlined />
                概览
              </span>
            ),
            children: renderDashboard()
          },
          {
            key: 'progress',
            label: (
              <span>
                <LineChartOutlined />
                学习进度
              </span>
            ),
            children: renderProgress()
          },
          {
            key: 'mastery',
            label: (
              <span>
                <TrophyOutlined />
                知识掌握
              </span>
            ),
            children: renderMastery()
          },
          {
            key: 'recommendations',
            label: (
              <span>
                <BulbOutlined />
                学习建议
              </span>
            ),
            children: renderRecommendations()
          }
        ]}
      />
    </div>
  );
};

export default LearningAnalytics;