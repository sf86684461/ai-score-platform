#!/usr/bin/env python3
# -*- coding: utf-8 -*-
from __future__ import annotations
import mimetypes
import os
from typing import Any, Dict

from services.ocr.provider_registry import get_ocr_provider

def parse_exam(file_path: str, meta: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """
    Unified entry for OCR parsing. Returns dict with normalized questions and raw payload.
    """
    mime, _ = mimetypes.guess_type(file_path)
    if not mime:
        # default
        ext = os.path.splitext(file_path)[1].lower()
        mime = "application/pdf" if ext == ".pdf" else "application/octet-stream"
    provider = get_ocr_provider()
    result = provider.extract_questions(file_path, mime=mime)
    # Convert to a simple serializable dict
    return {
        "questions": [q.__dict__ for q in result.questions],
        "raw": result.raw
    }