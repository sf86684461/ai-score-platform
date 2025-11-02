#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import re
import time
from typing import Any, Dict, List, Optional
from urllib.parse import urljoin
from bs4 import BeautifulSoup
from utils.logger import logger

class ShuajuanziAdapter:
    """
    适配 https://www.shijuan1.com/a/sjywgk/ 列表页与详情页
    策略：列表页提取详情链接 -> 详情页解析“本地下载”按钮的 .doc/.docx/.pdf 直链，并做基本校验。
    """
    BASE = "https://www.shijuan1.com"
    SUBJECT_PATHS = {
        "语文": "/a/sjywgk/",
        "数学": "/a/sjsxgk/",
        "英语": "/a/sjyygk/",
        "物理": "/a/sjwlgk/",
        "化学": "/a/sjhxgk/",
        "政治": "/a/sjzzgk/",
        "历史": "/a/sjlsgk/",
        "地理": "/a/sjdlgk/",
        "生物": "/a/sjswgk/",
    }

    def _map_subject_path(self, subject_name: str) -> str:
        name = (subject_name or "").strip()
        # 兼容英文/别名
        alias = {
            "chinese": "语文",
            "math": "数学",
            "mathematics": "数学",
            "english": "英语",
            "physics": "物理",
            "chemistry": "化学",
            "politics": "政治",
            "ideology": "政治",
            "history": "历史",
            "geography": "地理",
            "biology": "生物",
            "bio": "生物",
        }
        key = alias.get(name.lower(), name)
        path = self.SUBJECT_PATHS.get(key, "/a/sjywgk/")
        try:
            logger.info(f"[adapters:shj] subject={subject_name} mapped_path={path}")
        except Exception:
            pass
        return path

    def __init__(self, session):
        self.session = session

    def _as_str(self, v: Any) -> str:
        try:
            if isinstance(v, list):
                return str(v[0] if v else "")
            return "" if v is None else str(v)
        except Exception:
            return ""

    def _is_doc_like(self, href: str) -> bool:
        s = href.lower()
        # 放宽：接受文档与归档（zip/rar），归档后续由下载器解压提取
        return s.endswith(".pdf") or s.endswith(".doc") or s.endswith(".docx") or s.endswith(".zip") or s.endswith(".rar")

    def _subject_match(self, subject_name: str, text: str) -> bool:
        s = (text or "").lower()
        subj = (subject_name or "").lower()
        mapping = {
            "生物": ["生物", "biology", "bio"],
            "语文": ["语文", "chinese", "语文科"],
            "数学": ["数学", "math", "mathematics"],
            "英语": ["英语", "english"],
            "物理": ["物理", "physics"],
            "化学": ["化学", "chemistry"],
            "历史": ["历史", "history"],
            "地理": ["地理", "geography"],
            "政治": ["政治", "ideology", "政治与法治", "道德与法治"]
        }
        keys = mapping.get(subject_name, mapping.get(subj, [subj]))
        return any((k or "").lower() in s for k in keys if k)

    def _validate_url(self, url: str) -> Optional[str]:
        low = (url or "").lower()
        # 归档直接接受，解压阶段再验证内容
        if low.endswith(".zip") or low.endswith(".rar"):
            return url
        if low.endswith(".pdf") or low.endswith(".doc") or low.endswith(".docx"):
            return url
        try:
            h = self.session.head(url, timeout=15, allow_redirects=True)
            ct = h.headers.get("Content-Type", "").lower()
            cl = h.headers.get("Content-Length")
            if (("application/pdf" in ct) or ("msword" in ct) or ("officedocument" in ct)) and (cl and cl.isdigit() and int(cl) >= 10 * 1024):
                return url
        except Exception:
            pass
        try:
            r = self.session.get(url, stream=True, timeout=15, allow_redirects=True)
            ct = r.headers.get("Content-Type", "").lower()
            total = 0
            for chunk in r.iter_content(chunk_size=8192):
                if not chunk:
                    break
                total += len(chunk)
                if total >= 64 * 1024:
                    break
            if (("application/pdf" in ct) or ("msword" in ct) or ("officedocument" in ct)) and total >= 10 * 1024:
                return url
        except Exception:
            pass
        return None

    def _extract_detail_links(self, html: bytes, base_path: str) -> List[str]:
        soup = BeautifulSoup(html, "html.parser")
        links = []
        pattern = re.escape(base_path.rstrip("/")) + r"/\d+\.html"
        for a in soup.select('a[href]'):
            raw = a.get("href", "")
            href = self._as_str(raw)
            if not href:
                continue
            if re.search(pattern, href):
                links.append(urljoin(self.BASE, href))
        return list(dict.fromkeys(links))

    def _extract_downloads_from_detail(self, html: bytes) -> List[str]:
        soup = BeautifulSoup(html, "html.parser")
        candidates = []
        for a in soup.select('a[href]'):
            raw = a.get("href", "")
            href = self._as_str(raw).strip()
            txt = (a.get_text() or "").strip()
            if not href:
                continue
            full = urljoin(self.BASE, href)
            if self._is_doc_like(full) or ("下载" in txt) or ("本地" in txt) or ("附件" in txt):
                candidates.append(full)
        return list(dict.fromkeys(candidates))

    def search(self, subject_name: str, years: int) -> List[Dict[str, Any]]:
        mapped_path = self._map_subject_path(subject_name)
        list_url = urljoin(self.BASE, mapped_path)
        found: List[Dict[str, Any]] = []
        try:
            common_headers = {
                "Referer": self.BASE,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
                "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
                "Cache-Control": "no-cache",
                "Pragma": "no-cache",
                "Upgrade-Insecure-Requests": "1"
            }
            resp = self.session.get(list_url, timeout=15, headers=common_headers)
            if resp.status_code != 200:
                return found
            detail_links = self._extract_detail_links(resp.content, mapped_path)

            # 若首轮未提取到链接，短暂等待后重试一次（应对首访风控/缓存）
            if not detail_links:
                try:
                    logger.info("[adapters:shj] 首次 detail_links=0，进行短延时重试")
                except Exception:
                    pass
                time.sleep(0.8)
                resp2 = self.session.get(list_url, timeout=15, headers=common_headers)
                if resp2.status_code == 200:
                    detail_links = self._extract_detail_links(resp2.content, mapped_path)

            try:
                logger.info(f"[adapters:shj] detail_links={len(detail_links)} first={detail_links[:3]}")
            except Exception:
                pass
            # 限制数量，避免过多请求
            for durl in detail_links[:5]:
                try:
                    d_headers = dict(common_headers)
                    d_headers["Referer"] = list_url
                    dresp = self.session.get(durl, timeout=15, headers=d_headers)
                    if dresp.status_code != 200:
                        continue
                    downloads = self._extract_downloads_from_detail(dresp.content)
                    try:
                        logger.info(f"[adapters:shj] downloads({durl}) count={len(downloads)} first={downloads[:3]}")
                    except Exception:
                        pass
                    for url in downloads:
                        valid = self._validate_url(url)
                        try:
                            logger.info(f"[adapters:shj] candidate url={url} valid={bool(valid)}")
                        except Exception:
                            pass
                        if not valid:
                            continue
                        # 标题与年份估计
                        soup = BeautifulSoup(dresp.content, "html.parser")
                        title = (soup.title.string or "试卷下载").strip() if soup.title else "试卷下载"
                        year = None
                        m = re.search(r"(20\d{2})", title)
                        if m:
                            year = int(m.group(1))
                        is_archive = valid.lower().endswith((".zip", ".rar"))
                        item = {
                            "title": title,
                            "year": year or 2023,
                            "exam_type": "未知",
                            "difficulty_level": 3,
                            "source": "shijuan1.com",
                            "region": "",
                            "file_url": valid,
                            "referer": durl,
                            "is_archive": is_archive,
                            "description": title,
                            "tags": [subject_name, "试卷"],
                            "total_score": 150,
                            "duration": 120
                        }
                        # 学科过滤与标题规范化
                        if not (self._subject_match(subject_name, title) or self._subject_match(subject_name, valid) or self._subject_match(subject_name, durl)):
                            continue
                        if subject_name and (subject_name not in title):
                            title = f"{subject_name} - {title}"
                            try:
                                item["title"] = title
                            except Exception:
                                pass
                        found.append(item)
                except Exception:
                    continue
        except Exception:
            return found
        return found