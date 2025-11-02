import React, { useEffect, useState } from 'react';
import type { OcrSettings } from '../../api/settings';
import { getOcrSettings, updateOcrSettings } from '../../api/settings';
import {
  Box,
  Card,
  CardContent,
  Typography,
  Button,
  TextField,
  Select,
  MenuItem,
  FormControl,
  InputLabel,
  Switch,
  FormControlLabel,
  CircularProgress,
  Alert,
  Snackbar,
} from '@mui/material';

const OcrSettingsPage: React.FC = () => {
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [form, setForm] = useState<OcrSettings>({
    provider: 'baidu',
    use_pdf_direct: true,
    baidu_api_key: '',
    baidu_secret_key: '',
    baidu_api_url: '',
  });
  const [snackbar, setSnackbar] = useState({ open: false, message: '', severity: 'success' as 'success' | 'error' });

  const showSnackbar = (message: string, severity: 'success' | 'error') => {
    setSnackbar({ open: true, message, severity });
  };

  useEffect(() => {
    (async () => {
      try {
        const data = await getOcrSettings();
        setForm({
          provider: data.provider || 'baidu',
          use_pdf_direct: !!data.use_pdf_direct,
          baidu_api_key: data.baidu_api_key || '',
          baidu_secret_key: '', // Always empty on load for security
          baidu_api_url: data.baidu_api_url || '',
        });
      } catch (e: any) {
        showSnackbar(e.message || '加载配置失败', 'error');
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  const handleFormChange = (field: keyof OcrSettings, value: any) => {
    setForm(prev => ({ ...prev, [field]: value }));
  };

  const onSave = async () => {
    setSaving(true);
    try {
      const payload: Partial<OcrSettings> = { ...form };
      // Only send the secret key if it has been changed from the empty initial state
      if (!form.baidu_secret_key) {
        delete payload.baidu_secret_key;
      }
      await updateOcrSettings(payload);
      showSnackbar('保存成功', 'success');
    } catch (e: any) {
      showSnackbar(e.message || '保存失败', 'error');
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <Box sx={{ display: 'flex', justifyContent: 'center', p: 4 }}>
        <CircularProgress />
      </Box>
    );
  }

  return (
    <>
      <Card elevation={0} sx={{ border: '1px solid', borderColor: 'divider' }}>
        <CardContent>
          <Typography variant="h6" gutterBottom>OCR 解析设置</Typography>
          <Box component="form" noValidate autoComplete="off" sx={{ mt: 2, display: 'flex', flexDirection: 'column', gap: 3, maxWidth: 600 }}>
            <FormControl fullWidth>
              <InputLabel>引擎</InputLabel>
              <Select
                value={form.provider}
                label="引擎"
                onChange={e => handleFormChange('provider', e.target.value)}
              >
                <MenuItem value="baidu">百度 试卷切题识别</MenuItem>
                {/* Future providers can be added here */}
              </Select>
            </FormControl>

            {form.provider === 'baidu' && (
              <>
                <TextField
                  fullWidth
                  label="API Key"
                  value={form.baidu_api_key || ''}
                  onChange={e => handleFormChange('baidu_api_key', e.target.value)}
                />
                <TextField
                  fullWidth
                  type="password"
                  label="Secret Key"
                  placeholder="如需更新，请在此输入新的 Secret Key"
                  value={form.baidu_secret_key || ''}
                  onChange={e => handleFormChange('baidu_secret_key', e.target.value)}
                  helperText="出于安全考虑，此字段不会显示已保存的值。"
                />
                <TextField
                  fullWidth
                  label="URL 地址"
                  placeholder="https://aip.baidubce.com/rest/2.0/ocr/v1/general_basic"
                  value={form.baidu_api_url || ''}
                  onChange={e => handleFormChange('baidu_api_url', e.target.value)}
                  helperText="可填写自定义 OCR 接口地址，留空则使用默认教育切题接口。"
                />
                <FormControlLabel
                  control={
                    <Switch
                      checked={form.use_pdf_direct}
                      onChange={e => handleFormChange('use_pdf_direct', e.target.checked)}
                    />
                  }
                  label="优先使用 PDF 直传 (pdf_file)"
                />
              </>
            )}

            <Box sx={{ mt: 2 }}>
              <Button
                variant="contained"
                disabled={saving}
                onClick={onSave}
                startIcon={saving ? <CircularProgress size={20} /> : null}
              >
                保存设置
              </Button>
            </Box>
          </Box>
        </CardContent>
      </Card>
      <Snackbar
        open={snackbar.open}
        autoHideDuration={6000}
        onClose={() => setSnackbar(prev => ({ ...prev, open: false }))}
        anchorOrigin={{ vertical: 'top', horizontal: 'center' }}
      >
        <Alert
          onClose={() => setSnackbar(prev => ({ ...prev, open: false }))}
          severity={snackbar.severity}
          sx={{ width: '100%' }}
        >
          {snackbar.message}
        </Alert>
      </Snackbar>
    </>
  );
};

export default OcrSettingsPage;