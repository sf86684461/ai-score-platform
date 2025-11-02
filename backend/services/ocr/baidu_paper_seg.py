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
        if (os.path.splitext(pdf_path)[1].lower() == ".pdf") and self.use_pdf_direct:
            with open(pdf_path, "rb") as f:
                pdf_b64 = base64.b64encode(f.read()).decode("utf-8")
            payload = params.copy()
            payload["pdf_file"] = pdf_b64
            url = f"{(self.api_url_override or BAIDU_PAPER_SEG)}?access_token={token}"
            r = requests.post(url, data=payload, headers=headers, timeout=self.timeout)
            r.raise_for_status()
            raw_result = r.json()
        else:
            # 单张图片：image base64
            with open(file_path, "rb") as f:
                img_b64 = base64.b64encode(f.read()).decode("utf-8")
            payload = params.copy()
            payload["image"] = img_b64
            url = f"{(self.api_url_override or BAIDU_PAPER_SEG)}?access_token={token}"
            r = requests.post(url, data=payload, headers=headers, timeout=self.timeout)
            r.raise_for_status()
            raw_result = r.json()

        questions = self._normalize(raw_result)
        return OCRResult(questions=questions, raw=raw_result)

    # ---------- normalization ----------
    def _normalize(self, data: Dict[str, Any]) -> List[OCRQuestion]:
        """
        将百度返回结构稳健映射为内部 OCRQuestion 列表
        """
        qs: List[OCRQuestion] = []
        results = data.get("results") or data.get("result") or []
        if not isinstance(results, list):
            results = []
        idx = 1
        for item in results:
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
        return qs