#!/usr/bin/env python3
# -*- coding: utf-8 -*-
from __future__ import annotations
import os
import shutil
import subprocess
import tempfile
from typing import Optional

def which(cmd: str) -> Optional[str]:
    return shutil.which(cmd)

def ensure_pdf_from_office(input_path: str) -> str:
    """
    Convert doc/docx to PDF using LibreOffice headless.
    Returns path to the generated PDF.
    Raises RuntimeError if conversion fails.
    """
    if not os.path.exists(input_path):
        raise FileNotFoundError(input_path)
    soffice = which("soffice") or which("libreoffice")
    if not soffice:
        raise RuntimeError("LibreOffice (soffice) not found. Please install to enable doc/docx->PDF conversion.")
    out_dir = tempfile.mkdtemp(prefix="conv_pdf_")
    cmd = [soffice, "--headless", "--convert-to", "pdf", "--outdir", out_dir, input_path]
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if proc.returncode != 0:
        raise RuntimeError(f"LibreOffice convert failed: {proc.stderr.decode('utf-8', errors='ignore')}")
    base = os.path.splitext(os.path.basename(input_path))[0]
    pdf_path = os.path.join(out_dir, base + ".pdf")
    if not os.path.exists(pdf_path):
        # Try find any pdf in out_dir
        for f in os.listdir(out_dir):
            if f.lower().endswith(".pdf"):
                pdf_path = os.path.join(out_dir, f)
                break
    if not os.path.exists(pdf_path):
        raise RuntimeError("Converted PDF not found after LibreOffice conversion.")
    return pdf_path