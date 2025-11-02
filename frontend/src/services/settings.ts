import { api } from './api';

// 统一附加 Authorization 头
const getAuthHeaders = () => {
  const headers: Record<string, string> = {};
  try {
    const token = localStorage.getItem('token');
    if (token) {
      headers.Authorization = `Bearer ${token}`;
    }
  } catch {}
  try {
    const tenantId = localStorage.getItem('tenant_id');
    if (tenantId) {
      headers['X-Tenant-ID'] = tenantId;
    }
  } catch {}
  return headers;
};

// 系统设置相关API
export const settingsApi = {
  // AI模型管理
  getAIModels: () => {
    return api.get('/settings/ai-models', { headers: getAuthHeaders() });
  },

  createAIModel: (data: any) => {
    const body = { ...data };
    if (!body.model_name && body.name) body.model_name = body.name;
    return api.post('/settings/ai-models', body, { headers: getAuthHeaders() });
  },

  updateAIModel: (modelId: string, data: any) => {
    const body = { ...data };
    if (!body.model_name && body.name) body.model_name = body.name;
    return api.put(`/settings/ai-models/${modelId}`, body, { headers: getAuthHeaders() });
  },

  deleteAIModel: (modelId: string) => {
    return api.delete(`/settings/ai-models/${modelId}`, { headers: getAuthHeaders() });
  },

  testAIModel: (modelId: string, payload?: any) => {
    const body = payload && Object.keys(payload).length ? payload : { prompt: 'ping' };
    return api.post(
      `/settings/ai-models/${modelId}/test`,
      body,
      { headers: { 'Content-Type': 'application/json', ...getAuthHeaders() } }
    );
  },

  setDefaultAIModel: (modelId: string) => {
    return api.post(`/settings/ai-models/${modelId}/set-default`, {}, { headers: getAuthHeaders() });
  },
  unsetDefaultAIModel: (modelId: string) => {
    return api.post(`/settings/ai-models/${modelId}/unset-default`, {}, { headers: getAuthHeaders() });
  },

  toggleAIModelActive: (modelId: string) => {
    return api.post(`/settings/ai-models/${modelId}/toggle-active`, {}, { headers: getAuthHeaders() });
  },

  getAIModel: (modelId: string) => {
    return api.get(`/settings/ai-models/${modelId}`, { headers: getAuthHeaders() });
  },

  // 学科管理
  getSubjects: () => {
    return api.get('/subjects', { headers: getAuthHeaders() });
  },

  createSubject: (data: any) => {
    return api.post('/subjects', data, { headers: getAuthHeaders() });
  },

  updateSubject: (subjectId: string, data: any) => {
    return api.put(`/subjects/${subjectId}`, data, { headers: getAuthHeaders() });
  },

  deleteSubject: (subjectId: string) => {
    return api.delete(`/subjects/${subjectId}`, { headers: getAuthHeaders() });
  },

  // 学科初始化
  previewSubjectInitialization: () => {
    return api.get('/subjects/initialize/preview', { headers: getAuthHeaders() });
  },

  initializeSubjects: (options: { force_update?: boolean } = {}) => {
    return api.post('/subjects/initialize', options, { headers: getAuthHeaders() });
  },

  startSubjectInitialization: (options: { force_update?: boolean } = {}) => {
    return api.post('/subjects/initialize', options, { headers: getAuthHeaders() });
  },

  getInitializationProgress: (taskId?: string) => {
    const url = taskId ? `/subjects/initialize/progress/${taskId}` : '/subjects/initialize/progress';
    return api.get(url, { headers: getAuthHeaders() });
  },

  clearProgress: (taskId: string) => {
    return api.delete(`/subjects/initialize/progress/${taskId}`, { headers: getAuthHeaders() });
  },

  stopSubjectInitialization: () => {
    return api.post('/subjects/initialize/stop', {}, { headers: getAuthHeaders() });
  },

  getInitializationStatus: () => {
    return api.get('/subjects/initialize/status', { headers: getAuthHeaders() });
  },

  // 系统信息
  getSystemInfo: () => {
    return api.get('/settings/system-info', { headers: getAuthHeaders() });
  }
};

export default settingsApi;