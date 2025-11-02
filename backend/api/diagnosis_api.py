#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI智能学习系统 - API接口 - diagnosis_api.py

Description:
    学习诊断相关的轻量接口：
    - 获取学科列表
    - 按学科与题量生成诊断题目（调用 LLMService）
"""

from flask import Blueprint, request, jsonify, g
from flask_jwt_extended import jwt_required
from utils.response import success_response, error_response
from services.llm_service import llm_service
from models.knowledge import Subject
from utils.logger import get_logger

diagnosis_bp = Blueprint('diagnosis_api', __name__)
logger = get_logger(__name__)

def _build_default_questions(subject_name: str, subject_id: str | None, count: int = 10):
    """当 LLM 不可用时的本地兜底题目（单选）"""
    bank = {
        "数学": [
            ("下列哪个函数是奇函数？", ["f(x)=x²", "f(x)=x³", "f(x)=|x|", "f(x)=x²+1"], "f(x)=x³"),
            ("极限 lim(x→0) sin x / x 等于？", ["0", "1", "不存在", "∞"], "1"),
        ],
        "物理": [
            ("以下哪项属于矢量？", ["时间", "路程", "速度", "温度"], "速度"),
            ("欧姆定律的表达式是？", ["I=U/R", "P=UI", "Q=mcΔT", "F=ma"], "I=U/R"),
        ],
        "英语": [
            ("He ______ to school every day.", ["go", "goes", "is go", "going"], "goes"),
            ("I look forward ______ you.", ["to see", "to seeing", "seeing", "see"], "to seeing"),
        ],
        "化学": [
            ("NaCl 的化学键类型主要是？", ["离子键", "共价键", "金属键", "氢键"], "离子键"),
            ("下列物质中酸的是？", ["NaOH", "HCl", "NaCl", "NH₃"], "HCl"),
        ],
        "生物": [
            ("遗传的基本单位是？", ["染色体", "基因", "DNA", "核糖体"], "基因"),
            ("细胞呼吸的主要产物不包括？", ["二氧化碳", "水", "ATP", "乙醇"], "乙醇"),
        ],
        "历史": [
            ("‘文景之治’发生于哪个朝代？", ["秦", "汉", "唐", "宋"], "汉"),
            ("鸦片战争爆发于？", ["1839", "1840", "1842", "1848"], "1840"),
        ],
        "地理": [
            ("‘地转偏向力’与以下何者有关？", ["纬度", "经度", "海拔", "地形"], "纬度"),
            ("季风气候的显著特征是？", ["全年湿润", "年较差小", "冬夏风向相反", "全年干燥"], "冬夏风向相反"),
        ],
        "政治": [
            ("我国国家性质是？", ["资本主义国家", "社会主义国家", "封建国家", "联邦制国家"], "社会主义国家"),
            ("人民代表大会制度的本质是？", ["民主集中制", "三权分立", "司法独立", "议会内阁制"], "民主集中制"),
        ],
        "语文": [
            ("‘锲而不舍’的近义词是？", ["半途而废", "持之以恒", "知难而退", "轻而易举"], "持之以恒"),
            ("下列字形完全正确的一项是？", ["脉膊", "栩栩如生", "穿流不息", "张皇失措"], "栩栩如生"),
        ],
    }
    pool = bank.get(subject_name, bank.get("数学"))
    out = []
    for i in range(count):
        title, opts, ans = pool[i % len(pool)]
        out.append({
            "id": i + 1,
            "subject_id": subject_id or "",
            "knowledge_point_ids": [],
            "question_type": "single_choice",
            "difficulty_level": 3,
            "content": title,
            "options": opts,
            "correct_answer": ans,
            "explanation": "",
            "created_at": ""
        })
    return out

@diagnosis_bp.route('/diagnosis/subjects', methods=['GET'])
def list_subjects():
    """
    获取激活的学科列表
    返回:
    [
      { "id": "...", "code": "math", "name": "数学", "description": "..." }
    ]
    """
    try:
        tenant_id = getattr(g, 'tenant_id', 'default')
        # 简化：当前租户全部激活学科
        subjects = Subject.query.filter_by(is_active=True).order_by(Subject.sort_order.asc()).all()
        data = [{
            "id": str(s.id),
            "code": s.code,
            "name": s.name,
            "description": s.description or ""
        } for s in subjects]
        return success_response(data, "获取学科列表成功")
    except Exception as e:
        logger.error(f"获取学科列表失败: {e}")
        return error_response("获取学科列表失败", 500)

@diagnosis_bp.route('/diagnosis/generate-questions', methods=['POST'])
@jwt_required(optional=True)
def generate_questions():
    """
    按学科生成诊断题目
    请求:
    {
      "subject": "数学",           // 或
      "subject_id": "uuid",
      "difficulty": "medium",     // 可选: easy/medium/hard
      "count": 10                 // 可选，默认10
    }
    返回:
    { "questions": [ ... ] }
    """
    try:
        data = request.get_json() or {}
        subject_name = (data.get('subject') or '').strip()
        subject_id = data.get('subject_id')
        difficulty = (data.get('difficulty') or 'medium').strip().lower()
        count = int(data.get('count') or 10)
        count = max(1, min(30, count))  # 安全限制

        # 若只传了 subject_id，则查询名称
        if not subject_name and subject_id:
            subj = Subject.query.filter_by(id=subject_id).first()
            if subj:
                subject_name = subj.name

        if not subject_name:
            return error_response("缺少学科（subject 或 subject_id）", 400)

        logger.info(f"生成诊断题目 - 学科: {subject_name}, 题量: {count}, 难度: {difficulty}")
        normalized = []

        try:
            qs = llm_service.generate_questions(subject=subject_name, difficulty=difficulty, count=count)
        except Exception as e:
            logger.error(f"LLM 出题调用异常: {e}")
            qs = None

        if not qs:
            logger.warning("LLM 未返回题目，使用本地兜底题目")
            normalized = _build_default_questions(subject_name, subject_id, count)
            return success_response({"questions": normalized}, "题目生成成功(本地兜底)")

        # 适配前端 Question 类型的基础字段
        qid = 1
        for q in (qs or []):
            try:
                q_type = q.get('type') or q.get('question_type') or 'single_choice'
                options = q.get('options') or []
                normalized.append({
                    "id": qid,
                    "subject_id": subject_id or "",
                    "knowledge_point_ids": [],
                    "question_type": "single_choice" if q_type in ['choice', 'single_choice'] else q_type,
                    "difficulty_level": int(q.get('difficulty') or q.get('difficulty_level') or 3),
                    "content": q.get('question') or q.get('content') or "",
                    "options": options,
                    "correct_answer": q.get('answer') or q.get('correct_answer') or "",
                    "explanation": q.get('explanation') or "",
                    "created_at": ""
                })
                qid += 1
            except Exception as e:
                logger.warning(f"归一化题目失败，已跳过：{e}")
                continue

        # 若解析后仍无题，继续兜底
        if not normalized:
            logger.warning("LLM 解析后题目为空，使用本地兜底题目")
            normalized = _build_default_questions(subject_name, subject_id, count)
            return success_response({"questions": normalized}, "题目生成成功(本地兜底)")

        return success_response({"questions": normalized}, "题目生成成功")
    except Exception as e:
        logger.error(f"生成诊断题目失败: {e}")
        return error_response("题目生成失败", 500)