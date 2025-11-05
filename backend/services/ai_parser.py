#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI智能学习系统 - AI解析服务 - ai_parser.py

Description:
    AI智能解析服务，用于解析试卷文件，识别题目并关联知识点。

Author: Chang Xinglong
Date: 2025-08-31
Version: 1.0.0
License: Apache License 2.0
"""

import os
import json
import re
import time
from typing import List, Dict, Any, Optional, Tuple
from PIL import Image
import io
import docx
import pytesseract
import fitz  # PyMuPDF
from openai import OpenAI
from models import Question, KnowledgePoint, ExamPaper, AIModelConfig, Chapter, QuestionType
from utils.database import db
from utils.logger import logger
from flask import current_app
# 新增：OCR优先所需导入
from services.ocr.baidu_paper_seg import BaiduPaperSegProvider
import json as _json


def _load_ocr_settings() -> Dict[str, Any]:
    """从 instance/ocr_settings.json 加载OCR设置；失败返回默认配置"""
    default_settings = {
        "provider": "baidu",
        "use_pdf_direct": True,
        "baidu_api_key": "",
        "baidu_secret_key": "",
        "baidu_api_url": "",
        "enabled": True
    }
    try:
        inst_dir = getattr(current_app, "instance_path", None) or "instance"
        path = os.path.join(inst_dir, "ocr_settings.json")
        if not os.path.exists(path):
            alt = os.path.join("instance", "ocr_settings.json")
            path = alt if os.path.exists(alt) else None
        if path and os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                data = _json.load(f) or {}
                # 合并默认配置，确保所有必要字段存在
                return {**default_settings, **data}
        logger.warning(f"OCR设置文件不存在: {path}，使用默认配置")
    except Exception as e:
        logger.warning(f"加载OCR设置失败: {e}，使用默认配置")
    return default_settings

class AIParser:
    """AI解析器类"""
    
    def __init__(self):
        # 延迟初始化 OpenAI 客户端，在解析时根据租户默认模型动态加载
        self.client = None
        self.model_id = None
    
    def _ensure_client(self, tenant_id: str):
        if self.client is not None:
            return
        # 优先使用系统“AI模型管理”里配置的默认模型
        model = AIModelConfig.get_default_model(tenant_id)
        api_key = None
        base_url = None
        if model:
            cfg = model.get_api_config()
            api_key = cfg.get('api_key')
            self.model_id = cfg.get('model_id')
            # 兼容模型表字段名：优先使用 api_base_url，其次回退 base_url
            base_url = cfg.get('api_base_url') or cfg.get('base_url') or current_app.config.get('OPENAI_BASE_URL')
        # 其次使用环境变量/应用配置
        if not api_key:
            api_key = current_app.config.get('OPENAI_API_KEY')
        if not base_url:
            base_url = current_app.config.get('OPENAI_BASE_URL', 'https://api.openai.com/v1')
        if not api_key:
            raise ValueError('缺少 OpenAI API Key，请在系统设置中配置默认模型或设置 OPENAI_API_KEY')
        # 若未从模型配置取到 model_id，则回退应用配置
        if not self.model_id:
            self.model_id = current_app.config.get('AI_MODELS', {}).get('openai', {}).get('model_id', 'gpt-4o-mini')
        self.client = OpenAI(api_key=api_key, base_url=base_url)
        
    def parse_exam_paper(self, exam_paper_id: str) -> Dict[str, Any]:
        """解析试卷文件"""
        exam_paper: Optional[ExamPaper] = None
        try:
            # 获取试卷信息
            exam_paper = ExamPaper.query.get(exam_paper_id)
            if not exam_paper:
                raise ValueError(f"试卷不存在: {exam_paper_id}")
            
            # 1) OCR 优先（根据系统设置）→ 失败或无题再回退到 AI
            try:
                ocr_cfg = _load_ocr_settings()
                engine = (ocr_cfg.get("engine") or ocr_cfg.get("provider") or "").lower()
                enabled = bool(ocr_cfg.get("enabled", True))
                
                # 提取配置参数
                api_key = ocr_cfg.get("api_key") or ocr_cfg.get("baidu_api_key")
                secret_key = ocr_cfg.get("secret_key") or ocr_cfg.get("baidu_secret_key")
                api_url = ocr_cfg.get("baidu_api_url", "").strip()
                use_pdf_direct = bool(ocr_cfg.get("use_pdf_direct", True))
                
                if enabled and engine in ("baidu", "baidu_paper_seg", "baidu_education_paper_seg"):
                    if not api_key or not secret_key:
                        logger.warning("BaiduPaperSeg 未配置（缺少 api_key/secret_key），跳过百度切题，转向AI解析")
                    else:
                        # 使用前端配置的参数创建提供商
                        logger.info(f"使用百度OCR配置: API Key={api_key[:8]}***, URL={api_url or '默认教育切题接口'}, use_pdf_direct={use_pdf_direct}")
                        provider = BaiduPaperSegProvider(
                            api_key=api_key,
                            secret_key=secret_key,
                            api_url=api_url or None,
                            use_pdf_direct=use_pdf_direct
                        )
                        mime = f"application/{(exam_paper.file_type or 'pdf').lower()}"
                        try:
                            ocr_res = provider.extract_questions(exam_paper.file_path, mime=mime)
                            try:
                                logger.info(f"Baidu OCR raw keys={list((ocr_res.raw or {}).keys())} count={len(ocr_res.questions) if hasattr(ocr_res, 'questions') else 'NA'}")
                                # 记录前3题的原始数据
                                for idx, q in enumerate(ocr_res.questions[:3]):
                                    logger.info(f"[Baidu Debug] 题目{idx+1}: index={q.index}, qtype={q.qtype}, stem长度={len(q.stem or '')}, options数量={len(q.options or [])}, answer长度={len(q.answer or '')}")
                            except Exception:
                                pass
                            ocr_qs: List[Dict[str, Any]] = []
                            for q in ocr_res.questions:
                                # 使用百度OCR转换后的中文题型
                                qtype_display = q.qtype or "解答题"
                                
                                ocr_qs.append({
                                    "number": q.index or 0,
                                    "content": q.stem or "",
                                    "type": qtype_display,  # 使用中文题型（选择题、填空题、解答题）
                                    "options": q.options or [],
                                    "correct_answer": q.answer or "",
                                    "analysis": q.solution or "",
                                    "difficulty": 3,
                                    "score": 0,
                                    "knowledge_points": [],
                                    "tags": []
                                })
                            logger.info(f"[Baidu OCR] 原始提取 {len(ocr_qs)} 道题目，前3题内容长度: {[len(q.get('content','')) for q in ocr_qs[:3]]}")
                            if ocr_qs:
                                # 百度OCR已实现分页解析，严格使用原始结果，不做去重和过滤
                                questions = self._save_questions_to_db(ocr_qs, exam_paper)
                                exam_paper.parse_status = 'completed' if len(questions) > 0 else 'failed'
                                exam_paper.question_count = len(questions)
                                db.session.commit()
                                logger.info(f"Baidu-primary: 保存题目 {len(questions)} 道（已去重合并）")
                                return {
                                    'success': True,
                                    'questions_count': len(questions),
                                    'questions': [q.to_dict() for q in questions],
                                    'provider': 'baidu_ocr'
                                }
                            else:
                                logger.warning("BaiduPaperSeg 成功响应但未识别出题目，继续尝试AI解析")
                        except Exception as bp_err:
                            logger.warning(f"BaiduPaperSeg 失败，转向AI解析: {bp_err}")
                else:
                    if enabled:
                        logger.info(f"OCR引擎设置为 {engine or '未指定'}，当前仅支持 baidu；跳过百度切题")
                    else:
                        logger.info("OCR优先已关闭（enabled=false），跳过百度切题")
            except Exception as ocr_err:
                # 仅归类 OCR 优先阶段的错误，不中断；后续继续 AI/规则
                logger.warning(f"OCR优先阶段异常（分类：设置/提供方/数据）：{ocr_err}，将继续AI解析")
            
            # 2) 初始化 OpenAI 客户端（基于租户默认模型或环境变量），失败则走本地规则回退
            use_ai = True
            try:
                self._ensure_client(exam_paper.tenant_id)
            except Exception as e:
                logger.warning(f"OpenAI客户端初始化失败，使用本地规则回退: {str(e)}")
                self.client = None
                use_ai = False
            
            # 根据文件类型选择解析方法
            ext = (exam_paper.file_type or '').lower()
            if ext == 'pdf':
                text_content = self._extract_text_from_pdf(exam_paper.file_path)
            elif ext in ['png', 'jpg', 'jpeg', 'gif', 'webp', 'bmp']:
                text_content = self._extract_text_from_image(exam_paper.file_path)
            elif ext == 'docx':
                text_content = self._extract_text_from_docx(exam_paper.file_path)
            elif ext == 'doc':
                raise ValueError('暂不直接支持 .doc，请先转换为 .docx 后再解析')
            else:
                raise ValueError(f'不支持的文件类型: {ext}')
            
            # 识别题目：优先AI，若不可用或无结果则回退本地规则
            questions_data: List[Dict[str, Any]] = []
            if use_ai and self.client is not None:
                try:
                    questions_data = self._identify_questions_with_ai(text_content, exam_paper.subject_id)
                except Exception as ai_err:
                    logger.warning(f"AI识别失败，改用本地规则回退: {str(ai_err)}")
                    questions_data = self._identify_questions_with_rules(text_content)
            else:
                questions_data = self._identify_questions_with_rules(text_content)
            if not questions_data:
                # 再次兜底：用粗分法至少生成条目
                questions_data = self._identify_questions_with_rules(text_content)
            
            # 保存前后处理：统一做去重合并，避免 AI/规则路径的误切与重复
            questions_data = self._postprocess_questions(questions_data, prefer_ocr=False)
            questions = self._save_questions_to_db(questions_data, exam_paper)
            
            # 更新试卷状态（根据题目数）
            exam_paper.parse_status = 'completed' if len(questions) > 0 else 'failed'
            exam_paper.question_count = len(questions)
            db.session.commit()
            
            return {
                'success': True,
                'questions_count': len(questions),
                'questions': [q.to_dict() for q in questions]
            }
            
        except Exception as e:
            logger.error(f"解析试卷失败: {str(e)}")
            # 更新试卷状态为失败
            if 'exam_paper' in locals():
                exam_paper.parse_status = 'failed'
                exam_paper.parse_error = str(e)
                db.session.commit()
            return {
                'success': False,
                'error': str(e)
            }
    
    def _extract_text_from_pdf(self, file_path: str) -> str:
        """从PDF文件提取文本；若无可选文本，自动回退OCR"""
        try:
            doc = fitz.open(file_path)
            text = ""
            for page in doc:
                text += page.get_text()  # type: ignore
            # 若文本为空或过短，回退为逐页OCR（适用于扫描版PDF）
            if not text or len(text.strip()) < 20:
                ocr_text_parts: List[str] = []
                for page in doc:
                    try:
                        pix = page.get_pixmap()
                        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                        ocr_text = pytesseract.image_to_string(img, lang='chi_sim+eng')
                        if ocr_text:
                            ocr_text_parts.append(ocr_text)
                    except Exception as ocr_err:
                        logger.warning(f"PDF页面OCR失败: {str(ocr_err)}")
                if ocr_text_parts:
                    text = "\n".join(ocr_text_parts)
            doc.close()
            return text
        except Exception as e:
            logger.error(f"PDF文本提取失败: {str(e)}")
            raise
    
    def _extract_text_from_image(self, file_path: str) -> str:
        """从图片文件提取文本"""
        try:
            image = Image.open(file_path)
            # 使用OCR提取文本
            text = pytesseract.image_to_string(image, lang='chi_sim+eng')
            return text
        except Exception as e:
            logger.error(f"图片文本提取失败: {str(e)}")
            raise

    def _extract_text_from_docx(self, file_path: str) -> str:
        """从DOCX文件提取文本；若存在图片题干，做OCR回退"""
        try:
            doc = docx.Document(file_path)
            parts = []
            for para in doc.paragraphs:
                if para.text:
                    parts.append(para.text)
            # 表格文本
            for table in doc.tables:
                for row in table.rows:
                    for cell in row.cells:
                        cell_text = '\n'.join(p.text for p in cell.paragraphs if p.text)
                        if cell_text:
                            parts.append(cell_text)
            # 嵌入图片OCR（题干或选项可能是图片）
            try:
                for rel in doc.part._rels.values():
                    if "image" in rel.target_ref:
                        image_bytes = rel.target_part.blob
                        img = Image.open(io.BytesIO(image_bytes))
                        ocr_text = pytesseract.image_to_string(img, lang='chi_sim+eng')
                        if ocr_text and len(ocr_text.strip()) > 0:
                            parts.append(ocr_text)
            except Exception as ocr_doc_err:
                logger.warning(f"DOCX内嵌图片OCR失败: {str(ocr_doc_err)}")
            return '\n'.join(parts)
        except Exception as e:
            logger.error(f"DOCX文本提取失败: {str(e)}")
            raise
    
    def _identify_questions_with_ai(self, text_content: str, subject_id: str) -> List[Dict[str, Any]]:
        """使用AI识别题目，加入长文本分片与无结果回退"""
        try:
            # 获取学科相关的知识点（通过章节关联学科），并限制提示长度，避免超长导致失败
            knowledge_points = (
                KnowledgePoint.query
                .join(Chapter, KnowledgePoint.chapter_id == Chapter.id)
                .filter(Chapter.subject_id == subject_id)
                .all()
            )
            kp_lines = [f"{kp.id}: {kp.name}" for kp in knowledge_points]
            knowledge_points_text = "\n".join(kp_lines)
            if len(knowledge_points_text) > 3000:
                knowledge_points_text = knowledge_points_text[:3000] + "\n..."

            def _chunk_text(txt: str, max_chars: int = 8000, overlap: int = 300) -> List[str]:
                chunks: List[str] = []
                start = 0
                n = len(txt)
                while start < n:
                    end = min(start + max_chars, n)
                    chunk = txt[start:end]
                    chunks.append(chunk)
                    if end >= n:
                        break
                    start = end - overlap
                    if start < 0:
                        start = 0
                return chunks

            chunks = _chunk_text(text_content or "")
            all_questions: List[Dict[str, Any]] = []

            for idx, chunk in enumerate(chunks):
                prompt = f"""
你是一个专业的试卷解析AI助手。请分析以下试卷分片（第 {idx + 1}/{len(chunks)} 片段）内容，识别出其中的题目，并为每个题目关联相关的知识点。

试卷分片内容：
{chunk}

可用知识点列表（截断）：
{knowledge_points_text}

请按照以下JSON格式返回结果：
{{
  "questions": [
    {{
      "content": "题目内容",
      "type": "选择题/填空题/解答题/判断题",
      "options": ["A选项", "B选项", "C选项", "D选项"],
      "correct_answer": "正确答案",
      "analysis": "题目解析",
      "difficulty": 3,
      "score": 5,
      "knowledge_points": ["知识点ID1", "知识点ID2"],
      "tags": ["标签1", "标签2"]
    }}
  ]
}}

注意：
1. 仅返回本片段涉及的题目；
2. 题干过长时可适当截断但保证关键信息；
3. 如无法判断选项或答案，可留空；
"""
                try:
                    client = self.client
                    if client is None:
                        raise ValueError("AI 客户端为空")
                    response = None
                    max_retries = 3
                    base_delay = 1.2
                    backoff = 1.6
                    for attempt in range(max_retries):
                        try:
                            response = client.chat.completions.create(
                                model=self.model_id or "gpt-4o-mini",
                                messages=[
                                    {"role": "system", "content": "你是一个专业的试卷解析AI助手，擅长识别和分析各类型题目。"},
                                    {"role": "user", "content": prompt}
                                ],
                                temperature=0.1
                            )
                            break
                        except Exception as e2:
                            delay = base_delay * (backoff ** attempt)
                            logger.warning(f"AI分片重试 {attempt+1}/{max_retries}: {e2}; {delay:.1f}s 后重试")
                            time.sleep(delay)
                    if response is None:
                        raise TimeoutError("AI分片请求重试后仍失败")
                    # 轻微限速，降低 429 概率
                    time.sleep(0.5)
                    result_text = response.choices[0].message.content
                    if not result_text:
                        continue
                    try:
                        result = json.loads(result_text)
                    except json.JSONDecodeError:
                        json_match = re.search(r'\{.*\}', result_text, re.DOTALL)
                        if json_match:
                            result = json.loads(json_match.group())
                        else:
                            continue
                    qs = result.get('questions', []) or []
                    # 追加并去重（按内容+type简单去重）
                    for q in qs:
                        sig = (q.get('content', '').strip()[:80], q.get('type', ''))
                        if not any((qq.get('content', '').strip()[:80], qq.get('type', '')) == sig for qq in all_questions):
                            all_questions.append(q)
                except Exception as e:
                    logger.warning(f"分片{idx+1}识别失败: {str(e)}")
                    continue

            # 回退：若AI没有返回任何题目，使用粗略正则分割题干，至少给出题目数量
            if not all_questions:
                parts = re.split(r"(?m)(^\s*(第\s*\d+\s*题|\d+[\.、]\s*|[（(]\d+[）)]\s*))", text_content or "")
                merged: List[str] = []
                buf = ""
                for p in parts:
                    if re.match(r"^\s*(第\s*\d+\s*题|\d+[\.、]\s*|[（(]\d+[）)])\s*", p):
                        if buf.strip():
                            merged.append(buf.strip())
                        buf = p
                    else:
                        buf += p
                if buf.strip():
                    merged.append(buf.strip())
                for i, m in enumerate(merged):
                    all_questions.append({
                        'content': m[:2000],
                        'type': '解答题',
                        'options': [],
                        'correct_answer': '',
                        'analysis': '',
                        'difficulty': 3,
                        'score': 0,
                        'knowledge_points': [],
                        'tags': []
                    })

            return all_questions
        except Exception as e:
            logger.error(f"AI题目识别失败: {str(e)}")
            raise
    
    def _identify_questions_with_rules(self, text_content: str) -> List[Dict[str, Any]]:
        """
        基于规则的题目粗分：
        - 识别常见编号：第N题、N. / N、（N）/ (N)
        - 将每段作为一题，填充必要字段，方便后续人工修正或增强
        """
        try:
            txt = (text_content or "").strip()
            if not txt:
                return []
            # 分段：保留分隔符到片段中，便于题干包含题号
            parts = re.split(r"(?m)(^\s*(第\s*\d+\s*题|\d+\s*[\.、]\s*|[（(]\d+[）)]\s*))", txt)
            merged: List[str] = []
            buf = ""
            for p in parts:
                if re.match(r"^\s*(第\s*\d+\s*题|\d+\s*[\.、]\s*|[（(]\d+[）)])\s*", p):
                    if buf.strip():
                        merged.append(buf.strip())
                    buf = p
                else:
                    buf += p
            if buf.strip():
                merged.append(buf.strip())
            # 黑名单与题号判定
            blacklist = re.compile(r'^(注意事项|考试说明|答题须知|答题要求|温馨提示|本试卷|试卷说明|第[一二三四五六七八九十]+(卷|部分)|阅读材料|材料[一二三四五六七八九十]|背景材料|参考公式|常用数据|学科用表|命题说明)', re.UNICODE)
            qnum_pat = re.compile(r'^\s*(第\s*\d+\s*题|[（(]?\d{1,3}[）)]?[\.、]?\s+|[IVXⅠⅡⅢⅣⅤ]+\s*[\.．]\s+)', re.UNICODE)

            # 仅在遇到首个题号后开始计数
            started = False
            filtered_segments: List[str] = []
            for seg in merged:
                s = (seg or "").strip()
                if not s:
                    continue
                if not started:
                    if qnum_pat.match(s):
                        # 要求题干有效长度≥6
                        core = re.sub(r'^\s*(第\s*\d+\s*题|[（(]?\d{1,3}[）)]?[\.、.]?\s+|[IVXⅠⅡⅢⅣⅤ]+\s*[\.．]\s+)', '', s).strip()
                        if core and len(core) >= 6 and not blacklist.match(core):
                            started = True
                            filtered_segments.append(s)
                        else:
                            continue
                    else:
                        continue
                else:
                    # 过滤黑名单段
                    if blacklist.match(s):
                        continue
                    filtered_segments.append(s)

            # 合并过短续行片段，避免将说明行当题
            compact: List[str] = []
            for s in filtered_segments:
                if compact and len(s) < 40 and not qnum_pat.match(s):
                    compact[-1] = (compact[-1].rstrip() + "\n" + s).strip()
                else:
                    compact.append(s)

            results: List[Dict[str, Any]] = []
            for seg in compact:
                content = seg.strip()
                if not content:
                    continue

                # 选项解析：清洗并设置门槛，少于3个当作题干一部分
                options: List[str] = []
                opt_matches = re.split(r"(?m)(?:(?<=\n)|^)\s*([A-FＡ-Ｆ][\.\、\)]\s+)", content)
                if len(opt_matches) > 1:
                    tmp: List[str] = []
                    cur = ""
                    for i in range(len(opt_matches)):
                        if i % 2 == 1:
                            if cur:
                                tmp.append(cur)
                            cur = opt_matches[i]
                        else:
                            cur += opt_matches[i]
                    if cur:
                        tmp.append(cur)
                    cleaned_opts: List[str] = []
                    for t in tmp[1:]:
                        cleaned = re.sub(r"^\s*[A-FＡ-Ｆ][\.\、\)]\s+", "", (t or "").strip())
                        if len(cleaned) >= 2:
                            cleaned_opts.append(cleaned)
                    if len(cleaned_opts) >= 3:
                        options = cleaned_opts
                    else:
                        options = []

                # 若题号存在则去掉题号前缀，用于题干有效性校验
                core = re.sub(r'^\s*(第\s*\d+\s*题|[（(]?\d{1,3}[）)]?[\.、.]?\s+|[IVXⅠⅡⅢⅣⅤ]+\s*[\.．]\s+)', '', content).strip()
                if len(core) < 6 or blacklist.match(core):
                    continue

                results.append({
                    "content": content[:2000],
                    "type": "选择题" if options else "解答题",
                    "options": options,
                    "correct_answer": "",
                    "analysis": "",
                    "difficulty": 3,
                    "score": 0,
                    "knowledge_points": [],
                    "tags": []
                })
            return results
        except Exception:
            return []

    def _normalize_text(self, s: str) -> str:
        t = (s or "").strip()
        t = re.sub(r'\s+', ' ', t)
        # 使用 dict 版 maketrans，逐字符映射，避免长度不一致错误
        trans_map = {
            '．': '.', '，': '，', '；': '；', '：': '：', '？': '？', '！': '！',
            '（': '(', '）': ')',
            '【': '[', '】': ']',
            '｛': '{', '｝': '}',
            '［': '[', '］': ']',
            '“': '"', '”': '"',
            '‘': "'", '’': "'",
            '、': '、',
            '　': ' '
        }
        t = t.translate(str.maketrans(trans_map)).lower()
        return t

    def _postprocess_questions(self, qs: List[Dict[str, Any]], prefer_ocr: bool = False) -> List[Dict[str, Any]]:
        """
        统一后处理：去重、合并短段、收紧选择题判定、过滤噪声
        - prefer_ocr: True 时更偏向保留OCR条目；False 时偏向保留内容更完整更长的条目
        """
        if not qs:
            return []
        out: List[Dict[str, Any]] = []
        seen = set()

        def _sig(q: Dict[str, Any]) -> str:
            content = self._normalize_text(q.get("content", ""))[:120]
            content = re.sub(r'^(第\s*\d+\s*题|[0-9]{1,3}[\.、)]|[（(][0-9]{1,3}[）)])\s*', '', content)
            return content[:80]

        def _is_short_noise(q: Dict[str, Any]) -> bool:
            cnt = (q.get("content") or "").strip()
            if not cnt:
                return True
            # 黑名单：标题/说明/材料/分卷等不算题目
            if re.match(r'^(注意事项|考试说明|答题须知|答题要求|温馨提示|本试卷|试卷说明|第[一二三四五六七八九十]+(卷|部分)|阅读材料|材料[一二三四五六七八九十]|背景材料|参考公式|常用数据|学科用表|命题说明)', cnt):
                return True
            # 题干有效性（去掉题号与空白后长度过短）
            core = re.sub(r'^\s*(第\s*\d+\s*题|[（(]?\d{1,3}[）)]?[\.、.]?\s+|[IVXⅠⅡⅢⅣⅤ]+\s*[\.．]\s+)', '', cnt).strip()
            if len(core) < 6:
                return True
            if not re.search(r'[\u4e00-\u9fa50-9A-Za-z]', core):
                return True
            return False

        def _tighten_options(opts: List[str]) -> List[str]:
            cleaned: List[str] = []
            for o in opts or []:
                txt = re.sub(r'^\s*[A-FＡ-Ｆ][\.\、\)]\s+', '', (o or '').strip())
                if len(txt) >= 2:
                    cleaned.append(txt)
            return cleaned if len(cleaned) >= 3 else []

        # 初步清洗与去重
        for q in qs:
            q = dict(q)
            q["content"] = (q.get("content") or "").strip()
            q["options"] = _tighten_options(q.get("options") or [])
            if _is_short_noise(q):
                continue
            sig = _sig(q)
            if sig in seen:
                if not prefer_ocr:
                    for i in range(len(out)):
                        if _sig(out[i]) == sig and len(q["content"]) > len(out[i]["content"]):
                            out[i] = q
                            break
                continue
            seen.add(sig)
            out.append(q)

        # 合并相邻短段
        merged: List[Dict[str, Any]] = []
        for q in out:
            if merged and not q.get("options") and len(q.get("content", "")) < 40:
                prev = merged[-1]
                prev["content"] = (prev.get("content", "") + "\n" + q.get("content", "")).strip()
            else:
                merged.append(q)

        # 类型收敛
        for q in merged:
            if q.get("options"):
                q["type"] = "选择题"
            else:
                q["type"] = q.get("type") or "解答题"

        return merged

    def _save_questions_to_db(self, questions_data: List[Dict[str, Any]], exam_paper: ExamPaper) -> List[Question]:
        """保存题目到数据库（适配当前Question模型字段）"""
        questions: List[Question] = []

        # 题型映射与获取/创建
        def _get_or_create_qtype(tenant_id: str, type_text: str) -> Optional[QuestionType]:
            try:
                type_text = (type_text or '').strip()
                mapping = {
                    '选择题': ('single_choice', '选择题'),
                    '单选题': ('single_choice', '选择题'),
                    '多选题': ('multiple_choice', '多选题'),
                    '判断题': ('true_false', '判断题'),
                    '填空题': ('fill_blank', '填空题'),
                    '解答题': ('essay', '解答题'),
                    '计算题': ('calculation', '计算题')
                }
                code, name = mapping.get(type_text, ('essay', '解答题'))
                qt = QuestionType.query.filter_by(tenant_id=tenant_id, code=code).first()
                if qt:
                    return qt
                qt = QuestionType(
                    tenant_id=tenant_id,
                    code=code,
                    name=name,
                    description=f'{name}（自动创建）',
                    category='choice' if code in ['single_choice', 'multiple_choice', 'true_false'] else
                             'fill' if code == 'fill_blank' else
                             'calculation' if code == 'calculation' else 'essay'
                )
                db.session.add(qt)
                db.session.flush()
                return qt
            except Exception as e:
                logger.error(f"获取/创建题型失败: {str(e)}")
                return None

        # 选择知识点：优先 q_data 指定，其次兜底该学科任一知识点
        def _pick_knowledge_point(subject_id: str, kp_ids: List[Any]) -> Optional[KnowledgePoint]:
            # 1) 按传入ID查找
            for kid in kp_ids or []:
                try:
                    kp = KnowledgePoint.query.get(str(kid))
                    if kp:
                        return kp
                except Exception:
                    continue
            # 2) 兜底：该学科下任意一个知识点
            try:
                kp = (KnowledgePoint.query
                      .join(Chapter, KnowledgePoint.chapter_id == Chapter.id)
                      .filter(Chapter.subject_id == subject_id)
                      .first())
                return kp
            except Exception as e:
                logger.error(f"兜底选择知识点失败: {str(e)}")
                return None

        logger.info(f"[_save_questions_to_db] 开始保存 {len(questions_data)} 道题目，学科ID={exam_paper.subject_id}")
        for i, q_data in enumerate(questions_data):
            try:
                content = (q_data.get('content') or '').strip()
                if not content:
                    logger.debug(f"题目{i+1}: 内容为空，跳过")
                    continue

                # 生成标题：取首行或前50字符
                first_line = content.splitlines()[0] if '\n' in content else content
                title = first_line.strip()[:100] if first_line.strip() else content[:100]

                # 题型
                qtype = _get_or_create_qtype(exam_paper.tenant_id, q_data.get('type', '解答题'))
                if not qtype:
                    logger.warning(f"题目{i+1}: 题型不可用（type={q_data.get('type')}），跳过该题")
                    continue

                # 知识点
                kp = _pick_knowledge_point(exam_paper.subject_id, q_data.get('knowledge_points', []))
                if not kp:
                    logger.warning(f"题目{i+1}: 未找到可用知识点（subject_id={exam_paper.subject_id}），跳过该题（请先初始化学科大纲/知识点）")
                    continue
                
                logger.debug(f"题目{i+1}: 题型={qtype.name}, 知识点={kp.name}")

                # 构建题目
                question = Question(
                    tenant_id=exam_paper.tenant_id,
                    exam_paper_id=exam_paper.id,
                    knowledge_point_id=str(kp.id),
                    question_type_id=str(qtype.id),
                    question_number=q_data.get('number', i + 1),  # 优先使用OCR返回的序号
                    title=title,
                    content=content,
                    options=q_data.get('options', []),
                    answer=q_data.get('correct_answer', '') or q_data.get('answer', ''),
                    solution=q_data.get('analysis', '') or q_data.get('solution', ''),
                    difficulty=int(q_data.get('difficulty', 3) or 3),
                    score=int(q_data.get('score', 5) or 5),
                    tags=q_data.get('tags', []),
                    source=exam_paper.title,
                    year=exam_paper.year,
                    region=exam_paper.region,
                    exam_type=exam_paper.exam_type
                )

                db.session.add(question)
                db.session.flush()
                questions.append(question)

            except Exception as e:
                logger.error(f"保存题目{i+1}失败: {str(e)}")
                db.session.rollback()
                # 尝试继续下一题
                continue

        db.session.commit()
        logger.info(f"[_save_questions_to_db] 成功保存 {len(questions)} 道题目")
        return questions
    
    def parse_pending_papers(self, limit: int = 50) -> Dict[str, Any]:
        """批量解析待解析试卷（parse_status=pending），按创建时间或ID顺序处理"""
        try:
            q = ExamPaper.query.filter(ExamPaper.parse_status == 'pending').order_by(ExamPaper.created_at.asc())
            items = q.limit(limit).all()
            total = len(items)
            ok = 0
            fails = 0
            results = []
            for ep in items:
                try:
                    res = self.parse_exam_paper(ep.id)
                    ok += 1 if res.get('success') else 0
                    if not res.get('success'):
                        fails += 1
                    results.append({'id': ep.id, 'title': ep.title, 'success': res.get('success'), 'count': res.get('questions_count', 0), 'error': res.get('error')})
                except Exception as e:
                    fails += 1
                    results.append({'id': ep.id, 'title': ep.title, 'success': False, 'error': str(e)})
            return {'success': True, 'total': total, 'ok': ok, 'fails': fails, 'items': results}
        except Exception as e:
            logger.error(f"批量解析失败: {e}")
            return {'success': False, 'error': str(e)}
    
    def enhance_question_analysis(self, question_id: str) -> Dict[str, Any]:
        """增强题目分析"""
        try:
            question = Question.query.get(question_id)
            if not question:
                raise ValueError(f"题目不存在: {question_id}")
            # 确保 OpenAI 客户端已就绪（基于题目所属租户）
            try:
                self._ensure_client(question.tenant_id)
            except Exception as e:
                raise ValueError(f"AI客户端未就绪: {e}")
            if self.client is None:
                raise ValueError("AI 客户端为空")
            
            prompt = f"""
请对以下题目进行深度分析：

题目内容：{question.content}
题目类型：{question.type}
当前难度：{question.difficulty}

请提供：
1. 详细的解题思路和步骤
2. 涉及的核心知识点和概念
3. 常见错误和易错点
4. 解题技巧和方法
5. 相关的拓展知识

请以JSON格式返回：
{{
  "detailed_analysis": "详细解析",
  "solution_steps": ["步骤1", "步骤2", "步骤3"],
  "key_concepts": ["概念1", "概念2"],
  "common_mistakes": ["错误1", "错误2"],
  "solving_tips": ["技巧1", "技巧2"],
  "related_knowledge": ["相关知识1", "相关知识2"]
}}
"""
            
            response = self.client.chat.completions.create(
                model=self.model_id or "gpt-4o-mini",
                messages=[
                    {"role": "system", "content": "你是一个专业的教育分析师，擅长深度分析题目和提供学习指导。"},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.1
            )
            
            result_text = response.choices[0].message.content
            
            if not result_text:
                raise ValueError("AI返回的结果为空")
                
            result = json.loads(result_text)
            
            # 更新题目的分析信息
            question.detailed_analysis = result.get('detailed_analysis', '')
            question.solution_steps = result.get('solution_steps', [])
            question.key_concepts = result.get('key_concepts', [])
            question.common_mistakes = result.get('common_mistakes', [])
            question.solving_tips = result.get('solving_tips', [])
            question.related_knowledge = result.get('related_knowledge', [])
            
            db.session.commit()
            
            return {
                'success': True,
                'analysis': result
            }
            
        except Exception as e:
            logger.error(f"增强题目分析失败: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }

# AI解析器实例将在需要时创建