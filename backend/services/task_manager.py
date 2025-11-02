#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import uuid
import threading
import time
from concurrent.futures import ThreadPoolExecutor, Future
from typing import Any, Dict, Optional, Callable

from utils.logger import logger

class TaskStatus:
    QUEUED = "queued"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"

class TaskManager:
    """轻量任务管理器（线程池 + 内存任务表）
    注意：适合单实例部署。多实例/生产建议切 Celery/Redis。
    """
    def __init__(self, max_workers: int = 4):
        self._executor = ThreadPoolExecutor(max_workers=max_workers)
        self._tasks: Dict[str, Dict[str, Any]] = {}
        self._lock = threading.Lock()

    def submit(self, fn: Callable[..., Dict[str, Any]], *, kwargs: Optional[Dict[str, Any]] = None) -> str:
        task_id = str(uuid.uuid4())
        with self._lock:
            self._tasks[task_id] = {
                "status": TaskStatus.QUEUED,
                "progress": 0,
                "result": None,
                "error": None,
                "created_at": time.time(),
                "updated_at": time.time(),
            }

        def _runner():
            with self._lock:
                self._tasks[task_id]["status"] = TaskStatus.RUNNING
                self._tasks[task_id]["updated_at"] = time.time()
            try:
                res = fn(**(kwargs or {}))  # 期望返回 dict
                with self._lock:
                    self._tasks[task_id]["status"] = TaskStatus.SUCCESS
                    self._tasks[task_id]["result"] = res
                    self._tasks[task_id]["progress"] = 100
                    self._tasks[task_id]["updated_at"] = time.time()
            except Exception as e:
                logger.exception(f"[TaskManager] task {task_id} failed: {e}")
                with self._lock:
                    self._tasks[task_id]["status"] = TaskStatus.FAILED
                    self._tasks[task_id]["error"] = str(e)
                    self._tasks[task_id]["updated_at"] = time.time()

        self._executor.submit(_runner)
        return task_id

    def get(self, task_id: str) -> Dict[str, Any]:
        with self._lock:
            info = self._tasks.get(task_id)
            if not info:
                return {"status": "not_found"}
            # 精简返回
            return {
                "status": info["status"],
                "progress": info["progress"],
                "result": info["result"],
                "error": info["error"],
                "created_at": info["created_at"],
                "updated_at": info["updated_at"],
            }

# 全局单例
task_manager = TaskManager(max_workers=4)