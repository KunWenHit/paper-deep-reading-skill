# Paper Deep Reading Skill

`paper-deep-reading` is a Codex/agent skill for deep reading academic papers from PDF files. It is designed for Chinese academic reading workflows and is especially useful for Graph Anomaly Detection (GraphAD), Graph Signal Processing (GSP), spectral methods, diffusion models, graph neural networks, out-of-distribution detection, and cross-domain research transfer.

The skill takes a paper PDF as input and produces:

- a structured paper-reading report;
- a Word document (`.docx`);
- a chat-style summary for quick review;
- terminology cards with difficulty and importance levels;
- reusable JSONL memory records for future paper-reading association.

The intended user only needs to provide a PDF file or a PDF path. The skill handles extraction, translation, framework analysis, module decomposition, terminology explanation, reproducibility information, and report generation.

---

## 1. Main Features

### 1.1 Paper Metadata Extraction

The skill extracts and summarizes:

- English title;
- Chinese title translation;
- authors;
- publication year;
- journal or conference;
- DOI if available;
- code availability;
- data availability;
- datasets;
- evaluation metrics;
- baselines;
- limitations.

If the paper contains statements such as `Code availability`, `Data availability`, `The code is available`, or `GitHub`, the skill highlights them explicitly.

### 1.2 Abstract, Introduction, and Conclusion Translation

The skill translates:

- Abstract;
- Introduction;
- Conclusion;
- Limitations, if included in the conclusion section.

The translation is intended to be faithful, academic, and readable in Chinese.

### 1.3 Framework Figure and Data Flow Explanation

If the paper contains a clear framework, overview, architecture, pipeline, or method figure, the skill explains it by following the figure's data flow:

- input;
- intermediate modules;
- arrows and dependencies;
- training and inference differences;
- losses and feedback paths;
- final output.

If no clear framework figure exists, the skill reconstructs the method flow in text.

### 1.4 Method Module Decomposition

The skill decomposes the method in a structured style:

1. Issues;
2. limitations of existing methods;
3. summary of the motivation;
4. innovations and method modules;
5. algorithm flow;
6. core contributions;
7. inspiration for future research.

Each module is explained through:

- what problem it solves;
- input;
- core operation;
- output;
- why it works;
- its role in the full paper.

### 1.5 Terminology Cards

The skill extracts professional terms such as:

- graph filtering;
- spectral clustering;
- diffusion model;
- anomaly score;
- contrastive learning;
- graph Fourier transform;
- SURE optimization;
- thresholding;
- graph neural network modules;
- sampling strategies;
- loss functions.

Each terminology card contains:

- English term;
- Chinese translation;
- domain category;
- difficulty level from 1 to 5;
- importance level from 1 to 5;
- beginner-friendly explanation;
- mathematical intuition if needed;
- formula explanation if needed;
- role in the paper;
- reusable hint for future papers.

Terms with higher importance levels are explained in more detail.

### 1.6 Local Memory Database

The skill maintains a lightweight local JSONL memory database:

- `paper_reading_memory.jsonl`;
- `term_memory.jsonl`;
- `module_memory.jsonl`.

These files are runtime records and are ignored by Git by default. Example files are provided instead:

- `paper_reading_memory.example.jsonl`;
- `term_memory.example.jsonl`;
- `module_memory.example.jsonl`.

When a new paper contains terms or modules similar to previously read papers, the skill can generate association reminders.

---

## 2. Repository Structure

```text
.
|-- README.md
|-- .gitignore
|-- skills/
|   `-- paper-deep-reading/
|       |-- SKILL.md
|       |-- README.md
|       |-- config/
|       |   `-- default_config.json
|       |-- commands/
|       |   `-- paper-read.md
|       |-- scripts/
|       |   |-- docx_writer.py
|       |   |-- extract_pdf_text.py
|       |   |-- figure_detector.py
|       |   |-- github_export.ps1
|       |   |-- install_global_skill.ps1
|       |   |-- install_slash_command.ps1
|       |   |-- memory_db.py
|       |   |-- paper_deep_reading.py
|       |   |-- run_paper_read.py
|       |   |-- run_paper_read.ps1
|       |   |-- term_extractor.py
|       |   |-- test_global_skill.ps1
|       |   `-- uninstall_global_skill.ps1
|       |-- templates/
|       |   |-- paper_record_schema.json
|       |   |-- report_template.md
|       |   `-- term_card_template.md
|       |-- examples/
|       |   |-- example_input.md
|       |   `-- example_output_outline.md
|       `-- data/
|           |-- paper_reading_memory.example.jsonl
|           |-- term_memory.example.jsonl
|           `-- module_memory.example.jsonl
|-- .claude/
|   `-- commands/
|       `-- paper-read.md
|-- .codex/
|   `-- commands/
|       `-- paper-read.md
|-- papers/
|   `-- inbox/
|       `-- .gitkeep
`-- outputs/
    `-- paper_deep_reading/
        `-- .gitkeep
```

---

## 3. Installation

### 3.1 Clone This Repository

```powershell
git clone https://github.com/KunWenHit/paper-deep-reading-skill.git
cd paper-deep-reading-skill
```

### 3.2 Use as a Project-Level Skill

Start Codex or another compatible coding agent from the repository root. Then call the skill with a PDF path or place a PDF in `papers/inbox`.

### 3.3 Install as a Global Codex Skill

To make the skill globally available, run:

```powershell
.\skills\paper-deep-reading\scripts\install_global_skill.ps1
```

This installs or links the skill to:

```text
%USERPROFILE%\.agents\skills\paper-deep-reading
```

It also creates global runtime directories:

```text
%USERPROFILE%\.paper-deep-reading\papers\inbox
%USERPROFILE%\.paper-deep-reading\outputs
%USERPROFILE%\.paper-deep-reading\data
```

After installation, restart Codex if needed.

---

## 4. Usage

### 4.1 Recommended Global Skill Invocation

Use:

```text
$paper-deep-reading E:\Research\papers\example.pdf
```

or, if no PDF path is provided:

```text
$paper-deep-reading
```

When no path is provided, the skill reads the newest PDF from the global inbox:

```text
%USERPROFILE%\.paper-deep-reading\papers\inbox
```

### 4.2 Project Slash Command

If your client supports project slash commands:

```text
/paper-read E:\Research\papers\example.pdf
```

or:

```text
/paper-read
```

When no PDF path is provided, the skill reads the newest PDF from:

```text
papers/inbox
```

### 4.3 Fallback Python Invocation

If the agent does not support skill invocation or slash commands, run:

```powershell
python .\skills\paper-deep-reading\scripts\run_paper_read.py "E:\Research\papers\example.pdf"
```

or:

```powershell
python .\skills\paper-deep-reading\scripts\run_paper_read.py
```

---

## 5. Default Reading Focus

The default focus is:

```text
GraphAD cross-domain transfer; spectral methods; filtering; diffusion; graph signal processing; anomaly scoring; data augmentation
```

The default user profile assumes that the user is a graduate student at the Faculty of Computing, Harbin Institute of Technology, working on Graph Anomaly Detection and cross-domain transfer.

You can modify this in:

```text
skills/paper-deep-reading/config/default_config.json
```

---

## 6. Output

The skill generates outputs such as:

- `.docx` Word report;
- Markdown or chat summary;
- extracted terminology cards;
- JSONL memory records.

By default, project-level outputs are written to:

```text
outputs/paper_deep_reading
```

Global outputs are written to:

```text
%USERPROFILE%\.paper-deep-reading\outputs
```

---

## 7. Word Report Requirements

The generated Word report is expected to include:

1. Paper metadata;
2. Chinese title and one-sentence summary;
3. Abstract translation;
4. Introduction translation;
5. Conclusion translation;
6. Reading guide;
7. Framework figure and data flow explanation;
8. Issues and limitations of existing methods;
9. Innovation and method module decomposition;
10. Professional terminology explanations;
11. Algorithm flow;
12. Experimental settings, datasets, metrics, and results;
13. Code, dataset, and reproducibility information;
14. Limitations and research inspiration;
15. Local memory database update summary.

The report uses:

- Times New Roman for English text;
- a common Chinese font for Chinese text;
- WPS/Office-compatible formulas or consistent high-resolution formula images.

---

## 8. Runtime Memory Files

Runtime memory files are private by default and are not committed:

```text
skills/paper-deep-reading/data/*.jsonl
```

Only example memory files are tracked:

```text
skills/paper-deep-reading/data/*.example.jsonl
```

This prevents personal research records, unpublished paper notes, or private reading history from being pushed to GitHub.

---

## 9. Global Installation Test

After global installation, run:

```powershell
.\skills\paper-deep-reading\scripts\test_global_skill.ps1
```

This checks:

- global skill path;
- global inbox path;
- global output path;
- global data path;
- global AGENTS.md registration;
- basic command availability.

---

## 10. Uninstall Global Skill

To uninstall the global skill link:

```powershell
.\skills\paper-deep-reading\scripts\uninstall_global_skill.ps1
```

This does not delete the global runtime memory database by default. To remove all runtime data, manually delete:

```text
%USERPROFILE%\.paper-deep-reading
```

---

## 11. Troubleshooting

### 11.1 `$paper-deep-reading` Does Not Appear

Try:

1. Restart Codex.
2. Run `/skills` and check whether `paper-deep-reading` appears.
3. Confirm that the following file exists:

```text
%USERPROFILE%\.agents\skills\paper-deep-reading\SKILL.md
```

4. Confirm that `SKILL.md` contains valid YAML front matter with:

```yaml
---
name: paper-deep-reading
description: ...
---
```

### 11.2 `/paper-read` Does Not Work

Some clients do not support custom slash commands. Use:

```text
$paper-deep-reading <PDF path>
```

or the Python fallback:

```powershell
python .\skills\paper-deep-reading\scripts\run_paper_read.py "<PDF path>"
```

### 11.3 No PDF Found

Place a PDF in:

```text
papers/inbox
```

or in the global inbox:

```text
%USERPROFILE%\.paper-deep-reading\papers\inbox
```

Then run the command again.

### 11.4 Word Generation Fails

Check whether the Python environment has the required document-generation dependencies. Depending on the implementation, common dependencies may include:

- `python-docx`;
- `PyMuPDF`;
- `Pillow`;
- `matplotlib`.

Install missing dependencies in your active environment.

---

## 12. Recommended Workflow

For daily paper reading:

1. Put the paper PDF into the inbox.
2. Invoke `$paper-deep-reading` or `/paper-read`.
3. Review the chat summary.
4. Open the generated Word report.
5. Let the skill update memory records.
6. Reuse the accumulated terminology and module memory in future readings.

---

## 13. Notes on Repository Scope

This repository intentionally contains only the `paper-deep-reading` skill and related command, config, template, example, inbox, and output placeholder files.

It should not contain:

- raw research projects;
- ARIS workflow files unrelated to this skill;
- generated Word reports;
- paper PDFs;
- private reading records;
- personal runtime outputs.

If unrelated files appear in this repository, clean the repository using a fresh export directory and force-push only the allowed files.
