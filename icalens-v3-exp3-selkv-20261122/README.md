# SelKV 缓存层 V 合并消融实验

结果及限制见 `DevHistory.md`。本次实测完成100个分支，不预设补偿一定改善。

- `summary.json`、`summary_by_group.json`：总体与分组外部指标。
- `outputs.md`：100个greedy输出全文。
- `results.json`：逐token KL、目标log-prob、首词/序列/几何平均概率相对Full比例、实际缓存预算。
- `ica_semantic_axes.json`：按预设语义词汇路牌与Full激活选出的候选轴，含κ、prompt末词与关键词token输入位置的z、差值排名/5120。百分比是有符号的z/Full比例，不能当成准确率；|Full z|<1时不报该比率。
- `ica_readouts.json`：不依赖语义路牌的Full高激活候选轴。
- `ica_vector_metrics.json`：四个深层的完整投影向量相对偏差。
- `evidence_retention.json`：真正保留了多少关键证据token，避免把Top-K保留错说成合并恢复。
- `validation.json`、`memory_watch.json`：实验规模、实现选择与内存看护。

原始分布、隐藏状态、全5120轴投影和逐槽位保留清单：
`/home/lmxxf/work/ica-lens-qwen38-27b-v3/experiments/exp3_selkv_soft_token/`

使用指定venv运行 `run_exp3.py`；该脚本启动内存看护、加载本目录归档的流式模型加载器、生成考卷、执行分支并投影。已有结果时保留SVG/事故题并重跑背诵组；全量重跑应使用新的输出目录或先归档现有results.json。不要并发启动多个模型副本。

模型退出后用同一venv依次运行 `finalize.py` 和 `audit_evidence.py`，完成语义路牌、Levenshtein和证据保留率分析。`test_core.py`用于缓存数学与K原值不变检查。完整模型不在归档包中，模型、ICA权重与环境路径见主脚本。

实现：逐KV头独立选择（共享6个query头均分）、桶内最高累积注意力目标、空桶直接丢弃、只合并V、原RoPE Key不变、逐头alpha log R、不压GDN。W=32观察窗口取N-1前缀末尾，压缩后以原绝对位置重放最后一个prompt token。保护全部非文档token，文档保留floor(N/4)。

这是自构短长文考卷上的迁移消融，非原论文LongBench基准分数复现。背景包含大量重复核验附录，线索相对集中；不能外推到复杂多跳档案或长程Agent。

## exp3b 补充对照

运行 `run_exp3b.py`（启动0.25秒看护、单次模型驻留完成两设定与ICA），然后运行 `analyze_exp3b_semantic.py`（语义候选轴、规则事实匹配与审计）。数学/掩码检查为 `test_exp3b.py`；压缩核心为 `selkv_exp3b_core.py`。

结果：`results_exp3b.json`、`summary_exp3b.json`、`outputs_exp3b.md`、`ica_readouts_exp3b.json`、`ica_semantic_exp3b.json`、`ica_vectors_exp3b.json`、`validation_exp3b.json`、`memory_watch_exp3b.json`。

重数据在原实验目录的`exp3b/`子目录。原第一轮结果未覆盖。新运行已完成的设定/题会跳过；重复全量实验需先归档该轮results文件和重数据。所有分支统一greedy上限100，3组触顶保留原串并标注结束原因。

## 轻量归档索引

提交前已将超过500000字节的JSON及权重移至重数据目录。文中大型文件名为逻辑名称，实际路径、大小、SHA见`large_artifacts.json`；脚本通过`artifact_io.artifact_path`自动解析，包括跨实验引用。summary与outputs等轻量文件留在Git。模型加载器持有跨实验单模型锁，避免重复加载导致统一内存超限。
