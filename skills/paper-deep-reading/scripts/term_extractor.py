#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""论文术语抽取与术语卡片初稿生成。"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple


KNOWN_TERMS: Dict[str, Dict[str, str]] = {
    "Graph Anomaly Detection": {"zh": "图异常检测", "domain": "图异常检测"},
    "Graph Signal Processing": {"zh": "图信号处理", "domain": "图信号处理"},
    "Graph Signal Denoising": {"zh": "图信号去噪", "domain": "图信号处理"},
    "Graph Fourier Transform": {"zh": "图傅里叶变换", "domain": "谱图理论"},
    "Graph Laplacian": {"zh": "图拉普拉斯矩阵", "domain": "谱图理论"},
    "Spectral Filtering": {"zh": "谱域滤波", "domain": "谱域方法"},
    "Low-pass Filter": {"zh": "低通滤波器", "domain": "图信号处理"},
    "High-pass Filter": {"zh": "高通滤波器", "domain": "图信号处理"},
    "Band-pass Filter": {"zh": "带通滤波器", "domain": "图信号处理"},
    "Graph Neural Network": {"zh": "图神经网络", "domain": "图神经网络"},
    "Message Passing": {"zh": "消息传递", "domain": "图神经网络"},
    "Graph Convolutional Network": {"zh": "图卷积网络", "domain": "图神经网络"},
    "Graph Attention Network": {"zh": "图注意力网络", "domain": "图神经网络"},
    "Diffusion Model": {"zh": "扩散模型", "domain": "扩散模型"},
    "Forward Diffusion": {"zh": "前向扩散", "domain": "扩散模型"},
    "Reverse Denoising": {"zh": "反向去噪", "domain": "扩散模型"},
    "Denoising Score Matching": {"zh": "去噪分数匹配", "domain": "扩散模型"},
    "Contrastive Learning": {"zh": "对比学习", "domain": "对比学习"},
    "Out-of-Distribution": {"zh": "分布外", "domain": "OOD"},
    "Domain Generalization": {"zh": "域泛化", "domain": "OOD"},
    "Environment Inference": {"zh": "环境推断", "domain": "OOD"},
    "Invariant Learning": {"zh": "不变性学习", "domain": "OOD"},
    "Spectral Clustering": {"zh": "谱聚类", "domain": "聚类"},
    "Multi-view Clustering": {"zh": "多视图聚类", "domain": "聚类"},
    "Matrix Factorization": {"zh": "矩阵分解", "domain": "优化算法"},
    "Large Language Model": {"zh": "大语言模型", "domain": "LLM+Graph"},
    "Prompt Tuning": {"zh": "提示调优", "domain": "LLM+Graph"},
    "Text-rich Graph": {"zh": "文本丰富图", "domain": "LLM+Graph"},
    "Anomaly Score": {"zh": "异常分数", "domain": "图异常检测"},
    "AUROC": {"zh": "受试者工作特征曲线下面积", "domain": "检测指标"},
    "AUPRC": {"zh": "精确率-召回率曲线下面积", "domain": "检测指标"},
    "F1-score": {"zh": "F1 分数", "domain": "检测指标"},
}


DOMAIN_KEYWORDS: Dict[str, List[str]] = {
    "图异常检测": ["anomaly", "outlier", "fraud", "abnormal", "anomalous", "suspicious"],
    "图信号处理": ["graph signal", "denoising", "smoothness", "filter", "wavelet", "trend"],
    "谱图理论": ["laplacian", "eigen", "spectral", "fourier", "frequency", "spectrum"],
    "扩散模型": ["diffusion", "denoising", "noise", "score matching", "reverse process", "ddpm"],
    "图神经网络": ["gnn", "graph neural", "message passing", "aggregation", "encoder", "attention"],
    "聚类": ["clustering", "cluster", "k-means", "multi-view", "partition"],
    "对比学习": ["contrastive", "positive pair", "negative pair", "augmentation"],
    "OOD": ["out-of-distribution", "domain", "environment", "generalization", "invariant"],
    "LLM+Graph": ["large language model", "llm", "prompt", "text-rich", "language model"],
    "优化算法": ["loss", "regularization", "optimization", "matrix factorization", "gradient"],
    "检测指标": ["auroc", "auprc", "f1", "precision", "recall", "accuracy", "auc"],
}


ZH_BY_KEYWORD = [
    ("anomaly", "异常"),
    ("detection", "检测"),
    ("graph", "图"),
    ("signal", "信号"),
    ("diffusion", "扩散"),
    ("denoising", "去噪"),
    ("spectral", "谱域"),
    ("filter", "滤波器"),
    ("clustering", "聚类"),
    ("contrastive", "对比"),
    ("learning", "学习"),
    ("encoder", "编码器"),
    ("decoder", "解码器"),
    ("score", "分数"),
    ("sampling", "采样"),
    ("loss", "损失"),
    ("regularization", "正则化"),
    ("homophily", "同配性"),
    ("heterophily", "异配性"),
    ("out-of-distribution", "分布外"),
    ("prompt", "提示"),
]


def normalize_term(term: str) -> str:
    term = re.sub(r"[_\-]+", " ", term)
    term = re.sub(r"\s+", " ", term)
    return term.strip(" .,:;()[]{}")


def read_text_or_json(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        data = json.loads(text)
        if isinstance(data, dict):
            return data.get("full_text") or "\n".join(
                str(v) for v in data.get("sections", {}).values()
            )
    return text


def _known_term_counts(text: str) -> Counter[str]:
    lowered = text.lower()
    counts: Counter[str] = Counter()
    for term in KNOWN_TERMS:
        count = len(re.findall(rf"\b{re.escape(term.lower())}\b", lowered))
        if count:
            counts[term] += count
    aliases = {
        "GAD": "Graph Anomaly Detection",
        "GSP": "Graph Signal Processing",
        "GNN": "Graph Neural Network",
        "GCN": "Graph Convolutional Network",
        "GAT": "Graph Attention Network",
        "LLM": "Large Language Model",
    }
    for alias, full in aliases.items():
        count = len(re.findall(rf"\b{re.escape(alias)}s?\b", text))
        if count:
            counts[full] += count
    return counts


def _capitalized_phrase_counts(text: str) -> Counter[str]:
    """抽取像方法名/模块名的英文短语。"""
    phrase_re = re.compile(
        r"\b(?:[A-Z][A-Za-z0-9]+|[A-Z]{2,})(?:[-\s]+(?:[A-Z][A-Za-z0-9]+|[a-z]+|[A-Z]{2,})){1,5}\b"
    )
    counts: Counter[str] = Counter()
    banned = {
        "This paper",
        "In this",
        "The proposed",
        "Related Work",
        "Experimental Results",
        "Table",
        "Figure",
    }
    for match in phrase_re.finditer(text):
        term = normalize_term(match.group(0))
        if len(term) < 5 or len(term) > 80:
            continue
        if any(term.startswith(item) for item in banned):
            continue
        if re.search(r"\b(?:Figure|Table|Section|Algorithm|Equation)\b", term):
            continue
        if _looks_domain_relevant(term):
            counts[term] += 1
    return counts


def _acronym_counts(text: str) -> Counter[str]:
    counts: Counter[str] = Counter()
    for match in re.finditer(r"\b[A-Z][A-Z0-9]{2,8}\b", text):
        acronym = match.group(0)
        if acronym in {"PDF", "IEEE", "ACM", "USA", "URL", "DOI"}:
            continue
        counts[acronym] += 1
    return counts


def _looks_domain_relevant(term: str) -> bool:
    lowered = term.lower()
    return any(keyword in lowered for words in DOMAIN_KEYWORDS.values() for keyword in words)


def classify_domain(term: str, context: str = "") -> str:
    if term in KNOWN_TERMS:
        return KNOWN_TERMS[term]["domain"]
    haystack = f"{term} {context}".lower()
    scores: Dict[str, int] = {}
    for domain, keywords in DOMAIN_KEYWORDS.items():
        scores[domain] = sum(1 for keyword in keywords if keyword in haystack)
    best_domain, best_score = max(scores.items(), key=lambda item: item[1])
    return best_domain if best_score > 0 else "通用机器学习"


def translate_term(term: str) -> str:
    if term in KNOWN_TERMS:
        return KNOWN_TERMS[term]["zh"]
    if re.fullmatch(r"[A-Z0-9]{2,8}", term):
        return f"{term}（缩写，需结合论文定义确认）"
    lowered = term.lower()
    pieces = [zh for key, zh in ZH_BY_KEYWORD if key in lowered]
    if pieces:
        # 去重但保持顺序。
        deduped: List[str] = []
        for piece in pieces:
            if piece not in deduped:
                deduped.append(piece)
        return "".join(deduped)
    return "待人工确认中文译名"


def estimate_difficulty(domain: str, term: str) -> int:
    base = {
        "检测指标": 2,
        "图异常检测": 3,
        "图神经网络": 3,
        "聚类": 3,
        "对比学习": 3,
        "OOD": 4,
        "图信号处理": 4,
        "谱图理论": 5,
        "扩散模型": 5,
        "LLM+Graph": 3,
        "优化算法": 4,
    }.get(domain, 3)
    if re.search(r"laplacian|fourier|score matching|diffusion|spectral", term, re.I):
        base = max(base, 4)
    return min(5, max(1, base))


def estimate_importance(term: str, count: int, focus: str, domain: str) -> int:
    score = 2
    if count >= 3:
        score += 1
    if count >= 8:
        score += 1
    focus_lower = focus.lower()
    if focus and any(word in focus_lower for word in [domain.lower(), term.lower()]):
        score += 1
    if term in KNOWN_TERMS:
        score += 1
    if domain in {"图异常检测", "扩散模型", "图信号处理", "谱图理论", "OOD", "LLM+Graph"}:
        score += 1
    return min(5, max(1, score))


def explanation_for(domain: str, term_en: str, term_zh: str, importance: int) -> Tuple[str, str, str, str]:
    """按领域生成术语解释初稿。"""
    if domain == "图异常检测":
        explanation = (
            f"{term_en}（{term_zh}）关注在图结构里找“不合群”的节点、边或子图。"
            "直觉上，它不仅看单个样本的属性是否奇怪，还看它和邻居的连接方式是否违背正常模式。"
        )
        math_core = "常见数学核心是把节点属性矩阵 X 和邻接矩阵 A 一起建模，学习正常节点的表示或重构规律，再用偏差作为异常信号。"
        role = "在本文中通常承担问题定义、异常分数设计或实验任务定义的作用。"
    elif domain in {"图信号处理", "谱图理论"}:
        explanation = (
            f"{term_en}（{term_zh}）把图上的节点特征看成一组信号。"
            "如果相连节点的信号变化平缓，通常被理解为低频；如果相邻节点差异很大，就更像高频。"
        )
        math_core = "核心数学通常来自 Graph Laplacian（图拉普拉斯矩阵）的特征分解，用特征向量当图上的“频率基”，再在频域设计滤波或平滑操作。"
        role = "在本文中通常用于解释模型如何区分平滑正常模式与突变异常模式。"
    elif domain == "扩散模型":
        explanation = (
            f"{term_en}（{term_zh}）可以理解为“先逐步加噪声，再学习如何一步步去噪”。"
            "模型通过恢复被污染的数据来学习正常数据分布，因此异常样本往往更难被恢复。"
        )
        math_core = "数学底层通常是马尔可夫噪声过程和反向去噪过程：前向过程 q 逐步加噪，反向模型 p_theta 学习从噪声状态还原数据。"
        role = "在本文中通常用于构造生成式正常模式建模、去噪重构或异常打分。"
    elif domain == "图神经网络":
        explanation = (
            f"{term_en}（{term_zh}）通过邻居聚合更新节点表示。"
            "大白话说，一个节点会反复听邻居传来的信息，再把自己的属性和邻居信息融合成新的表示。"
        )
        math_core = "常见形式是 H^{l+1}=sigma(AH^lW)，其中 A 控制邻居传播，W 是可学习权重，sigma 是非线性函数。"
        role = "在本文中通常负责把图结构和节点属性编码为可用于检测、重构或分类的表示。"
    elif domain == "OOD":
        explanation = (
            f"{term_en}（{term_zh}）关注训练分布和测试分布不一致时模型是否还能可靠工作。"
            "它强调不要只记住某个数据集里的偶然模式，而要抓住跨环境稳定的规律。"
        )
        math_core = "常见数学思想是把数据划分为多个环境，约束模型学习在不同环境中都稳定有效的表示或预测关系。"
        role = "在本文中通常用于解释跨域、跨图或跨场景泛化能力。"
    elif domain == "LLM+Graph":
        explanation = (
            f"{term_en}（{term_zh}）把文本语义能力和图结构推理结合起来。"
            "LLM 负责理解文本、生成提示或补充语义，图模型负责处理连接关系。"
        )
        math_core = "数学上通常表现为文本嵌入、节点表示和图结构表示之间的对齐、融合或提示学习。"
        role = "在本文中通常用于增强节点语义、构造提示或辅助图异常检测。"
    elif domain == "检测指标":
        explanation = f"{term_en}（{term_zh}）用于衡量检测效果，尤其适合异常样本比例不均衡的场景。"
        math_core = "指标通常由真正例、假正例、真负例和假负例组合而来，用来衡量排序质量或分类质量。"
        role = "在本文中用于比较模型与 baseline（基线方法）的检测性能。"
    else:
        explanation = f"{term_en}（{term_zh}）是本文方法或实验中反复出现的关键概念，需要结合上下文理解。"
        math_core = "当前脚本只能给出初步归类；最终精读时应根据论文公式、模块输入输出和实验设置补全数学逻辑。"
        role = "在本文中可能是模块名、方法名或关键实验概念。"

    formula_notes = "若论文中该术语对应公式，需要解释公式输入、输出、关键参数和直觉含义；当前为脚本初稿，需 Codex 根据原文补全。"
    if importance >= 5:
        explanation += " 对这篇论文来说，它通常不是背景词，而是理解方法动机、模块设计或异常打分逻辑的入口。"
    reusable_hint = f"未来遇到同属“{domain}”的论文时，可先复用这个术语的“输入是什么、改变了什么、输出是什么、为什么有效”的理解框架。"
    return explanation, math_core, formula_notes, role + " " + reusable_hint


def extract_terms(text: str, focus: str = "", max_terms: int = 40) -> List[Dict[str, Any]]:
    """抽取术语卡片。"""
    counts = Counter()
    counts.update(_known_term_counts(text))
    counts.update(_capitalized_phrase_counts(text))
    counts.update(_acronym_counts(text))

    # 过滤过低频且不在已知术语表中的噪声。
    filtered = {
        normalize_term(term): count
        for term, count in counts.items()
        if count >= 2 or normalize_term(term) in KNOWN_TERMS
    }

    cards: List[Dict[str, Any]] = []
    for term, count in sorted(filtered.items(), key=lambda item: (-item[1], item[0]))[: max_terms * 2]:
        domain = classify_domain(term)
        term_zh = translate_term(term)
        difficulty = estimate_difficulty(domain, term)
        importance = estimate_importance(term, count, focus, domain)
        explanation, math_core, formula_notes, role_and_hint = explanation_for(domain, term, term_zh, importance)
        role, _, reusable_hint = role_and_hint.partition(" 未来遇到")
        if reusable_hint:
            reusable_hint = "未来遇到" + reusable_hint
        else:
            reusable_hint = f"未来遇到类似“{domain}”模块时，可复用该术语的输入-处理-输出解释路径。"
        cards.append(
            {
                "term_en": term,
                "term_zh": term_zh,
                "domain": domain,
                "difficulty": difficulty,
                "importance": importance,
                "frequency": count,
                "explanation": explanation,
                "math_core": math_core,
                "formula_notes": formula_notes,
                "role_in_paper": role.strip(),
                "reusable_hint": reusable_hint.strip(),
            }
        )

    cards.sort(key=lambda item: (-item["importance"], -item["frequency"], item["term_en"]))
    return cards[:max_terms]


def write_jsonl(records: Iterable[Dict[str, Any]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for record in records:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="从论文文本中抽取专业术语并生成术语卡片初稿")
    parser.add_argument("input", help="extract_pdf_text.py 输出 JSON 或纯文本文件")
    parser.add_argument("--focus", default="", help="用户关注方向，例如 GraphAD Diffusion GSP")
    parser.add_argument("--max", type=int, default=40, help="最多输出术语数量")
    parser.add_argument("--out", help="输出 JSONL 路径；不提供则打印 JSON 到 stdout")
    args = parser.parse_args(argv)

    text = read_text_or_json(Path(args.input))
    terms = extract_terms(text, focus=args.focus, max_terms=args.max)
    if args.out:
        write_jsonl(terms, Path(args.out))
    else:
        sys.stdout.write(json.dumps(terms, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
