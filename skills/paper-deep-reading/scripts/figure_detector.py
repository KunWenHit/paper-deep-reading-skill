#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Framework/Overview/Pipeline 图候选检测。"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional


FIGURE_KEYWORDS = [
    "framework",
    "overview",
    "pipeline",
    "architecture",
    "method",
    "model",
    "workflow",
    "flowchart",
    "process",
    "schema",
    "schematic",
    "proposed",
    "overall",
    "illustration",
]

IMPORTANT_EARLY_FIGURES = {"1", "1a", "2", "2a"}


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def _context_from_pages(pages: List[Dict[str, Any]], page_no: Optional[int], caption: str) -> str:
    """从同页文本中截取 caption 周边上下文。"""
    if page_no is None:
        return ""
    page_text = ""
    for page in pages:
        if int(page.get("page", -1)) == int(page_no):
            page_text = page.get("text", "")
            break
    if not page_text:
        return ""
    cap_start = page_text.lower().find(caption[:80].lower())
    if cap_start < 0:
        cap_start = 0
    left = max(0, cap_start - 700)
    right = min(len(page_text), cap_start + len(caption) + 900)
    return normalize(page_text[left:right])


def _score_caption(number: str, caption: str) -> Dict[str, Any]:
    lowered = caption.lower()
    matched = [kw for kw in FIGURE_KEYWORDS if kw in lowered]
    score = len(matched) * 3
    if number.lower() in IMPORTANT_EARLY_FIGURES:
        score += 2
    if re.search(r"\b(input|output|module|encoder|decoder|training|inference|loss|score)\b", lowered):
        score += 2
    if re.search(r"\b(a\)|\(a\)|b\)|\(b\)|c\)|\(c\))", caption, flags=re.I):
        score += 1
    return {
        "score": score,
        "matched_keywords": matched,
        "is_framework_like": score >= 3,
    }


def detect_framework_figures(extracted_or_text: Any, max_candidates: int = 8) -> List[Dict[str, Any]]:
    """返回候选框架图，优先使用 extract_pdf_text.py 的结构化结果。"""
    if isinstance(extracted_or_text, dict):
        captions = extracted_or_text.get("captions", {}).get("figures", [])
        pages = extracted_or_text.get("pages", [])
    else:
        captions = _captions_from_text(str(extracted_or_text))
        pages = [{"page": 1, "text": str(extracted_or_text)}]

    candidates: List[Dict[str, Any]] = []
    for item in captions:
        number = str(item.get("number", "")).strip()
        caption = normalize(item.get("caption", ""))
        if not caption:
            continue
        scoring = _score_caption(number, caption)
        page_no = item.get("page")
        candidates.append(
            {
                "figure_number": number,
                "page": page_no,
                "caption": caption,
                "context": _context_from_pages(pages, page_no, caption),
                **scoring,
            }
        )

    candidates.sort(key=lambda x: (x["is_framework_like"], x["score"]), reverse=True)
    return candidates[:max_candidates]


def _captions_from_text(text: str) -> List[Dict[str, Any]]:
    lines = text.splitlines()
    captions: List[Dict[str, Any]] = []
    pattern = re.compile(r"^\s*fig(?:ure)?\.?\s*([0-9]+[a-zA-Z]?)\s*[:.\-–—]?\s*(.*)", re.I)
    for i, line in enumerate(lines):
        match = pattern.match(line.strip())
        if not match:
            continue
        parts = [line.strip()]
        for next_line in lines[i + 1 : i + 8]:
            stripped = next_line.strip()
            if not stripped or pattern.match(stripped):
                break
            if len(" ".join(parts)) > 900:
                break
            parts.append(stripped)
        captions.append({"number": match.group(1), "caption": normalize(" ".join(parts)), "page": None})
    return captions


def load_input(path: Path) -> Any:
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        return json.loads(text)
    return text


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="检测论文中的 Framework/Overview/Pipeline 图候选")
    parser.add_argument("input", help="extract_pdf_text.py 输出的 JSON，或纯文本文件")
    parser.add_argument("--out", help="输出 JSON 文件路径；不提供则打印到 stdout")
    parser.add_argument("--max", type=int, default=8, help="最多输出候选图数量")
    args = parser.parse_args(argv)

    candidates = detect_framework_figures(load_input(Path(args.input)), max_candidates=args.max)
    text = json.dumps(candidates, ensure_ascii=False, indent=2)
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
