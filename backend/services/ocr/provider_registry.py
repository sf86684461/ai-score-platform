#!/usr/bin/env python3
# -*- coding: utf-8 -*-
from __future__ import annotations
import json
import os
from typing import Optional, Dict, Any

from services.ocr.base import OCRProvider
from services.ocr.baidu_paper_seg import BaiduPaperSegProvider

SETTINGS_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "..", "instance", "ocr_settings.json")

def load_settings() -> Dict[str, Any]:
    # instance/ocr_settings.json
    # Note: in this repo layout, instance sits at project root /instance; adjust if needed
    candidates = [
        os.path.join(os.getcwd(), "instance", "ocr_settings.json"),
        SETTINGS_PATH
    ]
    for p in candidates:
        if os.path.exists(p):
            try:
                with open(p, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                return {}
    return {}

def get_ocr_provider() -> OCRProvider:
    cfg = load_settings()
    provider = (os.getenv("OCR_PROVIDER") or cfg.get("provider") or "baidu").lower()
    if provider == "baidu":
        api_key = os.getenv("BAIDU_API_KEY") or cfg.get("baidu_api_key")
        secret_key = os.getenv("BAIDU_SECRET_KEY") or cfg.get("baidu_secret_key")
        use_pdf_direct = str(os.getenv("BAIDU_USE_PDF_DIRECT") or cfg.get("use_pdf_direct", "true")).lower() == "true"
        api_url = os.getenv("BAIDU_OCR_URL") or cfg.get("baidu_api_url") or ""
        return BaiduPaperSegProvider(api_key=api_key, secret_key=secret_key, use_pdf_direct=use_pdf_direct, api_url=api_url or None)
    # Future: add tencent/aliyun providers here
    return BaiduPaperSegProvider(api_key=os.getenv("BAIDU_API_KEY"), secret_key=os.getenv("BAIDU_SECRET_KEY"), use_pdf_direct=True)