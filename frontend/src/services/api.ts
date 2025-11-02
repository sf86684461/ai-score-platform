import axios from 'axios';

// API基础配置（容错：支持 ':5001/api' 或 '/api' 等写法）
const RAW_API_BASE_URL = (import.meta as any).env?.VITE_API_BASE_URL ?? 'http://localhost:5001/api';
function normalizeBaseUrl(raw: string): string {
  if (!raw) return 'http://localhost:5001/api';
  // 已是绝对URL
  if (/^https?:\/\//i.test(raw)) return raw;
  const { protocol, hostname } = window.location;
  // 形如 ':5001/api' -> 'http(s)://hostname:5001/api'
  if (raw.startsWith(':')) return `${protocol}//${hostname}${raw}`;
  // 形如 '/api' -> 同域
  if (raw.startsWith('/')) return `${protocol}//${hostname}${raw}`;
  // 其他相对写法 -> 默认 5001 端口
  return `${protocol}//${hostname}:5001/${raw.replace(/^\/+/, '')}`;
}
const API_BASE_URL = normalizeBaseUrl(RAW_API_BASE_URL);

// 创建axios实例
export const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 10000,
  headers: {
    'Content-Type': 'application/json',
  },
});

// 请求拦截器
api.interceptors.request.use(
  (config) => {
    // 添加认证token
    const token = localStorage.getItem('token');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    // 添加租户信息（不要设置 Host，浏览器会拒绝）
    delete (config.headers as any).Host;
    const tenantId =
      localStorage.getItem('tenantId') ||
      sessionStorage.getItem('tenantId') ||
      (config.headers as any)['X-Tenant-ID'] ||
      '';
    if (tenantId) {
      (config.headers as any)['X-Tenant-ID'] = tenantId;
    } else {
      delete (config.headers as any)['X-Tenant-ID'];
    }
    // Debug tenant header in dev if enabled
    try {
      const debugEnabled =
        ((import.meta as any).env?.VITE_DEBUG_TENANT === 'true') ||
        (localStorage.getItem('DEBUG_TENANT') === '1');
      if (debugEnabled) {
        // eslint-disable-next-line no-console
        console.debug('[api] X-Tenant-ID:', (config.headers as any)['X-Tenant-ID'] || '(none)', 'URL:', config.url);
      }
    } catch {}
    return config;
  },
  (error) => {
    return Promise.reject(error);
  }
);

// 响应拦截器
api.interceptors.response.use(
  (response) => {
    return response.data;
  },
  (error) => {
    // 处理认证错误与无效令牌
    const status = error.response?.status;
    const msg = error.response?.data?.error || '';
    if (
      status === 401 ||
      status === 422 ||
      (typeof msg === 'string' && /Invalid token|Subject must be a string/i.test(msg))
    ) {
      localStorage.removeItem('token');
      // 避免死循环：仅当不在登录页时跳转
      if (!window.location.pathname.startsWith('/login')) {
        window.location.href = '/login';
      }
    }
    return Promise.reject(error);
  }
);

// 试卷管理API
export const examPaperApi = {
  // 获取试卷列表
  getExamPapers: (token: string, subjectId?: string) => {
    const params: any = { per_page: 200, page: 1 };
    if (subjectId) params.subject_id = subjectId;
    return api.get('/exam-papers', {
      headers: { Authorization: `Bearer ${token}` },
      params
    });
  },

  // 获取科目列表
  getSubjects: (token: string) => {
    return api.get('/subjects', {
      headers: { Authorization: `Bearer ${token}` }
    });
  },

  // 上传试卷
  uploadExamPaper: (token: string, file: File, formData: any) => {
    const data = new FormData();
    data.append('file', file);
    Object.keys(formData).forEach(key => {
      if (key === 'file') {
        // 跳过file字段，已经单独处理
        return;
      }
      if (key === 'tags') {
        // 处理标签字段
        if (typeof formData[key] === 'string') {
          data.append(key, formData[key]);
        } else if (Array.isArray(formData[key])) {
          data.append(key, formData[key].join(','));
        }
      } else if (key === 'auto_generate_kg') {
        // 处理布尔值字段
        data.append(key, formData[key] ? 'true' : 'false');
      } else {
        data.append(key, formData[key]);
      }
    });
    
    return api.post('/exam-papers/upload', data, {
      headers: {
        Authorization: `Bearer ${token}`,
        'Content-Type': 'multipart/form-data'
      },
      timeout: 120000
    });
  },

  // 下载科目试卷（同步老接口，超时提高到120s，便于过渡）
  downloadSubjectPapers: (token: string, subjectId: string, years: number) => {
    return api.post(`/subjects/${subjectId}/download-papers`, 
      { years },
      {
        headers: { Authorization: `Bearer ${token}` },
        timeout: 120000
      }
    );
  },

  // 异步：启动下载任务，立即返回 task_id
  startDownloadTask: (token: string, subjectId: string, years: number) => {
    return api.post(`/subjects/${subjectId}/download-papers`, 
      { years, async: true },
      {
        headers: { Authorization: `Bearer ${token}` },
        timeout: 15000
      }
    );
  },

  // 异步：查询下载任务状态
  getDownloadTaskStatus: (token: string, taskId: string) => {
    return api.get(`/download-tasks/${taskId}`, {
      headers: { Authorization: `Bearer ${token}` }
    });
  },

  // 删除试卷
  deleteExamPaper: (token: string, paperId: string) => {
    return api.delete(`/exam-papers/${paperId}`, {
      headers: { Authorization: `Bearer ${token}` }
    });
  },

  // 获取试卷解析状态
  getParseStatus: (token: string, paperId: string) => {
    return api.get(`/exam-papers/${paperId}/parse-status`, {
      headers: { Authorization: `Bearer ${token}` }
    });
  },

  // 获取试卷详情
  getExamPaper: (token: string, paperId: string) => {
    return api.get(`/exam-papers/${paperId}`, {
      headers: { Authorization: `Bearer ${token}` }
    });
  },

  // 获取试卷题目列表
  getPaperQuestions: (token: string, paperId: string) => {
    return api.get(`/exam-papers/${paperId}/questions`, {
      headers: { Authorization: `Bearer ${token}` }
    });
  },

  // 更新试卷信息
  updateExamPaper: (token: string, paperId: string, data: any) => {
    return api.put(`/exam-papers/${paperId}`, data, {
      headers: { Authorization: `Bearer ${token}` }
    });
  },

  // 重新解析试卷
  reparseExamPaper: (token: string, paperId: string, force: boolean = true) => {
    // 支持 query 或 body 传参，这里统一走 body，后端也兼容 query
    return api.post(`/exam-papers/${paperId}/reparse?force=${force ? 'true' : 'false'}`, { force }, {
      headers: { Authorization: `Bearer ${token}` },
      timeout: 120000
    });
  },

  // 下载试卷（将触发后端自增 download_count）
  downloadExamPaper: async (token: string, paperId: string) => {
    const res = await api.get(`/exam-papers/${paperId}/download`, {
      headers: { Authorization: `Bearer ${token}` },
      responseType: 'blob' as any
    });
    return res; // blob
  }
};

export const analyticsApi = {
  getOverview: (userId: string = '1', days?: number) => {
    const params: any = { user_id: userId };
    if (days) params.days = days;
    return api.get('/analytics/overview', { params });
  },
  getSubjects: (userId: string = '1') => {
    return api.get('/analytics/subjects', { params: { user_id: userId } });
  }
};

export const diagnosisApi = {
  // 按学科与题量生成题目（由后端大模型生成）
  generateQuestions: (subjectName: string, count: number, difficulty: string = 'medium') => {
    // 后端要求字段为 subject 或 subject_id；此处传 subject
    // 难度枚举: easy/medium/hard
    const diff = ({ 简单: 'easy', 中等: 'medium', 困难: 'hard' } as any)[difficulty] || difficulty || 'medium';
    return api.post(
      '/diagnosis/generate-questions',
      {
        subject: subjectName,
        count,
        difficulty: diff
      },
      { timeout: 60000 } // 生成题目可能较慢，提高超时
    );
  }
};

export default api;