# 示例输出大纲

## 对话框摘要

- 中文标题：扩散式无监督图异常检测器
- 一句话概括：这篇论文尝试用 Diffusion Model（扩散模型）学习正常图结构/属性的生成规律，再通过重构偏差或去噪偏差为异常节点打分。
- Framework 图流程解说：输入图先进入图编码模块，得到节点表示；扩散过程逐步加入噪声；去噪网络学习从噪声状态恢复正常模式；异常分数来自恢复误差或概率差异。
- Issues：① 图异常标签稀缺；② 异常节点与正常节点结构混杂；③ 传统 GNN 容易被异常邻居污染。
- Method 模块：Graph Encoder（图编码器）、Forward Diffusion（前向扩散）、Reverse Denoising（反向去噪）、Anomaly Scoring（异常打分）。
- 核心术语：Diffusion Model（扩散模型）、Graph Anomaly Detection（图异常检测）、Denoising Score Matching（去噪分数匹配）。
- 源码/数据集/指标：若论文未明确公开，必须写“论文中未明确公开”；指标示例 AUROC（受试者工作特征曲线下面积）、AUPRC（精确率-召回率曲线下面积）。
- Word 文档路径：outputs/DiffGAD_A_Diffusion_based_Unsupervised_Graph_Anomaly_Detector_论文解读.docx

## Word 文档章节

1. 论文基本信息
2. 中文标题与一句话概括
3. 摘要原文翻译
4. 引言原文翻译
5. 结论原文翻译
6. 阅读导航
7. Framework 图与数据流动解读
8. Issues 与现有方法局限
9. 创新点和 Method 模块拆解
10. 专业术语分级解释
11. 算法流程总结
12. 实验设置、数据集、指标与结果
13. 源码、数据集与复现情况
14. 局限与启发
15. 本地记录数据库更新摘要
