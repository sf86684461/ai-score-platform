#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI智能学习系统 - API接口 - exam_papers.py

Description:
    真题试卷管理API接口，提供试卷上传、解析、管理等功能。

Author: Chang Xinglong
Date: 2025-08-31
Version: 1.0.0
License: Apache License 2.0
"""

import os
import uuid
from datetime import datetime
from flask import Blueprint, request, jsonify, g, current_app, send_file
from flask_jwt_extended import jwt_required, get_jwt_identity, get_jwt
from werkzeug.utils import secure_filename
from models import ExamPaper, Question, Subject, KnowledgePoint, KnowledgeGraph
from utils.database import db
from utils.response import success_response, error_response
from utils.decorators import admin_required, tenant_required
from sqlalchemy import desc, func, and_
from services.ai_parser import AIParser
from services.paper_downloader import PaperDownloader
from services.task_manager import task_manager
from services.knowledge_graph_service import KnowledgeGraphService
from services.vector_database_service import VectorDatabaseService
import threading

exam_papers_bp = Blueprint('exam_papers', __name__)

# 允许的文件类型
ALLOWED_EXTENSIONS = {'pdf', 'png', 'jpg', 'jpeg', 'gif', 'doc', 'docx'}

def allowed_file(filename):
    """检查文件类型是否允许"""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@exam_papers_bp.route('/exam-papers', methods=['GET'])
@jwt_required()
def get_exam_papers():
    """获取试卷列表"""
    try:
        # 从JWT或上下文获取租户
        claims = get_jwt()
        current_user_identity = get_jwt_identity()
        tenant_id = (
            (current_user_identity.get('tenant_id') if isinstance(current_user_identity, dict) else None)
            or claims.get('tenant_id')
            or getattr(getattr(g, 'current_user', None), 'tenant_id', None)
            or getattr(getattr(g, 'current_tenant', None), 'id', None)
            or g.get('tenant_id')
        )
        subject_id = request.args.get('subject_id')
        year = request.args.get('year', type=int)
        exam_type = request.args.get('exam_type')
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 20, type=int)
        
        if not tenant_id:
            return success_response({ 'papers': [], 'total': 0, 'pages': 0, 'current_page': page, 'per_page': per_page }, message='No tenant context')
        current_app.logger.info(f"[exam_papers:list] tenant_id={tenant_id}, subject_id={subject_id}, year={year}, exam_type={exam_type}, page={page}, per_page={per_page}")
        query = ExamPaper.query.filter_by(tenant_id=tenant_id, is_active=True)
        
        # 筛选条件
        if subject_id:
            query = query.filter_by(subject_id=subject_id)
        if year:
            query = query.filter_by(year=year)
        if exam_type:
            query = query.filter_by(exam_type=exam_type)
        
        # 分页
        pagination = query.order_by(desc(ExamPaper.year), desc(ExamPaper.created_at)).paginate(
            page=page, per_page=per_page, error_out=False
        )
        current_app.logger.info(f"[exam_papers:list] result total={pagination.total}, pages={pagination.pages}")
        
        result = {
            'papers': [paper.to_dict() for paper in pagination.items],
            'total': pagination.total,
            'pages': pagination.pages,
            'current_page': page,
            'per_page': per_page
        }
        
        return success_response(result)
        
    except Exception as e:
        return error_response(f'Failed to get exam papers: {str(e)}', 500)

@exam_papers_bp.route('/exam-papers/upload', methods=['POST'])
@jwt_required()
def upload_exam_paper():
    """上传试卷文件"""
    try:
        # 从JWT/JWT声明/g上下文解析租户，多重回退，避免identity为字符串时报错
        claims = get_jwt()
        current_user_identity = get_jwt_identity()
        tenant_id = (
            (current_user_identity.get('tenant_id') if isinstance(current_user_identity, dict) else None)
            or claims.get('tenant_id')
            or getattr(getattr(g, 'current_user', None), 'tenant_id', None)
            or getattr(getattr(g, 'current_tenant', None), 'id', None)
            or g.get('tenant_id')
        )
        if not tenant_id:
            return error_response('No tenant context', 400)
        
        # 检查文件
        if 'file' not in request.files:
            return error_response('No file provided', 400)
        
        file = request.files['file']
        if file.filename == '':
            return error_response('No file selected', 400)
        
        if not allowed_file(file.filename):
            return error_response('File type not allowed', 400)
        
        # 获取表单数据
        title = request.form.get('title', '').strip()
        subject_id = request.form.get('subject_id', '').strip()
        year = request.form.get('year', type=int)
        exam_type = request.form.get('exam_type', '').strip()
        region = request.form.get('region', '').strip()
        description = request.form.get('description', '').strip()
        tags = request.form.get('tags', '').strip()  # 新增标签字段
        auto_generate_kg = request.form.get('auto_generate_kg', 'false').lower() == 'true'  # 自动生成知识图谱选项
        
        if not all([title, subject_id]):
            return error_response('Title and subject_id are required', 400)
        
        # 验证学科是否存在
        subject = Subject.query.filter_by(id=subject_id, tenant_id=tenant_id).first()
        if not subject:
            return error_response('Subject not found', 404)
        
        # 保存文件
        if not file.filename:
            return error_response('Invalid filename', 400)
        
        filename = secure_filename(file.filename)
        file_ext = filename.rsplit('.', 1)[1].lower()
        new_filename = f"{uuid.uuid4().hex}.{file_ext}"
        
        # 创建上传目录
        upload_dir = os.path.join(current_app.config.get('UPLOAD_FOLDER', 'uploads'), 'exam_papers')
        os.makedirs(upload_dir, exist_ok=True)
        
        file_path = os.path.join(upload_dir, new_filename)
        file.save(file_path)
        
        # 处理标签
        tags_list = []
        if tags:
            tags_list = [tag.strip() for tag in tags.split(',') if tag.strip()]
        
        # 创建试卷记录
        exam_paper = ExamPaper(
            tenant_id=tenant_id,
            subject_id=subject_id,
            title=title,
            description=description,
            year=year,
            exam_type=exam_type,
            region=region,
            tags=tags_list,
            file_path=file_path,
            file_type=file_ext,
            file_size=os.path.getsize(file_path)
        )
        
        db.session.add(exam_paper)
        db.session.commit()
        
        # 启动AI解析任务（后台异步执行），先将状态置为 processing 并立即返回
        exam_paper.parse_status = 'processing'
        db.session.commit()

        # 捕获真实 app 对象以便在线程中使用应用上下文
        app_obj = current_app._get_current_object()

        def _run_parse_task(app, paper_id: str, auto_kg: bool):
            with app.app_context():
                try:
                    ai_parser = AIParser()
                    ai_parser.parse_exam_paper(paper_id)

                    paper = ExamPaper.query.get(paper_id)
                    if not paper:
                        return
                    # 根据解析结果更新状态
                    if (paper.question_count or 0) > 0:
                        paper.parse_status = 'completed'
                    else:
                        paper.parse_status = 'failed'
                        prev_result = paper.parse_result or {}
                        prev_result.update({'error': '未识别到题目，请确认文件为可文本识别的PDF/Word或安装OCR依赖'})
                        paper.parse_result = prev_result
                    db.session.commit()

                    # 自动生成知识图谱（仅在成功时）
                    if auto_kg and paper.parse_status == 'completed':
                        try:
                            from services.knowledge_graph_service import knowledge_graph_service
                            from services.vector_database_service import vector_db_service
                            knowledge_graph_service.generate_knowledge_graph(subject_id=paper.subject_id)
                            if paper.parse_result and 'content' in paper.parse_result:
                                content = paper.parse_result['content']
                                content_chunks = vector_db_service._split_text_into_chunks(content, chunk_size=500, overlap=50)
                                metadata = {
                                    'exam_paper_id': str(paper.id),
                                    'title': paper.title,
                                    'year': paper.year,
                                    'exam_type': paper.exam_type,
                                    'region': paper.region,
                                    'tags': paper.tags or [],
                                    'created_at': datetime.utcnow().isoformat()
                                }
                                vector_db_service.add_document_vectors(
                                    document_id=str(paper.id),
                                    document_type='exam_paper',
                                    content_chunks=content_chunks,
                                    metadata=metadata
                                )
                        except Exception as kg_error:
                            app.logger.error(f'Failed to generate knowledge graph for paper {paper_id}: {str(kg_error)}')
                except Exception as parse_error:
                    paper = ExamPaper.query.get(paper_id)
                    if paper:
                        paper.parse_status = 'failed'
                        paper.parse_result = {'error': str(parse_error)}
                        db.session.commit()
                    app.logger.error(f'Failed to parse exam paper {paper_id}: {str(parse_error)}')

        threading.Thread(target=_run_parse_task, args=(app_obj, exam_paper.id, auto_generate_kg), daemon=True).start()

        # 启动超时守护：若超过3分钟仍为processing，则标记为failed并给出提示
        def _timeout_guard(app, paper_id: str, seconds: int = 180):
            try:
                with app.app_context():
                    import time
                    time.sleep(seconds)
                    paper = ExamPaper.query.get(paper_id)
                    if paper and paper.parse_status == 'processing':
                        paper.parse_status = 'failed'
                        prev_result = paper.parse_result or {}
                        prev_result.update({'error': '解析超时，请重试或检查网络/模型配置'})
                        paper.parse_result = prev_result
                        db.session.commit()
                        app.logger.error(f'Parse timeout for exam paper {paper_id}')
            except Exception as e:
                app.logger.error(f'Timeout guard error for paper {paper_id}: {str(e)}')
        threading.Thread(target=_timeout_guard, args=(app_obj, exam_paper.id, 180), daemon=True).start()

        return success_response(exam_paper.to_dict())
        
    except Exception as e:
        return error_response(f'Failed to upload exam paper: {str(e)}', 500)

@exam_papers_bp.route('/exam-papers/<paper_id>/parse-status', methods=['GET'])
@jwt_required()
def get_parse_status(paper_id):
    """获取试卷解析状态"""
    try:
        # 从JWT/JWT声明/g上下文解析租户，多重回退，避免identity为字符串时报错
        claims = get_jwt()
        current_user_identity = get_jwt_identity()
        tenant_id = (
            (current_user_identity.get('tenant_id') if isinstance(current_user_identity, dict) else None)
            or claims.get('tenant_id')
            or getattr(getattr(g, 'current_user', None), 'tenant_id', None)
            or getattr(getattr(g, 'current_tenant', None), 'id', None)
            or g.get('tenant_id')
        )
        if not tenant_id:
            return error_response('No tenant context', 400)
        
        exam_paper = ExamPaper.query.filter_by(
            id=paper_id, 
            tenant_id=tenant_id
        ).first()
        
        if not exam_paper:
            return error_response('Exam paper not found', 404)
        
        return success_response({
            'parse_status': exam_paper.parse_status,
            'parse_result': exam_paper.parse_result,
            'question_count': exam_paper.question_count
        })
        
    except Exception as e:
        return error_response(f'Failed to get parse status: {str(e)}', 500)

@exam_papers_bp.route('/exam-papers/<paper_id>', methods=['GET'])
@jwt_required()
def get_exam_paper(paper_id):
    """获取试卷详情"""
    try:
        claims = get_jwt()
        current_user_identity = get_jwt_identity()
        tenant_id = (
            (current_user_identity.get('tenant_id') if isinstance(current_user_identity, dict) else None)
            or claims.get('tenant_id')
            or getattr(getattr(g, 'current_user', None), 'tenant_id', None)
            or getattr(getattr(g, 'current_tenant', None), 'id', None)
            or g.get('tenant_id')
        )
        include_questions = request.args.get('include_questions', 'false').lower() == 'true'
        
        paper = ExamPaper.query.filter_by(
            id=paper_id, tenant_id=tenant_id, is_active=True
        ).first()
        
        if not paper:
            return error_response('Exam paper not found', 404)
        
        return success_response(paper.to_dict(include_questions=include_questions))
        
    except Exception as e:
        return error_response(f'Failed to get exam paper: {str(e)}', 500)

@exam_papers_bp.route('/exam-papers/<paper_id>', methods=['PUT'])
@jwt_required()
def update_exam_paper(paper_id):
    """更新试卷信息"""
    try:
        claims = get_jwt()
        current_user_identity = get_jwt_identity()
        tenant_id = (
            (current_user_identity.get('tenant_id') if isinstance(current_user_identity, dict) else None)
            or claims.get('tenant_id')
            or getattr(getattr(g, 'current_user', None), 'tenant_id', None)
            or getattr(getattr(g, 'current_tenant', None), 'id', None)
            or g.get('tenant_id')
        )
        data = request.get_json()
        
        paper = ExamPaper.query.filter_by(
            id=paper_id, tenant_id=tenant_id, is_active=True
        ).first()
        
        if not paper:
            return error_response('Exam paper not found', 404)
        
        # 更新字段
        if 'title' in data:
            paper.title = data['title'].strip()
        if 'description' in data:
            paper.description = data['description'].strip()
        if 'year' in data:
            paper.year = data['year']
        if 'exam_type' in data:
            paper.exam_type = data['exam_type'].strip()
        if 'region' in data:
            paper.region = data['region'].strip()
        if 'total_score' in data:
            paper.total_score = data['total_score']
        if 'duration' in data:
            paper.duration = data['duration']
        if 'difficulty_level' in data:
            paper.difficulty_level = data['difficulty_level']
        
        paper.updated_at = datetime.utcnow()
        db.session.commit()
        
        return success_response(paper.to_dict())
        
    except Exception as e:
        return error_response(f'Failed to update exam paper: {str(e)}', 500)

@exam_papers_bp.route('/exam-papers/<paper_id>', methods=['DELETE'])
@jwt_required()
def delete_exam_paper(paper_id):
    """删除试卷（硬删除）：同时删除该试卷下的题目记录，尽量删除物理文件"""
    try:
        claims = get_jwt()
        current_user_identity = get_jwt_identity()
        tenant_id = (
            (current_user_identity.get('tenant_id') if isinstance(current_user_identity, dict) else None)
            or claims.get('tenant_id')
            or getattr(getattr(g, 'current_user', None), 'tenant_id', None)
            or getattr(getattr(g, 'current_tenant', None), 'id', None)
            or g.get('tenant_id')
        )
        if not tenant_id:
            return error_response('No tenant context', 400)
        
        paper = ExamPaper.query.filter_by(
            id=paper_id, tenant_id=tenant_id
        ).first()
        
        if not paper:
            return error_response('Exam paper not found', 404)

        # 记录文件路径，稍后尝试删除
        file_path = paper.file_path

        # 事务性删除：题目 -> 试卷
        try:
            # 删除题目记录（硬删除）
            deleted_q = db.session.query(Question).filter(
                Question.exam_paper_id == paper_id
            ).delete(synchronize_session=False)

            # 删除试卷记录
            db.session.delete(paper)
            db.session.commit()
        except Exception as tx_err:
            db.session.rollback()
            return error_response(f'Failed to delete exam paper (tx): {str(tx_err)}', 500)

        # 尝试删除物理文件（若存在）
        try:
            if file_path and os.path.isfile(file_path):
                os.remove(file_path)
        except Exception:
            # 忽略文件删除失败，不影响数据库结果
            pass

        return success_response({'message': 'Exam paper deleted permanently', 'deleted_questions': int(locals().get('deleted_q', 0))})
        
    except Exception as e:
        return error_response(f'Failed to delete exam paper: {str(e)}', 500)

@exam_papers_bp.route('/download-tasks/<task_id>', methods=['GET'])
@jwt_required()
def get_download_task_status(task_id):
    """查询下载任务状态"""
    try:
        info = task_manager.get(task_id)
        return success_response(info)
    except Exception as e:
        return error_response(f'Failed to get task status: {str(e)}', 500)

@exam_papers_bp.route('/exam-papers/<paper_id>/questions', methods=['GET'])
@jwt_required()
def get_paper_questions(paper_id):
    """获取试卷题目列表"""
    try:
        claims = get_jwt()
        current_user_identity = get_jwt_identity()
        tenant_id = (
            (current_user_identity.get('tenant_id') if isinstance(current_user_identity, dict) else None)
            or claims.get('tenant_id')
            or getattr(getattr(g, 'current_user', None), 'tenant_id', None)
            or getattr(getattr(g, 'current_tenant', None), 'id', None)
            or g.get('tenant_id')
        )
        
        paper = ExamPaper.query.filter_by(
            id=paper_id, tenant_id=tenant_id, is_active=True
        ).first()
        
        if not paper:
            return error_response('Exam paper not found', 404)
        
        questions = Question.query.filter_by(
            exam_paper_id=paper_id, is_active=True
        ).order_by(Question.question_number).all()
        
        return success_response([q.to_dict() for q in questions])
        
    except Exception as e:
        return error_response(f'Failed to get paper questions: {str(e)}', 500)

@exam_papers_bp.route('/exam-papers/<paper_id>/questions/<question_id>/knowledge-points', methods=['POST'])
@jwt_required()
def link_question_knowledge_points(paper_id, question_id):
    """关联题目与知识点"""
    try:
        claims = get_jwt()
        current_user_identity = get_jwt_identity()
        tenant_id = (
            (current_user_identity.get('tenant_id') if isinstance(current_user_identity, dict) else None)
            or claims.get('tenant_id')
            or getattr(getattr(g, 'current_user', None), 'tenant_id', None)
            or getattr(getattr(g, 'current_tenant', None), 'id', None)
            or g.get('tenant_id')
        )
        data = request.get_json()
        knowledge_point_ids = data.get('knowledge_point_ids', [])
        
        # 验证试卷和题目
        paper = ExamPaper.query.filter_by(
            id=paper_id, tenant_id=tenant_id, is_active=True
        ).first()
        
        if not paper:
            return error_response('Exam paper not found', 404)
        
        question = Question.query.filter_by(
            id=question_id, exam_paper_id=paper_id, is_active=True
        ).first()
        
        if not question:
            return error_response('Question not found', 404)
        
        # 验证知识点
        valid_points = KnowledgePoint.query.filter(
            KnowledgePoint.id.in_(knowledge_point_ids),
            KnowledgePoint.is_active == True
        ).all()
        
        if len(valid_points) != len(knowledge_point_ids):
            return error_response('Some knowledge points not found', 400)
        
        # 更新关联
        question.knowledge_points = knowledge_point_ids
        question.updated_at = datetime.utcnow()
        db.session.commit()
        
        return success_response(question.to_dict())
        
    except Exception as e:
        return error_response(f'Failed to link question knowledge points: {str(e)}', 500)

@exam_papers_bp.route('/subjects/<subject_id>/download-papers', methods=['POST'])
@jwt_required()
@tenant_required
def download_subject_papers(subject_id):
    """下载学科真题"""

    try:
        # 从JWT claims 或 g 中获取 tenant_id
        claims = get_jwt()
        tenant_id = claims.get('tenant_id') or getattr(getattr(g, 'current_user', None), 'tenant_id', None) or getattr(getattr(g, 'current_tenant', None), 'id', None) or g.get('tenant_id')
        if not tenant_id:
            return error_response('No tenant context', 400)
        data = request.get_json()
        years = data.get('years', 10)  # 默认下载近10年
        
        # 验证学科
        subject = Subject.query.filter_by(id=subject_id, tenant_id=tenant_id).first()
        if not subject:
            return error_response('Subject not found', 404)
        
        # 异步任务（可选）
        use_async = bool((data or {}).get('async', False))
        if use_async:
            def _task_func(subject_id: str, years: int, tenant_id: str):
                downloader = PaperDownloader()
                return downloader.download_subject_papers(subject_id, years, tenant_id)
            task_id = task_manager.submit(_task_func, kwargs={"subject_id": subject_id, "years": years, "tenant_id": tenant_id})
            return success_response({"task_id": task_id, "status": "queued"}, message=f"Task submitted for {subject.name}")
        
        # 创建下载器实例并开始下载
        downloader = PaperDownloader()
        result = downloader.download_subject_papers(subject_id, years, tenant_id)
        
        if result['success']:
            return success_response({
                'subject_name': result['subject_name'],
                'years': years,
                'total_found': result['total_found'],
                'saved_count': result['saved_count'],
                'status': 'completed'
            }, message=f'Successfully downloaded papers for {subject.name}')
        else:
            # 失败也返回 200，并把失败信息放到顶层 message，避免前端出现 [object Object]
            return success_response({
                'subject_name': subject.name,
                'years': years,
                'total_found': result.get('total_found', 0),
                'saved_count': result.get('saved_count', 0),
                'status': 'failed'
            }, message=f'Download failed: {result.get("error", "Unknown error")}')
        
    except Exception as e:
        # 兜底：也返回 200，失败信息放到顶层 message（years 可能尚未定义，做安全兜底）
        safe_years = locals().get('years', 10)
        return success_response({
            'subject_id': subject_id,
            'years': safe_years,
            'status': 'failed'
        }, message=f'Failed to start download: {str(e)}')

@exam_papers_bp.route('/exam-papers/<paper_id>/reparse', methods=['POST'])
@jwt_required()
def reparse_exam_paper(paper_id):
    """重新解析试卷：
    - 默认 force=true：先删除该试卷所有题目、重置状态为 pending，再立即调用解析
    - 返回最新题目数量与解析状态
    """
    try:
        # 租户解析（与本文件其它路由保持一致）
        claims = get_jwt()
        current_user_identity = get_jwt_identity()
        tenant_id = (
            (current_user_identity.get('tenant_id') if isinstance(current_user_identity, dict) else None)
            or claims.get('tenant_id')
            or getattr(getattr(g, 'current_user', None), 'tenant_id', None)
            or getattr(getattr(g, 'current_tenant', None), 'id', None)
            or g.get('tenant_id')
        )
        if not tenant_id:
            return error_response('No tenant context', 400)

        force = True
        # 允许 query 或 body 指定 force
        q_force = request.args.get('force')
        if q_force is not None:
            force = str(q_force).lower() == 'true'
        elif isinstance(request.json, dict) and 'force' in request.json:
            force = bool(request.json.get('force'))

        paper = ExamPaper.query.filter_by(id=paper_id, tenant_id=tenant_id).first()
        if not paper:
            return error_response('Exam paper not found', 404)

        deleted_q = 0
        if force:
            try:
                deleted_q = db.session.query(Question).filter(
                    Question.exam_paper_id == paper_id
                ).delete(synchronize_session=False)
                paper.parse_status = 'pending'
                paper.question_count = 0
                paper.parse_result = None
                db.session.commit()
            except Exception as tx_err:
                db.session.rollback()
                return error_response(f'Failed to reset paper before reparse: {str(tx_err)}', 500)

        # 立即同步重新解析（便于前端拿到最新数量）
        try:
            ai_parser = AIParser()
            res = ai_parser.parse_exam_paper(paper_id)
        except Exception as parse_err:
            return error_response(f'Failed to run reparse: {str(parse_err)}', 500)

        # 读取最新状态
        fresh = ExamPaper.query.get(paper_id)
        return success_response({
            'paper_id': paper_id,
            'force': bool(force),
            'deleted_questions': int(deleted_q),
            'parse_status': getattr(fresh, 'parse_status', None),
            'question_count': getattr(fresh, 'question_count', 0),
            'provider': (res.get('provider') if isinstance(res, dict) else None)
        })
    except Exception as e:
        return error_response(f'Failed to reparse exam paper: {str(e)}', 500)

@exam_papers_bp.route('/exam-papers/<paper_id>/download', methods=['GET'])
@jwt_required()
def download_exam_paper(paper_id):
    """下载试卷文件并自增下载次数"""
    try:
        claims = get_jwt()
        current_user_identity = get_jwt_identity()
        tenant_id = (
            (current_user_identity.get('tenant_id') if isinstance(current_user_identity, dict) else None)
            or claims.get('tenant_id')
            or getattr(getattr(g, 'current_user', None), 'tenant_id', None)
            or getattr(getattr(g, 'current_tenant', None), 'id', None)
            or g.get('tenant_id')
        )
        if not tenant_id:
            return error_response('No tenant context', 400)

        paper = ExamPaper.query.filter_by(
            id=paper_id, tenant_id=tenant_id, is_active=True
        ).first()
        if not paper:
            return error_response('Exam paper not found', 404)

        if not paper.file_path or not os.path.isfile(paper.file_path):
            return error_response('File not found', 404)

        # 自增下载次数（放在返回前，保证累计）
        try:
            paper.download_count = int(paper.download_count or 0) + 1
            paper.updated_at = datetime.utcnow()
            db.session.commit()
        except Exception:
            db.session.rollback()

        # 生成下载名：标题+原扩展名
        ext = ''
        try:
            ext = f".{(paper.file_type or '').strip().lower()}" if paper.file_type else os.path.splitext(paper.file_path)[1]
        except Exception:
            ext = os.path.splitext(paper.file_path)[1]
        download_name = f"{paper.title}{ext}" if paper.title else f"exam-paper{ext}"

        return send_file(
            paper.file_path,
            as_attachment=True,
            download_name=download_name
        )
    except Exception as e:
        return error_response(f'Failed to download paper: {str(e)}', 500)
@exam_papers_bp.route('/exam-papers/<paper_id>/questions-grouped', methods=['GET'])
@jwt_required()
def get_paper_questions_grouped(paper_id):
    """获取试卷题目列表（按题型分组）"""
    try:
        claims = get_jwt()
        current_user_identity = get_jwt_identity()
        tenant_id = (
            (current_user_identity.get('tenant_id') if isinstance(current_user_identity, dict) else None)
            or claims.get('tenant_id')
            or getattr(getattr(g, 'current_user', None), 'tenant_id', None)
            or getattr(getattr(g, 'current_tenant', None), 'id', None)
            or g.get('tenant_id')
        )
        
        paper = ExamPaper.query.filter_by(
            id=paper_id, tenant_id=tenant_id, is_active=True
        ).first()
        
        if not paper:
            return error_response('Exam paper not found', 404)
        
        include_answer = request.args.get('include_answer', 'true').lower() == 'true'
        
        questions = Question.query.filter_by(
            exam_paper_id=paper_id, is_active=True
        ).order_by(Question.question_number, Question.created_at).all()
        
        # 按题型分组
        from collections import defaultdict
        from models import QuestionType
        grouped = defaultdict(list)
        
        for q in questions:
            # 获取题型信息
            qtype = QuestionType.query.get(q.question_type_id)
            type_name = qtype.name if qtype else '未分类'
            
            q_dict = q.to_dict(include_answer=include_answer)
            # 添加题型名称到每个题目
            q_dict['type_name'] = type_name
            grouped[type_name].append(q_dict)
        
        # 转换为列表格式，保持题型顺序
        type_order = ['选择题', '单选题', '多选题', '判断题', '填空题', '解答题', '计算题']
        result = []
        for type_name in type_order:
            if type_name in grouped:
                result.append({
                    'type': type_name,
                    'questions': grouped[type_name],
                    'count': len(grouped[type_name])
                })
        
        # 添加其他未预设的题型
        for type_name, questions_list in grouped.items():
            if type_name not in type_order:
                result.append({
                    'type': type_name,
                    'questions': questions_list,
                    'count': len(questions_list)
                })
        
        return success_response({
            'groups': result,
            'total': len(questions)
        })
        
    except Exception as e:
        return error_response(f'Failed to get paper questions: {str(e)}', 500)
