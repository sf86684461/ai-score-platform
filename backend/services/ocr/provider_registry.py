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

class ProviderRegistry:
    """OCR提供商注册表，支持动态配置"""
    
    def __init__(self):
        self.settings = load_settings()
    
    def get_provider(
        self, 
        provider_name: str = "baidu",
        api_key: Optional[str] = None,
        secret_key: Optional[str] = None,
        api_url: Optional[str] = None,
        use_pdf_direct: Optional[bool] = None
    ) -> Optional[OCRProvider]:
        """
        获取OCR提供商实例，支持动态配置参数
        
        Args:
            provider_name: 提供商名称 (baidu/tencent/aliyun)
            api_key: API密钥（优先使用传入参数，其次使用配置文件）
            secret_key: 密钥（优先使用传入参数，其次使用配置文件）
            api_url: API地址（优先使用传入参数，其次使用配置文件）
            use_pdf_direct: 是否优先使用PDF直传（优先使用传入参数，其次使用配置文件）
        
        Returns:
            OCR提供商实例，如果配置不完整则返回None
        """
        provider = provider_name.lower()
        
        if provider == "baidu":
            # 优先使用传入的参数，其次使用配置文件，最后使用环境变量
            final_api_key = api_key or self.settings.get("baidu_api_key") or os.getenv("BAIDU_API_KEY")
            final_secret_key = secret_key or self.settings.get("baidu_secret_key") or os.getenv("BAIDU_SECRET_KEY")
            final_api_url = api_url if api_url is not None else (
                self.settings.get("baidu_api_url") or os.getenv("BAIDU_OCR_URL") or ""
            )
            final_use_pdf = use_pdf_direct if use_pdf_direct is not None else (
                self.settings.get("use_pdf_direct", True)
            )
            
            # 如果必要参数缺失，返回None
            if not final_api_key or not final_secret_key:
                return None
                
            return BaiduPaperSegProvider(
                api_key=final_api_key,
                secret_key=final_secret_key,
                use_pdf_direct=final_use_pdf,
                api_url=final_api_url or None
            )
        
        # Future: add tencent/aliyun providers here
        return None

def get_ocr_provider() -> OCRProvider:
    """向后兼容的方法，使用配置文件创建提供商"""
    registry = ProviderRegistry()
    cfg = load_settings()
    provider = (os.getenv("OCR_PROVIDER") or cfg.get("provider") or "baidu").lower()
    return registry.get_provider(provider) or BaiduPaperSegProvider(
        api_key=os.getenv("BAIDU_API_KEY"),
        secret_key=os.getenv("BAIDU_SECRET_KEY"),
        use_pdf_direct=True
    )