// 轻量本地题库：各学科若干单选题，用于快速组卷演示
// 说明：若所需题量超过本地条目数，将循环取用以满足数量
export type LocalQ = {
  content: string;
  options: string[];
  answer: string; // 与 options 中文本一致，判分时前端已做兼容
  difficulty?: number;
};

type Bank = Record<string, LocalQ[]>;

export const localQuestionBank: Bank = {
  数学: [
    { content: '函数 y = x^2 的顶点是？', options: ['(0,0)', '(1,1)', '(-1,1)', '(0,1)'], answer: '(0,0)', difficulty: 2 },
    { content: '不等式 |x| < 1 的解集是？', options: ['x < -1', 'x > 1', '-1 < x < 1', 'x ≤ -1 或 x ≥ 1'], answer: '-1 < x < 1', difficulty: 2 },
    { content: '下列哪个为等差数列？', options: ['1,2,3,5', '2,4,6,8', '2,3,5,8', '1,2,4,8'], answer: '2,4,6,8', difficulty: 1 }
  ],
  物理: [
    { content: '国际单位制中力的单位是？', options: ['牛(N)', '焦(J)', '瓦(W)', '帕(Pa)'], answer: '牛(N)', difficulty: 1 },
    { content: '匀速直线运动的速度是？', options: ['恒定', '逐渐增大', '逐渐减小', '先增大后减小'], answer: '恒定', difficulty: 1 }
  ],
  化学: [
    { content: 'H2O 属于哪类化合物？', options: ['氧化物', '酸', '碱', '盐'], answer: '氧化物', difficulty: 1 },
    { content: '下列哪种是离子键？', options: ['H-Cl', 'Na-Cl', 'H-O-H', 'C-H'], answer: 'Na-Cl', difficulty: 2 }
  ],
  生物: [
    { content: '遗传信息的主要载体是？', options: ['RNA', 'DNA', '蛋白质', '脂质'], answer: 'DNA', difficulty: 1 },
    { content: '细胞的能量工厂是？', options: ['细胞核', '线粒体', '核糖体', '高尔基体'], answer: '线粒体', difficulty: 1 }
  ],
  政治: [
    { content: '我国的根本政治制度是？', options: ['人民代表大会制度', '多党制', '三权分立', '总统制'], answer: '人民代表大会制度', difficulty: 1 },
    { content: '我国的根本制度是？', options: ['封建制度', '社会主义制度', '资本主义制度', '联邦制度'], answer: '社会主义制度', difficulty: 1 }
  ],
  历史: [
    { content: '“文景之治”发生在？', options: ['秦', '汉', '唐', '宋'], answer: '汉', difficulty: 1 },
    { content: '鸦片战争爆发于？', options: ['1839', '1840', '1842', '1848'], answer: '1840', difficulty: 1 }
  ],
  地理: [
    { content: '赤道的纬度为？', options: ['0°', '90°N', '90°S', '45°'], answer: '0°', difficulty: 1 },
    { content: '季风气候特征？', options: ['冬夏风向相反', '全年湿润', '年较差小', '全年干燥'], answer: '冬夏风向相反', difficulty: 2 }
  ],
  英语: [
    { content: 'He ____ to school every day.', options: ['go', 'goes', 'is go', 'going'], answer: 'goes', difficulty: 1 },
    { content: 'I look forward ____ you.', options: ['to see', 'to seeing', 'seeing', 'see'], answer: 'to seeing', difficulty: 2 }
  ],
  语文: [
    { content: '“锲而不舍”的近义词是？', options: ['半途而废', '持之以恒', '知难而退', '轻而易举'], answer: '持之以恒', difficulty: 1 },
    { content: '下列字形完全正确的一项是？', options: ['脉膊', '栩栩如生', '穿流不息', '张皇失措'], answer: '栩栩如生', difficulty: 2 }
  ]
};

// 组卷工具：按学科与题量返回题目数组
export function buildLocalQuestions(subjectName: string, count: number) {
  const pool = localQuestionBank[subjectName] || localQuestionBank['数学'] || [];
  const out = [];
  for (let i = 0; i < count; i++) {
    const item = pool[i % pool.length];
    out.push({
      id: Date.now() + i,
      subject_id: 0, // 前端不依赖此字段进行展示
      knowledge_point_ids: [],
      question_type: 'single_choice',
      difficulty_level: item.difficulty ?? 2,
      content: item.content,
      options: item.options,
      correct_answer: item.answer,
      explanation: ''
    });
  }
  return out;
}

export default localQuestionBank;