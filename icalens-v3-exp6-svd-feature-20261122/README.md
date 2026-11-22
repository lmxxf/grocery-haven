# exp6 保留全位置的特征宽度SVD：60组同考卷实测

结果首先看 `comparison_all.md`（29行跨实验同表）与 `DevHistory.md`。在线联合Strict25%在本套8份文档、10问题中达到10/10全事实正确，10个greedy输出全文与Full逐字相同；这是指定27B混合模型和本套盲压考卷的实测结果，不是任意语料的无损定理。

## 文件入口

- `summary.json`、`results.json`：分组/逐题KL、字面与规则事实评分、全对率、逐字Edit Sim、完整log-prob与字节账本。
- `outputs.md`：全部60个实际greedy输出和结束原因。
- `comparison_all.md/json`：Full、SelKV盲压/强制、ASTC默认/强制、ICA各路径/控制与SVD同表；区别实际动态KV比例、共享B和含共享B单请求比例。
- `energy_by_layer.json`：各层各头的秩、截断奇异值能量、BF16因子重构误差与字节。完整奇异谱在重数据目录的`*_spectra.json`。
- `ica_readouts.json`、`ica_semantic.json`、`ica_vectors.json`：L31/L47/L55/L63全部5120轴、目标路牌候选、κ、z、Δz、rank/5120及关键答案token位置。
- `calibration_inputs.json`、`calibration.json`：原exp4同4×768独立中英文自然语料，未使用测试文档或问题，无权重更新。离线基底为uncentered K/V-only四头联合SVD，不冒称复现EigenAttention全部Q/K联合/权重融合设置。
- `validation.json`、`storage_checks.json`：Full与旧基线零差、真实模型恒等因子后端零差、全位置、盲问因子一致性、960次逐矩阵严格字节检查、文件与结束状态。
- `memory_watch.json`：0.25秒统一内存看护；最低可用约54.82GiB，未触发，模型已退出。

重数据：`/home/lmxxf/work/ica-lens-qwen38-27b-v3/experiments/exp6_svd_feature/`

每题保存全分布、隐藏状态、全轴z、BF16 A/B与奇异谱。`offline_basis/`保存冻结校准基底和谱；`svd_cache/`是按输入矩阵SHA验证的磁盘分解计算缓存，非GPU常驻KV。重用同一文档的strict/latent和exact/semantic分解不使用问题，也不能用于声称冷启动SVD延迟。

## 存储后端

持久文档存BF16因子A/B，原FA缓存只保留精确role前缀和新增问题/答案。前缀切片显式clone，不保留大storage视图。注意力逐层临时重构当前文档的全部S个post-RoPE K/V行，再按prefix→document→tail拼接；逻辑位置与head_dim=256的scaling不变，不重新做k_norm或RoPE。

保留了行数、顺序与原逻辑位置，但K本身仍是有损post-RoPE近似，不能把“保留位置”解释为任何位置特征都完全无误差。GDN文档状态保持原值。

严格25%指文档持久因子A+B按实际BF16字节计算。离线分支A=25%，固定B另有16MiB；当前单请求把它算进去，文档A+B平均约46.22%。联合r256的A也是25%，但其B为每文档动态，文档总量同样平均46.22%。角色前缀、新问题/答案、逐层解压、FP32 matmul、GQA展开、SDPA、模型/GDN状态和验证快照另列，不把总进程或瞬时峰值称成25%。

加权分支选择单头严格预算：六个共享Query头×32文档query求均值协方差，加1e-4I；Value按文档注意力质量sqrt(a+1e-6)加权。K因子QR仅作代数重参数化以稳定BF16存储，不改变FP64加权重构。

## 复现

Python：`/home/lmxxf/work/interp-curvature-exp/venv/bin/python`。

1. `test_svd.py`：恒等行还原、实际因子字节、GQA与QR检查。
2. `run_svd.py`：启用看护、逐块FP8→BF16加载、冻结独立离线基底，顺序跑六分支并完成ICA投影。各分支重新Prefill，不保留一份Full文档cache给压缩分支当备份。
3. `finalize_svd.py`：规则评分、存储/位置/基线审计、目标语义候选轴与完整输出表。
4. `compare_all.py`：跨实验29行总表。

已有完整题记录会跳过；完整重跑前归档现有结果/重数据，可保留经矩阵SHA验证的SVD计算缓存。模型、ICA原权重和旧实验按脚本绝对路径读取。勿同时启动多个模型副本。这里是显式跟踪逻辑位置的研究后端，没有直接接入model.generate，也不宣称生产融合内核性能。

所有输出正常EOS，没有长度截断。评分规则复用前轮，语义路牌为解释候选，单轴或谱能量不能替代实际答题验收。

## 轻量归档索引

提交前已将超过500000字节的JSON及权重移至重数据目录。文中大型文件名为逻辑名称，实际路径、大小、SHA见`large_artifacts.json`；脚本通过`artifact_io.artifact_path`自动解析，包括跨实验引用。summary与outputs等轻量文件留在Git。模型加载器持有跨实验单模型锁，避免重复加载导致统一内存超限。
