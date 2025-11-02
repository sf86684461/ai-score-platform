#!/usr/bin/env python3
# -*- coding: utf-8 -*-
from __future__ import annotations
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Protocol

@dataclass
class OCRQuestion:
    index: int
    qtype: Optional[str]
    stem: str
    options: Optional[List[str]] = None
    answer: Optional[str] = None
    solution: Optional[str] = None
    page: Optional[int] = None
    bbox: Optional[List[int]] = None  # [x, y, w, h]

@dataclass
class OCRResult:
    questions: List[OCRQuestion]
    raw: Dict[str, Any]

class OCRProvider(Protocol):
    def extract_questions(self, file_path: str, mime: str = "application/pdf") -> OCRResult: ...