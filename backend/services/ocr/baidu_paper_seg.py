#!/usr/bin/env python3
# -*- coding: utf-8 -*-
from __future__ import annotations
import base64
import os
import time
from typing import Any, Dict, List, Optional, Tuple
import requests

# 按当前工程内其他文件的风格，使用 services.* 作为模块前缀
from services.ocr.base import OCRProvider, OCRResult, OCRQuestion
from services.utils.doc_convert import ensure_pdf_from_office

BAIDU_OAUTH = "https://aip.baidubce.com/oauth/2.0/token"
BAIDU_PAPER_SEG = "https://aip.baidubce.com/rest/2.0/ocr/v1/education_paper_seg"

class BaiduPaperSegProvider(OCRProvider):
    def __init__(self, api_key: Optional[str], secret_key: Optional[str], use_pdf_direct: bool = True, timeout: int = 60, api_url: Optional[str] = None):
        self.api_key = api_key or os.getenv("BAIDU_API_KEY")
        self.secret_key = secret_key or os.getenv("BAIDU_SECRET_KEY")
        self.use_pdf_direct = use_pdf_direct
        self.timeout = timeout
        self.api_url_override = (api_url or os.getenv("BAIDU_OCR_URL") or "").strip() or None
        self._token: Optional[Tuple[str, float]] = None  # (token, expire_ts)

    # ---------- token ----------
    def _get_token(self) -> str:
        now = time.time()
        if self._token and self._token[1] - now > 60:
            return self._token[0]
        params = {
            "grant_type": "client_credentials",
            "client_id": self.api_key,
            "client_secret": self.secret_key,
        }
        resp = requests.post(BAIDU_OAUTH, params=params, timeout=15)
        resp.raise_for_status()
        data = resp.json()
        token = data.get("access_token")
        expires_in = data.get("expires_in", 1800)
        if not token:
            raise RuntimeError(f"Baidu OAuth failed: {data}")
        self._token = (token, now + expires_in)
        return token

    # ---------- core ----------
    def extract_questions(self, file_path: str, mime: str = "application/pdf") -> OCRResult:
        if not os.path.exists(file_path):
            raise FileNotFoundError(file_path)
        # Normalize to PDF if office doc
        ext = os.path.splitext(file_path.lower())[1]
        pdf_path = file_path
        if ext in [".doc", ".docx"]:
            pdf_path = ensure_pdf_from_office(file_path)
        elif ext != ".pdf" and self.use_pdf_direct:
            # 非 PDF 且开启直传优先，则后续会走 image 模式
            pass

        token = self._get_token()
        headers = {"Content-Type": "application/x-www-form-urlencoded"}
        params: Dict[str, Any] = {
            "language_type": "CHN_ENG",
            "detect_direction": "true",
            "skip_no_text": "true",
            # 可选：'words_type': 'baidu_ink' 或 'handwriting'
        }

        raw_result: Dict[str, Any] = {}
        target_url = (self.api_url_override or BAIDU_PAPER_SEG)
        # 非 education_paper_seg 时给出提示（但仍尝试）
        try:
            if 'education_paper_seg' not in target_url:
                print(f"[BaiduOCR] Warning: api_url '{target_url}' may not be education_paper_seg; attempting anyway")
        except Exception:
            pass
        # 统一请求发送逻辑，支持 paddle-vl-parser 的 /task→/result 流程
        def _send(payload: Dict[str, Any]) -> Dict[str, Any]:
            url = f"{target_url}?access_token={token}"
            if "paddle-vl-parser" in target_url and "/task" in target_url:
                # 1) 提交任务
                create = requests.post(url, data=payload, headers=headers, timeout=self.timeout)
                create.raise_for_status()
                create_json = create.json() or {}
                # 提取 task_id/id
                task_id = (
                    create_json.get("task_id")
                    or (create_json.get("data", {}) or {}).get("task_id")
                    or create_json.get("id")
                )
                if not task_id:
                    # 将创建返回原样返回，交由上层规范化处理并打印诊断
                    return create_json
                # 2) 轮询结果
                import time as _t
                result_url = target_url.replace("/task", "/result")
                deadline = _t.time() + max(self.timeout, 60)
                while _t.time() < deadline:
                    try:
                        res = requests.post(f"{result_url}?access_token={token}", data={"task_id": task_id}, headers=headers, timeout=15)
                        res.raise_for_status()
                        js = res.json() or {}
                        status = js.get("status") or (js.get("data", {}) or {}).get("status")
                        # 常见：success/failed/processing
                        if str(status).lower() in ("success", "succeeded", "done", "ok"):
                            return js
                        if str(status).lower() in ("failed", "error"):
                            return js
                    except Exception:
                        pass
                    _t.sleep(1.2)
                return js  # 超时返回最后一次的结果
            else:
                resp = requests.post(url, data=payload, headers=headers, timeout=self.timeout)
                resp.raise_for_status()
                return resp.json() or {}

        if (os.path.splitext(pdf_path)[1].lower() == ".pdf") and self.use_pdf_direct:
            with open(pdf_path, "rb") as f:
                pdf_b64 = base64.b64encode(f.read()).decode("utf-8")
            
            # 分页解析PDF
            all_questions = []
            all_raw_results = []
            current_index = 1  # 题目编号计数器
            
            # 第一次请求：识别第1页并获取总页数
            payload = params.copy()
            payload["pdf_file"] = pdf_b64
            payload["pdf_file_num"] = "1"  # 从第1页开始
            
            first_result = _send(payload)
            all_raw_results.append(first_result)
            
            # 获取PDF总页数
            pdf_file_size = first_result.get("pdf_file_size", 1)
            print(f"[BaiduOCR] PDF总页数: {pdf_file_size}")
            
            # 解析第1页的结果（传入起始编号）
            first_questions = self._normalize(first_result, start_index=current_index)
            all_questions.extend(first_questions)
            current_index += len(first_questions)  # 更新编号计数器
            print(f"[BaiduOCR] 第1页识别到 {len(first_questions)} 道题目（编号 {current_index-len(first_questions)} - {current_index-1}）")
            
            # 如果有多页，继续解析剩余页面
            if pdf_file_size > 1:
                for page_num in range(2, pdf_file_size + 1):
                    try:
                        payload_page = params.copy()
                        payload_page["pdf_file"] = pdf_b64
                        payload_page["pdf_file_num"] = str(page_num)
                        
                        page_result = _send(payload_page)
                        all_raw_results.append(page_result)
                        
                        # 传入当前编号，确保连续
                        page_questions = self._normalize(page_result, start_index=current_index)
                        all_questions.extend(page_questions)
                        current_index += len(page_questions)
                        print(f"[BaiduOCR] 第{page_num}页识别到 {len(page_questions)} 道题目（编号 {current_index-len(page_questions)} - {current_index-1}）")
                    except Exception as e:
                        print(f"[BaiduOCR] 第{page_num}页解析失败: {e}")
                        continue
            
            print(f"[BaiduOCR] 共解析 {pdf_file_size} 页，总计识别 {len(all_questions)} 道题目（编号 1 - {len(all_questions)}）")
            
            # 合并所有页的原始结果
            raw_result = first_result.copy()
            raw_result["all_pages"] = all_raw_results
            raw_result["total_questions"] = len(all_questions)
            
            return OCRResult(questions=all_questions, raw=raw_result)
        else:
            # 单张图片：image base64
            with open(file_path, "rb") as f:
                img_b64 = base64.b64encode(f.read()).decode("utf-8")
            payload = params.copy()
            payload["image"] = img_b64
            raw_result = _send(payload)
            
            questions = self._normalize(raw_result)
            return OCRResult(questions=questions, raw=raw_result)

    # ---------- normalization ----------
    def _extract_question_number(self, text: str) -> Optional[int]:
        """从文本中提取题号"""
        import re
        # 匹配题号：1. 2. 或 1、2、等格式
        match = re.match(r'^\s*(\d{1,2})\s*[\.、．)\)）]', text)
        if match:
            return int(match.group(1))
        return None
    
    def _normalize(self, data: Dict[str, Any], start_index: int = 1) -> List[OCRQuestion]:
        """
        将百度返回结构稳健映射为内部 OCRQuestion 列表
        支持多种百度OCR接口返回格式：
        - paper_cut_edu: qus_result
        - education_paper_seg: results
        - 通用格式: result/results
        
        Args:
            data: OCR接口返回的原始数据
            start_index: 题目编号起始值（用于多页PDF的连续编号）
        """
        qs: List[OCRQuestion] = []
        
        # 尝试多种字段名（优先 qus_result，这是 paper_cut_edu 接口的标准字段）
        results = (
            data.get("qus_result")  # paper_cut_edu 接口
            or data.get("results")  # education_paper_seg 接口
            or data.get("result")
            or (data.get("data", {}) or {}).get("qus_result")
            or (data.get("data", {}) or {}).get("results")
            or (data.get("data", {}) or {}).get("result")
            or []
        )
        
        if not isinstance(results, list):
            results = []
        
        # 诊断：当无结果时打印返回的关键字段
        if not results:
            try:
                keys = list((data or {}).keys())
                err = (data.get('error_msg') or data.get('msg') or data.get('errmsg') or '')
                code = (data.get('error_code') or data.get('errno') or data.get('code') or '')
                qus_num = data.get('qus_result_num', 'N/A')
                print(f"[BaiduOCR] No results found. keys={keys}, qus_result_num={qus_num}, code={code}, err={err}")
            except Exception:
                pass
        
        idx = start_index  # 使用传入的起始编号
        filtered_count = 0
        
        # 定义需要过滤的说明文字模式
        filter_patterns = [
            r'本试卷共\d+页',
            r'\d+小题.*满分\d+分',
            r'考试用时\d+分钟',
            r'注意事项[：:]\s*$',
            r'^\d+\s*[\.、]\s*答卷前',
            r'^\d+\s*[\.、]\s*作答选择题时',
            r'^\d+\s*[\.、]\s*非选择题必须',
            r'^\d+\s*[\.、]\s*考生必须保持',
            r'^[一二三四五六七八九十]+\s*[\.、．]\s*选择题[：:]\s*本题共',
            r'^[一二三四五六七八九十]+\s*[\.、．]\s*填空题[：:]\s*本题共',
            r'^[一二三四五六七八九十]+\s*[\.、．]\s*解答题[：:]\s*本题共',
            r'全部选对的得\d+分',
            r'解答应写出文字说明',
            r'证明过程或演算步骤',
        ]
        
        import re
        
        def _is_description(text: str) -> bool:
            """判断是否为说明文字"""
            text = (text or "").strip()
            if not text:
                return True
            # 检查是否匹配任何过滤模式
            for pattern in filter_patterns:
                if re.search(pattern, text):
                    return True
            return False
        
        for item_idx, item in enumerate(results, 1):
            # paper_cut_edu 接口的特殊处理：数据在 qus_element 中
            if "qus_element" in item:
                # 从 qus_element 中提取题干和选项
                stem_parts = []
                options = []
                
                qus_elements = item.get("qus_element", [])
                for elem in qus_elements:
                    elem_type = elem.get("elem_type", "")
                    elem_words = elem.get("elem_word", [])
                    
                    # elem_type: 0=题干, 3=选项, 2=公式, 4=无用内容, 5=其他
                    if elem_type == "0":  # 题干
                        for word_info in elem_words:
                            word_text = word_info.get("word", "")
                            if word_text:
                                stem_parts.append(word_text)
                    elif elem_type == "3":  # 选项
                        for word_info in elem_words:
                            word_text = word_info.get("word", "")
                            if word_text:
                                options.append(word_text)
                
                stem = " ".join(stem_parts).strip()
                qtype = item.get("qus_type")
                bbox = item.get("qus_location")
                
                # 过滤空内容和说明文字
                if not stem and not options:
                    filtered_count += 1
                    continue
                
                # 过滤说明文字（qtype=3为其他，qtype=4为答题说明）
                if qtype in ["3", "4"]:
                    filtered_count += 1
                    continue
                
                # 使用正则过滤说明文字
                if _is_description(stem):
                    filtered_count += 1
                    continue
                
                # 将百度qtype转换为中文题型
                qtype_map = {
                    "0": "选择题",
                    "1": "填空题", 
                    "2": "解答题"
                }
                qtype_display = qtype_map.get(qtype, "解答题")
                
                # 使用连续编号
                qs.append(OCRQuestion(
                    index=idx,
                    qtype=qtype_display,  # 使用中文题型
                    stem=stem,
                    options=options if options else None,
                    answer=None,
                    solution=None,
                    page=None,
                    bbox=bbox
                ))
                idx += 1
            else:
                # 标准格式处理（education_paper_seg等）
                stem = item.get("question", "") or item.get("content", "") or ""
                opts = item.get("options") or item.get("choices") or None
                answer = item.get("answer") or item.get("standard_answer") or None
                solution = item.get("analysis") or item.get("explanation") or None
                qtype = item.get("type") or item.get("question_type") or None
                page = item.get("page_num") or item.get("page") or None
                bbox = item.get("location") or item.get("bbox") or None

                # 选项标准化为 list[str]
                if isinstance(opts, dict):
                    ordered = []
                    for k in ["A", "B", "C", "D", "E", "F"]:
                        if k in opts:
                            ordered.append(opts[k])
                    opts = ordered or list(opts.values())
                if isinstance(opts, str):
                    opts = [opts]

                qs.append(OCRQuestion(
                    index=idx,
                    qtype=qtype,
                    stem=str(stem).strip(),
                    options=opts, answer=answer, solution=solution,
                    page=page, bbox=bbox
                ))
                idx += 1
        
        # 输出统计信息
        if filtered_count > 0:
            print(f"[BaiduOCR] 解析完成: 原始{len(results)}项, 过滤{filtered_count}项说明文字, 保留{len(qs)}道题目")
        
        # 后处理：合并跨页选项、拆分合并题目
        qs = self._postprocess_questions(qs)
        
        return qs
    
    def _postprocess_questions(self, questions: List[OCRQuestion]) -> List[OCRQuestion]:
        """
        后处理题目列表：
        1. 合并跨页分离的题目（选项补全）
        2. 拆分被合并的题目（基于题号）
        3. 矫正题型（基于题号范围）
        4. 去重和修正题号
        """
        import re
        
        if not questions:
            return questions
        
        print(f"\n[BaiduOCR后处理] 开始处理 {len(questions)} 道原始题目")
        
        # 步骤1: 合并只有选项没有题干的题目到前一题
        merged_questions = []
        for i, q in enumerate(questions):
            stem = (q.stem or "").strip()
            options = q.options or []
            
            # 从题干中提取真实题号
            real_qnum = self._extract_question_number(stem)
            
            # 判断是否只是选项片段（没有题号开头）
            has_question_number = (real_qnum is not None)
            
            # 情况1: 只有选项没有题干，合并到前一题
            if not stem and options and merged_questions:
                prev_q = merged_questions[-1]
                prev_options = prev_q.options or []
                prev_q.options = prev_options + options
                print(f"[BaiduOCR后处理] 情况1-合并纯选项到题目{prev_q.index}: 新增{len(options)}个选项")
                continue
            
            # 情况2: 有内容但不是以题号开头（可能是跨页的选项C、D等）
            if stem and not has_question_number:
                # 检查是否以选项字母开头（A-F）
                if re.match(r'^\s*[A-F]\s*[\.、．)\)）]', stem) and merged_questions:
                    # 这是跨页选项，合并到前一题
                    prev_q = merged_questions[-1]
                    
                    # 将stem中的选项提取出来
                    extracted_options = []
                    # 分割选项
                    option_parts = re.split(r'(?=[A-F]\s*[\.、．)\)）])', stem)
                    for part in option_parts:
                        part = part.strip()
                        if part and re.match(r'^[A-F]\s*[\.、．)\)）]', part):
                            # 去掉选项字母前缀
                            option_text = re.sub(r'^[A-F]\s*[\.、．)\)）]\s*', '', part).strip()
                            if option_text:
                                extracted_options.append(option_text)
                    
                    if extracted_options:
                        prev_options = prev_q.options or []
                        prev_q.options = prev_options + extracted_options
                        print(f"[BaiduOCR后处理] 情况2-合并跨页选项到题号{prev_q.index}: stem='{stem[:50]}...', 提取{len(extracted_options)}个选项")
                        continue
                else:
                    # 不是选项，可能是没有题号的说明文字，跳过
                    print(f"[BaiduOCR后处理] 跳过无题号内容: '{stem[:50]}...'")
                    continue
            
            # 跳过既无题干又无选项的项
            if not stem and not options:
                continue
            
            # 更新题号为提取的真实题号
            if real_qnum:
                q.index = real_qnum
                
            merged_questions.append(q)
        
        print(f"[BaiduOCR后处理] 合并后剩余 {len(merged_questions)} 道题目")
        
        # 步骤2: 拆分被合并的题目（检测题干中包含多个题号）
        split_questions = []
        for q in merged_questions:
            stem = (q.stem or "").strip()
            if not stem:
                split_questions.append(q)
                continue
            
            # 查找所有题号
            pattern = r'(?:^|\s)(\d{1,2})\s*[\.、．)\)）]'
            matches = list(re.finditer(pattern, stem))
            
            if len(matches) <= 1:
                # 单题，直接添加
                split_questions.append(q)
            else:
                # 多题合并，需要拆分
                print(f"[BaiduOCR后处理] 检测到合并题目，包含{len(matches)}道题: {[m.group(1) for m in matches]}")
                for i, match in enumerate(matches):
                    qnum = int(match.group(1))
                    start_pos = match.start()
                    end_pos = matches[i+1].start() if i+1 < len(matches) else len(stem)
                    
                    # 提取该题内容
                    content = stem[start_pos:end_pos].strip()
                    
                    # 尝试提取选项（如果是选择题）
                    options_pattern = r'([A-F])\s*[\.、．]\s*([^A-F]+?)(?=\s*[A-F]\s*[\.、．]|$)'
                    sub_options_matches = re.findall(options_pattern, content)
                    sub_options = [opt[1].strip() for opt in sub_options_matches] if sub_options_matches else None
                    
                    new_q = OCRQuestion(
                        index=qnum,
                        qtype=q.qtype,
                        stem=content,
                        options=sub_options if sub_options and len(sub_options) >= 2 else None,
                        answer=None,
                        solution=None,
                        page=q.page,
                        bbox=None
                    )
                    split_questions.append(new_q)
        
        print(f"[BaiduOCR后处理] 拆分后共 {len(split_questions)} 道题目")
        
        # 步骤3: 去重（同一题号只保留一个，优先保留内容更完整的）
        dedup_dict = {}
        for q in split_questions:
            qnum = q.index
            if qnum not in dedup_dict:
                dedup_dict[qnum] = q
            else:
                # 比较长度，保留更完整的
                existing_len = len(q.stem or "") + len(str(q.options or []))
                current_len = len((dedup_dict[qnum].stem or "")) + len(str(dedup_dict[qnum].options or []))
                if existing_len > current_len:
                    print(f"[BaiduOCR后处理] 题号{qnum}重复，替换为更完整的版本")
                    dedup_dict[qnum] = q
                else:
                    print(f"[BaiduOCR后处理] 题号{qnum}重复，保留原版本")
        
        # 转为列表并按题号排序
        final_questions = sorted(dedup_dict.values(), key=lambda x: x.index or 0)
        
        print(f"[BaiduOCR后处理] 去重后共 {len(final_questions)} 道题目")
        
        # 步骤4: 矫正题型（基于题号范围）
        # 根据常见试卷结构：1-12选择题，13-16填空题，17-22解答题
        for q in final_questions:
            qnum = q.index or 0
            
            # 题型矫正规则
            if 1 <= qnum <= 12:
                q.qtype = "选择题"
            elif 13 <= qnum <= 16:
                q.qtype = "填空题"
            elif 17 <= qnum <= 22:
                q.qtype = "解答题"
            else:
                # 保持原有题型
                pass
        
        print(f"[BaiduOCR后处理] 最终输出{len(final_questions)}道题目")
        return final_questions
