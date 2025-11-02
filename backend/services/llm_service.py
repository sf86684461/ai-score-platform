#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI智能学习系统 - 业务服务 - llm_service.py

Description:
    LLM服务，提供大语言模型调用、内容生成等AI功能。

Author: Chang Xinglong
Date: 2025-08-30
Version: 1.0.0
License: Apache License 2.0
"""


import json
import requests
from typing import Dict, List, Any, Optional
from models.ai_model import AIModelConfig
from utils.logger import get_logger

logger = get_logger(__name__)

class LLMService:
    """
    大语言模型服务类
    """
    
    def __init__(self):
        self.default_model = None
        self._initialized = False
    
    def _ensure_initialized(self):
        """
        确保服务已初始化
        """
        if not self._initialized:
            self._load_default_model()
            self._initialized = True
    
    def _load_default_model(self):
        """
        加载默认模型配置
        """
        try:
            # 首先查找设置为默认的模型
            self.default_model = AIModelConfig.query.filter_by(
                is_active=True,
                is_default=True
            ).first()
            
            # 如果没有默认模型，查找任何可用的模型
            if not self.default_model:
                self.default_model = AIModelConfig.query.filter_by(
                    is_active=True
                ).first()
            
            if not self.default_model:
                logger.warning("未找到任何AI模型配置，创建备用模型")
                self.default_model = self._create_fallback_model()
            else:
                logger.info(f"加载AI模型: {self.default_model.model_name} ({self.default_model.model_type})")
                
        except Exception as e:
            logger.error(f"加载默认模型失败: {str(e)}")
            self.default_model = self._create_fallback_model()
    
    def get_available_models(self) -> List[AIModelConfig]:
        """
        获取所有可用的AI模型
        """
        try:
            from flask import current_app
            with current_app.app_context():
                return AIModelConfig.query.filter_by(is_active=True).all()
        except Exception as e:
            logger.error(f"获取可用模型失败: {str(e)}")
            return []
    
    def get_model_by_id(self, model_id: str) -> Optional[AIModelConfig]:
        """
        根据ID获取AI模型配置
        """
        try:
            from flask import current_app
            with current_app.app_context():
                return AIModelConfig.query.filter_by(id=model_id, is_active=True).first()
        except Exception as e:
            logger.error(f"获取模型配置失败: {str(e)}")
            return None
    
    def refresh_default_model(self):
        """
        刷新默认模型配置
        """
        self._initialized = False
        self._ensure_initialized()
    
    def _create_fallback_model(self):
        """
        创建备用模型配置
        """
        class FallbackModel:
            def __init__(self):
                self.model_name = "gpt-3.5-turbo"
                self.api_key = "fallback-key"
                self.api_url = "https://api.openai.com/v1/chat/completions"
                self.model_type = "openai"
                self.max_tokens = 1000
                self.temperature = 0.7
        
        return FallbackModel()
    
    def generate_text(self, prompt: str, model_name: Optional[str] = None, images: Optional[List[str]] = None, **kwargs) -> str:
        """
        生成文本
        
        Args:
            prompt: 输入提示
            model_name: 模型名称
            **kwargs: 其他参数
            
        Returns:
            str: 生成的文本
        """
        try:
            # 确保服务已初始化
            self._ensure_initialized()
            
            # 获取模型配置
            model = self._get_model(model_name)
            if not model:
                return "模型配置不可用"
            
            # 构建请求参数（支持多模态）
            if images and isinstance(images, list) and len(images) > 0:
                # OpenAI兼容多模态格式：content 为数组，包含 text 和 image_url
                content_items = [{"type": "text", "text": prompt}]
                for img in images[:5]:  # 最多5张，避免过大
                    if isinstance(img, str) and img:
                        content_items.append({
                            "type": "image_url",
                            "image_url": {"url": img}
                        })
                messages = [{"role": "user", "content": content_items}]
            else:
                messages = [{"role": "user", "content": prompt}]
            
            request_data = {
                "model": getattr(model, 'model_id', getattr(model, 'model_name', '')),  # 优先使用model_id
                "messages": messages,
                "temperature": kwargs.get("temperature", getattr(model, 'temperature', 0.7)),
                "max_tokens": kwargs.get("max_tokens", getattr(model, 'max_tokens', 1000)),
                "top_p": kwargs.get("top_p", getattr(model, 'top_p', 1.0))
            }
            
            # 发送请求
            response = self._make_request(model, request_data)
            
            if response and "choices" in response:
                content = response["choices"][0]["message"]["content"]
                return content
            
            return "生成失败"
            
        except Exception as e:
            logger.error(f"文本生成失败: {str(e)}")
            return f"生成错误: {str(e)}"
    
    def generate_questions(self, subject: str, difficulty: str, count: int = 5) -> List[Dict]:
        """
        生成题目（OpenAI 兼容接口：/v1/chat/completions）
        优先走 LLM；若失败，返回 [] 以让上层兜底。
        """
        try:
            self._ensure_initialized()
            model = self._get_model(None)
            if not model:
                logger.error("无可用模型配置")
                return []

            # 严格要求输出纯 JSON 数组
            system_prompt = (
                "你是出题专家。仅输出 JSON 数组，不要任何额外文字、标点或说明。"
                "每一题结构为: {"
                '"type":"choice","question":"题干","options":["A. ...","B. ...","C. ...","D. ..."],'
                '"answer":"A","explanation":"解析"'
                "}. options 必须是 4 个字符串，answer 必须是 A/B/C/D 之一。"
            )
            user_prompt = (
                f"科目:{subject}，难度:{difficulty}，数量:{count}。"
                "请生成选择题（choice）为主，确保可判分。仅输出 JSON 数组。"
            )

            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ]

            request_data = {
                "model": getattr(model, 'model_id', getattr(model, 'model_name', '')),
                "messages": messages,
                "temperature": getattr(model, 'temperature', 0.7),
                "max_tokens": getattr(model, 'max_tokens', 1200),
            }

            # 调用一次，失败再重试一次
            for attempt in range(2):
                resp = self._make_request(model, request_data)
                if not resp or "choices" not in resp or not resp["choices"]:
                    logger.warning(f"LLM 出题响应为空或无 choices，尝试次数: {attempt+1}")
                    continue
                content = resp["choices"][0]["message"].get("content", "").strip()
                if not content:
                    logger.warning(f"LLM 出题 content 为空，尝试次数: {attempt+1}")
                    continue

                # 解析 JSON：支持提取代码块或截取数组
                parsed = None
                try:
                    # 1) 直接解析
                    parsed = json.loads(content)
                except Exception:
                    # 2) 提取 ```json ... ``` 内部
                    import re
                    m = re.search(r"```(?:json)?\\s*(\\[.*?\\])\\s*```", content, re.S)
                    if m:
                        try:
                            parsed = json.loads(m.group(1))
                        except Exception:
                            parsed = None
                    if parsed is None:
                        # 3) 截取第一个 '[' 到最后一个 ']'
                        start = content.find('[')
                        end = content.rfind(']')
                        if start != -1 and end != -1 and end > start:
                            try:
                                parsed = json.loads(content[start:end+1])
                            except Exception:
                                parsed = None

                if isinstance(parsed, list) and parsed:
                    # 归一化为简单结构，交给上层再转换
                    return parsed

                # 本次解析失败，重试
                logger.warning(f"LLM 出题解析失败，尝试次数: {attempt+1}")

            # 两次失败，返回空数组让上层兜底
            return []

        except Exception as e:
            logger.error(f"题目生成失败: {str(e)}")
            return []
    
    def generate_explanation(self, question: str, answer: str, student_answer: str) -> str:
        """
        生成解题解析
        
        Args:
            question: 题目
            answer: 正确答案
            student_answer: 学生答案
            
        Returns:
            str: 解析内容
        """
        prompt = f"""
        题目：{question}
        正确答案：{answer}
        学生答案：{student_answer}
        
        请分析学生的答题情况，提供详细的解题思路和错误分析。
        
        要求：
        1. 指出学生答案的对错
        2. 分析错误原因（如果有错误）
        3. 提供正确的解题步骤
        4. 给出学习建议
        """
        
        return self.generate_text(prompt)
    
    @staticmethod
    def generate_content(prompt: str, max_tokens: int = 1000, temperature: float = 0.7, **kwargs) -> Dict[str, Any]:
        """
        静态方法：生成内容（兼容其他服务的静态调用）
        
        Args:
            prompt: 输入提示
            max_tokens: 最大token数
            temperature: 温度参数
            **kwargs: 其他参数
            
        Returns:
            Dict: 包含生成内容的字典
        """
        try:
            content = llm_service.generate_text(
                prompt=prompt, 
                max_tokens=max_tokens, 
                temperature=temperature, 
                **kwargs
            )
            return {
                'content': content,
                'success': True
            }
        except Exception as e:
            logger.error(f"内容生成失败: {str(e)}")
            return {
                'content': f"生成失败: {str(e)}",
                'success': False
            }
    
    def generate_study_plan(self, weak_points: List[str], study_time: int) -> str:
        """
        生成学习计划
        
        Args:
            weak_points: 薄弱知识点
            study_time: 学习时间（分钟）
            
        Returns:
            str: 学习计划
        """
        weak_points_str = "、".join(weak_points)
        
        prompt = f"""
        学生的薄弱知识点：{weak_points_str}
        可用学习时间：{study_time}分钟
        
        请制定一个详细的学习计划，包括：
        1. 学习顺序和时间分配
        2. 每个知识点的学习方法
        3. 练习建议
        4. 复习安排
        """
        
        return self.generate_text(prompt)
    
    def _get_model(self, model_name: Optional[str] = None) -> Any:
        """
        获取模型配置
        
        Args:
            model_name: 模型名称
            
        Returns:
            AIModelConfig: 模型配置
        """
        self._ensure_initialized()
        
        if model_name:
            # 不限制tenant_id，查找所有激活的模型
            return AIModelConfig.query.filter_by(
                model_name=model_name,
                is_active=True
            ).first()
        
        return self.default_model
    
    def evaluate_answer(self, question_text: str, correct_answer: str, 
                       student_answer: str, question_type: str) -> Dict[str, Any]:
        """
        评估学生答案
        
        Args:
            question_text: 题目内容
            correct_answer: 正确答案
            student_answer: 学生答案
            question_type: 题目类型
            
        Returns:
            Dict: 评估结果
        """
        try:
            # 简单的评分逻辑，可以后续扩展为AI评分
            if question_type in ['short_answer', 'essay']:
                # 主观题评分
                correct_words = set(correct_answer.lower().split())
                student_words = set(student_answer.lower().split())
                
                if not correct_words:
                    return {'score_percentage': 0.0, 'feedback': '标准答案为空'}
                
                # 计算关键词匹配度
                intersection = correct_words.intersection(student_words)
                similarity = len(intersection) / len(correct_words)
                
                # 根据相似度给分
                if similarity >= 0.8:
                    score_percentage = 1.0
                    feedback = '答案很好，涵盖了主要要点'
                elif similarity >= 0.6:
                    score_percentage = 0.8
                    feedback = '答案较好，但可以更完善'
                elif similarity >= 0.4:
                    score_percentage = 0.6
                    feedback = '答案基本正确，但缺少一些要点'
                elif similarity >= 0.2:
                    score_percentage = 0.3
                    feedback = '答案部分正确，需要补充更多内容'
                else:
                    score_percentage = 0.1
                    feedback = '答案需要重新组织，请参考标准答案'
                
                return {
                    'score_percentage': score_percentage,
                    'feedback': feedback,
                    'similarity': similarity
                }
            else:
                # 客观题直接比较
                is_correct = student_answer.strip().upper() == correct_answer.strip().upper()
                return {
                    'score_percentage': 1.0 if is_correct else 0.0,
                    'feedback': '正确' if is_correct else '错误',
                    'similarity': 1.0 if is_correct else 0.0
                }
                
        except Exception as e:
            logger.error(f"评估答案失败: {str(e)}")
            return {
                'score_percentage': 0.5,
                'feedback': '评分系统暂时不可用，给予中等分数',
                'similarity': 0.5
            }
    
    def _make_request(self, model: AIModelConfig, data: Dict) -> Optional[Dict]:
        """
        发送API请求
        
        Args:
            model: 模型配置
            data: 请求数据
            
        Returns:
            Dict: 响应数据
        """
        try:
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {getattr(model, 'api_key', '')}"
            }
            
            # 构建完整的API URL
            base_url = getattr(model, 'api_base_url', '')
            if not base_url:
                base_url = getattr(model, 'api_url', getattr(model, 'api_endpoint', ''))
            
            # 对于Azure OpenAI，需要添加特定的路径和参数
            if 'azure.com' in base_url or model.model_type == 'azure_openai':
                # Azure OpenAI的URL格式
                if not base_url.endswith('/'):
                    base_url += '/'
                api_url = f"{base_url}openai/deployments/{model.model_id}/chat/completions?api-version=2024-02-15-preview"
                headers["api-key"] = model.api_key
                if "Authorization" in headers:
                    del headers["Authorization"]  # Azure使用api-key而不是Authorization
            else:
                api_url = base_url if base_url.endswith('/chat/completions') else f"{base_url}/chat/completions"
            
            response = requests.post(
                api_url,
                headers=headers,
                json=data,
                timeout=60
            )
            
            if response.status_code == 200:
                return response.json()
            else:
                logger.error(f"API请求失败: {response.status_code} - {response.text}")
                return None
                
        except Exception as e:
            logger.error(f"API请求异常: {str(e)}")
            return None
    
    def _generate_default_questions(self, subject: str, difficulty: str, count: int) -> List[Dict]:
        """
        生成默认题目（当AI生成失败时使用）
        
        Args:
            subject: 学科
            difficulty: 难度
            count: 题目数量
            
        Returns:
            List[Dict]: 默认题目列表
        """
        questions = []
        
        for i in range(count):
            question = {
                "type": "choice",
                "question": f"{subject}示例题目{i+1}（{difficulty}难度）",
                "options": ["A. 选项1", "B. 选项2", "C. 选项3", "D. 选项4"],
                "answer": "A",
                "explanation": "这是一道示例题目的解析"
            }
            questions.append(question)
        
        return questions

# 创建全局实例
llm_service = LLMService()