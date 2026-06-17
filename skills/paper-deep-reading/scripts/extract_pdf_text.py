#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""论文文本抽取工具。

支持 PDF、DOCX、TXT、Markdown。PDF 抽取会按可用依赖依次尝试：
pdfplumber -> PyMuPDF(fitz) -> pypdf。脚本目标是稳定给 Codex 提供结构化原文，
不是替代 Codex 做最终翻译和深度解读。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple


SECTION_ALIASES = {
    "abstract": [
        "abstract",
    ],
    "introduction": [
        "introduction",
        "1 introduction",
        "i introduction",
    ],
    "conclusion": [
        "conclusion",
        "conclusions",
        "conclusion and future work",
        "conclusions and future work",
        "conclusions and limitations",
        "conclusion and limitation",
    ],
    "limitations": [
        "limitation",
        "limitations",
        "limitations and future work",
    ],
    "method": [
        "method",
        "methodology",
        "proposed method",
        "approach",
        "framework",
        "model",
    ],
    "experiments": [
        "experiment",
        "experiments",
        "experimental setup",
        "experimental results",
        "evaluation",
        "results",
    ],
    "related_work": [
        "related work",
        "background",
        "preliminaries",
    ],
}


@dataclass
class PageText:
    page: int
    text: str


def normalize_text(text: str) -> str:
    """规范化空白，尽量保留段落边界。"""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[\t\f\v]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[ \u00a0]{2,}", " ", text)
    return text.strip()


def _extract_pdf_with_pdfplumber(path: Path, max_pages: Optional[int] = None) -> List[PageText]:
    import pdfplumber  # type: ignore

    pages: List[PageText] = []
    with pdfplumber.open(str(path)) as pdf:
        for i, page in enumerate(pdf.pages, start=1):
            if max_pages is not None and i > max_pages:
                break
            text = page.extract_text(x_tolerance=1, y_tolerance=3) or ""
            pages.append(PageText(page=i, text=normalize_text(text)))
    return pages


def _extract_pdf_with_fitz(path: Path, max_pages: Optional[int] = None) -> List[PageText]:
    import fitz  # type: ignore

    pages: List[PageText] = []
    doc = fitz.open(str(path))
    for i, page in enumerate(doc, start=1):
        if max_pages is not None and i > max_pages:
            break
        text = page.get_text("text") or ""
        pages.append(PageText(page=i, text=normalize_text(text)))
    doc.close()
    return pages


def _extract_pdf_with_pypdf(path: Path, max_pages: Optional[int] = None) -> List[PageText]:
    from pypdf import PdfReader  # type: ignore

    reader = PdfReader(str(path))
    pages: List[PageText] = []
    for i, page in enumerate(reader.pages, start=1):
        if max_pages is not None and i > max_pages:
            break
        text = page.extract_text() or ""
        pages.append(PageText(page=i, text=normalize_text(text)))
    return pages


def extract_pdf_pages(path: Path, backend: str = "auto", max_pages: Optional[int] = None) -> Tuple[List[PageText], List[str]]:
    """抽取 PDF 分页文本，并返回降级警告。"""
    warnings: List[str] = []
    all_backends = {
        "pypdf": ("pypdf", _extract_pdf_with_pypdf),
        "pdfplumber": ("pdfplumber", _extract_pdf_with_pdfplumber),
        "pymupdf": ("PyMuPDF", _extract_pdf_with_fitz),
    }
    # 默认优先 pypdf：速度通常明显快于 pdfplumber；如果需要更好的版面保真，
    # 可通过 CLI 指定 --backend pdfplumber。
    if backend == "auto":
        backend_order = ["pypdf", "pdfplumber", "pymupdf"]
    else:
        if backend not in all_backends:
            raise ValueError(f"未知 PDF 后端：{backend}")
        backend_order = [backend]
    backends = [all_backends[name] for name in backend_order]
    for name, func in backends:
        try:
            pages = func(path, max_pages=max_pages)
            if any(page.text.strip() for page in pages):
                page_note = f"，页数限制：{max_pages}" if max_pages is not None else ""
                warnings.append(f"PDF 文本抽取后端：{name}{page_note}")
                return pages, warnings
            warnings.append(f"{name} 未抽取到有效文本")
        except Exception as exc:  # noqa: BLE001 - 这里要收集可选依赖失败原因
            warnings.append(f"{name} 不可用或抽取失败：{exc}")
    raise RuntimeError(
        "无法从 PDF 抽取文本。请安装 pdfplumber、pymupdf 或 pypdf，"
        "或先用 OCR/其他工具转为 TXT。"
    )


def extract_docx_text(path: Path) -> Tuple[str, List[str]]:
    """读取 DOCX 文本。"""
    warnings: List[str] = []
    try:
        from docx import Document  # type: ignore
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError("读取 DOCX 需要安装 python-docx") from exc

    doc = Document(str(path))
    parts: List[str] = []
    for para in doc.paragraphs:
        text = para.text.strip()
        if text:
            parts.append(text)
    for table in doc.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cells:
                parts.append(" | ".join(cells))
    warnings.append("DOCX 文本抽取后端：python-docx")
    return normalize_text("\n".join(parts)), warnings


def read_plain_text(path: Path) -> str:
    """读取普通文本，自动尝试常见编码。"""
    for encoding in ("utf-8", "utf-8-sig", "gb18030", "latin-1"):
        try:
            return normalize_text(path.read_text(encoding=encoding))
        except UnicodeDecodeError:
            continue
    return normalize_text(path.read_text(errors="ignore"))


def find_heading_key(line: str) -> Optional[str]:
    """判断某一行是否像章节标题。"""
    cleaned = re.sub(r"^\s*(?:\d+|[IVX]+)\.?\s+", "", line.strip(), flags=re.I)
    cleaned = re.sub(r"[:：]\s*$", "", cleaned)
    lowered = cleaned.lower()
    lowered = re.sub(r"\s+", " ", lowered)
    if len(lowered) > 90:
        return None
    for key, aliases in SECTION_ALIASES.items():
        for alias in aliases:
            if lowered == alias or lowered.startswith(alias + " "):
                return key
    return None


def split_sections(text: str) -> Dict[str, str]:
    """按常见英文论文标题切分章节。"""
    sections: Dict[str, List[str]] = {}
    current: Optional[str] = None
    current_lines: List[str] = []

    def flush() -> None:
        nonlocal current, current_lines
        if current and current_lines:
            existing = sections.setdefault(current, [])
            existing.extend(current_lines)
        current_lines = []

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            if current:
                current_lines.append("")
            continue
        key = find_heading_key(line)
        if key:
            flush()
            current = key
            current_lines = []
            continue
        if current:
            current_lines.append(line)
    flush()
    return {key: normalize_text("\n".join(lines)) for key, lines in sections.items()}


def guess_title(text: str) -> str:
    """从首页前若干行猜英文标题。"""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    stop_words = (
        "abstract",
        "keywords",
        "introduction",
        "arxiv",
        "doi",
        "preprint",
        "copyright",
        "published as",
        "conference paper",
    )
    candidates: List[str] = []
    for line in lines[:80]:
        lowered = line.lower()
        if any(word in lowered for word in stop_words):
            if candidates:
                break
            continue
        if re.fullmatch(r"[\d\s.\-–—]+", line):
            continue
        if 8 <= len(line) <= 180 and sum(ch.isalpha() for ch in line) >= 6:
            candidates.append(line)
        if len(candidates) >= 3:
            break
    if not candidates:
        return "Unknown Title"
    title = candidates[0]
    if len(candidates) > 1 and not re.search(r"[.!?]$", title) and len(title) < 100:
        maybe_second = candidates[1]
        if len(title + " " + maybe_second) <= 180 and not re.search(r"@|\d{4}", maybe_second):
            title = title + " " + maybe_second
    title = re.sub(r"\b([A-Z])\s+([A-Z]{2,})\b", r"\1\2", title)
    title = re.sub(r"\s*-\s*", "-", title)
    return re.sub(r"\s+", " ", title).strip()


def guess_authors(text: str, title: str) -> List[str]:
    """用标题后、摘要前的文本猜作者行。"""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    authors: List[str] = []
    try:
        title_index = next(i for i, line in enumerate(lines) if line == title or title.startswith(line))
    except StopIteration:
        title_index = 0
    for line in lines[title_index + 1 : title_index + 12]:
        lowered = line.lower()
        if lowered.startswith("abstract") or lowered.startswith("keywords"):
            break
        if "@" in line or re.search(r"\b(university|institute|department|school|college)\b", lowered):
            continue
        if 3 <= len(line) <= 220 and sum(ch.isalpha() for ch in line) >= 3:
            authors.append(line)
    if not authors:
        return []
    joined = " ".join(authors[:3])
    parts = re.split(r"\s*,\s*|\s+and\s+|;\s*", joined)
    cleaned = [re.sub(r"\d+|\*|†|‡", "", part).strip() for part in parts]
    return [part for part in cleaned if 2 <= len(part) <= 80][:20]


def find_year(text: str) -> Optional[str]:
    years = re.findall(r"\b(20[0-3]\d|19[8-9]\d)\b", text)
    if not years:
        return None
    # 论文首页、页眉、参考文献都会有年份；取出现较早且较新的年份。
    return sorted(set(years), reverse=True)[0]


def find_doi(text: str) -> Optional[str]:
    match = re.search(r"\b10\.\d{4,9}/[-._;()/:A-Za-z0-9]+\b", text)
    if match:
        return match.group(0).rstrip(".")
    return None


def find_venue(text: str) -> Optional[str]:
    """粗略抽取会议/期刊线索，无法确定时返回 None。"""
    patterns = [
        r"Proceedings of the ([^\n]{5,120})",
        r"Published in ([^\n]{5,120})",
        r"Accepted (?:at|to|by) ([^\n]{5,120})",
        r"\b(NeurIPS|ICLR|ICML|KDD|WWW|TheWebConf|AAAI|IJCAI|CIKM|SIGIR|TKDE|TPAMI|TNNLS|Pattern Recognition|Information Fusion)\b[^\n]{0,80}",
    ]
    for pattern in patterns:
        match = re.search(pattern, text, flags=re.I)
        if match:
            return re.sub(r"\s+", " ", match.group(0)).strip()
    return None


def extract_keyword_windows(text: str, keywords: Iterable[str], window: int = 550) -> List[str]:
    """围绕关键词截取证据片段。"""
    snippets: List[str] = []
    lowered = text.lower()
    for keyword in keywords:
        start = 0
        needle = keyword.lower()
        while True:
            index = lowered.find(needle, start)
            if index < 0:
                break
            left = max(0, index - window // 2)
            right = min(len(text), index + window // 2)
            snippet = normalize_text(text[left:right])
            if snippet and snippet not in snippets:
                snippets.append(snippet)
            start = index + len(needle)
    return snippets[:12]


def extract_availability(text: str) -> Dict[str, Dict[str, Any]]:
    code_keywords = [
        "code availability",
        "the code is available",
        "source code",
        "github",
        "gitlab",
        "implementation is available",
        "available at https://github",
    ]
    data_keywords = [
        "data availability",
        "dataset availability",
        "the data is available",
        "datasets are available",
        "available at zenodo",
        "data can be obtained",
    ]
    url_pattern = r"https?://[^\s\])}>\"']+"

    def build(snippets: List[str], kind: str) -> Dict[str, Any]:
        evidence = snippets[0] if snippets else ""
        urls = re.findall(url_pattern, "\n".join(snippets))
        if urls:
            status = "论文中提供了链接"
        elif snippets:
            status = "论文中有相关声明，但未抽取到明确链接"
        else:
            status = "论文中未明确公开"
        return {
            "status": status,
            "url": urls[0] if urls else None,
            "evidence": evidence,
            "kind": kind,
        }

    code_snippets = extract_keyword_windows(text, code_keywords)
    data_snippets = extract_keyword_windows(text, data_keywords)
    return {
        "code": build(code_snippets, "code"),
        "data": build(data_snippets, "data"),
    }


def _caption_blocks(text: str, caption_prefix: str) -> List[Dict[str, Any]]:
    """抽取 Figure/Table caption，适合无 OCR 的 PDF 文本。"""
    lines = text.splitlines()
    blocks: List[Dict[str, Any]] = []
    prefix_re = re.compile(rf"^\s*(?:{caption_prefix})\.?\s*([0-9]+[a-zA-Z]?)\s*[:.\-–—]?\s*(.*)", re.I)
    for i, line in enumerate(lines):
        match = prefix_re.match(line.strip())
        if not match:
            continue
        parts = [line.strip()]
        for next_line in lines[i + 1 : i + 8]:
            stripped = next_line.strip()
            if not stripped:
                break
            if prefix_re.match(stripped):
                break
            if find_heading_key(stripped):
                break
            if len(" ".join(parts)) > 900:
                break
            parts.append(stripped)
        caption = normalize_text(" ".join(parts))
        blocks.append(
            {
                "number": match.group(1),
                "caption": caption,
                "line_index": i,
            }
        )
    return blocks


def extract_captions_from_pages(pages: List[PageText]) -> Dict[str, List[Dict[str, Any]]]:
    figures: List[Dict[str, Any]] = []
    tables: List[Dict[str, Any]] = []
    for page in pages:
        for item in _caption_blocks(page.text, r"fig(?:ure)?"):
            item["page"] = page.page
            figures.append(item)
        for item in _caption_blocks(page.text, r"table"):
            item["page"] = page.page
            tables.append(item)
    return {"figures": figures, "tables": tables}


def extract_document(path_like: str, pdf_backend: str = "auto", max_pages: Optional[int] = None) -> Dict[str, Any]:
    """抽取论文文件为结构化字典。"""
    path = Path(path_like).expanduser().resolve()
    if not path.exists():
        raise FileNotFoundError(f"论文文件不存在：{path}")

    suffix = path.suffix.lower()
    warnings: List[str] = []
    pages: List[PageText] = []

    if suffix == ".pdf":
        pages, warnings = extract_pdf_pages(path, backend=pdf_backend, max_pages=max_pages)
        full_text = normalize_text("\n\n".join(page.text for page in pages))
    elif suffix == ".docx":
        full_text, warnings = extract_docx_text(path)
        pages = [PageText(page=1, text=full_text)]
    elif suffix in {".txt", ".md", ".markdown"}:
        full_text = read_plain_text(path)
        warnings = [f"普通文本读取：{suffix}"]
        pages = [PageText(page=1, text=full_text)]
    else:
        raise ValueError(f"暂不支持的文件类型：{suffix}")

    title = guess_title(pages[0].text if pages else full_text)
    sections = split_sections(full_text)
    captions = extract_captions_from_pages(pages)
    availability = extract_availability(full_text)

    result = {
        "source_path": str(path),
        "document_type": suffix.lstrip("."),
        "basic_info": {
            "title_en": title,
            "title_zh": "",
            "authors": guess_authors(pages[0].text if pages else full_text, title),
            "year": find_year(full_text),
            "venue": find_venue(full_text),
            "venue_rank": "需人工确认",
            "doi": find_doi(full_text),
            "code_availability": availability["code"],
            "data_availability": availability["data"],
        },
        "sections": sections,
        "captions": captions,
        "pages": [asdict(page) for page in pages],
        "full_text": full_text,
        "extraction_warnings": warnings,
    }
    return result


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="抽取论文 PDF/DOCX/TXT/Markdown 的结构化文本")
    parser.add_argument("paper", help="论文文件路径")
    parser.add_argument("--out", help="输出 JSON 文件路径；不提供则打印到 stdout")
    parser.add_argument("--no-full-text", action="store_true", help="输出时省略 full_text，便于查看")
    parser.add_argument("--backend", choices=["auto", "pypdf", "pdfplumber", "pymupdf"], default="auto", help="PDF 文本抽取后端")
    parser.add_argument("--max-pages", type=int, help="最多抽取前 N 页，便于快速测试")
    args = parser.parse_args(argv)

    result = extract_document(args.paper, pdf_backend=args.backend, max_pages=args.max_pages)
    if args.no_full_text:
        result = dict(result)
        result["full_text"] = ""

    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
