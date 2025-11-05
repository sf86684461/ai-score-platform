import React, { useState, useEffect } from 'react';
import { Table, Tag, Button, Space, Collapse, Empty, Spin, message, Modal } from 'antd';
import { EyeOutlined, EditOutlined, DeleteOutlined } from '@ant-design/icons';
import { examPaperApi } from '../services/api';

const { Panel } = Collapse;

interface Question {
  id: string;
  question_number: number;
  type_name: string;
  content: string;
  options: string[];
  answer: string;
  solution: string;
  difficulty: number;
  score: number;
}

interface QuestionGroup {
  type: string;
  questions: Question[];
  count: number;
}

interface QuestionListGroupedProps {
  paperId: string;
  token: string;
}

const QuestionListGrouped: React.FC<QuestionListGroupedProps> = ({ paperId, token }) => {
  const [loading, setLoading] = useState(false);
  const [groups, setGroups] = useState<QuestionGroup[]>([]);
  const [total, setTotal] = useState(0);
  const [selectedQuestion, setSelectedQuestion] = useState<Question | null>(null);
  const [detailVisible, setDetailVisible] = useState(false);

  useEffect(() => {
    if (paperId && token) {
      loadQuestions();
    }
  }, [paperId, token]);

  const loadQuestions = async () => {
    if (!paperId || !token) return;
    
    setLoading(true);
    try {
      const response = await examPaperApi.getQuestionsByType(token, paperId);
      const data = response?.data || response;
      setGroups(data?.groups || []);
      setTotal(data?.total || 0);
    } catch (error) {
      console.error('Failed to load questions:', error);
      message.error('加载题目失败');
      setGroups([]);
      setTotal(0);
    } finally {
      setLoading(false);
    }
  };

  const handleViewDetail = (question: Question) => {
    setSelectedQuestion(question);
    setDetailVisible(true);
  };

  const handleEdit = (question: Question) => {
    message.info('编辑功能开发中...');
  };

  const handleDelete = async (questionId: string) => {
    message.info('删除功能开发中...');
  };

  const columns = [
    {
      title: '题型',
      dataIndex: 'type_name',
      key: 'type_name',
      width: 100,
      render: (text: string) => <Tag color="blue">{text}</Tag>
    },
    {
      title: '编号',
      dataIndex: 'question_number',
      key: 'question_number',
      width: 80,
      sorter: (a: Question, b: Question) => (a.question_number || 0) - (b.question_number || 0),
    },
    {
      title: '题目',
      dataIndex: 'content',
      key: 'content',
      ellipsis: true,
      render: (text: string) => {
        const preview = text.length > 80 ? text.substring(0, 80) + '...' : text;
        return <span title={text}>{preview}</span>;
      }
    },
    {
      title: '答案',
      dataIndex: 'answer',
      key: 'answer',
      width: 100,
      ellipsis: true,
      render: (text: string) => text ? <Tag color="green">{text.substring(0, 20)}</Tag> : '--'
    },
    {
      title: '章节',
      key: 'chapter',
      width: 120,
      render: () => '--'
    },
    {
      title: '难易程度',
      dataIndex: 'difficulty',
      key: 'difficulty',
      width: 100,
      render: (difficulty: number) => {
        const levels = ['易', '较易', '中', '较难', '难'];
        const colors = ['green', 'lime', 'orange', 'red', 'volcano'];
        const level = difficulty && difficulty >= 1 && difficulty <= 5 ? difficulty - 1 : 2;
        return <Tag color={colors[level]}>{levels[level]}</Tag>;
      }
    },
    {
      title: '编辑时间',
      key: 'edit_time',
      width: 150,
      render: () => new Date().toLocaleString('zh-CN', { 
        year: 'numeric', 
        month: '2-digit', 
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit'
      })
    },
    {
      title: '操作',
      key: 'action',
      width: 180,
      fixed: 'right' as const,
      render: (_: any, record: Question) => (
        <Space size="small">
          <Button 
            type="link" 
            size="small" 
            icon={<EyeOutlined />}
            onClick={() => handleViewDetail(record)}
          >
            查看
          </Button>
          <Button 
            type="link" 
            size="small" 
            icon={<EditOutlined />}
            onClick={() => handleEdit(record)}
          >
            编辑
          </Button>
          <Button 
            type="link" 
            size="small" 
            danger
            icon={<DeleteOutlined />}
            onClick={() => handleDelete(record.id)}
          >
            删除
          </Button>
        </Space>
      ),
    },
  ];

  if (loading) {
    return <Spin tip="加载题目中..." style={{ display: 'block', margin: '40px auto' }} />;
  }

  if (!groups || groups.length === 0) {
    return <Empty description="暂无题目数据" />;
  }

  return (
    <div style={{ padding: '20px' }}>
      <div style={{ marginBottom: '16px', fontSize: '16px', fontWeight: 'bold' }}>
        题目列表（共 {total} 题）
      </div>
      
      {groups.length > 0 && (
        <Collapse 
          defaultActiveKey={groups.length > 0 ? [groups[0]?.type || '0'] : []} 
          ghost
        >
          {groups.map((group, index) => (
            <Panel 
              header={
                <Space>
                  <Tag color="blue">{group.type}</Tag>
                  <span>{group.count} 题</span>
                </Space>
              } 
              key={group.type || index.toString()}
            >
              <Table
                dataSource={group.questions || []}
                columns={columns}
                rowKey="id"
                pagination={false}
                size="small"
                scroll={{ x: 1200 }}
                bordered
              />
            </Panel>
          ))}
        </Collapse>
      )}

      {/* 题目详情弹窗 */}
      <Modal
        title="题目详情"
        open={detailVisible}
        onCancel={() => setDetailVisible(false)}
        footer={null}
        width={800}
      >
        {selectedQuestion && (
          <div>
            <div style={{ marginBottom: '16px' }}>
              <strong>题型：</strong>
              <Tag color="blue">{selectedQuestion.type_name}</Tag>
              <strong style={{ marginLeft: '16px' }}>编号：</strong>
              {selectedQuestion.question_number}
            </div>
            
            <div style={{ marginBottom: '16px' }}>
              <strong>题目内容：</strong>
              <div style={{ marginTop: '8px', whiteSpace: 'pre-wrap' }}>
                {selectedQuestion.content}
              </div>
            </div>

            {selectedQuestion.options && selectedQuestion.options.length > 0 && (
              <div style={{ marginBottom: '16px' }}>
                <strong>选项：</strong>
                <div style={{ marginTop: '8px' }}>
                  {selectedQuestion.options.map((option, idx) => (
                    <div key={idx} style={{ marginBottom: '4px' }}>
                      {String.fromCharCode(65 + idx)}. {option}
                    </div>
                  ))}
                </div>
              </div>
            )}

            <div style={{ marginBottom: '16px' }}>
              <strong>答案：</strong>
              <Tag color="green" style={{ marginLeft: '8px' }}>{selectedQuestion.answer || '暂无'}</Tag>
            </div>

            {selectedQuestion.solution && (
              <div style={{ marginBottom: '16px' }}>
                <strong>解析：</strong>
                <div style={{ marginTop: '8px', whiteSpace: 'pre-wrap', background: '#f5f5f5', padding: '12px', borderRadius: '4px' }}>
                  {selectedQuestion.solution}
                </div>
              </div>
            )}
          </div>
        )}
      </Modal>
    </div>
  );
};

export default QuestionListGrouped;
