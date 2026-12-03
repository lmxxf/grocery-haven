# 运行前固定的实验设计

- 日期：2026-12-04；机器：DGX Spark / GB10，统一内存。
- checkpoint：google/cellgemma-e4b，本地缓存下载真实权重；全 BF16。
- 两个数据集各固定 controls_sample.json 的 cells[0]，不挑选输出好看的样本。
- 横向条件：Panobinostat、Palbociclib、Trametinib、Bortezomib、Olaparib、Ruxolitinib，各 0.5 uM。结构来源 PubChem，Panobinostat 沿用官方示例字符串。
- 浓度：Panobinostat 0.01、0.1、0.5、5.0 uM。只检验变化，不预设必须单调。
- 名称/结构：Panobinostat 与 Bortezomib 两个完整输入作为对照；各自去名称、去结构；交换二者名称与结构。浓度、Source、Mean Global 均固定。
- 均值提示：原始、原序列乱序、倒序、换成 Source、换成同数据集另一个细胞的均值预测、置空。数值解码基线始终固定，隔离 Stage 1 提示的作用。
- 数值均值：另行固定 Stage 1 输出，Stage 2 用控制表达替代均值基线，或打乱基线数值与基因的对应关系。
- 主比较 greedy，重复一次相同 greedy 输入。官方 temperature=0.7 的 Panobinostat 重复三个种子，K562 一个种子。max_new_tokens=8192，必须记录是否 EOS，不把截断当完整输出。
- 条件打乱并编号 Cxx；先对编号计算全量两两指标，再关联标签。是编号化、预先固定指标的计算消融，不声称实验者双盲。
- 指标：残差 cosine/Pearson、残差 RMSE、signed Top-50 Jaccard、相对控制的 LFC 与均值基线 cosine、残差范数；固定通路小面板见 analyze.py，不按结果挑基因。
- 无处理后真实表达标签：不报告预测准确率，不把对扰动敏感等同于生物学正确，不把结构敏感等同于学会化学或排除训练记忆。
- 此处 LFC 严格沿用官方代码 predicted_expression - control_expression；输入是归一化后 log1p 表达，不额外计算 log2，也不是测序原始 count。

## 执行中调整（主实验完成后，未查看完成的采样结果）

主实验实际多条触及 8192 上限。为缩短总时长，官方温度的 3 次 Panobinostat 重复与 1 次 K562 改为 batch=4：共同 torch RNG seed=1729，每行独立抽样。条件标签改为 draw1/draw2/draw3/draw4，不再声称三个独立种子。原来尚未完成的单条采样被中止，日志保留，不计作结果。主实验结果不变。批内随机数抽样有各自结果，可用于观察重复采样波动；它不是三次独立进程复现实验。
