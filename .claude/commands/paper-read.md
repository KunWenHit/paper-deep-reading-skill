# /paper-read

使用项目内论文精读 Skill：`skills/paper-deep-reading/SKILL.md`

调用方式：

- `/paper-read <PDF路径>`：精读指定 PDF。
- `/paper-read`：自动精读 `papers/inbox/` 中最新 PDF。

执行要求：

1. 不需要用户额外说明任务。
2. 自动使用默认关注方向：GraphAD cross-domain transfer。
3. 自动生成 Word 文档。
4. 自动更新本地 JSONL 记录数据库。
5. 自动在对话中输出主要解读内容。
6. 如果给出了 PDF 路径，调用：
   `python skills/paper-deep-reading/scripts/run_paper_read.py "<PDF路径>"`
7. 如果没有给出 PDF 路径，调用：
   `python skills/paper-deep-reading/scripts/run_paper_read.py`
