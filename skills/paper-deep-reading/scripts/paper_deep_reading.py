#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""paper-deep-reading 总入口脚本。"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_DIR = SCRIPT_DIR.parent
PROJECT_ROOT = SKILL_DIR.parents[1]
DEFAULT_CONFIG_PATH = SKILL_DIR / "config" / "default_config.json"
NO_PDF_MESSAGE = "未找到论文 PDF。请将 PDF 放入当前项目或全局 papers/inbox，或使用 /paper-read <PDF路径> / $paper-deep-reading <PDF路径>。"
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from docx_writer import create_docx_report, markdown_report, safe_filename  # noqa: E402
from extract_pdf_text import extract_document, normalize_text  # noqa: E402
from figure_detector import detect_framework_figures  # noqa: E402
from memory_db import PaperReadingMemory, make_paper_id, now_iso  # noqa: E402
from term_extractor import extract_terms, write_jsonl  # noqa: E402


METRIC_PATTERNS = [
    "AUROC",
    "AUPRC",
    "AUC",
    "F1",
    "F1-score",
    "Precision",
    "Recall",
    "Accuracy",
    "ACC",
    "NMI",
    "ARI",
    "RMSE",
    "MAE",
    "SNR",
    "Delta SNR",
    "∆SNR",
]



def expand_config_path(value: str | Path) -> Path:
    """展开环境变量和用户目录，例如 %USERPROFILE%/.paper-deep-reading。"""
    raw = str(value).replace("%USERPROFILE%", str(Path.home()))
    return Path(os.path.expandvars(raw)).expanduser()


def resolve_against(value: str | Path, base: Path) -> Path:
    path = expand_config_path(value)
    if path.is_absolute():
        return path.resolve()
    return (base / path).resolve()


def is_relative_to(path: Path, base: Path) -> bool:
    try:
        path.resolve().relative_to(base.resolve())
        return True
    except ValueError:
        return False


def load_config(config_path: Optional[str | Path] = None) -> Dict[str, Any]:
    """读取配置；如果配置文件不存在，则使用内置默认值。"""
    path = Path(config_path) if config_path else DEFAULT_CONFIG_PATH
    if not path.is_absolute():
        cwd_candidate = (Path.cwd() / path).resolve()
        skill_candidate = (PROJECT_ROOT / path).resolve()
        path = cwd_candidate if cwd_candidate.exists() else skill_candidate
    if not path.exists():
        return {
            "global_mode": "auto",
            "default_focus": "",
            "default_inbox": "papers/inbox",
            "default_output_dir": "outputs/paper_deep_reading",
            "default_data_dir": "skills/paper-deep-reading/data",
            "global_home": "%USERPROFILE%/.paper-deep-reading",
            "global_inbox": "%USERPROFILE%/.paper-deep-reading/papers/inbox",
            "global_output_dir": "%USERPROFILE%/.paper-deep-reading/outputs",
            "global_data_dir": "%USERPROFILE%/.paper-deep-reading/data",
            "generate_docx": True,
            "show_chat_summary": True,
            "update_memory_db": True,
        }
    return json.loads(path.read_text(encoding="utf-8"))


def detect_call_mode(config: Dict[str, Any]) -> str:
    """根据当前工作目录判断使用项目模式还是全局模式。"""
    configured = str(config.get("global_mode", "auto")).lower().strip()
    if configured in {"project", "global"}:
        return configured
    cwd = Path.cwd().resolve()
    project_skill = PROJECT_ROOT / "skills" / "paper-deep-reading"
    if project_skill.exists() and is_relative_to(cwd, PROJECT_ROOT):
        return "project"
    return "global"


def latest_pdf_in_inbox(inbox_dir: Path) -> Optional[Path]:
    if not inbox_dir.exists():
        return None
    pdfs = [p for p in inbox_dir.glob("*.pdf") if p.is_file()]
    if not pdfs:
        return None
    return max(pdfs, key=lambda p: p.stat().st_mtime)


def unique_paths(paths: Iterable[Path]) -> List[Path]:
    seen: set[str] = set()
    result: List[Path] = []
    for path in paths:
        key = str(path.resolve()) if path.exists() else str(path.absolute())
        if key not in seen:
            seen.add(key)
            result.append(path)
    return result


def resolve_paper_argument(paper_arg: Optional[str], config: Dict[str, Any]) -> Path:
    """解析显式论文路径；未提供时按优先级寻找最新 PDF。"""
    if paper_arg:
        paper_path = expand_config_path(paper_arg)
        if not paper_path.is_absolute():
            cwd_candidate = (Path.cwd() / paper_path).resolve()
            project_candidate = (PROJECT_ROOT / paper_path).resolve()
            paper_path = cwd_candidate if cwd_candidate.exists() else project_candidate
        if not paper_path.exists():
            raise FileNotFoundError(f"论文文件不存在：{paper_path}")
        return paper_path.resolve()

    inbox_candidates = unique_paths(
        [
            (Path.cwd() / "papers" / "inbox").resolve(),
            resolve_against(config.get("default_inbox", "papers/inbox"), PROJECT_ROOT),
            resolve_against(config.get("global_inbox", "%USERPROFILE%/.paper-deep-reading/papers/inbox"), Path.cwd()),
        ]
    )
    for inbox in inbox_candidates:
        latest = latest_pdf_in_inbox(inbox)
        if latest is not None:
            return latest.resolve()
    raise FileNotFoundError(NO_PDF_MESSAGE)


def resolve_output_dir(out_arg: Optional[str], config: Dict[str, Any], mode: str) -> Path:
    if out_arg:
        return resolve_against(out_arg, Path.cwd())
    if mode == "project":
        return resolve_against(config.get("default_output_dir", "outputs/paper_deep_reading"), PROJECT_ROOT)
    return resolve_against(config.get("global_output_dir", "%USERPROFILE%/.paper-deep-reading/outputs"), Path.cwd())


def resolve_data_dir(data_arg: Optional[str], config: Dict[str, Any], mode: str) -> Path:
    if data_arg:
        return resolve_against(data_arg, Path.cwd())
    if mode == "project":
        return resolve_against(config.get("default_data_dir", "skills/paper-deep-reading/data"), PROJECT_ROOT)
    return resolve_against(config.get("global_data_dir", "%USERPROFILE%/.paper-deep-reading/data"), Path.cwd())


def ensure_runtime_dirs(out_dir: Path, data_dir: Path, config: Dict[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    data_dir.mkdir(parents=True, exist_ok=True)
    for name in ("paper_reading_memory.jsonl", "term_memory.jsonl", "module_memory.jsonl"):
        (data_dir / name).touch(exist_ok=True)
    global_inbox = resolve_against(config.get("global_inbox", "%USERPROFILE%/.paper-deep-reading/papers/inbox"), Path.cwd())
    global_inbox.mkdir(parents=True, exist_ok=True)


DATASET_NAMES = [
    "Cora",
    "Citeseer",
    "Pubmed",
    "BlogCatalog",
    "Flickr",
    "ACM",
    "Reddit",
    "Amazon",
    "Yelp",
    "T-Finance",
    "T-Social",
    "Elliptic",
    "Weibo",
    "Enron",
    "PPI",
    "ogbn-arxiv",
    "ogbn-products",
    "MNIST",
    "CIFAR",
]


def sentences(text: str, max_count: int = 12) -> List[str]:
    text = normalize_text(text)
    if not text:
        return []
    parts = re.split(r"(?<=[.!?。！？])\s+", text)
    cleaned = [part.strip() for part in parts if 20 <= len(part.strip()) <= 500]
    return cleaned[:max_count]


def first_sentences(text: str, max_count: int = 3, max_chars: int = 1200) -> str:
    picked = sentences(text, max_count=max_count)
    joined = "\n".join(picked)
    return joined[:max_chars] if joined else ""


def extract_issue_candidates(extracted: Dict[str, Any], max_items: int = 5) -> List[str]:
    haystack = "\n".join(
        [
            extracted.get("sections", {}).get("abstract", ""),
            extracted.get("sections", {}).get("introduction", ""),
            extracted.get("sections", {}).get("related_work", ""),
        ]
    )
    keywords = [
        "challenge",
        "problem",
        "however",
        "limitation",
        "limited",
        "difficult",
        "hard",
        "scarce",
        "lack",
        "ignore",
        "fail",
        "noise",
        "heterophily",
        "imbalance",
        "out-of-distribution",
    ]
    found: List[str] = []
    for sent in sentences(haystack, max_count=80):
        lowered = sent.lower()
        if any(keyword in lowered for keyword in keywords):
            found.append(sent)
        if len(found) >= max_items:
            break
    return found


def extract_limitations(extracted: Dict[str, Any], max_items: int = 5) -> List[str]:
    text = "\n".join(
        [
            extracted.get("sections", {}).get("limitations", ""),
            extracted.get("sections", {}).get("conclusion", ""),
        ]
    )
    keywords = ["limitation", "future work", "cannot", "not", "remain", "need", "only"]
    found: List[str] = []
    for sent in sentences(text, max_count=60):
        lowered = sent.lower()
        if any(keyword in lowered for keyword in keywords):
            found.append(sent)
        if len(found) >= max_items:
            break
    return found


def find_metrics(text: str) -> List[str]:
    result: List[str] = []
    for metric in METRIC_PATTERNS:
        if re.search(rf"\b{re.escape(metric)}\b", text, re.I):
            result.append(metric)
    return result


def find_datasets(text: str) -> List[str]:
    result: List[str] = []
    for name in DATASET_NAMES:
        if re.search(rf"\b{re.escape(name)}\b", text, re.I):
            result.append(name)
    # 再补充 “XXX dataset” 形式。
    for match in re.finditer(r"\b([A-Z][A-Za-z0-9_\-]{2,30})\s+dataset\b", text):
        name = match.group(1)
        if name not in result and name.lower() not in {"real", "public", "synthetic"}:
            result.append(name)
    return result[:30]


def find_baseline_snippets(text: str, max_items: int = 6) -> List[str]:
    found: List[str] = []
    for sent in sentences(text, max_count=120):
        lowered = sent.lower()
        if "baseline" in lowered or "compared with" in lowered or "compare against" in lowered or "state-of-the-art" in lowered:
            found.append(sent)
        if len(found) >= max_items:
            break
    return found


def build_framework_analysis(figures: List[Dict[str, Any]]) -> str:
    if not figures:
        return (
            "论文未提供明显整体框架图，或当前文本抽取未识别到 Framework（框架）、Overview（总览）、"
            "Pipeline（流程）、Architecture（架构）等图题。建议根据 Method（方法）章节重建流程："
            "先确认输入图/信号/文本是什么，再跟踪编码、滤波、扩散、聚合、损失约束和异常打分的顺序。"
        )

    blocks: List[str] = []
    for fig in figures:
        if not fig.get("is_framework_like") and fig.get("score", 0) < 2:
            continue
        blocks.append(
            "\n".join(
                [
                    f"候选 Figure {fig.get('figure_number')}（页码 {fig.get('page', '未知')}）：{fig.get('caption')}",
                    "数据流解读初稿：请结合原图箭头从输入开始读。先看输入数据类型，再看图中是否有 encoder（编码器）、filter（滤波器）、diffusion/denoising（扩散/去噪）、"
                    "aggregation（聚合）、loss（损失）和 scoring（打分）模块；每个箭头都要说明变量如何变化。若训练和推理路径不同，需要分别解释。",
                    f"抽取到的图周边上下文：{fig.get('context', '')[:700] or '未抽取到上下文。'}",
                ]
            )
        )
    if not blocks:
        return (
            "未检测到高置信度 Framework 图。可以优先查看 Figure 1 或 Figure 2，并按输入、模块、损失、输出四步重建方法流程。"
        )
    return "\n\n".join(blocks)


def build_method_modules(terms: List[Dict[str, Any]], figures: List[Dict[str, Any]], focus: str) -> List[Dict[str, Any]]:
    modules: List[Dict[str, Any]] = []
    method_domains = {"图异常检测", "图信号处理", "谱图理论", "扩散模型", "图神经网络", "聚类", "对比学习", "OOD", "LLM+Graph", "优化算法"}
    selected = [
        term
        for term in terms
        if term.get("domain") in method_domains and int(term.get("importance", 0)) >= 4
    ][:6]
    for term in selected:
        name = f"{term.get('term_en')}（{term.get('term_zh')}）"
        domain = term.get("domain", "通用机器学习")
        modules.append(
            {
                "module_name": name,
                "problem": f"该模块通常用于解决与{domain}相关的核心建模问题；需结合论文 Method（方法）章节补充具体 Issue。",
                "input": "输入通常来自原始图、节点属性、图信号、文本表示或上一层模块输出；需根据公式和 Framework 图确认。",
                "core_operation": term.get("math_core") or "核心操作需根据论文公式和图中箭头补全。",
                "output": "输出通常是节点表示、去噪结果、滤波后信号、异常分数或训练损失。",
                "why_effective": term.get("explanation") or "需根据论文实验和消融补充为什么有效。",
                "paper_role": term.get("role_in_paper") or f"该模块与用户关注方向 {focus or '未指定'} 相关。",
                "reusable_hint": term.get("reusable_hint"),
            }
        )
    if not modules and figures:
        modules.append(
            {
                "module_name": "Framework Reconstruction（框架流程重建）",
                "problem": "当前脚本检测到候选框架图，但无法直接读取图中箭头和模块细节。",
                "input": "候选图 caption 和同页上下文。",
                "core_operation": "人工或 Codex 需要按图中箭头重建输入、模块、中间表示、损失和输出。",
                "output": "完整 Method（方法）模块拆解。",
                "why_effective": "框架图通常压缩了论文最核心的数据流，是理解方法的最快入口。",
                "paper_role": "用于把论文从摘要式总结推进到机制级精读。",
                "reusable_hint": "未来遇到只有 caption 但无 OCR 图中文字的论文，也可先用 caption 定位图号，再人工查看图。",
            }
        )
    return modules


def build_issues_text(issues: List[str], limitations: List[str]) -> str:
    issue_lines = issues or ["待 Codex 根据 Abstract（摘要）和 Introduction（引言）补全本文真正要解决的 Issues。"]
    limitation_lines = limitations or ["待 Codex 根据 Related Work（相关工作）和 Conclusion（结论）补全现有方法局限。"]
    lines = ["Issues："]
    for i, issue in enumerate(issue_lines[:5], start=1):
        lines.append(f"{_circled(i)} {issue}")
    lines.append("")
    lines.append("现有方法局限：")
    for i, limitation in enumerate(limitation_lines[:5], start=1):
        lines.append(f"{_circled(i)} {limitation}")
    lines.append("")
    lines.append("总结：这部分需要把论文动机串起来，说明为什么旧方法不足以解决上述问题，以及新方法为什么有必要。")
    return "\n".join(lines)


def _circled(i: int) -> str:
    chars = "①②③④⑤⑥⑦⑧⑨"
    return chars[i - 1] if 1 <= i <= len(chars) else f"{i}."


def build_algorithm_flow(modules: List[Dict[str, Any]]) -> str:
    if not modules:
        return (
            "算法流程初稿：1. 读取输入数据；2. 构造图/特征/信号表示；3. 进入核心编码或滤波模块；"
            "4. 计算训练损失；5. 推理阶段输出异常分数或预测结果。需根据论文 Algorithm（算法）和公式补全每一步变量变化。"
        )
    lines = ["算法流程初稿："]
    for i, module in enumerate(modules, start=1):
        lines.append(
            f"{i}. {module.get('module_name')}：输入为{module.get('input')}；核心变化是{module.get('core_operation')}；输出为{module.get('output')}。"
        )
    lines.append("如果论文区分 training（训练）和 inference（推理），最终报告必须分开写两条路径，并解释损失函数分别约束哪些模块。")
    return "\n".join(lines)


def build_experiment_summary(extracted: Dict[str, Any], full_text: str) -> str:
    info = extracted.get("basic_info", {})
    metrics = find_metrics(full_text)
    datasets = find_datasets(full_text)
    baselines = find_baseline_snippets(full_text)
    lines = [
        f"发表年份：{info.get('year') or '未明确'}",
        f"期刊/会议：{info.get('venue') or '未明确'}",
        f"期刊/会议等级：{info.get('venue_rank') or '需人工确认'}",
        f"数据集名称：{', '.join(datasets) if datasets else '未自动识别，需根据实验表格确认'}",
        f"检测指标：{', '.join(metrics) if metrics else '未自动识别，需根据实验设置确认'}",
        "任务类型：需根据论文实验设置确认，例如 node anomaly detection（节点异常检测）、graph anomaly detection（图级异常检测）、clustering（聚类）或 signal denoising（信号去噪）。",
    ]
    if baselines:
        lines.append("Baseline（基线方法）相关原文线索：")
        lines.extend(f"- {item}" for item in baselines)
    else:
        lines.append("Baseline（基线方法）：未自动识别，需根据实验表格和 compared methods（对比方法）段落确认。")
    lines.append("主要实验结论：需结合主结果表、消融实验、参数敏感性和可视化结果补全。")
    return "\n".join(lines)


def build_repro_summary(info: Dict[str, Any], datasets: List[str], metrics: List[str]) -> str:
    code = info.get("code_availability", {}) or {}
    data = info.get("data_availability", {}) or {}
    return "\n".join(
        [
            f"是否公开源码：{code.get('status', '论文中未明确公开')}",
            f"源码链接或申请方式：{code.get('url') or '论文中未明确公开'}",
            f"源码证据：{code.get('evidence') or '未抽取到明确证据'}",
            f"是否公开数据集：{data.get('status', '论文中未明确公开')}",
            f"数据集链接或申请方式：{data.get('url') or '论文中未明确公开'}",
            f"已识别数据集：{', '.join(datasets) if datasets else '未自动识别'}",
            f"已识别指标：{', '.join(metrics) if metrics else '未自动识别'}",
        ]
    )


def make_report(extracted: Dict[str, Any], focus: str, out_dir: Path, max_terms: int) -> Dict[str, Any]:
    full_text = extracted.get("full_text", "")
    info = extracted.get("basic_info", {})
    figures = detect_framework_figures(extracted)
    terms = extract_terms(full_text, focus=focus, max_terms=max_terms)
    issues = extract_issue_candidates(extracted)
    limitations = extract_limitations(extracted)
    modules = build_method_modules(terms, figures, focus)
    metrics = find_metrics(full_text)
    datasets = find_datasets(full_text)

    title_en = info.get("title_en") or "Unknown Title"
    title_zh = info.get("title_zh") or f"待 Codex 翻译：{title_en}"
    abstract = extracted.get("sections", {}).get("abstract", "")
    introduction = extracted.get("sections", {}).get("introduction", "")
    conclusion = extracted.get("sections", {}).get("conclusion", "")

    report = {
        "title_zh": title_zh,
        "basic_info": {**info, "title_zh": title_zh},
        "focus": focus,
        "one_sentence_summary": (
            "一句话概括初稿："
            + (first_sentences(abstract, 1, 360) or "待 Codex 根据摘要和问题设定总结这篇论文到底解决什么问题。")
        ),
        "abstract_translation": "【待 Codex 忠实翻译 Abstract（摘要）】\n\n原文摘录：\n" + (abstract or "未抽取到 Abstract（摘要）。"),
        "introduction_translation": "【待 Codex 忠实翻译 Introduction（引言）】\n\n原文摘录：\n" + (first_sentences(introduction, 8, 2200) or "未抽取到 Introduction（引言）。"),
        "conclusion_translation": "【待 Codex 忠实翻译 Conclusion（结论）】\n\n原文摘录：\n" + (conclusion or "未抽取到 Conclusion（结论）。"),
        "reading_guide": (
            "建议阅读顺序：1. 先读 Abstract（摘要）和问题设定，确定论文解决的核心矛盾；"
            "2. 再看 Framework/Overview/Pipeline 图（框架/总览/流程图），按箭头追踪数据如何变化；"
            "3. 再读 Method（方法）里的核心模块，区分输入、操作、输出和损失；"
            "4. 然后读术语和公式，理解数学直觉；"
            "5. 最后看实验、源码、数据集和局限。"
        ),
        "framework_analysis": build_framework_analysis(figures),
        "framework_figures": figures,
        "issues": issues,
        "limitations": limitations,
        "issues_and_limitations": build_issues_text(issues, limitations),
        "method_modules": modules,
        "terms": terms,
        "algorithm_flow": build_algorithm_flow(modules),
        "experiment_summary": build_experiment_summary(extracted, full_text),
        "reproducibility_summary": build_repro_summary(info, datasets, metrics),
        "limitations_and_insights": "\n".join(
            [
                "局限初稿：",
                *(f"- {item}" for item in (limitations or ["未自动识别，需要根据 Conclusion（结论）和 Limitation（局限）章节确认。"])),
                "",
                f"对用户当前研究方向（{focus or '未指定'}）的启发：请从问题设定、模块设计、异常分数、数据集迁移、频谱/扩散/LLM+Graph 机制中提炼可复用思路。",
            ]
        ),
        "memory_update_summary": "数据库尚未更新。",
        "created_at": now_iso(),
        "outputs": {},
    }
    return report


def update_memory(report: Dict[str, Any], data_dir: Path) -> Dict[str, Any]:
    db = PaperReadingMemory(data_dir)
    info = report.get("basic_info", {})
    title_en = info.get("title_en") or "Unknown Title"
    paper_id = make_paper_id(title_en, info.get("year"), info.get("doi"))

    reminders = db.generate_reminders(
        report.get("terms", []),
        report.get("method_modules", []),
        report.get("issues", []),
    )
    paper_record = {
        "record_type": "paper",
        "paper_id": paper_id,
        "title_en": title_en,
        "title_zh": info.get("title_zh") or report.get("title_zh"),
        "authors": info.get("authors", []),
        "year": info.get("year"),
        "venue": info.get("venue"),
        "venue_rank": info.get("venue_rank", "需人工确认"),
        "doi": info.get("doi"),
        "code_availability": info.get("code_availability", {}),
        "data_availability": info.get("data_availability", {}),
        "core_issues": report.get("issues", []),
        "method_modules": report.get("method_modules", []),
        "datasets": find_datasets(report.get("_full_text_for_memory", "")),
        "metrics": find_metrics(report.get("_full_text_for_memory", "")),
        "limitations": report.get("limitations", []),
        "reusable_hints": reminders,
        "created_at": now_iso(),
    }
    paper_added = db.add_paper(paper_record)
    term_count = db.add_terms(report.get("terms", []), paper_id=paper_id, title_en=title_en)
    module_count = db.add_modules(report.get("method_modules", []), paper_id=paper_id, title_en=title_en)

    report["memory_update_summary"] = "\n".join(
        [
            f"paper_id：{paper_id}",
            f"论文记录：{'新增' if paper_added else '已存在，未重复写入'}",
            f"新增术语记录：{term_count}",
            f"新增模块记录：{module_count}",
            "关联提醒：",
            *(f"- {item}" for item in (reminders or ["暂无历史关联提醒。"])),
        ]
    )
    report["related_reminders"] = reminders
    return report


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def run_pipeline(
    paper: str,
    focus: str,
    out_dir: Path,
    data_dir: Path,
    max_terms: int,
    update_db: bool = True,
    pdf_backend: str = "auto",
    max_pages: Optional[int] = None,
    generate_docx: bool = True,
) -> Dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    extracted = extract_document(paper, pdf_backend=pdf_backend, max_pages=max_pages)
    title_en = extracted.get("basic_info", {}).get("title_en") or Path(paper).stem
    base_name = safe_filename(title_en)

    extraction_path = out_dir / f"{base_name}_extraction.json"
    write_json(extraction_path, extracted)

    terms = extract_terms(extracted.get("full_text", ""), focus=focus, max_terms=max_terms)
    terms_path = out_dir / f"{base_name}_terms.jsonl"
    write_jsonl(terms, terms_path)

    report = make_report(extracted, focus=focus, out_dir=out_dir, max_terms=max_terms)
    report["_full_text_for_memory"] = extracted.get("full_text", "")
    if update_db:
        report = update_memory(report, data_dir)
    else:
        report["memory_update_summary"] = "用户选择不更新本地记录数据库。"
    report.pop("_full_text_for_memory", None)

    analysis_path = out_dir / f"{base_name}_analysis.json"
    markdown_path = out_dir / f"{base_name}_论文解读.md"
    docx_path = out_dir / f"{base_name}_论文解读.docx"

    report["outputs"] = {
        "extraction_json": str(extraction_path),
        "terms_jsonl": str(terms_path),
        "analysis_json": str(analysis_path),
        "markdown": str(markdown_path),
        "docx": str(docx_path),
    }
    write_json(analysis_path, report)
    markdown_path.write_text(markdown_report(report), encoding="utf-8")

    if generate_docx:
        try:
            create_docx_report(report, docx_path)
        except Exception as exc:  # noqa: BLE001
            report["outputs"]["docx"] = None
            report["outputs"]["docx_error"] = str(exc)
            write_json(analysis_path, report)
    else:
        report["outputs"]["docx"] = None
        report["outputs"]["docx_error"] = "配置 generate_docx=false，已跳过 Word 文档生成。"
        write_json(analysis_path, report)

    return report


def console_summary(report: Dict[str, Any]) -> str:
    info = report.get("basic_info", {})
    terms = report.get("terms", [])[:10]
    modules = report.get("method_modules", [])[:5]
    outputs = report.get("outputs", {})
    lines = [
        f"中文标题：{info.get('title_zh') or report.get('title_zh')}",
        f"英文标题：{info.get('title_en')}",
        "",
        f"一句话概括：{report.get('one_sentence_summary')}",
        "",
        "Framework 图流程解说：",
        str(report.get("framework_analysis", ""))[:1200],
        "",
        "Issues：",
        *(f"- {item}" for item in (report.get("issues") or ["待 Codex 补全"])),
        "",
        "Method 模块拆解：",
        *(f"- {module.get('module_name')}: {module.get('problem')}" for module in modules),
        "",
        "核心术语列表：",
        *(f"- {term.get('term_en')}（{term.get('term_zh')}）：{term.get('domain')}，帮助等级 {term.get('importance')}/5" for term in terms),
        "",
        "源码/数据集/指标：",
        str(report.get("reproducibility_summary", "")),
        "",
        f"Word 文档路径：{outputs.get('docx') or '未生成，原因：' + str(outputs.get('docx_error', '未知'))}",
        f"Markdown 初稿路径：{outputs.get('markdown')}",
        f"结构化分析路径：{outputs.get('analysis_json')}",
    ]
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="自动精读论文，生成 Word 解读文档，并更新 JSONL 记忆库。"
    )
    parser.add_argument("--paper", help="论文 PDF/DOCX/TXT/Markdown 路径；不传则自动读取 inbox 最新 PDF")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG_PATH), help="默认配置 JSON 路径")
    parser.add_argument("--focus", help="研究关注方向；不传则读取配置默认值")
    parser.add_argument("--out", help="输出目录；不传则按 project/global 模式自动选择")
    parser.add_argument("--data-dir", help="记忆库目录；不传则按 project/global 模式自动选择")
    parser.add_argument("--max-terms", type=int, default=35, help="最多抽取术语数量")
    parser.add_argument("--no-db-update", action="store_true", help="不更新本地 data/*.jsonl 记忆库")
    parser.add_argument("--pdf-backend", choices=["auto", "pypdf", "pdfplumber", "pymupdf"], default="auto", help="PDF 文本抽取后端")
    parser.add_argument("--max-pages", type=int, help="最多读取前 N 页，适合快速测试")
    args = parser.parse_args(argv)

    config = load_config(args.config)
    mode = detect_call_mode(config)
    try:
        paper_path = resolve_paper_argument(args.paper, config)
    except FileNotFoundError as exc:
        print(str(exc), file=sys.stderr)
        print("未提供论文路径：可使用 $paper-deep-reading <PDF路径>，或将 PDF 放入 inbox 后运行 $paper-deep-reading。", file=sys.stderr)
        return 2

    focus = args.focus if args.focus is not None else config.get("default_focus", "")
    out_dir = resolve_output_dir(args.out, config, mode)
    data_dir = resolve_data_dir(args.data_dir, config, mode)
    ensure_runtime_dirs(out_dir, data_dir, config)
    update_memory_enabled = bool(config.get("update_memory_db", True)) and not args.no_db_update
    generate_docx = bool(config.get("generate_docx", True))

    print(f"[paper-deep-reading] Mode: {mode}")
    print(f"[paper-deep-reading] Using paper: {paper_path}")
    print(f"[paper-deep-reading] Focus: {focus}")
    print(f"[paper-deep-reading] Output dir: {out_dir}")
    print(f"[paper-deep-reading] Memory DB dir: {data_dir}")
    print(f"[paper-deep-reading] Memory DB: {'enabled' if update_memory_enabled else 'disabled'}")
    print("[paper-deep-reading] Invocation hint: $paper-deep-reading <PDF路径> or $paper-deep-reading; /paper-read is a compatible shortcut when supported.")

    report = run_pipeline(
        paper=str(paper_path),
        focus=focus,
        out_dir=out_dir,
        data_dir=data_dir,
        max_terms=args.max_terms,
        update_db=update_memory_enabled,
        pdf_backend=args.pdf_backend,
        max_pages=args.max_pages,
        generate_docx=generate_docx,
    )
    if config.get("show_chat_summary", True):
        print(console_summary(report))
    else:
        print(json.dumps(report.get("outputs", {}), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
