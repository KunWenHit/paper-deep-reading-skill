#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""论文精读报告 Word 生成器。"""

from __future__ import annotations

import argparse
import json
import re
import tempfile
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional


def safe_filename(name: str, max_len: int = 90) -> str:
    cleaned = re.sub(r"[\\/:*?\"<>|]+", " ", name or "paper")
    cleaned = re.sub(r"\s+", "_", cleaned).strip("._ ")
    cleaned = re.sub(r"[^0-9A-Za-z_\-\u4e00-\u9fff]+", "_", cleaned)
    return (cleaned[:max_len].strip("_") or "paper")


def _require_docx():
    try:
        from docx import Document  # type: ignore
        from docx.oxml import OxmlElement  # type: ignore
        from docx.oxml.ns import qn  # type: ignore
        from docx.shared import Inches, Pt  # type: ignore
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError("生成 Word 需要安装 python-docx。可先输出 Markdown 初稿。") from exc
    return Document, OxmlElement, qn, Inches, Pt


def _set_run_font(run: Any, qn: Any, Pt: Any, size: int = 11, bold: Optional[bool] = None) -> None:
    run.font.name = "Times New Roman"
    run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    r_pr = run._element.get_or_add_rPr()
    r_fonts = r_pr.rFonts
    if r_fonts is None:
        from docx.oxml import OxmlElement  # type: ignore

        r_fonts = OxmlElement("w:rFonts")
        r_pr.append(r_fonts)
    r_fonts.set(qn("w:ascii"), "Times New Roman")
    r_fonts.set(qn("w:hAnsi"), "Times New Roman")
    r_fonts.set(qn("w:eastAsia"), "宋体")


def _set_paragraph_text(paragraph: Any, text: str, qn: Any, Pt: Any, size: int = 11, bold: Optional[bool] = None) -> None:
    run = paragraph.add_run(text)
    _set_run_font(run, qn, Pt, size=size, bold=bold)


def _configure_styles(doc: Any, qn: Any, Pt: Any) -> None:
    styles = doc.styles
    for style_name in ["Normal", "Body Text"]:
        if style_name in styles:
            style = styles[style_name]
            style.font.name = "Times New Roman"
            style.font.size = Pt(11)
            style._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    for i in range(1, 5):
        style_name = f"Heading {i}"
        if style_name in styles:
            style = styles[style_name]
            style.font.name = "Times New Roman"
            style._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")


def _add_toc(doc: Any, OxmlElement: Any, qn: Any, Pt: Any) -> None:
    heading = doc.add_heading("目录", level=1)
    for run in heading.runs:
        _set_run_font(run, qn, Pt, size=16, bold=True)

    paragraph = doc.add_paragraph()
    run = paragraph.add_run()
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = 'TOC \\o "1-3" \\h \\z \\u'
    fld_separate = OxmlElement("w:fldChar")
    fld_separate.set(qn("w:fldCharType"), "separate")
    placeholder = OxmlElement("w:t")
    placeholder.text = "请在 WPS/Word 中右键更新域以显示目录。"
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_separate)
    run._r.append(placeholder)
    run._r.append(fld_end)
    _set_run_font(run, qn, Pt)


def _add_heading(doc: Any, text: str, level: int, qn: Any, Pt: Any) -> None:
    paragraph = doc.add_heading(level=level)
    _set_paragraph_text(paragraph, text, qn, Pt, size=max(11, 18 - level * 2), bold=True)


def _add_paragraphs(doc: Any, text: Any, qn: Any, Pt: Any) -> None:
    if text is None:
        text = "未抽取到相关内容。"
    if isinstance(text, (list, tuple)):
        for item in text:
            _add_paragraphs(doc, item, qn, Pt)
        return
    text = str(text).strip()
    if not text:
        text = "未抽取到相关内容。"
    for block in re.split(r"\n{2,}", text):
        for line in block.splitlines():
            line = line.strip()
            if not line:
                continue
            paragraph = doc.add_paragraph()
            _set_paragraph_text(paragraph, line, qn, Pt)


def _add_kv_table(doc: Any, rows: Iterable[tuple[str, Any]], qn: Any, Pt: Any) -> None:
    rows = list(rows)
    table = doc.add_table(rows=max(1, len(rows)), cols=2)
    table.style = "Table Grid"
    for i, (key, value) in enumerate(rows):
        table.cell(i, 0).text = str(key)
        table.cell(i, 1).text = _stringify(value)
    for row in table.rows:
        for cell in row.cells:
            for paragraph in cell.paragraphs:
                for run in paragraph.runs:
                    _set_run_font(run, qn, Pt)


def _stringify(value: Any) -> str:
    if value is None or value == "":
        return "未明确"
    if isinstance(value, dict):
        parts = []
        for key in ["status", "url", "evidence"]:
            if value.get(key):
                parts.append(f"{key}: {value.get(key)}")
        return "\n".join(parts) if parts else json.dumps(value, ensure_ascii=False)
    if isinstance(value, list):
        return "；".join(str(item) for item in value) if value else "未明确"
    return str(value)


def _render_formula_image(formula: str, out_dir: Path) -> Optional[Path]:
    """将公式渲染成统一 DPI 的图片；失败时返回 None，正文改用自然语言说明。"""
    try:
        import matplotlib.pyplot as plt  # type: ignore
    except Exception:  # noqa: BLE001
        return None

    latex = formula.strip()
    if not latex:
        return None
    if not (latex.startswith("$") and latex.endswith("$")):
        latex = f"${latex}$"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / (safe_filename(formula[:40]) + ".png")
    try:
        fig = plt.figure(figsize=(6.2, 0.7), dpi=220)
        fig.text(0.02, 0.52, latex, fontsize=14, va="center")
        plt.axis("off")
        fig.savefig(out_path, dpi=220, bbox_inches="tight", pad_inches=0.06, transparent=True)
        plt.close(fig)
        return out_path
    except Exception:  # noqa: BLE001
        try:
            plt.close("all")
        except Exception:  # noqa: BLE001
            pass
        return None


def _add_formula_or_note(doc: Any, formula: str, note: str, qn: Any, Pt: Any, Inches: Any, temp_dir: Path) -> None:
    image = _render_formula_image(formula, temp_dir)
    if image and image.exists():
        doc.add_picture(str(image), width=Inches(5.8))
    else:
        paragraph = doc.add_paragraph()
        _set_paragraph_text(paragraph, f"公式说明：{note or '该公式需在精读时转为自然语言解释；当前环境未稳定渲染公式图片，因此未插入 LaTeX 源码。'}", qn, Pt)


def _add_term_section(doc: Any, terms: List[Dict[str, Any]], qn: Any, Pt: Any) -> None:
    if not terms:
        _add_paragraphs(doc, "未抽取到术语卡片。", qn, Pt)
        return

    table = doc.add_table(rows=1, cols=5)
    table.style = "Table Grid"
    headers = ["术语", "领域", "难度", "帮助等级", "一句话解释"]
    for i, header in enumerate(headers):
        table.cell(0, i).text = header
    for term in terms:
        cells = table.add_row().cells
        cells[0].text = f"{term.get('term_en', '')}（{term.get('term_zh', '')}）"
        cells[1].text = str(term.get("domain", ""))
        cells[2].text = str(term.get("difficulty", ""))
        cells[3].text = str(term.get("importance", ""))
        cells[4].text = str(term.get("explanation", ""))[:260]
    for row in table.rows:
        for cell in row.cells:
            for paragraph in cell.paragraphs:
                for run in paragraph.runs:
                    _set_run_font(run, qn, Pt, size=10)

    for term in terms:
        _add_heading(doc, f"{term.get('term_en', '')}（{term.get('term_zh', '')}）", 3, qn, Pt)
        _add_paragraphs(
            doc,
            [
                f"领域归类：{term.get('domain', '未明确')}；理解难度：{term.get('difficulty', '未明确')} / 5；帮助等级：{term.get('importance', '未明确')} / 5。",
                f"小白解释：{term.get('explanation', '待补充')}",
                f"数学底层直觉：{term.get('math_core', '待补充')}",
                f"公式说明：{term.get('formula_notes', '待补充')}",
                f"在本文中的作用：{term.get('role_in_paper', '待补充')}",
                f"可复用提醒：{term.get('reusable_hint', '待补充')}",
            ],
            qn,
            Pt,
        )


def _add_module_section(doc: Any, modules: List[Dict[str, Any]], qn: Any, Pt: Any) -> None:
    if not modules:
        _add_paragraphs(doc, "未自动抽取到明确模块；请根据 Method（方法）章节和 Framework 图（框架图）补全。", qn, Pt)
        return
    for idx, module in enumerate(modules, start=1):
        _add_heading(doc, f"{idx}. {module.get('module_name', '未命名模块')}", 3, qn, Pt)
        rows = [
            ("要解决什么问题", module.get("problem")),
            ("输入是什么", module.get("input")),
            ("核心操作是什么", module.get("core_operation")),
            ("输出是什么", module.get("output")),
            ("为什么有效", module.get("why_effective")),
            ("与整篇论文目标的关系", module.get("paper_role")),
        ]
        _add_kv_table(doc, rows, qn, Pt)


def create_docx_report(report: Dict[str, Any], out_path: Path | str) -> Path:
    Document, OxmlElement, qn, Inches, Pt = _require_docx()
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    doc = Document()
    _configure_styles(doc, qn, Pt)

    title = report.get("title_zh") or report.get("basic_info", {}).get("title_zh") or "论文精读报告"
    subtitle = report.get("basic_info", {}).get("title_en", "")
    _add_heading(doc, str(title), 0, qn, Pt)
    if subtitle:
        _add_paragraphs(doc, subtitle, qn, Pt)
    _add_toc(doc, OxmlElement, qn, Pt)

    info = report.get("basic_info", {})
    _add_heading(doc, "1. 论文基本信息", 1, qn, Pt)
    _add_kv_table(
        doc,
        [
            ("英文标题", info.get("title_en")),
            ("中文标题", info.get("title_zh") or report.get("title_zh")),
            ("作者", info.get("authors")),
            ("年份", info.get("year")),
            ("期刊/会议", info.get("venue")),
            ("期刊/会议等级", info.get("venue_rank", "需人工确认")),
            ("DOI", info.get("doi")),
            ("源码情况", info.get("code_availability")),
            ("数据集情况", info.get("data_availability")),
        ],
        qn,
        Pt,
    )

    sections = [
        ("2. 中文标题与一句话概括", report.get("one_sentence_summary")),
        ("3. 摘要原文翻译", report.get("abstract_translation")),
        ("4. 引言原文翻译", report.get("introduction_translation")),
        ("5. 结论原文翻译", report.get("conclusion_translation")),
        ("6. 阅读导航", report.get("reading_guide")),
        ("7. Framework 图与数据流动解读", report.get("framework_analysis")),
        ("8. Issues 与现有方法局限", report.get("issues_and_limitations")),
    ]
    for heading, content in sections:
        _add_heading(doc, heading, 1, qn, Pt)
        _add_paragraphs(doc, content, qn, Pt)

    _add_heading(doc, "9. 创新点和 Method 模块拆解", 1, qn, Pt)
    _add_module_section(doc, report.get("method_modules", []), qn, Pt)

    _add_heading(doc, "10. 专业术语分级解释", 1, qn, Pt)
    _add_term_section(doc, report.get("terms", []), qn, Pt)

    for heading, content in [
        ("11. 算法流程总结", report.get("algorithm_flow")),
        ("12. 实验设置、数据集、指标与结果", report.get("experiment_summary")),
        ("13. 源码、数据集与复现情况", report.get("reproducibility_summary")),
        ("14. 局限与启发", report.get("limitations_and_insights")),
        ("15. 本地记录数据库更新摘要", report.get("memory_update_summary")),
    ]:
        _add_heading(doc, heading, 1, qn, Pt)
        _add_paragraphs(doc, content, qn, Pt)

    formulas = report.get("formulas", []) or []
    if formulas:
        _add_heading(doc, "附录：公式图片与自然语言说明", 1, qn, Pt)
        with tempfile.TemporaryDirectory() as tmp:
            temp_dir = Path(tmp)
            for item in formulas:
                if isinstance(item, dict):
                    _add_formula_or_note(
                        doc,
                        str(item.get("formula", "")),
                        str(item.get("note", "")),
                        qn,
                        Pt,
                        Inches,
                        temp_dir,
                    )

    doc.save(str(out_path))
    return out_path


def markdown_report(report: Dict[str, Any]) -> str:
    info = report.get("basic_info", {})
    lines = [
        f"# {report.get('title_zh') or info.get('title_zh') or '论文精读报告'}",
        "",
        "## 1. 论文基本信息",
        "",
        f"- 英文标题：{info.get('title_en', '未明确')}",
        f"- 中文标题：{info.get('title_zh') or report.get('title_zh') or '待 Codex 翻译'}",
        f"- 作者：{_stringify(info.get('authors'))}",
        f"- 年份：{_stringify(info.get('year'))}",
        f"- 期刊/会议：{_stringify(info.get('venue'))}",
        f"- 期刊/会议等级：{_stringify(info.get('venue_rank', '需人工确认'))}",
        f"- DOI：{_stringify(info.get('doi'))}",
        f"- 源码情况：{_stringify(info.get('code_availability'))}",
        f"- 数据集情况：{_stringify(info.get('data_availability'))}",
        "",
    ]
    ordered = [
        ("2. 中文标题与一句话概括", "one_sentence_summary"),
        ("3. 摘要原文翻译", "abstract_translation"),
        ("4. 引言原文翻译", "introduction_translation"),
        ("5. 结论原文翻译", "conclusion_translation"),
        ("6. 阅读导航", "reading_guide"),
        ("7. Framework 图与数据流动解读", "framework_analysis"),
        ("8. Issues 与现有方法局限", "issues_and_limitations"),
        ("9. 创新点和 Method 模块拆解", "method_modules"),
        ("10. 专业术语分级解释", "terms"),
        ("11. 算法流程总结", "algorithm_flow"),
        ("12. 实验设置、数据集、指标与结果", "experiment_summary"),
        ("13. 源码、数据集与复现情况", "reproducibility_summary"),
        ("14. 局限与启发", "limitations_and_insights"),
        ("15. 本地记录数据库更新摘要", "memory_update_summary"),
    ]
    for heading, key in ordered:
        lines.extend([f"## {heading}", ""])
        value = report.get(key)
        if key == "method_modules":
            modules = value or []
            if not modules:
                lines.append("未自动抽取到明确模块；请根据 Method（方法）章节和 Framework 图（框架图）补全。")
            for module in modules:
                lines.extend(
                    [
                        f"### {module.get('module_name', '未命名模块')}",
                        "",
                        f"- 要解决什么问题：{module.get('problem', '待补充')}",
                        f"- 输入是什么：{module.get('input', '待补充')}",
                        f"- 核心操作是什么：{module.get('core_operation', '待补充')}",
                        f"- 输出是什么：{module.get('output', '待补充')}",
                        f"- 为什么有效：{module.get('why_effective', '待补充')}",
                        f"- 与整篇论文目标的关系：{module.get('paper_role', '待补充')}",
                        "",
                    ]
                )
        elif key == "terms":
            terms = value or []
            if not terms:
                lines.append("未抽取到术语卡片。")
            for term in terms:
                lines.extend(
                    [
                        f"### {term.get('term_en', '')}（{term.get('term_zh', '')}）",
                        "",
                        f"- 领域归类：{term.get('domain', '未明确')}",
                        f"- 理解难度：{term.get('difficulty', '未明确')} / 5",
                        f"- 帮助等级：{term.get('importance', '未明确')} / 5",
                        f"- 小白解释：{term.get('explanation', '待补充')}",
                        f"- 数学底层直觉：{term.get('math_core', '待补充')}",
                        f"- 公式说明：{term.get('formula_notes', '待补充')}",
                        f"- 在本文中的作用：{term.get('role_in_paper', '待补充')}",
                        f"- 可复用提醒：{term.get('reusable_hint', '待补充')}",
                        "",
                    ]
                )
        else:
            lines.append(str(value or "未抽取到相关内容。"))
            lines.append("")
    return "\n".join(lines).strip() + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="根据结构化分析 JSON 生成论文解读 Word")
    parser.add_argument("--input", required=True, help="paper_deep_reading.py 生成的 analysis JSON")
    parser.add_argument("--out", required=True, help="输出 docx 路径")
    args = parser.parse_args(argv)

    report = json.loads(Path(args.input).read_text(encoding="utf-8"))
    path = create_docx_report(report, args.out)
    print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
