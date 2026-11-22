# ASTC L10→L11 27B迁移实测

已完成8份密集文档、10个问题、5分支的50组测量。结论与每项实现差异见DevHistory.md。不是原9B AppWorld基准分数复现。

## 文件

- `cases.json`：与exp3b逐字节一致的考卷。
- `results.json`、`summary.json`：每题/分组外部指标、实际文档和全层KV保留率、原词与软组线索占用、保护违例。
- `outputs.md`：全部greedy输出、结束原因、KL、字面命中、规则事实匹配、Edit Sim。
- `ica_readouts.json`、`ica_semantic.json`：Full激活与目标词汇路牌筛选的候选轴，含κ、z、差值rank/5120与关键答案token位置。
- `ica_vectors.json`：四个深层的完整投影向量相对偏差。
- `selkv_comparison.json`：和exp3b相同10问题的横向对比，包含各自真实全16层FA KV预算。
- `validation.json`：Full基线零差、物理缓存长度、Native保护/误差界、盲问一致性等审计。
- `calibration_inputs.json`、`calibration.json`、`spectral_basis.pt`：独立自然语料校准记录及冻结谱基；未使用本批测试资料/问题，无梯度更新。
- `UPSTREAM_LICENSE`：原adaptive_pool的MIT许可证；源码commit在DevHistory中。

重数据：`/home/lmxxf/work/ica-lens-qwen38-27b-v3/experiments/exp4_astc_soft_token/`
其中每题包含原L10残差、chi/psi/保护掩码、每分支合并组/逻辑位置、完整预测分布、四层隐藏状态及全部5120轴投影。原仓关键源文件和树在upstream目录，未安装或修改全局Transformers包。

## 复现

Python：`/home/lmxxf/work/interp-curvature-exp/venv/bin/python`。

1. 运行 `test_astc.py` 核对保护、误差界、组末位置与强制预算。
2. 运行 `run_astc.py`。启动0.25秒内存看护，流式加载模型，使用归档冻结谱基，执行五分支并投影。已有results记录的完整题目会跳过；全量重跑请先归档现有结果并使用独立重数据目录。
3. 模型正常退出后运行 `finalize_astc.py`，生成语义候选、规则事实匹配和与exp3b的Full基线核对。

模型、ICA权重和exp3b对照数据仍按脚本中的绝对路径读取，未复制几十GB权重进本包。不要同时启动多个模型副本。

## 解释约束

Native使用QA8的0.55/0.75/0.50阈值、16槽及原提交门槛，不放宽保护或误差界。ASTC-GDN-25%是强制预算消融，可能放宽保护和误差界，每题均明确记录，不应冒称Native默认设置。Forced4与Eviction使用相同线索分段及组末逻辑位置，仅比较均值合并和保留原残差。

前11层的状态和两层全注意力KV保留原长，后53层在新序列上重算。后段25%对应全16层FA KV约34.8%，不是全模型25%；同时改变后段GDN状态，不能将与SelKV的差异只归因于Key/Value匹配。

ICA路牌为候选解释，不证明一轴一概念；|Full z|<1时不报不稳定百分比。规则事实得分使用与exp3b相同的显式规则，不等同人工理解判分。

## 轻量归档索引

提交前已将超过500000字节的JSON及权重移至重数据目录。文中大型文件名为逻辑名称，实际路径、大小、SHA见`large_artifacts.json`；脚本通过`artifact_io.artifact_path`自动解析，包括跨实验引用。summary与outputs等轻量文件留在Git。模型加载器持有跨实验单模型锁，避免重复加载导致统一内存超限。
