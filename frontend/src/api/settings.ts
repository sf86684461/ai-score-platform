export type OcrSettings = {
  provider: string;
  use_pdf_direct: boolean;
  baidu_api_key?: string;
  baidu_secret_key?: string;
  baidu_api_url?: string;
};

export async function getOcrSettings(): Promise<OcrSettings> {
  const res = await fetch('/api/settings/ocr', { credentials: 'include' });
  if (!res.ok) throw new Error('Failed to load OCR settings');
  return res.json();
}

export async function updateOcrSettings(data: Partial<OcrSettings>): Promise<void> {
  const res = await fetch('/api/settings/ocr', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    credentials: 'include',
    body: JSON.stringify(data),
  });
  if (!res.ok) throw new Error('Failed to save OCR settings');
}