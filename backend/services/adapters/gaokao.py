#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import re
from typing import Any, Dict, List, Optional
from urllib.parse import urljoin
from bs4 import BeautifulSoup
from utils.logger import logger

class GaokaoAdapter:
    """
    适配 https://www.gaokao.com/e/20230504/6453b1a8af065.shtml 等详情页
    策略：直接解析详情页正文，提取 .pdf/.doc/.docx 的下载链接，并做基本校验。
    """
    BASE = "https://www.gaokao.com"

    def __init__(self, session):
        self.session = session

    def _is_doc_like(self, href: str) -> bool:
        s = href.lower()
        return s.endswith(".pdf") or s.endswith(".doc") or s.endswith(".docx")

    def _validate_url(self, url: str) -> Optional[str]:
        # 放宽：若显式为 .pdf/.doc/.docx，直接接受；否则再做轻量校验
        low = (url or "").lower()
        if low.endswith(".pdf") or low.endswith(".doc") or low.endswith(".docx"):
            return url
        try:
            h = self.session.head(url, timeout=15, allow_redirects=True)
            ct = h.headers.get("Content-Type", "").lower()
            cl = h.headers.get("Content-Length")
            if ("application/pdf" in ct or "msword" in ct or "officedocument" in ct) and (cl and cl.isdigit() and int(cl) >= 10 * 1024):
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
            if ("application/pdf" in ct or "msword" in ct or "officedocument" in ct) and total >= 10 * 1024:
                return url
        except Exception:
            pass
        return None

    def search(self, subject_name: str, years: int) -> List[Dict[str, Any]]:
        # 直接针对给定详情页进行解析（可扩展为搜索入口）
        target_detail = "https://www.gaokao.com/e/20230504/6453b1a8af065.shtml"
        found: List[Dict[str, Any]] = []
        try:
            resp = self.session.get(target_detail, timeout=15)
            if resp.status_code != 200:
                return found
            soup = BeautifulSoup(resp.content, "html.parser")
            try:
                logger.info(f"[adapters:gk] loaded detail {target_detail} status={resp.status_code}")
            except Exception:
                pass
            title_el = soup.find("title")
            title = title_el.get_text(strip=True) if title_el else "高考语文试卷"
            # 提取正文中的下载链接
            links = soup.select('a[href]')
            try:
                logger.info(f"[adapters:gk] all_links={len(links)}")
            except Exception:
                pass
            candidates: List[str] = []
            for a in links:
                href = a.get("href", "").strip()
                text = (a.get_text() or "").strip()
                if not href:
                    continue
                full = urljoin(self.BASE, href)
                if self._is_doc_like(full) or ("下载" in text or "附件" in text):
                    candidates.append(full)
            # 去重与校验
            try:
                logger.info(f"[adapters:gk] candidates_before_dedup count={len(candidates)} first={candidates[:3]}")
            except Exception:
                pass
            seen = set()
            for url in candidates:
                if url in seen:
                    continue
                seen.add(url)
                valid = self._validate_url(url)
                if not valid:
                    try:
                        logger.info(f"[adapters:gk] candidate invalid url={url}")
                    except Exception:
                        pass
                    continue
                try:
                    logger.info(f"[adapters:gk] accepted url={valid}")
                except Exception:
                    pass
                # 尝试从URL推断年份
                year = None
                m = re.search(r"(20\d{2})", url)
                if m:
                    year = int(m.group(1))
                item = {
                    "title": title,
                    "year": year or 2023,
                    "exam_type": "高考",
                    "difficulty_level": 3,
                    "source": "gaokao.com",
                    "region": "",
                    "file_url": valid,
                    "referer": target_detail,
                    "description": title,
                    "tags": ["高考", subject_name],
                    "total_score": 150,
                    "duration": 120
                }
                found.append(item)
        except Exception:
            return found
        return found