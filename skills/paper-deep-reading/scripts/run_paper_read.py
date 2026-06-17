#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""paper-read / paper-deep-reading 轻量调用包装器。"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Optional


SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_DIR = SCRIPT_DIR.parent
PROJECT_ROOT = SKILL_DIR.parents[1]
DEFAULT_CONFIG = SKILL_DIR / "config" / "default_config.json"


def load_config(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def resolve_config_path(raw: str) -> Path:
    path = Path(raw).expanduser()
    if path.is_absolute():
        return path
    cwd_candidate = (Path.cwd() / path).resolve()
    if cwd_candidate.exists():
        return cwd_candidate
    return (PROJECT_ROOT / path).resolve()


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="调用 paper-deep-reading；可指定 PDF，也可自动读取项目/全局 inbox 最新 PDF。"
    )
    parser.add_argument("paper", nargs="?", help="可选的 PDF/DOCX/TXT/Markdown 路径")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG), help="默认配置 JSON 路径")
    parser.add_argument("--out", help="输出目录；不传则由 paper_deep_reading.py 按 project/global 模式选择")
    parser.add_argument("--data-dir", help="记忆库目录；不传则由 paper_deep_reading.py 按 project/global 模式选择")
    parser.add_argument("--focus", help="研究关注方向；不传则使用 config.default_focus")
    parser.add_argument("--max-terms", type=int, default=35, help="最多抽取术语数量")
    parser.add_argument("--max-pages", type=int, help="最多读取前 N 页，适合快速测试")
    parser.add_argument(
        "--pdf-backend",
        choices=["auto", "pypdf", "pdfplumber", "pymupdf"],
        default="auto",
        help="PDF 文本抽取后端",
    )
    parser.add_argument("--no-db-update", action="store_true", help="不更新 JSONL 记忆库")
    args = parser.parse_args(argv)

    config_path = resolve_config_path(args.config)
    config = load_config(config_path)
    focus = args.focus if args.focus is not None else config.get("default_focus", "")

    cmd = [
        sys.executable,
        str(SCRIPT_DIR / "paper_deep_reading.py"),
        "--config",
        str(config_path),
        "--focus",
        focus,
        "--max-terms",
        str(args.max_terms),
        "--pdf-backend",
        args.pdf_backend,
    ]
    if args.paper:
        cmd.extend(["--paper", args.paper])
    if args.out:
        cmd.extend(["--out", args.out])
    if args.data_dir:
        cmd.extend(["--data-dir", args.data_dir])
    if args.max_pages is not None:
        cmd.extend(["--max-pages", str(args.max_pages)])
    if args.no_db_update:
        cmd.append("--no-db-update")

    return subprocess.call(cmd, cwd=str(Path.cwd()))


if __name__ == "__main__":
    raise SystemExit(main())
