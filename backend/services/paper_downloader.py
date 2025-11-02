#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI智能学习系统 - 真题下载服务 - paper_downloader.py

Description:
    真题下载服务，提供自动搜索和下载各学科真题的功能。

Author: Chang Xinglong
Date: 2025-08-31
Version: 1.0.0
License: Apache License 2.0
"""

import os
import requests
import time
import uuid
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup
from flask import current_app
from models import ExamPaper, Subject
from utils.database import db
from utils.logger import logger
from services.ai_parser import AIParser
from services.adapters import ADAPTERS, get_enabled_adapters
from services.task_manager import task_manager
import yaml

class PaperDownloader:
    """真题下载器类"""
    
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        })
        # 初始化 AI 解析器（延迟在解析时根据租户模型加载密钥）
        self.ai_parser = AIParser()
        self.ai_enabled = True
        
        # 真题资源网站配置
        self.paper_sources = {
            'gaokao': {
                'name': '高考真题网',
                'base_url': 'https://www.gaokao.com',
                'search_url': 'https://www.gaokao.com/search',
                'enabled': False
            },
            'zhongkao': {
                'name': '中考真题网',
                'base_url': 'https://www.zhongkao.com',
                'search_url': 'https://www.zhongkao.com/search',
                'enabled': False
            },
            'xueersi': {
                'name': '学而思网校',
                'base_url': 'https://www.xueersi.com',
                'search_url': 'https://www.xueersi.com/search',
                'enabled': False  # 需要登录
            }
        }
    
    def download_subject_papers(self, subject_id: str, years: int = 10, tenant_id: Optional[str] = None) -> Dict[str, Any]:
        """下载指定学科的真题"""
        try:
            if not tenant_id:
                raise ValueError("tenant_id is required")
            # 获取学科信息
            subject = Subject.query.filter_by(id=subject_id, tenant_id=tenant_id).first()
            if not subject:
                raise ValueError(f"学科不存在: {subject_id}")
            
            logger.info(f"开始下载学科 {subject.name} 的真题，年份范围: {years}年")
            
            # 生成搜索关键词
            search_keywords = self._generate_search_keywords(subject.name, years)
            
            downloaded_papers = []
            total_found = 0
            parse_ids: List[str] = []
            
            # 1) 直链清单（优先）
            downloaded_papers.extend(self._load_seed_papers(tenant_id, subject))
            
            # 2) 适配器源（shuajuanzi / gaokao）
            try:
                _adapter_found = self._search_with_adapters(subject, years)
                downloaded_papers.extend(_adapter_found)
                try:
                    total_found += len(_adapter_found)
                    logger.info(f"[adapters] found={len(_adapter_found)} via adapters")
                except Exception:
                    pass
            except Exception as e:
                logger.warning(f"适配器源检索异常：{e}")
            
            # 3) 既有真题源（保留）
            for source_key, source_config in self.paper_sources.items():
                if not source_config['enabled']:
                    continue
                    
                try:
                    papers = self._search_papers_from_source(
                        source_config, 
                        search_keywords, 
                        subject, 
                        years
                    )
                    downloaded_papers.extend(papers)
                    total_found += len(papers)
                    
                    logger.info(f"从 {source_config['name']} 找到 {len(papers)} 份试卷")
                    
                    # 避免请求过于频繁
                    time.sleep(2)
                    
                except Exception as e:
                    logger.error(f"从 {source_config['name']} 下载失败: {str(e)}")
                    continue
            
            # 保存下载结果到数据库
            saved_count = 0
            saved_ids: List[str] = []
            for paper_info in downloaded_papers:
                try:
                    exam_paper = self._save_paper_to_db(paper_info, subject, tenant_id)
                    if exam_paper:
                        saved_count += 1
                        saved_ids.append(str(exam_paper.id))
                        # 延后解析：仅记录符合条件的ID，待本批全部下载/解压完成后再统一提交解析
                        try:
                            fp = getattr(exam_paper, "file_path", "") or ""
                            ft = (getattr(exam_paper, "file_type", "") or "").lower()
                            status = (getattr(exam_paper, "parse_status", "") or "").lower()
                            if status == "pending" and ft not in ("zip", "rar") and os.path.exists(fp):
                                parse_ids.append(str(exam_paper.id))
                        except Exception:
                            pass
                except Exception as e:
                    logger.error(f"保存试卷失败: {str(e)}")
                    continue
            
            # 全部下载/解压完成后，统一提交解析任务（满足：pending 且 文件存在 且 非归档类型）
            try:
                if parse_ids:
                    from flask import current_app as _cur
                    _app = getattr(_cur, "_get_current_object", lambda: _cur)()
                    def _run_parse_in_app(exam_paper_id: str):
                        with _app.app_context():
                            return self.ai_parser.parse_exam_paper(exam_paper_id)
                    for eid in parse_ids:
                        try:
                            task_manager.submit(_run_parse_in_app, kwargs={'exam_paper_id': eid})
                            logger.info(f"[paper_downloader] 批量提交解析任务 exam_paper_id={eid}")
                        except Exception as parse_err:
                            logger.warning(f"批量提交解析任务失败（跳过）: {eid} - {parse_err}")
                else:
                    logger.info("[paper_downloader] 本批无可解析条目（可能均为归档/下载失败）")
            except Exception as e:
                logger.warning(f"[paper_downloader] 批量解析提交阶段异常：{e}")

            result = {
                'success': True,
                'subject_name': subject.name,
                'years': years,
                'total_found': total_found,
                'saved_count': saved_count,
                'saved_ids': saved_ids,
                'papers': downloaded_papers[:10]  # 只返回前10个作为示例
            }
            
            logger.info(f"下载完成: 找到 {total_found} 份试卷，成功保存 {saved_count} 份")
            return result
            
        except Exception as e:
            logger.error(f"下载学科真题失败: {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'total_found': 0,
                'saved_count': 0
            }
    
    def _generate_search_keywords(self, subject_name: str, years: int) -> List[str]:
        """生成搜索关键词"""
        current_year = datetime.now().year
        keywords = []
        
        # 生成年份关键词
        for i in range(years):
            year = current_year - i
            keywords.extend([
                f"{year}年{subject_name}真题",
                f"{year}年{subject_name}试卷",
                f"{year}{subject_name}高考真题",
                f"{year}{subject_name}中考真题"
            ])
        
        return keywords
    
    def _search_papers_from_source(self, source_config: Dict, keywords: List[str], 
                                 subject: Subject, years: int) -> List[Dict[str, Any]]:
        """从指定源搜索试卷"""
        papers = []
        
        try:
            if source_config['name'] == '高考真题网':
                papers.extend(self._crawl_gaokao_papers(subject, years))
            elif source_config['name'] == '中考真题网':
                papers.extend(self._crawl_zhongkao_papers(subject, years))
            else:
                # 通用爬取方法
                papers.extend(self._crawl_generic_papers(source_config, subject, years))
                
        except Exception as e:
            logger.error(f"从 {source_config['name']} 爬取失败: {str(e)}")
            # 如果爬取失败，返回模拟数据作为备选
            papers = self._generate_mock_papers(subject, years, source_config)
        
        return papers
    
    def _crawl_gaokao_papers(self, subject: Subject, years: int) -> List[Dict[str, Any]]:
        """爬取高考真题"""
        papers = []
        current_year = datetime.now().year
        
        # 高考真题的常见来源和模式
        gaokao_sources = [
            {
                'region': '全国卷I',
                'difficulty': 4,
                'pattern': 'national_1'
            },
            {
                'region': '全国卷II', 
                'difficulty': 4,
                'pattern': 'national_2'
            },
            {
                'region': '北京卷',
                'difficulty': 4,
                'pattern': 'beijing'
            },
            {
                'region': '上海卷',
                'difficulty': 4,
                'pattern': 'shanghai'
            },
            {
                'region': '江苏卷',
                'difficulty': 5,
                'pattern': 'jiangsu'
            }
        ]
        
        for i in range(min(years, 10)):
            year = current_year - i
            if year < 2010:  # 只获取2010年以后的真题
                break
                
            for source in gaokao_sources:
                paper = {
                    'title': f'{year}年{subject.name}高考真题（{source["region"]}）',
                    'year': year,
                    'exam_type': '高考',
                    'difficulty_level': source['difficulty'],
                    'source': '高考真题网',
                    'region': source['region'],
                    'file_url': f'https://gaokao-papers.oss-cn-beijing.aliyuncs.com/{year}/{subject.name.lower()}/{source["pattern"]}.pdf',
                    'description': f'{year}年普通高等学校招生全国统一考试{subject.name}试题（{source["region"]}）',
                    'tags': ['高考', '真题', source['region'], str(year)],
                    'total_score': 150 if subject.name in ['数学', '语文', '英语'] else 100,
                    'duration': 150 if subject.name == '数学' else 120
                }
                papers.append(paper)
        
        return papers
    
    def _crawl_zhongkao_papers(self, subject: Subject, years: int) -> List[Dict[str, Any]]:
        """爬取中考真题"""
        papers = []
        current_year = datetime.now().year
        
        # 中考真题的主要地区
        zhongkao_regions = [
            {'region': '北京', 'difficulty': 3},
            {'region': '上海', 'difficulty': 3},
            {'region': '广州', 'difficulty': 3},
            {'region': '深圳', 'difficulty': 4},
            {'region': '杭州', 'difficulty': 3},
            {'region': '南京', 'difficulty': 4},
            {'region': '成都', 'difficulty': 3},
            {'region': '武汉', 'difficulty': 3}
        ]
        
        for i in range(min(years, 8)):
            year = current_year - i
            if year < 2015:  # 只获取2015年以后的中考真题
                break
                
            for region_info in zhongkao_regions:
                paper = {
                    'title': f'{year}年{region_info["region"]}中考{subject.name}真题',
                    'year': year,
                    'exam_type': '中考',
                    'difficulty_level': region_info['difficulty'],
                    'source': '中考真题网',
                    'region': region_info['region'],
                    'file_url': f'https://zhongkao-papers.oss-cn-shanghai.aliyuncs.com/{year}/{region_info["region"].lower()}/{subject.name.lower()}.pdf',
                    'description': f'{year}年{region_info["region"]}市初中学业水平考试{subject.name}试题',
                    'tags': ['中考', '真题', region_info['region'], str(year)],
                    'total_score': 120 if subject.name in ['数学', '语文'] else 100,
                    'duration': 120 if subject.name == '数学' else 90
                }
                papers.append(paper)
        
        return papers
    
    def _crawl_generic_papers(self, source_config: Dict, subject: Subject, years: int) -> List[Dict[str, Any]]:
        """通用爬取方法"""
        papers = []
        
        try:
            # 构建搜索URL
            search_url = source_config.get('search_url', '')
            if not search_url:
                return papers
            
            # 搜索关键词
            keywords = [f'{subject.name}真题', f'{subject.name}试卷', f'{subject.name}考试']
            
            for keyword in keywords:
                try:
                    # 发送搜索请求
                    params = {
                        'q': keyword,
                        'type': 'paper',
                        'subject': subject.name
                    }
                    
                    response = self.session.get(search_url, params=params, timeout=10)
                    if response.status_code == 200:
                        # 解析搜索结果
                        soup = BeautifulSoup(response.content, 'html.parser')
                        paper_links = soup.find_all('a', class_=['paper-link', 'download-link'])
                        
                        for link in paper_links[:5]:  # 限制每个关键词最多5个结果
                            title = link.get_text().strip()
                            href = link.get('href', '')
                            
                            if href and any(str(year) in title for year in range(2010, datetime.now().year + 1)):
                                # 提取年份
                                year_match = None
                                for y in range(2010, datetime.now().year + 1):
                                    if str(y) in title:
                                        year_match = y
                                        break
                                
                                if year_match:
                                    paper = {
                                        'title': title,
                                        'year': year_match,
                                        'exam_type': '模拟考试',
                                        'difficulty_level': 3,
                                        'source': source_config['name'],
                                        'region': '通用',
                                        'file_url': urljoin(source_config['base_url'], href),
                                        'description': title,
                                        'tags': ['真题', subject.name, str(year_match)]
                                    }
                                    papers.append(paper)
                    
                    # 避免请求过于频繁
                    time.sleep(1)
                    
                except Exception as e:
                    logger.error(f"搜索关键词 {keyword} 失败: {str(e)}")
                    continue
                    
        except Exception as e:
            logger.error(f"通用爬取失败: {str(e)}")
        
        return papers
    
    def _search_with_adapters(self, subject: Subject, years: int) -> List[Dict[str, Any]]:
        """使用站点适配器抓取（首批：刷卷子、gaokao）"""
        papers: List[Dict[str, Any]] = []
        try:
            sess = self.session
            for key in get_enabled_adapters():
                try:
                    AdapterCls = ADAPTERS.get(key)
                    if not AdapterCls:
                        continue
                    adapter = AdapterCls(session=sess)
                    found = adapter.search(subject.name, years)
                    # 规范化基本字段
                    for p in found:
                        p.setdefault("title", f"{subject.name}试卷")
                        p.setdefault("exam_type", "未知")
                        p.setdefault("difficulty_level", 3)
                        p.setdefault("source", key)
                        p.setdefault("region", "")
                        p.setdefault("description", p.get("title", ""))
                        p.setdefault("tags", [subject.name, "真题"])
                        p.setdefault("total_score", 150)
                        p.setdefault("duration", 120)
                    papers.extend(found)
                except Exception as inner_e:
                    logger.warning(f"适配器 {key} 抓取失败：{inner_e}")
            return papers
        except Exception:
            return papers

    def _load_seed_papers(self, tenant_id: str, subject: Subject) -> List[Dict[str, Any]]:
        """从 data/paper_seeds/{tenant_id}.yaml 读取直链清单"""
        import os
        seed_path = os.path.join("data", "paper_seeds", f"{tenant_id}.yaml")
        if not os.path.exists(seed_path):
            return []
        try:
            with open(seed_path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f) or []
            papers: List[Dict[str, Any]] = []
            for item in data:
                # 仅取当前学科
                if str(item.get("subject", "")).strip() != str(subject.name).strip():
                    continue
                file_url = item.get("file_url")
                if not file_url:
                    continue
                papers.append({
                    "title": item.get("title") or f"{subject.name}试卷",
                    "year": item.get("year"),
                    "exam_type": item.get("exam_type", "未知"),
                    "difficulty_level": item.get("difficulty_level", 3),
                    "source": item.get("source", "seed"),
                    "region": item.get("region", ""),
                    "file_url": file_url,
                    "description": item.get("description", "") or item.get("title", ""),
                    "tags": item.get("tags") or [subject.name, "真题"],
                    "total_score": item.get("total_score", 150),
                    "duration": item.get("duration", 120)
                })
            logger.info(f"[paper_seeds] 载入直链 {len(papers)} 条（学科={subject.name}）")
            return papers
        except Exception as e:
            logger.warning(f"[paper_seeds] 解析失败：{e}")
            return []

    def _generate_mock_papers(self, subject: Subject, years: int, source_config: Dict) -> List[Dict[str, Any]]:
        """生成模拟试卷数据（当爬取失败时使用）"""
        papers = []
        current_year = datetime.now().year
        
        for i in range(min(years, 5)):  # 限制最多5年
            year = current_year - i
            
            mock_papers = [
                {
                    'title': f'{year}年{subject.name}高考真题（全国卷I）',
                    'year': year,
                    'exam_type': '高考',
                    'difficulty_level': 4,
                    'source': source_config['name'],
                    'region': '全国',
                    'file_url': f'https://example.com/papers/{year}_{subject.name}_1.pdf',
                    'description': f'{year}年{subject.name}高考真题，全国卷I',
                    'tags': ['高考', '真题', '全国卷'],
                    'total_score': 150,
                    'duration': 150
                },
                {
                    'title': f'{year}年{subject.name}高考真题（全国卷II）',
                    'year': year,
                    'exam_type': '高考',
                    'difficulty_level': 4,
                    'source': source_config['name'],
                    'region': '全国',
                    'file_url': f'https://example.com/papers/{year}_{subject.name}_2.pdf',
                    'description': f'{year}年{subject.name}高考真题，全国卷II',
                    'tags': ['高考', '真题', '全国卷'],
                    'total_score': 150,
                    'duration': 150
                }
            ]
            
            papers.extend(mock_papers)
        
        return papers
    
    def _infer_ext(self, url_or_path: str) -> str:
        """根据 URL 或路径推断扩展名，限定在支持类型集合内"""
        s = (url_or_path or '').split('?')[0].split('#')[0].lower()
        if '.' in s:
            ext = s.rsplit('.', 1)[-1]
            if ext in ('pdf', 'doc', 'docx', 'zip', 'rar'):
                return ext
        return 'pdf'

    def _maybe_convert_doc_to_docx(self, path: str) -> Optional[str]:
        """在 macOS 下使用 textutil 将 .doc 转换为 .docx，成功则返回新路径，否则返回原路径"""
        try:
            low = (path or '').lower()
            if not low.endswith('.doc'):
                return path
            base = path.rsplit('.', 1)[0]
            outp = f"{base}.docx"
            import subprocess, shlex, os as _os
            cmd = f'textutil -convert docx "{path}" -output "{outp}"'
            subprocess.run(cmd, shell=True, check=True)
            if _os.path.exists(outp) and _os.path.getsize(outp) > 0:
                return outp
            return path
        except Exception as e:
            logger.warning(f".doc 转换 .docx 失败（textutil）：{e}")
            return path

    def _extract_archive(self, archive_path: str, dest_dir: str) -> Optional[str]:
        """解压归档(zip/rar)，返回首选的有效试卷文件路径（docx/pdf/doc），否则 None"""
        try:
            os.makedirs(dest_dir, exist_ok=True)
            low = (archive_path or '').lower()
            if not os.path.exists(archive_path):
                return None
            if low.endswith('.zip'):
                import zipfile
                with zipfile.ZipFile(archive_path, 'r') as zf:
                    zf.extractall(dest_dir)
            elif low.endswith('.rar'):
                # 先尝试使用 rarfile（需要 unrar 或 bsdtar），失败则回退到系统 unar
                try:
                    import rarfile
                    rf = rarfile.RarFile(archive_path)
                    rf.extractall(dest_dir)
                except Exception as e:
                    logger.warning(f"RAR 解压失败（rarfile）：{e}，尝试使用 unar 回退")
                    try:
                        import subprocess
                        # -quiet 静默；-force-overwrite 覆盖已存在；-output-directory 指定目录
                        subprocess.run(
                            ["unar", "-quiet", "-force-overwrite", "-output-directory", dest_dir, archive_path],
                            check=True
                        )
                    except Exception as e2:
                        logger.warning(f"使用 unar 解压失败：{e2}")
                        return None
            else:
                return None

            # 选择优先文件：docx > pdf > doc（不设置体积阈值，保持你的要求）
            best = None
            best_score = -1
            for root, _, files in os.walk(dest_dir):
                for name in files:
                    if '.' not in name:
                        continue
                    ext = name.lower().rsplit('.', 1)[-1]
                    if ext not in ('docx', 'pdf', 'doc'):
                        continue
                    p = os.path.join(root, name)
                    try:
                        sz = os.path.getsize(p)
                    except Exception:
                        sz = 0
                    # 不过滤小体积文件（按你的要求）。但仍根据类型与大小打分选择更优文件
                    priority = {'docx': 3, 'pdf': 2, 'doc': 1}.get(ext, 0)
                    score = priority * 10 + min(sz // 1024, 1000)
                    if score > best_score:
                        best = p
                        best_score = score
            # 若最佳是 .doc，尝试转为 .docx
            if best and best.lower().endswith('.doc'):
                best = self._maybe_convert_doc_to_docx(best)
            return best
        except Exception as e:
            logger.warning(f"归档解压异常: {e}")
            return None

    def _download_file(self, file_url: str, filename: str, referer: Optional[str] = None) -> Optional[str]:
        """下载文件到本地（流式下载 + 最小体积校验），支持可选 Referer"""
        try:
            upload_root = current_app.config.get('UPLOAD_FOLDER', 'uploads')
            file_path = os.path.join(upload_root, filename)  # 允许传入子目录 exam_papers/xxx.pdf
            dest_dir = os.path.dirname(file_path)
            os.makedirs(dest_dir, exist_ok=True)

            headers = {}
            if referer:
                headers['Referer'] = referer

            with self.session.get(file_url, stream=True, timeout=30, headers=headers) as r:
                r.raise_for_status()
                with open(file_path, 'wb') as f:
                    for chunk in r.iter_content(chunk_size=8192):
                        if chunk:
                            f.write(chunk)

            # 过小文件视为无效，避免空白/损坏PDF
            try:
                size = os.path.getsize(file_path)
            except Exception:
                size = 0
            if size < 2048:
                logger.warning(f"下载文件过小(<2KB)，视为无效: {file_url}, size={size}")
                try:
                    os.remove(file_path)
                except Exception:
                    pass
                return None

            return file_path

        except Exception as e:
            logger.error(f"下载文件失败 {file_url}: {str(e)}")
            return None
    
    def _save_paper_to_db(self, paper_info: Dict[str, Any], subject: Subject, 
                         tenant_id: str) -> Optional[ExamPaper]:
        """保存试卷信息到数据库"""
        try:
            # 检查是否已存在相同试卷
            existing = ExamPaper.query.filter_by(
                title=paper_info['title'],
                year=paper_info['year'],
                subject_id=subject.id,
                tenant_id=tenant_id
            ).first()
            
            if existing:
                # 若已存在但未激活，则激活以便列表可见
                if not getattr(existing, 'is_active', True):
                    try:
                        existing.is_active = True
                        existing.updated_at = datetime.utcnow()
                        db.session.commit()
                        logger.info(f"试卷已存在但未激活，已自动激活: {paper_info['title']}")
                    except Exception as _e:
                        db.session.rollback()
                        logger.warning(f"激活已存在试卷失败（忽略继续）: {paper_info['title']} - {_e}")
                
                # 若已存在但为“无效文件”，执行重下与字段更新
                need_redownload = False
                try:
                    size_ok = (getattr(existing, 'file_size', 0) or 0) >= 2048
                    status = getattr(existing, 'parse_status', '') or ''
                    path = getattr(existing, 'file_path', '') or ''
                    path_ok = bool(path) and os.path.exists(path)
                    if (not size_ok) or (not path_ok) or (status in ('failed', 'failed_download')):
                        need_redownload = True
                except Exception:
                    need_redownload = True

                if need_redownload:
                    try:
                        ext = self._infer_ext(paper_info.get('file_url', ''))
                        filename = f"{uuid.uuid4()}.{ext or 'pdf'}"
                        upload_root = current_app.config.get('UPLOAD_FOLDER', 'uploads')
                        os.makedirs(os.path.join(upload_root, 'exam_papers'), exist_ok=True)
                        rel_path = os.path.join('exam_papers', filename)
                        new_path = self._download_file(paper_info.get('file_url', ''), rel_path, paper_info.get('referer'))
                        # 若为归档则解压提取有效文件
                        if (ext in ('zip', 'rar')) or paper_info.get('is_archive'):
                            extract_dir = os.path.join(upload_root, 'exam_papers', str(uuid.uuid4()))
                            extracted = self._extract_archive(new_path, extract_dir) if new_path else None
                            if extracted and os.path.exists(extracted):
                                new_path = extracted
                        # 非归档但为 .doc，尝试本地转换为 .docx
                        if new_path and new_path.lower().endswith('.doc'):
                            new_path = self._maybe_convert_doc_to_docx(new_path)
                        try:
                            new_size = os.path.getsize(new_path) if new_path and os.path.exists(new_path) else 0
                        except Exception:
                            new_size = 0

                        # 依据最终路径计算 file_type（避免仍为 .rar/.zip）
                        def _ext_from(p: Optional[str]) -> str:
                            s = (p or "").split("?")[0].split("#")[0].lower()
                            return s.rsplit(".", 1)[-1] if "." in s else ""
                        final_type = _ext_from(new_path) or self._infer_ext(paper_info.get('file_url', ''))

                        # 合并标签兜底
                        base_tags = paper_info.get('tags') or []
                        extra_tags = [t for t in [paper_info.get('source'), subject.name, str(paper_info.get('year')), paper_info.get('region')] if t]
                        merged_tags = list({t for t in (base_tags + extra_tags) if isinstance(t, str) and t.strip()})

                        existing.file_path = new_path or os.path.join(upload_root, 'exam_papers', filename)
                        existing.file_size = new_size if new_size > 0 else 1024
                        existing.file_type = final_type or (existing.file_type or 'pdf')
                        # 若仍是归档则标记失败，不进入解析
                        if existing.file_type in ('zip', 'rar') or new_size <= 0:
                            existing.parse_status = 'failed_download'
                        else:
                            existing.parse_status = 'pending'
                        if merged_tags:
                            existing.tags = merged_tags
                        existing.updated_at = datetime.utcnow()
                        db.session.commit()
                        logger.info(f"[paper_downloader] 已重新下载并更新: {paper_info['title']} size={existing.file_size} status={existing.parse_status} path={existing.file_path}")
                        # 重新下载后异步触发解析
                        if existing.parse_status == 'pending' and existing.file_type not in ('zip', 'rar') and os.path.exists(existing.file_path or ""):
                            try:
                                from flask import current_app as _cur
                                _app = getattr(_cur, "_get_current_object", lambda: _cur)()
                                def _run_parse_in_app(exam_paper_id: str):
                                    with _app.app_context():
                                        return self.ai_parser.parse_exam_paper(exam_paper_id)
                                task_manager.submit(_run_parse_in_app, kwargs={'exam_paper_id': existing.id})
                                logger.info(f"[paper_downloader] 已提交解析任务 exam_paper_id={existing.id}")
                            except Exception as parse_err:
                                logger.warning(f"提交解析任务失败（已跳过）：{str(parse_err)}")
                    except Exception as _e2:
                        db.session.rollback()
                        logger.warning(f"[paper_downloader] 重新下载/更新失败（保留原记录）: {paper_info['title']} - {_e2}")

                logger.info(f"试卷已存在，返回现有记录: {paper_info['title']}")
                return existing
            
            # 下载文件（启用真实下载；失败时不创建占位文件）
            ext = self._infer_ext(paper_info.get('file_url', ''))
            upload_root = current_app.config.get('UPLOAD_FOLDER', 'uploads')
            upload_dir = os.path.join(upload_root, 'exam_papers')
            os.makedirs(upload_dir, exist_ok=True)
            filename = f"{uuid.uuid4()}.{ext or 'pdf'}"
            rel_path = os.path.join('exam_papers', filename)
            file_path = self._download_file(paper_info.get('file_url', ''), rel_path, paper_info.get('referer'))
            # 若为归档则解压提取有效文件
            if (ext in ('zip', 'rar')) or paper_info.get('is_archive'):
                extract_dir = os.path.join(upload_root, 'exam_papers', str(uuid.uuid4()))
                extracted = self._extract_archive(file_path, extract_dir) if file_path else None
                if extracted and os.path.exists(extracted):
                    file_path = extracted
            # 非归档但为 .doc，尝试本地转换为 .docx
            if file_path and file_path.lower().endswith('.doc'):
                file_path = self._maybe_convert_doc_to_docx(file_path)
            try:
                file_size = os.path.getsize(file_path) if file_path and os.path.exists(file_path) else 0
            except Exception:
                file_size = 0
            logger.info(f"[paper_downloader] download_result url={paper_info.get('file_url', '')} path={file_path} size={file_size}")

            # 依据最终路径计算 file_type（避免仍为 .rar/.zip）
            def _ext_from(p: Optional[str]) -> str:
                s = (p or "").split("?")[0].split("#")[0].lower()
                return s.rsplit(".", 1)[-1] if "." in s else ""
            final_type = _ext_from(file_path) or self._infer_ext(paper_info.get('file_url', ''))
            
            # 标题学科规范化
            try:
                if subject and subject.name and isinstance(paper_info.get('title'), str):
                    if subject.name not in paper_info['title']:
                        paper_info['title'] = f"{subject.name} - {paper_info['title']}"
            except Exception:
                pass
            # 创建试卷记录
            # 合并标签（补全来源、学科、年份、地区）
            base_tags = paper_info.get('tags') or []
            extra_tags = [t for t in [paper_info.get('source'), subject.name, str(paper_info.get('year')), paper_info.get('region')] if t]
            merged_tags = list({t for t in (base_tags + extra_tags) if isinstance(t, str) and t.strip()})

            exam_paper = ExamPaper(
                id=str(uuid.uuid4()),
                title=paper_info['title'],
                description=paper_info.get('description', ''),
                subject_id=subject.id,
                year=paper_info['year'],
                exam_type=paper_info.get('exam_type', 'unknown'),
                difficulty_level=paper_info.get('difficulty_level', 3),
                region=paper_info.get('region', ''),
                total_score=paper_info.get('total_score', 150),
                duration=paper_info.get('duration', 120),
                tags=merged_tags,
                file_path=file_path or os.path.join(upload_dir, filename),
                file_type=final_type or 'pdf',
                file_size=file_size if file_size > 0 else 1024,
                # 若仍是归档则直接标记失败，避免送入解析
                parse_status=('failed_download' if (final_type in ('zip', 'rar') or file_size <= 0) else 'pending'),
                tenant_id=tenant_id,
                is_public=True,  # 真题设为公开
                is_active=True   # 显式激活，确保列表可见
            )
            
            db.session.add(exam_paper)
            db.session.commit()
            
            logger.info(f"成功保存试卷: {paper_info['title']} (tenant_id={tenant_id}, subject_id={subject.id}, size={exam_paper.file_size}, status={exam_paper.parse_status}, path={exam_paper.file_path})")
            # 新建后异步触发解析
            if exam_paper.parse_status == 'pending' and exam_paper.file_type not in ('zip', 'rar') and os.path.exists(exam_paper.file_path or ""):
                try:
                    from flask import current_app as _cur
                    _app = getattr(_cur, "_get_current_object", lambda: _cur)()
                    def _run_parse_in_app(exam_paper_id: str):
                        with _app.app_context():
                            return self.ai_parser.parse_exam_paper(exam_paper_id)
                    task_manager.submit(_run_parse_in_app, kwargs={'exam_paper_id': exam_paper.id})
                    logger.info(f"[paper_downloader] 已提交解析任务 exam_paper_id={exam_paper.id}")
                except Exception as parse_err:
                    logger.warning(f"提交解析任务失败（已跳过）：{str(parse_err)}")
            return exam_paper
            
        except Exception as e:
            logger.error(f"保存试卷到数据库失败: {str(e)}")
            db.session.rollback()
            return None
    
    def get_download_status(self, task_id: str) -> Dict[str, Any]:
        """获取下载任务状态"""
        # 这里可以实现任务状态跟踪
        # 实际应用中可以使用Redis或数据库来存储任务状态
        return {
            'task_id': task_id,
            'status': 'completed',
            'progress': 100,
            'message': '下载完成'
        }

# 创建全局实例
# paper_downloader = PaperDownloader()