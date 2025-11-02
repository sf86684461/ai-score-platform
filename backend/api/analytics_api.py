#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI智能学习系统 - API接口 - analytics_api.py

Description:
  学习分析轻量统计（MVP）：
  - GET /analytics/overview
  - GET /analytics/subjects
  先返回稳定结构的轻量统计，后续可替换为真实数据源（数据库/日志/埋点聚合）。
"""

from flask import Blueprint, request
from utils.response import success_response, error_response
from utils.logger import get_logger
from datetime import datetime, timedelta

analytics_bp = Blueprint('analytics', __name__)
logger = get_logger(__name__)

def _mock_overview(user_id: str):
    # 轻量示例：覆盖 Exam.tsx 需要的统计面板数据
    today = datetime.utcnow().date()
    recent = []
    for i in range(7):
        d = today - timedelta(days=i)
        recent.append({
            "date": d.isoformat(),
            "questions_answered": max(0, 20 - i * 2),
            "accuracy": max(0, 75 - i)  # 简单衰减
        })
    return {
        "totalStudyTime": 60 * 120,  # 120分钟，单位秒
        "totalAnswered": 300,
        "accuracy": 80.0,
        "recent7d": list(reversed(recent))
    }

def _mock_subjects(user_id: str):
    return [
        {"subject": "数学", "avg_score": 82, "count": 5, "recent": [80, 82, 85]},
        {"subject": "物理", "avg_score": 78, "count": 4, "recent": [76, 78, 79]},
        {"subject": "化学", "avg_score": 75, "count": 3, "recent": [74, 75, 77]},
    ]

@analytics_bp.route('/analytics/overview', methods=['GET'])
def analytics_overview():
    try:
        user_id = request.args.get('user_id', '1')
        data = _mock_overview(user_id)
        return success_response(data, "获取学习概览成功")
    except Exception as e:
        logger.error(f"获取学习概览失败: {e}")
        return error_response("获取学习概览失败", 500)

@analytics_bp.route('/analytics/subjects', methods=['GET'])
def analytics_subjects():
    try:
        user_id = request.args.get('user_id', '1')
        items = _mock_subjects(user_id)
        return success_response(items, "获取学科表现成功")
    except Exception as e:
        logger.error(f"获取学科表现失败: {e}")
        return error_response("获取学科表现失败", 500)