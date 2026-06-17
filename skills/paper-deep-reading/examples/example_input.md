# 示例输入

用户可以这样请求：

```text
请使用 paper-deep-reading 精读 E:\Paper_Reading\GAD\05_DiffGAD A Diffusion-based Unsupervised Graph Anomaly Detector.pdf
研究方向：GraphAD、Diffusion、无监督异常检测
关注点：扩散模型如何建模异常、异常分数如何计算、Framework 图数据流、源码和数据集是否公开
```

也可以直接运行：

```bash
python scripts/paper_deep_reading.py --paper "E:\Paper_Reading\GAD\05_DiffGAD A Diffusion-based Unsupervised Graph Anomaly Detector.pdf" --focus "GraphAD Diffusion unsupervised anomaly detection" --out "outputs"
```
