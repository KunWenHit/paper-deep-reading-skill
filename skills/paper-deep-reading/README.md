# paper-deep-reading

`paper-deep-reading` 是面向论文精读的 Codex Skill。它支持 PDF/DOCX/TXT/Markdown 论文输入，自动完成论文基本信息抽取、摘要/引言/结论翻译、Framework 图解读、Issues 与现有方法局限总结、Method 模块拆解、专业术语分级解释、实验/源码/数据集/指标/局限总结、Word 文档生成和本地 JSONL 记忆库更新。

## 全局安装与调用

安装为用户级 Codex Skill：

```powershell
.\skills\paper-deep-reading\scripts\install_global_skill.ps1
```

安装后可以在任意 Codex 项目中调用：

```text
$paper-deep-reading E:\Research\papers\xxx.pdf
$paper-deep-reading
```

只输入 `$paper-deep-reading` 时，会自动读取全局 inbox 中最新 PDF：

```text
%USERPROFILE%\.paper-deep-reading\papers\inbox
```

全局输出目录：

```text
%USERPROFILE%\.paper-deep-reading\outputs
```

全局记忆库目录：

```text
%USERPROFILE%\.paper-deep-reading\data
```

如果 `$paper-deep-reading` 在当前客户端不可用，请在 Codex 中输入 `/skills` 选择 `paper-deep-reading`，或使用下面的 Python fallback 命令。`/paper-read` 是项目级兼容快捷方式，不同客户端对自定义 slash command 的支持可能不同。

自检全局安装：

```powershell
.\skills\paper-deep-reading\scripts\test_global_skill.ps1
```

卸载全局 Skill：

```powershell
.\skills\paper-deep-reading\scripts\uninstall_global_skill.ps1
```

卸载脚本不会删除 `%USERPROFILE%\.paper-deep-reading\data` 中的真实论文记忆库。

## 最简调用方式

### 方式一：指定 PDF

```text
/paper-read E:\Research\papers\xxx.pdf
```

### 方式二：自动读取 inbox 最新 PDF

把 PDF 放到：

```text
papers/inbox/
```

然后输入：

```text
/paper-read
```

## 本地 fallback 调用

如果当前 Codex / Claude Code / ccswitch 环境暂时没有原生识别项目级斜杠命令，可以直接运行：

```powershell
python .\skills\paper-deep-reading\scripts\run_paper_read.py "E:\Research\papers\xxx.pdf"
python .\skills\paper-deep-reading\scripts\run_paper_read.py
```

PowerShell 包装器也可直接调用：

```powershell
.\skills\paper-deep-reading\scripts\run_paper_read.ps1 "E:\Research\papers\xxx.pdf"
.\skills\paper-deep-reading\scripts\run_paper_read.ps1
```

全局安装后，也可以从任意目录运行：

```powershell
python "$env:USERPROFILE\.agents\skills\paper-deep-reading\scripts\run_paper_read.py" "E:\Research\papers\xxx.pdf"
python "$env:USERPROFILE\.agents\skills\paper-deep-reading\scripts\run_paper_read.py"
```

## 默认配置

默认配置位于：

```text
skills/paper-deep-reading/config/default_config.json
```

默认关注方向：

```text
GraphAD cross-domain transfer; spectral methods; filtering; diffusion; graph signal processing; anomaly scoring; data augmentation
```

项目默认 inbox：

```text
papers/inbox
```

项目默认输出目录：

```text
outputs/paper_deep_reading
```

## 斜杠命令文件

项目级命令模板会安装到：

```text
.claude/commands/paper-read.md
.codex/commands/paper-read.md
```

如果当前 Codex 版本不原生支持 `.codex/commands`，该文件仍作为项目级命令说明保留；使用 `$paper-deep-reading` 或本地 fallback 命令即可。

重新安装项目级命令模板：

```powershell
.\skills\paper-deep-reading\scripts\install_slash_command.ps1
```

## GitHub 导入/推送

准备导出到 GitHub 时运行：

```powershell
.\skills\paper-deep-reading\scripts\github_export.ps1 `
  -RepoUrl "https://github.com/<USER>/<REPO>.git" `
  -Branch "main"
```

脚本默认提交 Skill、命令模板、`.gitignore`、`papers/inbox/.gitkeep` 和 `outputs/paper_deep_reading/.gitkeep`。真实运行记忆库 `data/*.jsonl` 默认不提交，只提交 `data/*.example.jsonl` 示例文件。

## 主要文件

- `SKILL.md`：Codex 使用的 Skill 说明。
- `config/default_config.json`：默认关注方向、inbox、输出目录、Word 样式、全局路径和必备章节。
- `commands/paper-read.md`：项目级斜杠命令模板源文件。
- `scripts/paper_deep_reading.py`：总入口脚本。
- `scripts/run_paper_read.py`：轻量 Python 包装器，适合 Skill 和 slash command 调用。
- `scripts/run_paper_read.ps1`：PowerShell 包装器。
- `scripts/install_slash_command.ps1`：安装 `.claude` 和 `.codex` 项目级命令模板。
- `scripts/install_global_skill.ps1`：安装用户级 Skill、全局 inbox/output/data 和 AGENTS 指令块。
- `scripts/uninstall_global_skill.ps1`：卸载用户级 Skill 并移除 AGENTS 指令块。
- `scripts/test_global_skill.ps1`：检查全局安装是否可用。
- `scripts/github_export.ps1`：GitHub 导入/推送脚本。
- `data/*.jsonl`：本地私有记忆库。
- `data/*.example.jsonl`：可提交的示例记录。
