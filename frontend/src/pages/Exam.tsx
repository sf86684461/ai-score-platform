import React, { useState } from 'react';
import {
  Card,
  Table,
  Button,
  Tag,
  Space,
  Modal,
  Form,
  Input,
  Select,
  DatePicker,
  Radio,
  Checkbox,
  Progress,
  Statistic,
  Row,
  Col,
  Tabs,
  List,
  Avatar,
  Typography,
  App as AntdApp,
  Tooltip,
  Badge,
  Popconfirm,
  Divider,
  Steps,
  Alert
} from 'antd';
import {
  BookOutlined,
  TrophyOutlined,
  ClockCircleOutlined,
  CheckCircleOutlined,
  ExclamationCircleOutlined,
  PlusOutlined,
  EditOutlined,
  DeleteOutlined,
  EyeOutlined,
  BarChartOutlined,
  PlayCircleOutlined,
  PauseCircleOutlined,
  FileTextOutlined,
  StarOutlined
} from '@ant-design/icons';
import type { ExamSession, Question, Subject } from '../types';
import { diagnosisApi, examPaperApi, analyticsApi } from '../services/api';
import { buildLocalQuestions } from '../data/localQuestions';

const { TextArea } = Input;
const { Option } = Select;
const { RangePicker } = DatePicker;
const { Title, Text } = Typography;
// const { TabPane } = Tabs; // 已弃用，改用items属性
const { Step } = Steps;

// 扩展考试会话类型
interface ExtendedExamSession extends ExamSession {
  subjectName?: string;
  questionCount?: number;
  passedCount?: number;
  accuracy?: number;
}

// 考试统计数据类型
interface ExamStats {
  totalExams: number;
  completedExams: number;
  averageScore: number;
  passRate: number;
  subjectPerformance: { subject: string; score: number; count: number }[];
  recentExams: { date: string; score: number; subject: string }[];
}

// 模拟学科数据
const mockSubjects: Subject[] = [
  { id: 1, name: '数学', description: '数学学科', created_at: '2024-01-01' },
  { id: 2, name: '物理', description: '物理学科', created_at: '2024-01-01' },
  { id: 3, name: '化学', description: '化学学科', created_at: '2024-01-01' },
  { id: 4, name: '生物', description: '生物学科', created_at: '2024-01-01' },
  { id: 5, name: '语文', description: '语文学科', created_at: '2024-01-01' },
  { id: 6, name: '英语', description: '英语学科', created_at: '2024-01-01' },
  { id: 7, name: '政治', description: '政治学科', created_at: '2024-01-01' },
  { id: 8, name: '历史', description: '历史学科', created_at: '2024-01-01' },
  { id: 9, name: '地理', description: '地理学科', created_at: '2024-01-01' }
];

// 模拟考试数据
const mockExamSessions: ExtendedExamSession[] = [
  {
    id: 1,
    user_id: 1,
    exam_type: 'practice',
    subject_id: 1,
    total_questions: 20,
    correct_answers: 16,
    score: 80,
    time_spent: 1800,
    started_at: '2024-01-15T10:00:00Z',
    completed_at: '2024-01-15T10:30:00Z',
    subjectName: '数学',
    questionCount: 20,
    passedCount: 16,
    accuracy: 80
  },
  {
    id: 2,
    user_id: 1,
    exam_type: 'formal',
    subject_id: 2,
    total_questions: 25,
    correct_answers: 20,
    score: 85,
    time_spent: 2400,
    started_at: '2024-01-14T14:00:00Z',
    completed_at: '2024-01-14T14:40:00Z',
    subjectName: '物理',
    questionCount: 25,
    passedCount: 20,
    accuracy: 85
  },
  {
    id: 3,
    user_id: 1,
    exam_type: 'practice',
    subject_id: 3,
    total_questions: 15,
    correct_answers: 12,
    score: 75,
    time_spent: 1200,
    started_at: '2024-01-13T09:00:00Z',
    completed_at: '2024-01-13T09:20:00Z',
    subjectName: '化学',
    questionCount: 15,
    passedCount: 12,
    accuracy: 75
  }
];

// 模拟题目数据
const mockQuestions: Question[] = [
  {
    id: 1,
    subject_id: 1,
    knowledge_point_ids: [1, 2],
    content: '函数f(x)=x²-2x+1的最小值是？',
    question_type: 'single_choice',
    options: ['0', '1', '-1', '2'],
    correct_answer: '0',
    difficulty_level: 3,
    explanation: '这是一个二次函数，开口向上，顶点为(1,0)，所以最小值为0。',
    created_at: '2024-01-01T00:00:00Z'
  },
  {
    id: 2,
    subject_id: 1,
    knowledge_point_ids: [3],
    content: '求导数：f(x)=3x²+2x-1，f\'(x)=？',
    question_type: 'single_choice',
    options: ['6x+2', '3x+2', '6x-1', '3x-1'],
    correct_answer: '6x+2',
    difficulty_level: 2,
    explanation: '根据求导法则，f\'(x)=6x+2。',
    created_at: '2024-01-01T00:00:00Z'
  }
];

// 模拟统计数据
const mockExamStats: ExamStats = {
  totalExams: 15,
  completedExams: 12,
  averageScore: 78.5,
  passRate: 80,
  subjectPerformance: [
    { subject: '数学', score: 82, count: 5 },
    { subject: '物理', score: 78, count: 4 },
    { subject: '化学', score: 75, count: 3 }
  ],
  recentExams: [
    { date: '2024-01-15', score: 80, subject: '数学' },
    { date: '2024-01-14', score: 85, subject: '物理' },
    { date: '2024-01-13', score: 75, subject: '化学' },
    { date: '2024-01-12', score: 88, subject: '数学' },
    { date: '2024-01-11', score: 72, subject: '物理' }
  ]
};

const ExamPage: React.FC = () => {
  const { modal, message } = AntdApp.useApp();
  const [examSessions, setExamSessions] = useState<ExtendedExamSession[]>(mockExamSessions);
  const [currentQuestions, setCurrentQuestions] = useState<Question[]>(mockQuestions);
  const [examStats, setExamStats] = useState<ExamStats>(mockExamStats);
const [statsLoading, setStatsLoading] = useState(false);
  const [isExamModalVisible, setIsExamModalVisible] = useState(false);
  const [isQuestionModalVisible, setIsQuestionModalVisible] = useState(false);
  const [currentExam, setCurrentExam] = useState<ExtendedExamSession | null>(null);
  const [currentQuestionIndex, setCurrentQuestionIndex] = useState(0);
  const [userAnswers, setUserAnswers] = useState<Record<number, string>>({});
  const [examInProgress, setExamInProgress] = useState(false);
  const [examTimeLeft, setExamTimeLeft] = useState(3600); // 60分钟
  const [form] = Form.useForm();
  const [starting, setStarting] = useState(false);
  // 记录本次考试配置
  const [currentExamConfig, setCurrentExamConfig] = useState<{
    subjectId: number;
    subjectName: string;
    examType: 'practice' | 'formal';
    questionCount: number;
    timeLimit: number;
  } | null>(null);

  // 加载学习分析数据（MVP）
  React.useEffect(() => {
    const loadStats = async () => {
      try {
        setStatsLoading(true);
        const userId = localStorage.getItem('user_id') || '1';
        const [ovRes, subRes]: any = await Promise.all([
          analyticsApi.getOverview(userId),
          analyticsApi.getSubjects(userId)
        ]);
        const ov = ovRes?.data ?? ovRes ?? {};
        const subs = Array.isArray(subRes?.data) ? subRes.data : (Array.isArray(subRes) ? subRes : []);
        const mapped = {
          totalExams: (ov?.totalExams ?? mockExamStats.totalExams),
          completedExams: (ov?.completedExams ?? mockExamStats.completedExams),
          averageScore: (ov?.averageScore ?? mockExamStats.averageScore),
          passRate: (ov?.passRate ?? mockExamStats.passRate),
          subjectPerformance: subs.map((s: any) => ({
            subject: s.subject || s.name || '未命名',
            score: Number(s.avg_score ?? s.score ?? 0),
            count: Number(s.count ?? 0)
          })),
          recentExams: (ov?.recent7d || []).map((d: any) => ({
            date: d.date || '',
            score: Number(d.accuracy ?? 0),
            subject: '综合'
          }))
        } as ExamStats;
        setExamStats(prev => ({
          ...prev,
          ...mapped,
          subjectPerformance: mapped.subjectPerformance.length ? mapped.subjectPerformance : prev.subjectPerformance,
          recentExams: mapped.recentExams.length ? mapped.recentExams : prev.recentExams
        }));
      } catch (e) {
        // 拉取失败维持 mock，不中断渲染
        console.warn('加载学习分析失败，已使用本地占位：', e);
      } finally {
        setStatsLoading(false);
      }
    };
    loadStats();
  }, []);

  // 根据学科ID获取名称
  const getSubjectNameById = (id: number) => {
    const s = mockSubjects.find(x => x.id === id);
    return s ? s.name : '未知学科';
  };

  // 倒计时：考试进行时每秒递减，到 0 自动提交
  React.useEffect(() => {
    if (!examInProgress || !isQuestionModalVisible) return;
    const timer = window.setInterval(() => {
      setExamTimeLeft(prev => {
        if (prev <= 1) {
          window.clearInterval(timer);
          // 自动提交（避免重复弹窗，可直接提交）
          handleSubmitExam();
          return 0;
        }
        return prev - 1;
      });
    }, 1000);
    return () => window.clearInterval(timer);
  }, [examInProgress, isQuestionModalVisible]);

  // 按所选学科与题量生成本地题目
  const generateQuestions = (subjectId: number, count: number): Question[] => {
    const subjectName = getSubjectNameById(subjectId);
    const optionsPool = ['A', 'B', 'C', 'D'];
    return Array.from({ length: count }).map((_, idx) => {
      const correctIndex = idx % 4;
      return {
        id: Date.now() + idx,
        subject_id: subjectId,
        knowledge_point_ids: [1],
        content: `【${subjectName}】第${idx + 1}题：这是一个示例题目，用于本地演示。请选择正确答案。`,
        question_type: 'single_choice',
        options: optionsPool.map((opt, i) => `${opt}. 选项${i + 1}`),
        correct_answer: `${optionsPool[correctIndex]}. 选项${correctIndex + 1}`,
        difficulty_level: ((idx % 5) + 1) as any,
        explanation: `本题为本地模拟数据，正确答案为第 ${correctIndex + 1} 项。`,
        created_at: new Date().toISOString()
      } as Question;
    });
  };

  // 判分：兼容 A/B/C/D、"A. 选项1"、直接文本、以及数组（多选）
  const isCorrect = (q: Question, userAns: any): boolean => {
    if (!q) return false;
    const opts = Array.isArray(q.options) ? q.options : [];
    // 规范化单个答案为可比较的文本
    const normalizeOne = (ans: any): string | null => {
      if (ans == null) return null;
      let s = String(ans).trim();
      // 若是 "A. ..." 取前缀字母；若是单个字母，映射到文本；否则使用原文本
      const letterMatch = /^[A-Da-d](?:\s*[\.|\)]\s*)?/.exec(s);
      if (letterMatch) {
        const ch = letterMatch[0].charAt(0).toUpperCase();
        const idx = ch.charCodeAt(0) - 65; // A->0
        return (typeof opts[idx] === 'string' ? (opts[idx] as string) : String(opts[idx] ?? s));
      }
      return s;
    };
    // 规范化答案（兼容数组）
    const normalize = (ans: any): string | string[] | null => {
      if (ans == null) return null;
      if (Array.isArray(ans)) {
        return (ans.map(a => normalizeOne(a)).filter(Boolean) as string[]);
      }
      return normalizeOne(ans);
    };

    const u = normalize(userAns);
    const c = normalize((q as any).correct_answer);

    if (Array.isArray(c)) {
      // 多选：集合相等（忽略顺序、去重）
      const setA = new Set((Array.isArray(u) ? u : [u]).filter(Boolean));
      const setB = new Set(c.filter(Boolean));
      if (setA.size !== setB.size) return false;
      for (const v of setB) if (!setA.has(v)) return false;
      return true;
    } else {
      return (u != null) && u === c;
    }
  };

  // 考试会话表格列配置
  const examColumns = [
    {
      title: '考试ID',
      dataIndex: 'id',
      key: 'id',
      width: 80
    },
    {
      title: '学科',
      dataIndex: 'subjectName',
      key: 'subjectName',
      render: (text: string) => <Tag color="blue">{text}</Tag>
    },
    {
      title: '考试类型',
      dataIndex: 'exam_type',
      key: 'exam_type',
      render: (type: string) => (
        <Tag color={type === 'formal' ? 'red' : 'green'}>
          {type === 'formal' ? '正式考试' : '练习考试'}
        </Tag>
      )
    },
    {
      title: '题目数量',
      dataIndex: 'total_questions',
      key: 'total_questions'
    },
    {
      title: '正确数量',
      dataIndex: 'correct_answers',
      key: 'correct_answers',
      render: (correct: number, record: ExtendedExamSession) => (
        <span style={{ color: correct >= record.total_questions * 0.6 ? '#52c41a' : '#ff4d4f' }}>
          {correct}/{record.total_questions}
        </span>
      )
    },
    {
      title: '得分',
      dataIndex: 'score',
      key: 'score',
      render: (score: number) => (
        <span style={{ color: score >= 60 ? '#52c41a' : '#ff4d4f', fontWeight: 'bold' }}>
          {score}分
        </span>
      )
    },
    {
      title: '用时',
      dataIndex: 'time_spent',
      key: 'time_spent',
      render: (time: number) => `${Math.floor(time / 60)}分${time % 60}秒`
    },
    {
      title: '开始时间',
      dataIndex: 'started_at',
      key: 'started_at',
      render: (date: string) => new Date(date).toLocaleString()
    },
    {
      title: '操作',
      key: 'action',
      render: (_: any, record: ExtendedExamSession) => (
        <Space size="middle">
          <Tooltip title="查看详情">
            <Button
              type="link"
              icon={<EyeOutlined />}
              onClick={() => handleViewExam(record)}
            />
          </Tooltip>
          <Tooltip title="重新考试">
            <Button
              type="link"
              icon={<PlayCircleOutlined />}
              onClick={() => handleRetakeExam(record)}
            />
          </Tooltip>
        </Space>
      )
    }
  ];

  // 处理创建新考试
  const handleCreateExam = () => {
    setIsExamModalVisible(true);
    form.resetFields();
  };

  // 处理开始考试
  const handleStartExam = async (values: any) => {
    try {
      setStarting(true);
      const subjectId = Number(values.subjectId);
      const subjectName = getSubjectNameById(subjectId);
      const count = Number(values.questionCount);
      const timeLimit = Number(values.timeLimit);
      const source = values.source || 'local';

      let qs: Question[] = [];

      if (source === 'local') {
        // 直接从本地题库组卷，极速响应
        qs = buildLocalQuestions(subjectName, count) as unknown as Question[];
        // 标注 subject_id
        qs = qs.map((q, idx) => ({ ...q, id: q.id ?? (Date.now() + idx), subject_id: subjectId }));
      } else if (source === 'bank') {
        // 从已解析试卷题库拉题
        const token = localStorage.getItem('token') || '';
        const papersRes: any = await examPaperApi.getExamPapers(token);
        const rawPapers = papersRes?.data ?? papersRes ?? [];
        let papers: any[] = [];
        if (Array.isArray(rawPapers)) {
          papers = rawPapers;
        } else if (Array.isArray(rawPapers?.items)) {
          papers = rawPapers.items;
        } else if (Array.isArray(rawPapers?.results)) {
          papers = rawPapers.results;
        } else if (rawPapers && typeof rawPapers === 'object') {
          try {
            papers = Object.values(rawPapers);
          } catch {
            papers = [];
          }
        }
        if (!papers.length) {
          message.warning('题库暂无试卷，已为你切换为本地题库');
          qs = buildLocalQuestions(subjectName, count) as unknown as Question[];
          qs = qs.map((q, idx) => ({ ...q, id: q.id ?? (Date.now() + idx), subject_id: subjectId }));
        }
        const selectedPaper = papers.find((p: any) => (p?.subject === subjectName || p?.subject_name === subjectName)) || papers[0];
        const paperId = selectedPaper?.id;
        if (!paperId) {
          message.warning('该学科未找到试卷，已为你切换为本地题库');
          qs = buildLocalQuestions(subjectName, count) as unknown as Question[];
          qs = qs.map((q, idx) => ({ ...q, id: q.id ?? (Date.now() + idx), subject_id: subjectId }));
        }
        const qsRes: any = await examPaperApi.getPaperQuestions(token, paperId);
        const rawQs = qsRes?.data ?? qsRes ?? [];
        const list = Array.isArray(rawQs) ? rawQs : (Array.isArray(rawQs?.questions) ? rawQs.questions : []);
        qs = list.slice(0, count).map((q: any, idx: number) => {
          const opts = Array.isArray(q?.options)
            ? q.options.map((o: any) => (typeof o === 'string' ? o : (o?.text || o?.label || o?.value || '')))
            : undefined;
          return {
            id: q?.id ?? (Date.now() + idx),
            subject_id: subjectId,
            knowledge_point_ids: q?.knowledge_point_ids ?? [],
            content: q?.content ?? q?.question ?? q?.title ?? '',
            question_type: (q?.question_type ?? 'single_choice') as any,
            options: opts,
            correct_answer: q?.correct_answer ?? q?.answer,
            difficulty_level: (q?.difficulty_level ?? q?.difficulty ?? 3) as any,
            explanation: q?.explanation ?? '',
            created_at: new Date().toISOString()
          } as Question;
        });
        if (qs.length === 0) {
          message.error('题库未返回题目，请检查后端服务或试卷内容。');
          return;
        }
      } else {
        // 调用后端按学科与题量生成题目
        const res: any = await diagnosisApi.generateQuestions(subjectName, count, 'medium');
        const data = res?.data ?? res;
        const list = Array.isArray(data?.questions) ? data.questions
          : (Array.isArray(data) ? data : []);
        qs = list.map((q: any, idx: number) => {
          const opts = Array.isArray(q?.options)
            ? q.options.map((o: any) => (typeof o === 'string' ? o : (o?.text || o?.label || o?.value || '')))
            : undefined;
          return {
            id: q?.id ?? (Date.now() + idx),
            subject_id: subjectId,
            knowledge_point_ids: q?.knowledge_point_ids ?? [],
            content: q?.content ?? q?.question ?? q?.title ?? '',
            question_type: (q?.question_type ?? 'single_choice') as any,
            options: opts,
            correct_answer: q?.correct_answer ?? q?.answer,
            difficulty_level: (q?.difficulty_level ?? q?.difficulty ?? 3) as any,
            explanation: q?.explanation ?? '',
            created_at: new Date().toISOString()
          } as Question;
        });
        if (qs.length === 0) {
          message.error('未获取到题目，请稍后重试或检查后端服务。');
          return;
        }
      }

      setCurrentQuestions(qs);
      setCurrentQuestionIndex(0);
      setUserAnswers({});
      setExamInProgress(true);
      setExamTimeLeft(timeLimit * 60);
      setIsExamModalVisible(false);
      setIsQuestionModalVisible(true);

      setCurrentExamConfig({
        subjectId,
        subjectName,
        examType: values.examType || 'practice',
        questionCount: count,
        timeLimit
      });

      message.success(`考试已开始（${subjectName}，${count}题，来源：${source === 'local' ? '本地题库' : 'AI生成'}）！`);
    } catch (error: any) {
      console.error('开始考试失败: ', error);
      const msg = error?.response?.data?.message || error?.message || '开始考试失败';
      message.error(msg);
    } finally {
      setStarting(false);
    }
  };

  // 处理查看考试详情
  const handleViewExam = (exam: ExtendedExamSession) => {
    setCurrentExam(exam);
    // 这里可以打开详情模态框
    message.info(`查看考试 ${exam.id} 的详情`);
  };

  // 处理重新考试
  const handleRetakeExam = (exam: ExtendedExamSession) => {
    setCurrentExam(exam);
    setIsExamModalVisible(true);
    form.setFieldsValue({
      subjectId: exam.subject_id,
      examType: exam.exam_type,
      questionCount: exam.total_questions,
      timeLimit: 60
    });
  };

  // 处理答题
  const handleAnswerQuestion = (questionId: number, answer: string) => {
    setUserAnswers(prev => ({
      ...prev,
      [questionId]: answer
    }));
  };

  // 处理下一题
  const handleNextQuestion = () => {
    if (currentQuestionIndex < currentQuestions.length - 1) {
      setCurrentQuestionIndex(prev => prev + 1);
    } else {
      handleSubmitExam();
    }
  };

  // 处理上一题
  const handlePrevQuestion = () => {
    if (currentQuestionIndex > 0) {
      setCurrentQuestionIndex(prev => prev - 1);
    }
  };

  // 处理提交考试
  const handleSubmitExam = () => {
    modal.confirm({
      title: '确认提交',
      content: '确定要提交考试吗？提交后将无法修改答案。',
      onOk: () => {
        // 计算得分（使用兼容判分）
        let correctCount = 0;
        currentQuestions.forEach(question => {
          if (isCorrect(question, userAnswers[question.id])) {
            correctCount++;
          }
        });

        const score = currentQuestions.length > 0
          ? Math.round((correctCount / currentQuestions.length) * 100)
          : 0;

        // 计算用时（若无计时则至少为 0）
        const timeSpent = Math.max(0, (currentExamConfig?.timeLimit || 60) * 60 - examTimeLeft);

        const newExam: ExtendedExamSession = {
          id: Date.now(),
          user_id: 1,
          exam_type: (currentExamConfig?.examType || 'practice') as any,
          subject_id: currentExamConfig?.subjectId || 1,
          total_questions: currentQuestions.length,
          correct_answers: correctCount,
          score,
          time_spent: timeSpent,
          started_at: new Date().toISOString(),
          completed_at: new Date().toISOString(),
          subjectName: currentExamConfig?.subjectName || '数学',
          questionCount: currentQuestions.length,
          passedCount: correctCount,
          accuracy: score
        };

        setExamSessions(prev => [newExam, ...prev]);
        setExamInProgress(false);
        setIsQuestionModalVisible(false);

        message.success(`考试完成！得分：${score}分`);
      }
    });
  };

  // 格式化时间
  const formatTime = (seconds: number) => {
    const hours = Math.floor(seconds / 3600);
    const minutes = Math.floor((seconds % 3600) / 60);
    const secs = seconds % 60;
    return `${hours.toString().padStart(2, '0')}:${minutes.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
  };

  return (
    <div style={{ padding: '24px' }}>
      <div style={{ marginBottom: 24 }}>
        <Title level={2}>
          <TrophyOutlined style={{ marginRight: 8 }} />
          考试测评
        </Title>
        <Text type="secondary">在线考试系统，支持练习和正式考试</Text>
      </div>

      <Tabs 
        defaultActiveKey="exams"
        items={[
          {
            key: 'exams',
            label: '考试记录',
            children: (
              <Card>
                <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <Space>
                    <Button
                      type="primary"
                      icon={<PlusOutlined />}
                      onClick={handleCreateExam}
                    >
                      开始新考试
                    </Button>
                  </Space>
                </div>
                
                <Table
                  columns={examColumns}
                  dataSource={examSessions}
                  rowKey="id"
                  pagination={{
                    pageSize: 10,
                    showSizeChanger: true,
                    showQuickJumper: true,
                    showTotal: (total) => `共 ${total} 条记录`
                  }}
                />
              </Card>
            )
          },
          {
            key: 'analysis',
            label: '成绩分析',
            children: (
              <>
                <Row gutter={16}>
                  <Col span={6}>
                    <Card>
                      <Statistic
                        title="总考试次数"
                        value={examStats.totalExams}
                        prefix={<BookOutlined />}
                      />
                    </Card>
                  </Col>
                  <Col span={6}>
                    <Card>
                      <Statistic
                        title="完成考试"
                        value={examStats.completedExams}
                        prefix={<CheckCircleOutlined />}
                        suffix={`/ ${examStats.totalExams}`}
                      />
                    </Card>
                  </Col>
                  <Col span={6}>
                    <Card>
                      <Statistic
                        title="平均分数"
                        value={examStats.averageScore}
                        precision={1}
                        prefix={<StarOutlined />}
                        suffix="分"
                      />
                    </Card>
                  </Col>
                  <Col span={6}>
                    <Card>
                      <Statistic
                        title="通过率"
                        value={examStats.passRate}
                        prefix={<TrophyOutlined />}
                        suffix="%"
                      />
                    </Card>
                  </Col>
                </Row>

                <Row gutter={16} style={{ marginTop: 16 }}>
                  <Col span={12}>
                    <Card title="学科表现" extra={<BarChartOutlined />}>
                      <List
                        dataSource={examStats.subjectPerformance}
                        renderItem={item => (
                          <List.Item>
                            <div style={{ width: '100%' }}>
                              <List.Item.Meta
                                avatar={<Avatar style={{ backgroundColor: '#1890ff' }}>{item.count}</Avatar>}
                                title={
                                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                                    <Text strong>{item.subject}</Text>
                                    <Text type="secondary">{`考试 ${item.count} 次`}</Text>
                                  </div>
                                }
                                description={
                                  <div style={{ display: 'flex', alignItems: 'center', marginTop: 4 }}>
                                    <Progress percent={item.score} size="small" style={{ flex: 1, marginRight: 8 }} showInfo={false} />
                                    <Text strong style={{ color: '#1890ff' }}>{item.score}分</Text>
                                  </div>
                                }
                              />
                            </div>
                          </List.Item>
                        )}
                      />
                    </Card>
                  </Col>
                  <Col span={12}>
                    <Card title="最近考试">
                      <List
                        dataSource={examStats.recentExams}
                        renderItem={item => (
                          <List.Item>
                            <List.Item.Meta
                              title={new Date(item.date).toLocaleDateString()}
                              description={item.subject}
                            />
                            <div>
                              <Text strong style={{ color: item.score >= 60 ? '#52c41a' : '#ff4d4f' }}>
                                {item.score}分
                              </Text>
                            </div>
                          </List.Item>
                        )}
                      />
                    </Card>
                  </Col>
                </Row>
              </>
            )
          }
        ]}
      />

      {/* 创建考试模态框 */}
      <Modal
        title="开始新考试"
        open={isExamModalVisible}
        onCancel={() => setIsExamModalVisible(false)}
        footer={null}
        width={600}
      >
        <Form
          form={form}
          layout="vertical"
          onFinish={handleStartExam}
        >
          <Form.Item
            name="subjectId"
            label="选择学科"
            rules={[{ required: true, message: '请选择学科' }]}
          >
            <Select placeholder="请选择学科">
              {mockSubjects.map(subject => (
                <Option key={subject.id} value={subject.id}>
                  {subject.name}
                </Option>
              ))}
            </Select>
          </Form.Item>

          <Form.Item
            name="source"
            label="题目来源"
            initialValue="local"
            rules={[{ required: true, message: '请选择题目来源' }]}
          >
            <Radio.Group>
              <Radio value="local">本地题库（推荐，速度快）</Radio>
              <Radio value="bank">题库（已解析试卷）</Radio>
              <Radio value="ai">AI生成</Radio>
            </Radio.Group>
          </Form.Item>

          <Form.Item
            name="examType"
            label="考试类型"
            rules={[{ required: true, message: '请选择考试类型' }]}
          >
            <Radio.Group>
              <Radio value="practice">练习考试</Radio>
              <Radio value="formal">正式考试</Radio>
            </Radio.Group>
          </Form.Item>

          <Form.Item
            name="questionCount"
            label="题目数量"
            rules={[{ required: true, message: '请选择题目数量' }]}
          >
            <Select placeholder="请选择题目数量">
              <Option value={10}>10题</Option>
              <Option value={20}>20题</Option>
              <Option value={30}>30题</Option>
              <Option value={50}>50题</Option>
            </Select>
          </Form.Item>

          <Form.Item
            name="timeLimit"
            label="考试时长（分钟）"
            rules={[{ required: true, message: '请选择考试时长' }]}
          >
            <Select placeholder="请选择考试时长">
              <Option value={30}>30分钟</Option>
              <Option value={60}>60分钟</Option>
              <Option value={90}>90分钟</Option>
              <Option value={120}>120分钟</Option>
            </Select>
          </Form.Item>

          <Form.Item>
            <Space>
              <Button type="primary" htmlType="submit" loading={starting} disabled={starting}>
                开始考试
              </Button>
              <Button onClick={() => setIsExamModalVisible(false)}>
                取消
              </Button>
            </Space>
          </Form.Item>
        </Form>
      </Modal>

      {/* 答题模态框 */}
      <Modal
        title={`考试进行中 - 第${currentQuestionIndex + 1}题 / 共${currentQuestions.length}题`}
        open={isQuestionModalVisible}
        onCancel={() => {
          modal.confirm({
            title: '确认退出',
            content: '确定要退出考试吗？当前进度将不会保存。',
            onOk: () => {
              setExamInProgress(false);
              setIsQuestionModalVisible(false);
            }
          });
        }}
        footer={null}
        width={800}
        closable={false}
      >
        {currentQuestions.length > 0 && (
          <div>
            <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <Steps
                current={currentQuestionIndex}
                size="small"
                progressDot
                style={{ flex: 1, overflowX: 'auto', whiteSpace: 'nowrap', paddingBottom: 8 }}
              >
                {currentQuestions.map((_, index) => (
                  <Step key={index} />
                ))}
              </Steps>
              <div style={{ marginLeft: 16 }}>
                <Text strong>剩余时间：{formatTime(examTimeLeft)}</Text>
              </div>
            </div>

            <Alert
              message={`难度等级：${currentQuestions[currentQuestionIndex]?.difficulty_level || 1}星`}
              type="info"
              showIcon
              style={{ marginBottom: 16 }}
            />

            <Card>
              <div style={{ marginBottom: 24 }}>
                <Title level={4}>
                  题目 {currentQuestionIndex + 1}：
                </Title>
                <div style={{ fontSize: 16, lineHeight: 1.6 }}>
                  {currentQuestions[currentQuestionIndex]?.content}
                </div>
              </div>

              {currentQuestions[currentQuestionIndex]?.question_type === 'single_choice' && (
                <Radio.Group
                  value={userAnswers[currentQuestions[currentQuestionIndex]?.id]}
                  onChange={(e) => handleAnswerQuestion(currentQuestions[currentQuestionIndex]?.id, e.target.value)}
                  style={{ width: '100%' }}
                >
                  <Space direction="vertical" style={{ width: '100%' }}>
                    {currentQuestions[currentQuestionIndex]?.options?.map((option, index) => (
                      <Radio key={index} value={option} style={{ fontSize: 16, padding: '8px 0' }}>
                        {String.fromCharCode(65 + index)}. {option}
                      </Radio>
                    ))}
                  </Space>
                </Radio.Group>
              )}
            </Card>

            <div style={{ marginTop: 24, display: 'flex', justifyContent: 'space-between' }}>
              <Button
                disabled={currentQuestionIndex === 0}
                onClick={handlePrevQuestion}
              >
                上一题
              </Button>
              
              <div>
                <Text type="secondary">
                  已答题：{Object.keys(userAnswers).length} / {currentQuestions.length}
                </Text>
              </div>

              <Button
                type="primary"
                onClick={handleNextQuestion}
              >
                {currentQuestionIndex === currentQuestions.length - 1 ? '提交考试' : '下一题'}
              </Button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
};

export default ExamPage;