# OCR 配置使用说明

## 概述

系统现已支持通过前端设置界面动态配置百度 OCR 参数，后端会自动读取并使用这些配置。

## 配置流程

### 1. 前端设置

1. 登录系统后，进入 **设置** 页面
2. 找到 **OCR 解析设置** 标签页
3. 配置以下参数：

   - **引擎**: 选择 "百度 试卷切题识别"
   - **API Key**: 输入您的百度 OCR API Key
   - **Secret Key**: 输入您的百度 OCR Secret Key
   - **URL 地址**: 输入 OCR 接口地址
     - 教育切题接口: `https://aip.baidubce.com/rest/2.0/ocr/v1/paper_cut_edu`
     - 教育试卷分割: `https://aip.baidubce.com/rest/2.0/ocr/v1/education_paper_seg`
     - 留空则使用默认教育切题接口
   - **优先使用 PDF 直传**: 启用此选项可提高 PDF 文件的识别准确率

4. 点击 **保存设置**

### 2. 配置文件位置

前端保存的配置会写入以下文件：
```
instance/ocr_settings.json
```

配置示例：
```json
{
  "provider": "baidu",
  "use_pdf_direct": true,
  "baidu_api_key": "您的API Key",
  "baidu_secret_key": "您的Secret Key",
  "baidu_api_url": "https://aip.baidubce.com/rest/2.0/ocr/v1/paper_cut_edu",
  "enabled": true,
  "comment": "使用百度试卷切题教育版接口"
}
```

### 3. 后端读取配置

后端在解析试卷时会自动：

1. **读取配置文件**: 从 `instance/ocr_settings.json` 加载配置
2. **验证参数**: 检查 API Key、Secret Key 是否配置完整
3. **创建提供商**: 使用您配置的参数创建百度 OCR 提供商实例
4. **调用接口**: 使用您指定的 URL 调用百度 OCR 服务

## 代码实现

### 1. 配置加载 (`backend/services/ai_parser.py`)

```python
def _load_ocr_settings() -> Dict[str, Any]:
    """从 instance/ocr_settings.json 加载OCR设置"""
    default_settings = {
        "provider": "baidu",
        "use_pdf_direct": True,
        "baidu_api_key": "",
        "baidu_secret_key": "",
        "baidu_api_url": "",
        "enabled": True
    }
    # 读取配置文件并合并默认值
    # ...
    return settings
```

### 2. 提供商创建 (`backend/services/ocr/provider_registry.py`)

```python
class ProviderRegistry:
    def get_provider(
        self, 
        provider_name: str = "baidu",
        api_key: Optional[str] = None,
        secret_key: Optional[str] = None,
        api_url: Optional[str] = None,
        use_pdf_direct: Optional[bool] = None
    ) -> Optional[OCRProvider]:
        # 优先使用传入参数，其次使用配置文件
        final_api_key = api_key or self.settings.get("baidu_api_key")
        final_secret_key = secret_key or self.settings.get("baidu_secret_key")
        final_api_url = api_url or self.settings.get("baidu_api_url")
        # ...
        return BaiduPaperSegProvider(...)
```

### 3. OCR 调用 (`backend/services/ai_parser.py`)

```python
# 提取配置参数
api_key = ocr_cfg.get("baidu_api_key")
secret_key = ocr_cfg.get("baidu_secret_key")
api_url = ocr_cfg.get("baidu_api_url", "").strip()
use_pdf_direct = bool(ocr_cfg.get("use_pdf_direct", True))

# 创建提供商实例
provider = BaiduPaperSegProvider(
    api_key=api_key,
    secret_key=secret_key,
    api_url=api_url or None,
    use_pdf_direct=use_pdf_direct
)

# 调用 OCR 服务
ocr_res = provider.extract_questions(file_path)
```

## 支持的接口

### 1. 教育切题接口 (推荐)

```
https://aip.baidubce.com/rest/2.0/ocr/v1/paper_cut_edu
```

**特点**:
- 专为教育试卷设计
- 自动识别题型（选择题、填空题、解答题等）
- 提取题目、选项、答案
- 准确率高

### 2. 教育试卷分割接口

```
https://aip.baidubce.com/rest/2.0/ocr/v1/education_paper_seg
```

**特点**:
- 识别试卷结构
- 分割题目区域
- 需要开通权限

### 3. 通用文档 OCR (备用)

```
https://aip.baidubce.com/rest/2.0/ocr/v1/doc_analysis
```

**特点**:
- 通用文档识别
- 不专门针对试卷
- 识别准确率较低

## 验证配置

### 方法 1: 运行测试脚本

```bash
cd /Users/shaofeng/Desktop/毕业设计/王永秀/ai-score-platform
./venv311/bin/python test_ocr_config.py
```

### 方法 2: 查看日志

上传试卷后，查看后端日志：

```bash
tail -f backend_server.log | grep -E "OCR|baidu|Baidu"
```

成功的日志示例：
```
使用百度OCR配置: API Key=K9HOy6lc***, URL=https://aip.baidubce.com/rest/2.0/ocr/v1/paper_cut_edu, use_pdf_direct=True
Baidu OCR raw keys=['results', 'log_id'] count=30
[Baidu OCR] 原始提取 30 道题目
Baidu-primary: 保存题目 30 道（已去重合并）
```

## 常见问题

### Q1: 配置后不生效？

**解决方案**:
1. 检查配置文件格式是否正确（JSON格式）
2. 重启后端服务
3. 确认 `enabled` 字段为 `true`

### Q2: API 调用失败？

**可能原因**:
1. API Key 或 Secret Key 错误
2. 接口未开通权限
3. 网络连接问题

**排查方法**:
```bash
# 查看详细错误信息
tail -100 backend_server.log | grep -A 5 "OCR.*失败"
```

### Q3: 识别结果不准确？

**优化建议**:
1. 使用 `paper_cut_edu` 教育切题接口
2. 启用 "优先使用 PDF 直传"
3. 确保试卷图片清晰、格式规范

## 扩展功能

### 禁用 OCR (使用 AI 解析)

如果需要临时禁用 OCR，可以：

**方法 1**: 前端设置中将 `enabled` 设为 `false`

**方法 2**: 直接修改配置文件
```json
{
  "enabled": false,
  "comment": "禁用OCR，使用AI解析"
}
```

### 切换为其他 OCR 提供商

目前支持百度 OCR，未来可扩展支持：
- 腾讯云 OCR
- 阿里云 OCR
- 自定义 OCR 服务

## 技术架构

```
前端设置界面
    ↓ (保存配置)
instance/ocr_settings.json
    ↓ (读取配置)
ProviderRegistry
    ↓ (创建提供商)
BaiduPaperSegProvider
    ↓ (调用接口)
百度 OCR API
    ↓ (返回结果)
AIParser (解析并保存)
    ↓
数据库
```

## 安全说明

- **Secret Key 不会在前端显示**: 出于安全考虑，已保存的 Secret Key 在前端会显示为 `****xxxx` 格式
- **配置文件权限**: 建议将 `instance/` 目录设置为仅服务器可读写
- **密钥保护**: 不要将 API Key 和 Secret Key 提交到版本控制系统

## 更新日志

- **2025-11-06**: 实现前端动态配置功能
- **2025-11-06**: 支持 `paper_cut_edu` 接口
- **2025-11-06**: 添加配置验证和日志记录
