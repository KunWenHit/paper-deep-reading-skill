---
name: paper-deep-reading
description: Deep-read academic papers from PDF files. Use this skill when the user provides a paper PDF or asks for paper deep reading, Chinese translation of abstract/introduction/conclusion, framework figure explanation, module decomposition, terminology cards, source-code/data availability, Word report generation, and reusable paper-reading memory for GraphAD cross-domain research.
---

# paper-deep-reading

这是一个面向“论文精读”的 Codex Skill。它支持从 PDF/DOCX/TXT/Markdown 论文中自动完成论文基本信息抽取、摘要/引言/结论翻译、Framework（框架）图解读、Issues（问题）与现有方法局限总结、Method（方法）模块拆解、专业术语分级解释、实验/源码/数据集/指标/局限总结、Word 文档生成和本地 JSONL 记忆库更新。

## 推荐触发方式

优先使用用户级 Skill 调用：

```text
$paper-deep-reading <PDF路径>
$paper-deep-reading
```

`$paper-deep-reading <PDF路径>` 精读指定论文；`$paper-deep-reading` 自动从 inbox 中读取最新 PDF。该方式最稳定，适合在任意 Codex 项目中调用。

兼容保留项目级斜杠命令：

```text
/paper-read <PDF路径>
/paper-read
```

如果当前客户端不支持自定义 slash command（斜杠命令），请使用 `$paper-deep-reading`，或在 Codex 中通过 `/skills` 选择 `paper-deep-reading`。

自然语言触发仍然保留，例如“精读这篇论文”“生成论文解读 Word”“提取术语/框架图/方法模块/Issues/局限”。

## 固定默认值

- 默认配置：`skills/paper-deep-reading/config/default_config.json`
- 项目 inbox：`papers/inbox`
- 项目输出：`outputs/paper_deep_reading`
- 全局 inbox：`%USERPROFILE%/.paper-deep-reading/papers/inbox`
- 全局输出：`%USERPROFILE%/.paper-deep-reading/outputs`
- 全局记忆库：`%USERPROFILE%/.paper-deep-reading/data`
- 默认关注方向：GraphAD cross-domain transfer; spectral methods; filtering; diffusion; graph signal processing; anomaly scoring; data augmentation
- 用户背景：哈尔滨工业大学计算学部在读研究生，主要研究方向是 Graph Anomaly Detection（图异常检测），当前关注图异常检测交叉迁移研究。

## 运行方式

当用户输入 `$paper-deep-reading <PDF路径>` 或 `/paper-read <PDF路径>` 时，运行：

```powershell
python .\skills\paper-deep-reading\scripts\run_paper_read.py "<PDF路径>"
```

当用户只输入 `$paper-deep-reading` 或 `/paper-read` 时，运行：

```powershell
python .\skills\paper-deep-reading\scripts\run_paper_read.py
```

如果 Skill 已安装到全局目录，也可以从任意项目调用：

```powershell
python "$env:USERPROFILE\.agents\skills\paper-deep-reading\scripts\run_paper_read.py" "<PDF路径>"
python "$env:USERPROFILE\.agents\skills\paper-deep-reading\scripts\run_paper_read.py"
```

无显式 PDF 路径时，脚本按顺序寻找：

1. 当前工作目录的 `papers/inbox`；
2. Skill 所在项目根目录的 `papers/inbox`；
3. 全局 `%USERPROFILE%/.paper-deep-reading/papers/inbox`。

如果没有找到 PDF，必须提示用户将 PDF 放入 inbox，或使用 `$paper-deep-reading <PDF路径>` / `/paper-read <PDF路径>`。

## 核心流程

1. 读取论文基本信息：英文标题、中文标题翻译、作者、年份、期刊/会议、DOI、代码声明、数据声明。遇到 Code availability（代码可用性）、Data availability（数据可用性）、GitHub（代码仓库）等字段要重点提取；无法确认源码时写“论文中未明确公开”或“需要作者申请”。
2. 翻译 Abstract（摘要）、Introduction（引言）、Conclusion（结论）或 Conclusions and Limitation（结论与局限），保持学术准确且自然。
3. 输出阅读导航：先说明论文解决什么问题，再给建议阅读顺序。
4. 检测 Framework（框架）、Overview（总览）、Pipeline（流程）、Architecture（架构）、Method（方法）等图标题；如果检测到，按图中箭头解释输入、模块、变量变化、损失、训练/推理差异和输出。如果没有明显框架图，用文字重建流程。
5. 按 Issues（问题）→ 现有方法局限 → 总结 → 创新点和 Method（方法）→ 算法流程 → 核心贡献的风格拆解，不要只堆公式。
6. 抽取专业术语，按领域归类，标注 difficulty（理解难度）和 importance（理解本文帮助等级）。重要性为 5 的术语要解释原理、数学直觉、公式参数、输入输出和论文作用。
7. 汇总实验、数据集、指标、Baseline（基线方法）、源码、局限和对 GraphAD（图异常检测）交叉迁移的启发。
8. 更新 JSONL 记忆库：`paper_reading_memory.jsonl`、`term_memory.jsonl`、`module_memory.jsonl`。处理新论文前先检索历史记录；发现相同术语、相似模块或相似 Issue 时，在输出中添加“关联提醒”。
9. 生成 Word `.docx`，包含目录提示，英文 Times New Roman，中文使用常规中文字体。公式优先使用 WPS/Office 可渲染对象；不能稳定渲染时，使用统一字号、DPI、高度的高清公式图片，禁止把 LaTeX 源码乱码写入正文。
10. 如果论文数量小于 3，除生成 Word 外，还要在对话中输出主要解读内容。

## 输出章节顺序

1. 论文基本信息
2. 中文标题与一句话概括
3. 摘要原文翻译
4. 引言原文翻译
5. 结论原文翻译
6. 阅读导航
7. Framework图与数据流动解读
8. Issues与现有方法局限
9. 创新点和Method模块拆解
10. 专业术语分级解释
11. 算法流程总结
12. 实验设置、数据集、指标与结果
13. 源码、数据集与复现情况
14. 局限与启发
15. 本地记录数据库更新摘要

## 重要约束

- 所有解释中出现英文术语时，必须保持中英对应，例如 Graph Signal Denoising（图信号去噪）。
- Framework（框架）图解读必须讲数据如何流动，不允许只复述模块名。
- 不能编造源码、数据集或会议等级；不确定时标注“论文中未明确公开”或“需人工确认”。
- 真实运行记忆库默认保持本地私有；GitHub 导出时提交 `*.example.jsonl` 示例文件，不提交真实 `data/*.jsonl` 记录。
