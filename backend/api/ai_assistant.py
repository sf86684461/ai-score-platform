#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI智能学习系统 - API接口 - ai_assistant.py

Description:
    AI助手（高小分）相关接口：聊天、PPT生成。
"""

from flask import Blueprint, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from utils.response import success_response, error_response
from utils.logger import get_logger
from services.ai_assistant_service import AIAssistantService
from services.ppt_generation_service import ppt_generation_service

logger = get_logger(__name__)

assistant_bp = Blueprint('ai_assistant', __name__, url_prefix='/api/ai-assistant')
# 保持向后兼容，供 api/__init__.py 按 ai_assistant_bp 导入
ai_assistant_bp = assistant_bp

@assistant_bp.route('/chat', methods=['POST'])
@jwt_required()
def chat():
    try:
        payload = request.get_json() or {}
        message = payload.get('message', '').strip()
        context = payload.get('context')
        template_id = payload.get('template_id')
        attachments = payload.get('attachments')
        
        current_user = get_jwt_identity()
        user_id = current_user.get('user_id') if isinstance(current_user, dict) else str(current_user)
        if not user_id:
            return error_response('缺少用户身份', 401)
        if not message:
            return error_response('缺少消息内容', 400)
        
        svc = AIAssistantService()
        res = svc.chat_with_user(user_id=user_id, message=message, context=context, template_id=template_id, attachments=attachments)
        
        if not res.get('success'):
            return error_response(res.get('error') or 'AI助手对话失败')
        
        # 兼容前端期望的字段命名
        data = {
            'response': res.get('response') or res.get('reply'),
            'assistant_name': res.get('assistant_name'),
            'model_used': res.get('model_used'),
            'timestamp': res.get('timestamp'),
            'suggestions': res.get('suggestions'),
            'referenced_documents': res.get('referenced_data', {}).get('documents', [])
        }
        return success_response(data, message='对话成功')
    except Exception as e:
        logger.error(f"AI助手对话失败: {e}")
        return error_response('AI助手对话失败，请稍后重试')

@assistant_bp.route('/generate-ppt', methods=['POST'])
@jwt_required()
def generate_ppt():
    try:
        payload = request.get_json() or {}
        content = (payload.get('content') or '').strip()
        title = (payload.get('title') or 'AI生成的演示文稿').strip()
        template_id = payload.get('template_id')
        template_name = payload.get('template_name')  # 兼容备用
        
        current_user = get_jwt_identity()
        user_id = current_user.get('user_id') if isinstance(current_user, dict) else str(current_user)
        tenant_id = current_user.get('tenant_id') if isinstance(current_user, dict) else 'default'
        if not user_id:
            return error_response('缺少用户身份', 401)
        if not content:
            return error_response('请提供PPT内容', 400)
        
        # 生成PPT
        result = ppt_generation_service.generate_ppt_from_text(
            user_id=user_id,
            tenant_id=str(tenant_id or 'default'),
            content=content,
            title=title,
            template='default',
            template_id=template_id
        )
        if not result.get('success'):
            return error_response(result.get('error') or 'PPT生成失败')
        
        data = result.get('data', {})
        # 兼容前端，提供 message 字段
        data['message'] = 'PPT生成成功！'
        return success_response(data, message='PPT生成成功')
    except Exception as e:
        logger.error(f"PPT生成失败: {e}")
        return error_response('PPT生成失败，请稍后重试')
