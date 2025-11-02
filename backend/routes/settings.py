#!/usr/bin/env python3
# -*- coding: utf-8 -*-
from __future__ import annotations
import json
import os
from flask import Blueprint, jsonify, request
from utils.logger import logger

bp = Blueprint("settings", __name__)
SETTINGS_DIR = os.path.join(os.getcwd(), "instance")
SETTINGS_FILE = os.path.join(SETTINGS_DIR, "ocr_settings.json")

DEFAULTS = {
    "provider": "baidu",
    "use_pdf_direct": True,
    "baidu_api_key": "",
    "baidu_secret_key": ""
}

def _read():
    if os.path.exists(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return {**DEFAULTS, **data}
        except Exception as e:
            logger.error(f"[settings] read error: {e}")
            return DEFAULTS.copy()
    return DEFAULTS.copy()

def _write(data: dict):
    os.makedirs(SETTINGS_DIR, exist_ok=True)
    with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

@bp.route("/api/settings/ocr", methods=["GET"])
def get_ocr():
    data = _read()
    # never leak secrets back if you don't want; here we return masked secret
    masked = data.copy()
    if masked.get("baidu_secret_key"):
        masked["baidu_secret_key"] = "****" + masked["baidu_secret_key"][-4:]
    return jsonify(masked)

@bp.route("/api/settings/ocr", methods=["PUT"])
def put_ocr():
    payload = request.get_json(silent=True) or {}
    data = _read()
    for k in ["provider", "use_pdf_direct", "baidu_api_key", "baidu_secret_key"]:
        if k in payload:
            data[k] = payload[k]
    _write(data)
    return jsonify({"ok": True})