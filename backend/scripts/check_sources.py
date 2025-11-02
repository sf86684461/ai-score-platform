#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json
import sys
import time
from urllib.parse import quote

import requests

SITES = [
    ("shijuan1_home", "https://www.shijuan1.com/"),
    ("shijuan1_robots", "https://www.shijuan1.com/robots.txt"),
    ("shuajuanzi_home", "https://www.shuajuanzi.com/default.aspx"),
    ("examcoo_home", "https://www.examcoo.com/index/ku"),
    ("gaokao_search", "https://www.gaokao.com/search?q=" + quote("语文真题")),
    ("zhongkao_search", "https://www.zhongkao.com/search?q=" + quote("语文真题")),
]

UA = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

def brief(resp: requests.Response):
    ct = resp.headers.get("Content-Type", "")
    cl = resp.headers.get("Content-Length")
    text = resp.text if ("text" in ct.lower() or "html" in ct.lower()) else ""
    markers = {
        "cloudflare": ("__cf_", "cloudflare"),
        "anti_bot": ("captcha", "verify", "访问过于频繁", "人机验证"),
        "spa_heavy": ("<script", "window.__NUXT__", "webpackJsonp", "React"),
        "pdf_link_hint": (".pdf", "下载", "真题"),
    }
    found = {k: any(s.lower() in text.lower() for s in v) for k, v in markers.items()} if text else {}
    size = len(text.encode("utf-8")) if text else (int(cl) if cl and cl.isdigit() else -1)
    return {
        "status": resp.status_code,
        "final_url": resp.url,
        "content_type": ct,
        "size_bytes": size,
        "hints": found,
    }

def main():
    sess = requests.Session()
    sess.headers.update(UA)
    results = {}
    for name, url in SITES:
        try:
            resp = sess.get(url, timeout=15, allow_redirects=True)
            results[name] = brief(resp)
        except Exception as e:
            results[name] = {"error": str(e)}
        # 轻微限速
        time.sleep(0.3)
    print(json.dumps(results, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()