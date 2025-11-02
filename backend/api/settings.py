#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI智能学习系统 - API接口 - settings.py

Description:
    系统设置API接口，提供AI模型配置、系统参数设置等功能。

Author: Chang Xinglong
Date: 2025-08-31
Version: 1.0.0
License: Apache License 2.0
"""

from flask import Blueprint, request, jsonify, make_response, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity, get_jwt
from datetime import datetime
from utils.response import success_response, error_response
from utils.decorators import admin_required, tenant_required
from models.ai_model import AIModelConfig
from models.tenant import Tenant
from utils.database import db
from utils.logger import get_logger
from services.llm_service import llm_service
import json
import os
from pathlib import Path
from typing import Any, Dict
import uuid

logger = get_logger(__name__)

# 创建蓝图
settings_bp = Blueprint('settings', __name__, url_prefix='/settings')

# 统一处理 CORS（仅作用于本蓝图）
@settings_bp.before_app_request
def _settings_cors_preflight():
    # 仅拦截本蓝图路径的预检
    try:
        path = request.path or ''
        # API 总前缀一般是 /api，蓝图前缀是 /settings
        if request.method == 'OPTIONS' and '/api/settings' in path:
            resp = make_response('', 200)
            origin = request.headers.get('Origin', '*')
            resp.headers['Access-Control-Allow-Origin'] = origin
            resp.headers['Vary'] = 'Origin'
            resp.headers['Access-Control-Allow-Methods'] = 'GET, POST, PUT, DELETE, OPTIONS'
            resp.headers['Access-Control-Allow-Headers'] = 'Authorization, Content-Type, X-Tenant-ID'
            resp.headers['Access-Control-Allow-Credentials'] = 'true'
            resp.headers['Access-Control-Max-Age'] = '86400'
            return resp
    except Exception:
        # 出错时不阻断正常流程
        return None

@settings_bp.after_request
def _settings_cors_headers(response):
    try:
        origin = request.headers.get('Origin')
        if origin:
            response.headers['Access-Control-Allow-Origin'] = origin
            response.headers['Vary'] = 'Origin'
        else:
            response.headers['Access-Control-Allow-Origin'] = '*'
        response.headers['Access-Control-Allow-Methods'] = 'GET, POST, PUT, DELETE, OPTIONS'
        response.headers['Access-Control-Allow-Headers'] = 'Authorization, Content-Type, X-Tenant-ID'
        response.headers['Access-Control-Allow-Credentials'] = 'true'
    except Exception:
        pass
    return response


OCR_SETTINGS_FILENAME = 'ocr_settings.json'
OCR_SETTINGS_DEFAULTS: Dict[str, Any] = {
    'provider': 'baidu',
    'use_pdf_direct': True,
    'baidu_api_key': '',
    'baidu_secret_key': '',
    'baidu_api_url': ''
}


def _get_ocr_settings_dir() -> Path:
    try:
        instance_path = Path(current_app.instance_path)
    except RuntimeError:
        instance_path = Path(os.getcwd()) / 'instance'
    if not instance_path.exists():
        instance_path.mkdir(parents=True, exist_ok=True)
    return instance_path


def _get_ocr_settings_path() -> Path:
    return _get_ocr_settings_dir() / OCR_SETTINGS_FILENAME


def _load_ocr_settings() -> Dict[str, Any]:
    settings_path = _get_ocr_settings_path()
    if settings_path.exists():
        try:
            with settings_path.open('r', encoding='utf-8') as fh:
                data = json.load(fh)
            if isinstance(data, dict):
                return {**OCR_SETTINGS_DEFAULTS, **data}
        except Exception as exc:
            logger.error(f'读取 OCR 设置失败: {exc}')
    return OCR_SETTINGS_DEFAULTS.copy()


def _save_ocr_settings(data: Dict[str, Any]) -> None:
    settings_path = _get_ocr_settings_path()
    settings_path.parent.mkdir(parents=True, exist_ok=True)
    with settings_path.open('w', encoding='utf-8') as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)


def _mask_secret(settings: Dict[str, Any]) -> Dict[str, Any]:
    masked = dict(settings)
    secret = masked.get('baidu_secret_key') or ''
    if secret:
        suffix = secret[-4:] if len(secret) >= 4 else secret
        masked['baidu_secret_key'] = f'****{suffix}'
    return masked


def _coerce_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        return value.strip().lower() in {'1', 'true', 'yes', 'y', 'on'}
    return default


# ------- OCR settings endpoints (no auth required) -------
@settings_bp.route('/ocr', methods=['GET'])
def get_ocr_settings_api():
    settings = _load_ocr_settings()
    masked = _mask_secret(settings)
    return jsonify(masked), 200


@settings_bp.route('/ocr', methods=['PUT'])
def put_ocr_settings_api():
    payload = request.get_json(silent=True) or {}
    data = _load_ocr_settings()

    if 'provider' in payload:
        data['provider'] = payload.get('provider') or 'baidu'
    if 'use_pdf_direct' in payload:
        data['use_pdf_direct'] = _coerce_bool(payload.get('use_pdf_direct'), True)
    if 'baidu_api_key' in payload:
        data['baidu_api_key'] = payload.get('baidu_api_key') or ''
    if 'baidu_secret_key' in payload:
        sec = payload.get('baidu_secret_key') or ''
        # 忽略掩码值（****xxxx）
        if sec and not str(sec).startswith('****'):
            data['baidu_secret_key'] = sec
    if 'baidu_api_url' in payload:
        # 允许为空字符串，表示使用默认教育切题接口
        data['baidu_api_url'] = (payload.get('baidu_api_url') or '').strip()

    _save_ocr_settings(data)
    return jsonify({'ok': True}), 200

@settings_bp.route('/ai-models', methods=['GET'])
@jwt_required()
@tenant_required
def get_ai_models():
    """
    获取AI模型配置列表
    """
    try:
        claims = get_jwt()
        tenant_id = claims.get('tenant_id')
        
        models = AIModelConfig.query.filter_by(
            tenant_id=tenant_id,
            is_active=True
        ).order_by(AIModelConfig.is_default.desc(), AIModelConfig.model_name).all()
        
        models_data = [model.to_dict(include_sensitive=False) for model in models]
        
        return success_response(
            data={
                'models': models_data,
                'total': len(models_data)
            },
            message='获取AI模型配置成功'
        )
        
    except Exception as e:
        logger.error(f"获取AI模型配置失败: {str(e)}")
        return error_response(message='获取AI模型配置失败')

@settings_bp.route('/ai-models/<model_id>', methods=['GET'])
@jwt_required()
@tenant_required
def get_ai_model(model_id):
    """
    获取单个AI模型配置详情（包含敏感信息）
    """
    try:
        claims = get_jwt()
        tenant_id = claims.get('tenant_id')
        
        model_config = AIModelConfig.query.filter_by(
            id=model_id,
            tenant_id=tenant_id
        ).first()
        
        if not model_config:
            return error_response(message='模型配置不存在')
        
        return success_response(
            data=model_config.to_dict(include_sensitive=True),
            message='获取AI模型配置成功'
        )
        
    except Exception as e:
        logger.error(f"获取AI模型配置失败: {str(e)}")
        return error_response(message='获取AI模型配置失败')

@settings_bp.route('/ai-models', methods=['POST', 'OPTIONS'])
@jwt_required()
@admin_required
@tenant_required
def create_ai_model():
    data: dict = {}
    """
    创建AI模型配置
    """
    # 处理 CORS 预检
    if request.method == 'OPTIONS':
        return success_response(message='OK')
    try:
        claims = get_jwt()
        tenant_id = claims.get('tenant_id')
        data = request.get_json()
        
        # 验证必填字段
        required_fields = ['name', 'model_type', 'model_id']
        for field in required_fields:
            if not data.get(field):
                return error_response(message=f'缺少必填字段: {field}')
        
        # 验证模型类型（放宽以支持前端下拉的选项）
        valid_model_types = ['openai', 'azure', 'azure_openai', 'doubao', 'claude', 'custom', 'anthropic', 'google']
        if data['model_type'] not in valid_model_types:
            return error_response(message=f'不支持的模型类型: {data["model_type"]}，支持的类型: {", ".join(valid_model_types)}')
        
        # 验证关键配置参数（对 openai/custom 放宽 base_url 要求并提供默认值）
        if data['model_type'] in ['azure', 'azure_openai']:
            if not data.get('api_key'):
                return error_response(message='API密钥是必填字段')
            if not data.get('api_base_url'):
                return error_response(message='API基础URL是必填字段')
        elif data['model_type'] in ['openai', 'custom']:
            if not data.get('api_key'):
                return error_response(message='API密钥是必填字段')
            # 如果未提供基础URL，对 openai/custom 自动设置默认值
            if not data.get('api_base_url'):
                # OpenAI 兼容接口的默认基础URL
                data['api_base_url'] = 'https://api.openai.com/v1'
        elif data['model_type'] in ['doubao', 'volcengine', 'bytedance']:
            # 豆包（火山方舟）要求 api_key；base_url 可为空则使用默认
            if not data.get('api_key'):
                return error_response(message='API密钥是必填字段')
            if not data.get('api_base_url'):
                # 火山方舟 Ark v3 默认基础URL
                data['api_base_url'] = 'https://ark.cn-beijing.volces.com/api/v3'
        
        # 验证数值参数
        numeric_fields = {
            'max_tokens': (1, 32000),
            'temperature': (0.0, 2.0),
            'top_p': (0.0, 1.0),
            'frequency_penalty': (-2.0, 2.0),
            'presence_penalty': (-2.0, 2.0)
        }
        
        for field, (min_val, max_val) in numeric_fields.items():
            if field in data and data[field] is not None:
                try:
                    value = float(data[field])
                    if not (min_val <= value <= max_val):
                        return error_response(message=f'{field}参数值应在{min_val}-{max_val}之间')
                except (ValueError, TypeError):
                    return error_response(message=f'{field}参数必须是数字')
        
        # 幂等创建：若相同配置已存在则直接返回已有记录
        existing_same_config = AIModelConfig.query.filter_by(
            tenant_id=tenant_id,
            model_type=data['model_type'],
            model_id=data['model_id'],
            api_base_url=data.get('api_base_url')
        ).first()
        if existing_same_config:
            return success_response(
                data=existing_same_config.to_dict(include_sensitive=False),
                message='AI模型配置已存在，返回已有记录'
            )

        # 检查模型名称是否已存在：若重名则自动追加后缀 -2/-3... 直到唯一
        base_name = (data['name'] or '').strip()
        if not base_name:
            return error_response(message='缺少必填字段: name')
        suffix = 2
        new_name = base_name
        while AIModelConfig.query.filter_by(
            tenant_id=tenant_id,
            model_name=new_name
        ).first():
            new_name = f"{base_name}-{suffix}"
            suffix += 1
        # 使用唯一化后的名称
        data['name'] = new_name
        
        # 规范布尔能力，并同步到 supported_features
        s_stream = bool(data.get('supports_streaming', False))
        s_func = bool(data.get('supports_function_calling', False))
        s_vision = bool(data.get('supports_vision', False))
        features = data.get('supported_features', [])
        features = features[:] if isinstance(features, list) else []
        def _ensure_feature(flag: bool, token: str):
            nonlocal features
            if flag and token not in features:
                features.append(token)
            if not flag and token in features:
                # 创建时若关闭则不强行移除，保持前端传入为准
                pass
        _ensure_feature(s_stream, 'streaming')
        _ensure_feature(s_func, 'function_calling')
        _ensure_feature(s_vision, 'vision')

        # 创建新模型配置
        model_config = AIModelConfig(
            id=str(uuid.uuid4()),
            tenant_id=tenant_id,
            model_name=data['name'],
            model_type=data['model_type'],
            model_id=data['model_id'],
            api_key=data.get('api_key'),
            api_base_url=data.get('api_base_url'),
            api_version=data.get('api_version'),
            max_tokens=data.get('max_tokens', 2000),
            temperature=data.get('temperature', 0.7),
            top_p=data.get('top_p', 0.9),
            frequency_penalty=data.get('frequency_penalty', 0.0),
            presence_penalty=data.get('presence_penalty', 0.0),
            # 能力标记通过 supported_features 保存，to_dict 会兼容输出
            # 其他可选扩展（含同步后的 features）
            supported_features=features,
            use_cases=data.get('use_cases', []),
            rate_limit=data.get('rate_limit'),
            timeout=data.get('timeout', 30),
            retry_count=data.get('retry_count', 3),
            cost_per_1k_tokens=data.get('cost_per_1k_tokens'),
            monthly_quota=data.get('monthly_quota'),
            is_default=data.get('is_default', False)
        )
        
        # 如果设置为默认模型，取消其他模型的默认状态
        if model_config.is_default:
            AIModelConfig.query.filter_by(
                tenant_id=tenant_id,
                is_default=True
            ).update({'is_default': False})
        
        db.session.add(model_config)
        db.session.commit()
        
        # 刷新LLM服务配置
        try:
            llm_service.refresh_default_model()
            logger.info(f"LLM服务配置已刷新，新创建模型: {model_config.model_name}")
        except Exception as refresh_error:
            logger.warning(f"刷新LLM服务配置失败: {str(refresh_error)}")
        
        return success_response(
            data=model_config.to_dict(include_sensitive=False),
            message='AI模型配置创建成功'
        )
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"创建AI模型配置失败: {str(e)}")
        logger.error(f"请求数据: {data}")
        return error_response(message=f'创建AI模型配置失败: {str(e)}')

@settings_bp.route('/ai-models/<model_id>', methods=['PUT', 'OPTIONS'])
@jwt_required()
@admin_required
@tenant_required
def update_ai_model(model_id):
    """
    更新AI模型配置
    """
    # 处理 CORS 预检
    if request.method == 'OPTIONS':
        return success_response(message='OK')
    try:
        claims = get_jwt()
        tenant_id = claims.get('tenant_id')
        data = request.get_json()
        
        model_config = AIModelConfig.query.filter_by(
            id=model_id,
            tenant_id=tenant_id
        ).first()
        
        if not model_config:
            return error_response(message='模型配置不存在')
        
        # 更新字段
        updatable_fields = [
            'model_name', 'model_type', 'model_id', 'api_key', 'api_base_url',
            'api_version', 'max_tokens', 'temperature', 'top_p', 'frequency_penalty',
            'presence_penalty',
            # 能力标记（布尔）
            'supports_streaming', 'supports_function_calling', 'supports_vision',
            # 其他
            'supported_features', 'use_cases', 'rate_limit',
            'timeout', 'retry_count', 'cost_per_1k_tokens', 'monthly_quota', 'is_default'
        ]

        def _parse_bool(val):
            if isinstance(val, bool):
                return val
            if val is None:
                return None
            if isinstance(val, (int, float)):
                return bool(val)
            if isinstance(val, str):
                s = val.strip().lower()
                if s == '':
                    return None  # 空字符串视为未提供，避免误覆盖
                if s in ('true', '1', 'yes', 'y', 'on'):
                    return True
                if s in ('false', '0', 'no', 'n', 'off'):
                    return False
            # 其他类型不解析，视为未提供
            return None

        bool_fields = {'supports_streaming', 'supports_function_calling', 'supports_vision', 'is_default'}

        # 先更新非布尔字段（包括 supported_features 仅当显式传入时）
        provided_keys = set(data.keys())
        for field in updatable_fields:
            if field in data and field not in bool_fields:
                setattr(model_config, field, data[field])

        # 解析布尔字段（仅对请求体中显式提供的键进行更新）
        parsed_bools: dict[str, bool] = {}
        token_map = {
            'supports_streaming': 'streaming',
            'supports_function_calling': 'function_calling',
            'supports_vision': 'vision',
        }
        for bf in bool_fields:
            if bf in provided_keys:
                parsed = _parse_bool(data.get(bf))
                if parsed is not None:
                    # 记录解析结果，同时把该布尔属性作为临时属性挂到对象上（便于 to_dict 兼容逻辑）
                    setattr(model_config, bf, parsed)
                    parsed_bools[bf] = parsed

        # 基于解析结果重建 supported_features，整体替换以确保持久化
        if parsed_bools:
            existing = model_config.supported_features or []
            if not isinstance(existing, list):
                existing = []
            feat_set = set(existing)
            for bf, val in parsed_bools.items():
                token = token_map.get(bf)
                if not token:
                    continue
                if val:
                    feat_set.add(token)
                else:
                    feat_set.discard(token)
            model_config.supported_features = list(feat_set)
        
        # 如果设置为默认模型，取消其他模型的默认状态
        if data.get('is_default'):
            AIModelConfig.query.filter(
                AIModelConfig.tenant_id == tenant_id,
                AIModelConfig.id != model_id,
                AIModelConfig.is_default == True
            ).update({'is_default': False})
        
        model_config.updated_at = datetime.utcnow()
        db.session.commit()
        
        # 刷新LLM服务配置
        try:
            llm_service.refresh_default_model()
            logger.info(f"LLM服务配置已刷新，模型ID: {model_id}")
        except Exception as refresh_error:
            logger.warning(f"刷新LLM服务配置失败: {str(refresh_error)}")
        
        return success_response(
            data=model_config.to_dict(include_sensitive=False),
            message='AI模型配置更新成功'
        )
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"更新AI模型配置失败: {str(e)}")
        return error_response(message='更新AI模型配置失败')

@settings_bp.route('/ai-models/<model_id>', methods=['DELETE', 'OPTIONS'])
@jwt_required()
@admin_required
@tenant_required
def delete_ai_model(model_id):
    """
    删除AI模型配置
    """
    # 处理 CORS 预检
    if request.method == 'OPTIONS':
        return success_response(message='OK')
    try:
        claims = get_jwt()
        tenant_id = claims.get('tenant_id')
        
        model_config = AIModelConfig.query.filter_by(
            id=model_id,
            tenant_id=tenant_id
        ).first()
        
        if not model_config:
            return error_response(message='模型配置不存在')
        
        # 检查是否为默认模型
        if model_config.is_default:
            return error_response(message='不能删除默认模型，请先设置其他模型为默认')
        
        model_name = model_config.model_name
        db.session.delete(model_config)
        db.session.commit()
        
        # 刷新LLM服务配置
        try:
            llm_service.refresh_default_model()
            logger.info(f"LLM服务配置已刷新，已删除模型: {model_name}")
        except Exception as refresh_error:
            logger.warning(f"刷新LLM服务配置失败: {str(refresh_error)}")
        
        return success_response(message='AI模型配置删除成功')
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"删除AI模型配置失败: {str(e)}")
        return error_response(message='删除AI模型配置失败')

@settings_bp.route('/ai-models/<model_id>/test', methods=['POST', 'OPTIONS'])
@jwt_required()
@tenant_required
def test_ai_model(model_id):
    """
    测试AI模型连接
    """
    import requests
    import time
    
    # 处理 CORS 预检
    if request.method == 'OPTIONS':
        return success_response(message='OK')
    try:
        claims = get_jwt()
        tenant_id = claims.get('tenant_id')
        
        model_config = AIModelConfig.query.filter_by(
            id=model_id,
            tenant_id=tenant_id
        ).first()
        
        if not model_config:
            return error_response(message='模型配置不存在')
        
        # 检查必要参数
        validation_errors = []
        if not model_config.api_key:
            validation_errors.append('API密钥未设置')
        if not model_config.api_base_url:
            validation_errors.append('API基础URL未设置')
        if not model_config.model_id:
            validation_errors.append('模型ID未设置')
        
        if validation_errors:
            return error_response(
                message=f'模型配置不完整: {", ".join(validation_errors)}'
            )
        
        # 实际测试模型连接
        start_time = time.time()
        
        # 根据是否支持视觉，构造不同的测试消息
        if getattr(model_config, 'supports_vision', False):
            # 视觉测试：使用公开示例图片链接，OpenAI 兼容 chat/completions 结构
            sample_image_url = "https://picsum.photos/seed/ai-score/512"
            test_data = {
                "model": model_config.model_id,
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": "请用一句话描述这张图片内容，并以“Test successful”结尾。"},
                            {"type": "image_url", "image_url": {"url": sample_image_url}}
                        ]
                    }
                ],
                "max_tokens": 60,
                "temperature": 0.3
            }
        else:
            # 文本测试
            test_data = {
                "model": model_config.model_id,
                "messages": [
                    {"role": "user", "content": "Hello, this is a connection test. Please respond with 'Test successful'."}
                ],
                "max_tokens": 50,
                "temperature": 0.3
            }
        
        headers = {
            "Content-Type": "application/json"
        }
        
        # 根据模型类型设置不同的请求参数
        base_url = (model_config.api_base_url or '').rstrip('/')
        if model_config.model_type == 'azure' or 'azure.com' in (model_config.api_base_url or ''):
            # Azure OpenAI
            api_url = f"{base_url}/openai/deployments/{model_config.model_id}/chat/completions?api-version=2024-02-15-preview"
            headers["api-key"] = model_config.api_key
        elif model_config.model_type in ['openai', 'custom']:
            # OpenAI 或自定义（兼容 OpenAI 接口）
            api_url = f"{base_url}/chat/completions"
            headers["Authorization"] = f"Bearer {model_config.api_key}"
        elif model_config.model_type in ['doubao', 'volcengine', 'bytedance'] or 'ark.' in base_url:
            # 豆包（火山方舟 Ark v3），多数提供 OpenAI 兼容的 chat/completions
            # 默认基础URL： https://ark.cn-beijing.volces.com/api/v3
            # 兼容形态：{base}/chat/completions
            api_url = f"{base_url}/chat/completions" if base_url else "https://ark.cn-beijing.volces.com/api/v3/chat/completions"
            headers["Authorization"] = f"Bearer {model_config.api_key}"
        else:
            return error_response(message=f'不支持的模型类型: {model_config.model_type}（当前支持 openai/azure/custom/doubao 测试）')
        
        try:
            response = requests.post(
                api_url,
                headers=headers,
                json=test_data,
                timeout=15
            )
            
            response_time = round(time.time() - start_time, 2)
            
            if response.status_code == 200:
                result = response.json()
                if 'choices' in result and len(result['choices']) > 0:
                    test_response = result['choices'][0]['message']['content']
                    
                    test_result = {
                        'status': 'success',
                        'response_time': response_time,
                        'test_message': '模型连接正常',
                        'test_response': test_response,
                        'model_info': {
                            'name': model_config.model_name,
                            'type': model_config.model_type,
                            'model_id': model_config.model_id,
                            'version': model_config.api_version
                        },
                        'usage': result.get('usage', {})
                    }
                    
                    return success_response(
                        data=test_result,
                        message='模型测试成功'
                    )
                else:
                    return error_response(
                        message=f'模型响应格式异常 (响应时间: {response_time}s)'
                    )
            else:
                error_detail = response.text[:200] if response.text else 'No error details'
                return error_response(
                    message=f'API请求失败 (HTTP {response.status_code}): {error_detail}'
                )
                
        except requests.exceptions.Timeout:
            response_time = round(time.time() - start_time, 2)
            return error_response(
                message=f'连接超时 (响应时间: {response_time}s)'
            )
        except requests.exceptions.ConnectionError:
            return error_response(
                message=f'连接错误，请检查API URL是否正确: {api_url}'
            )
        except Exception as req_error:
            response_time = round(time.time() - start_time, 2)
            return error_response(
                message=f'请求异常: {str(req_error)} (响应时间: {response_time}s)'
            )
        
    except Exception as e:
        logger.error(f"测试AI模型失败: {str(e)}")
        return error_response(message=f'测试AI模型失败: {str(e)}')

@settings_bp.route('/ai-models/<model_id>/set-default', methods=['POST', 'OPTIONS'])
@jwt_required()
@admin_required
@tenant_required
def set_default_model(model_id):
    """
    设置默认AI模型
    """
    # 处理 CORS 预检
    if request.method == 'OPTIONS':
        return success_response(message='OK')
    try:
        claims = get_jwt()
        tenant_id = claims.get('tenant_id')
        
        model_config = AIModelConfig.query.filter_by(
            id=model_id,
            tenant_id=tenant_id
        ).first()
        
        if not model_config:
            return error_response(message='模型配置不存在')
        
        # 取消其他模型的默认状态
        AIModelConfig.query.filter_by(
            tenant_id=tenant_id,
            is_default=True
        ).update({'is_default': False})
        
        # 设置当前模型为默认
        model_config.is_default = True
        model_config.updated_at = datetime.utcnow()
        
        db.session.commit()
        
        # 刷新LLM服务配置
        try:
            llm_service.refresh_default_model()
            logger.info(f"LLM服务配置已刷新，新默认模型ID: {model_id}")
        except Exception as refresh_error:
            logger.warning(f"刷新LLM服务配置失败: {str(refresh_error)}")
        
        return success_response(
            data=model_config.to_dict(include_sensitive=False),
            message='默认模型设置成功'
        )
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"设置默认模型失败: {str(e)}")
        return error_response(message='设置默认模型失败')

@settings_bp.route('/ai-models/<model_id>/unset-default', methods=['POST', 'OPTIONS'])
@jwt_required()
@admin_required
@tenant_required
def unset_default_model(model_id):
    """
    取消某个模型的默认状态
    """
    # 处理 CORS 预检
    if request.method == 'OPTIONS':
        return success_response(message='OK')
    try:
        claims = get_jwt()
        tenant_id = claims.get('tenant_id')
        
        model_config = AIModelConfig.query.filter_by(
            id=model_id,
            tenant_id=tenant_id
        ).first()
        
        if not model_config:
            return error_response(message='模型配置不存在')
        
        if not model_config.is_default:
            # 已不是默认，视为幂等成功
            return success_response(
                data=model_config.to_dict(include_sensitive=False),
                message='该模型已不是默认'
            )
        
        model_config.is_default = False
        model_config.updated_at = datetime.utcnow()
        db.session.commit()
        
        # 刷新LLM服务配置（此时可能没有默认模型，允许存在这种状态）
        try:
            llm_service.refresh_default_model()
            logger.info(f"LLM服务配置已刷新，已取消默认模型: {model_id}")
        except Exception as refresh_error:
            logger.warning(f"刷新LLM服务配置失败: {str(refresh_error)}")
        
        return success_response(
            data=model_config.to_dict(include_sensitive=False),
            message='已取消默认模型'
        )
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"取消默认模型失败: {str(e)}")
        return error_response(message='取消默认模型失败')

@settings_bp.route('/ai-models/<model_id>/toggle-active', methods=['POST', 'OPTIONS'])
@jwt_required()
@admin_required
@tenant_required
def toggle_model_active(model_id):
    """
    切换AI模型的启用/禁用状态
    """
    # 处理 CORS 预检
    if request.method == 'OPTIONS':
        return success_response(message='OK')
    try:
        claims = get_jwt()
        tenant_id = claims.get('tenant_id')
        
        model_config = AIModelConfig.query.filter_by(
            id=model_id,
            tenant_id=tenant_id
        ).first()
        
        if not model_config:
            return error_response(message='模型配置不存在')
        
        # 如果是默认模型且要禁用，需要先检查是否有其他可用模型
        if model_config.is_default and model_config.is_active:
            other_active_models = AIModelConfig.query.filter(
                AIModelConfig.tenant_id == tenant_id,
                AIModelConfig.id != model_id,
                AIModelConfig.is_active == True
            ).count()
            
            if other_active_models == 0:
                return error_response(message='不能禁用默认模型，请先启用其他模型或设置其他模型为默认')
        
        # 切换激活状态
        model_config.is_active = not model_config.is_active
        model_config.updated_at = datetime.utcnow()
        
        # 如果禁用了默认模型，自动设置第一个可用模型为默认
        if model_config.is_default and not model_config.is_active:
            model_config.is_default = False
            
            # 找到第一个可用模型设为默认
            new_default = AIModelConfig.query.filter_by(
                tenant_id=tenant_id,
                is_active=True
            ).filter(AIModelConfig.id != model_id).first()
            
            if new_default:
                new_default.is_default = True
                new_default.updated_at = datetime.utcnow()
        
        db.session.commit()
        
        # 刷新LLM服务配置
        try:
            llm_service.refresh_default_model()
            logger.info(f"LLM服务配置已刷新，模型ID: {model_id}，状态: {'启用' if model_config.is_active else '禁用'}")
        except Exception as refresh_error:
            logger.warning(f"刷新LLM服务配置失败: {str(refresh_error)}")
        
        status_text = '启用' if model_config.is_active else '禁用'
        return success_response(
            data=model_config.to_dict(include_sensitive=False),
            message=f'模型{status_text}成功'
        )
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"切换模型状态失败: {str(e)}")
        return error_response(message='切换模型状态失败')

@settings_bp.route('/system-info', methods=['GET'])
@jwt_required()
def get_system_info():
    """
    获取系统信息
    """
    try:
        # 获取AI模型统计信息
        total_models = AIModelConfig.query.count()
        active_models = AIModelConfig.query.filter_by(is_active=True).count()
        default_model_obj = AIModelConfig.query.filter_by(is_default=True).first()
        default_model = default_model_obj.model_name if default_model_obj else '未设置'
        
        system_info = {
            'version': '1.1.0',
            'environment': 'development',
            'database_status': 'connected',
            'ai_service_status': 'running',
            'total_models': total_models,
            'active_models': active_models,
            'default_model': default_model
        }
        
        return success_response(
            data=system_info,
            message='获取系统信息成功'
        )
        
    except Exception as e:
        logger.error(f"获取系统信息失败: {str(e)}")
        return error_response(message='获取系统信息失败')