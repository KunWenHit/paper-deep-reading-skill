#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""paper-deep-reading 的本地 JSONL 记录数据库。"""

from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def load_jsonl(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    records: List[Dict[str, Any]] = []
    for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        stripped = line.strip()
        if not stripped:
            continue
        try:
            item = json.loads(stripped)
            if isinstance(item, dict):
                records.append(item)
        except json.JSONDecodeError as exc:
            raise ValueError(f"JSONL 格式错误：{path}:{line_no}: {exc}") from exc
    return records


def append_jsonl(path: Path, record: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def normalize_text(text: Any) -> str:
    return re.sub(r"\s+", " ", str(text or "").lower()).strip()


def tokenize(text: Any) -> List[str]:
    raw = normalize_text(text)
    english = re.findall(r"[a-zA-Z][a-zA-Z0-9\-]{2,}", raw)
    chinese = re.findall(r"[\u4e00-\u9fff]{2,}", raw)
    return english + chinese


def overlap_score(query: Any, target: Any) -> float:
    q = set(tokenize(query))
    t = set(tokenize(target))
    if not q or not t:
        return 0.0
    return len(q & t) / max(1, min(len(q), len(t)))


def make_paper_id(title_en: str, year: Any = None, doi: Any = None) -> str:
    if doi:
        base = str(doi).lower()
    else:
        base = f"{title_en}-{year or ''}".lower()
    base = re.sub(r"[^a-z0-9]+", "-", base).strip("-")
    return base[:100] or "unknown-paper"


class PaperReadingMemory:
    """负责读写 paper/term/module 三个 JSONL 数据库。"""

    def __init__(self, data_dir: Path | str):
        self.data_dir = Path(data_dir)
        self.paper_path = self.data_dir / "paper_reading_memory.jsonl"
        self.term_path = self.data_dir / "term_memory.jsonl"
        self.module_path = self.data_dir / "module_memory.jsonl"
        self.data_dir.mkdir(parents=True, exist_ok=True)

    def load_papers(self) -> List[Dict[str, Any]]:
        return load_jsonl(self.paper_path)

    def load_terms(self) -> List[Dict[str, Any]]:
        return load_jsonl(self.term_path)

    def load_modules(self) -> List[Dict[str, Any]]:
        return load_jsonl(self.module_path)

    def append_unique(self, path: Path, record: Dict[str, Any], key_fields: Sequence[str]) -> bool:
        existing = load_jsonl(path)
        key = tuple(normalize_text(record.get(field)) for field in key_fields)
        for old in existing:
            old_key = tuple(normalize_text(old.get(field)) for field in key_fields)
            if key == old_key:
                return False
        append_jsonl(path, record)
        return True

    def add_paper(self, record: Dict[str, Any]) -> bool:
        record = dict(record)
        record.setdefault("record_type", "paper")
        record.setdefault("created_at", now_iso())
        record.setdefault(
            "paper_id",
            make_paper_id(record.get("title_en", ""), record.get("year"), record.get("doi")),
        )
        return self.append_unique(self.paper_path, record, ["paper_id"])

    def add_terms(self, terms: Iterable[Dict[str, Any]], paper_id: str, title_en: str) -> int:
        count = 0
        for term in terms:
            record = dict(term)
            record.setdefault("record_type", "term")
            record.setdefault("paper_id", paper_id)
            record.setdefault("source_title_en", title_en)
            record.setdefault("created_at", now_iso())
            if self.append_unique(self.term_path, record, ["paper_id", "term_en"]):
                count += 1
        return count

    def add_modules(self, modules: Iterable[Dict[str, Any]], paper_id: str, title_en: str) -> int:
        count = 0
        for module in modules:
            record = dict(module)
            record.setdefault("record_type", "module")
            record.setdefault("paper_id", paper_id)
            record.setdefault("source_title_en", title_en)
            record.setdefault("created_at", now_iso())
            if self.append_unique(self.module_path, record, ["paper_id", "module_name"]):
                count += 1
        return count

    def search_terms(self, query_terms: Iterable[Dict[str, Any]], top_k: int = 5) -> List[Dict[str, Any]]:
        historical = self.load_terms()
        results: List[Tuple[float, Dict[str, Any], Dict[str, Any]]] = []
        for query in query_terms:
            q_text = f"{query.get('term_en', '')} {query.get('term_zh', '')} {query.get('domain', '')}"
            for old in historical:
                target = f"{old.get('term_en', '')} {old.get('term_zh', '')} {old.get('domain', '')}"
                score = overlap_score(q_text, target)
                if normalize_text(query.get("term_en")) and normalize_text(query.get("term_en")) == normalize_text(old.get("term_en")):
                    score = max(score, 1.0)
                if score >= 0.45:
                    results.append((score, query, old))
        return [
            {"score": round(score, 3), "current": current, "historical": old}
            for score, current, old in sorted(results, key=lambda item: item[0], reverse=True)[:top_k]
        ]

    def search_modules(self, module_queries: Iterable[Dict[str, Any]], top_k: int = 5) -> List[Dict[str, Any]]:
        historical = self.load_modules()
        results: List[Tuple[float, Dict[str, Any], Dict[str, Any]]] = []
        for query in module_queries:
            q_text = " ".join(str(query.get(key, "")) for key in ("module_name", "problem", "core_operation", "reusable_hint"))
            for old in historical:
                target = " ".join(str(old.get(key, "")) for key in ("module_name", "problem", "core_operation", "reusable_hint"))
                score = overlap_score(q_text, target)
                if score >= 0.38:
                    results.append((score, query, old))
        return [
            {"score": round(score, 3), "current": current, "historical": old}
            for score, current, old in sorted(results, key=lambda item: item[0], reverse=True)[:top_k]
        ]

    def search_issues(self, issue_queries: Iterable[str], top_k: int = 5) -> List[Dict[str, Any]]:
        papers = self.load_papers()
        results: List[Tuple[float, str, Dict[str, Any]]] = []
        for issue in issue_queries:
            for paper in papers:
                target = " ".join(paper.get("core_issues", []) or [])
                score = overlap_score(issue, target)
                if score >= 0.35:
                    results.append((score, issue, paper))
        return [
            {"score": round(score, 3), "current_issue": issue, "historical": old}
            for score, issue, old in sorted(results, key=lambda item: item[0], reverse=True)[:top_k]
        ]

    def generate_reminders(
        self,
        terms: Iterable[Dict[str, Any]],
        modules: Iterable[Dict[str, Any]],
        issues: Iterable[str],
        top_k: int = 8,
    ) -> List[str]:
        reminders: List[str] = []
        for result in self.search_terms(terms, top_k=top_k):
            cur = result["current"]
            old = result["historical"]
            reminders.append(
                "关联提醒：该术语 "
                f"{cur.get('term_en')}（{cur.get('term_zh')}）与之前精读过的 "
                f"{old.get('source_title_en', old.get('title_en', '未知论文'))} 论文相似，"
                "可复用其术语理解框架。"
            )
        for result in self.search_modules(modules, top_k=top_k):
            cur = result["current"]
            old = result["historical"]
            reminders.append(
                "关联提醒：该模块 "
                f"{cur.get('module_name', '未知模块')} 与之前精读过的 "
                f"{old.get('source_title_en', old.get('title_en', '未知论文'))} 论文相似，"
                "可复用其模块拆解框架。"
            )
        for result in self.search_issues(issues, top_k=top_k):
            old = result["historical"]
            reminders.append(
                "关联提醒：该 Issue 与之前精读过的 "
                f"{old.get('title_en', '未知论文')} 论文相似，可复用其问题设定理解框架。"
            )
        # 去重但保持顺序。
        deduped: List[str] = []
        for reminder in reminders:
            if reminder not in deduped:
                deduped.append(reminder)
        return deduped[:top_k]


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="检索 paper-deep-reading 本地 JSONL 记录数据库")
    parser.add_argument("--data", default=str(Path(__file__).resolve().parents[1] / "data"), help="data 目录")
    parser.add_argument("--query", required=True, help="检索词，可以是术语、模块或 Issue")
    parser.add_argument("--kind", choices=["term", "module", "issue"], default="term")
    parser.add_argument("--top-k", type=int, default=5)
    args = parser.parse_args(argv)

    db = PaperReadingMemory(args.data)
    if args.kind == "term":
        results = db.search_terms([{"term_en": args.query, "term_zh": "", "domain": ""}], top_k=args.top_k)
    elif args.kind == "module":
        results = db.search_modules([{"module_name": args.query}], top_k=args.top_k)
    else:
        results = db.search_issues([args.query], top_k=args.top_k)
    print(json.dumps(results, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
