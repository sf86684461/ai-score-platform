import api from '../services/api';

export type OcrSettings = {
  provider: string;
  use_pdf_direct: boolean;
  baidu_api_key?: string;
  baidu_secret_key?: string;
  baidu_api_url?: string;
};

export type SubjectInitProgress = {
  task_id?: string;
  status: 'pending' | 'running' | 'completed' | 'failed' | 'waiting_for_conflicts';
  created_count?: number;
  updated_count?: number;
  total?: number;
  message?: string;
  conflicts?: any[];
  // 进度扩展字段（前端显示用，可选）
  progress_percent?: number;
  start_time?: string;
  end_time?: string;
  current_subject?: string;
  current_stage?: string;
  stage_progress?: number;
  download_source?: string;
  completed_subjects?: any[];
  errors?: any[];
};

export async function getOcrSettings(): Promise<OcrSettings> {
  const data = await api.get('/settings/ocr', { withCredentials: true } as any);
  return data as unknown as OcrSettings;
}

export async function updateOcrSettings(data: Partial<OcrSettings>): Promise<void> {
  await api.put('/settings/ocr', data, { withCredentials: true } as any);
}