#!/usr/bin/env python3
# -*- coding: utf-8 -*-
from typing import Dict, List

from .shuajuanzi import ShuajuanziAdapter
from .gaokao import GaokaoAdapter

ADAPTERS: Dict[str, type] = {
    "shuajuanzi": ShuajuanziAdapter,
    "gaokao": GaokaoAdapter,
}

def get_enabled_adapters() -> List[str]:
    # 仅启用第一试卷网（按用户要求）
    return ["shuajuanzi"]