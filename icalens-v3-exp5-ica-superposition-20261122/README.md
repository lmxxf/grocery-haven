# ICA最强轴叠加：同考卷100组新测量

主实验90组：指定Full、L10 MaxAbs/TopK256、FA mean/MaxAbs/TopK256/Power，加L10/FA各一个同模长均值对照。额外10组为FA MaxAbs位置匹配控制C_(l-1)，不替换指定C_l的结果。该控制引用主实验10份Full分布/隐藏状态，同时重新核对未压缩首词分布；引用基线不重复算新测量。

## 结果入口

- `comparison.md/json`：Full、SelKV Forced、ASTC L10、本轮主实验及位置匹配控制17行同表。含KL、字面命中、规则事实、全对、逐字Edit Sim/全匹配、ICA偏差、真实KV预算。
- `outputs.md`、`outputs_matched_site.md`：全部greedy输出与结束原因。
- `results.json`、`summary.json`：主实验逐题及分组指标。
- `results_matched_site.json`、`summary_matched_site.json`：额外位置控制及引用基线，单独保存。
- `ica_readouts.json`、`ica_semantic.json`、`ica_vectors.json`，以及对应`*_matched_site.json`：L31/L47/L55/L63全5120轴投影统计；含路牌、κ、prompt末词和目标答案关键词token位置上的z、Δz、rank/5120。
- `peak_geometry_per_case.json`、`peak_geometry_summary.json`：原强峰→合成→归一化/转BF16后真实峰值的抽查结果。后峰值比较每层固定前最多8个合并块的Top256并集，不是整篇/目标专属信息保留率；raw范数及输出半径指标覆盖全部块。
- `inverse_validation.json`、`inverse_validation_matched.json`：原FP32尝试未过1e-5，使用FP64后的往返检查。实际h往返检查也记在逐题数据中。
- `validation_combined.json`、`validation.json`、`validation_matched_site.json`：基线零差、状态一致性、盲问、精度、文件规模与触顶审计。
- `DevHistory.md`：具体公式、边界例外、实现选择与解释限制。

重数据：`/home/lmxxf/work/ica-lens-qwen38-27b-v3/experiments/exp5_ica_superposition/`

每题保存分布、隐藏状态、全轴z、合并组及峰值诊断；`ica_cache/`保存实际C/center/inv_CT，`matched_site/`保存位置控制。原模型、ICA源权重、SelKV/ASTC旧结果未覆盖。常驻C和逆矩阵FP64约6.64GiB，KV占比不等于总内存降幅。

## 实现口径

ICA步骤严格使用单位化残差、center、C.T、inv(C.T)，再单位化并乘原模长均值。几何运算FP64，模型BF16，均值控制FP32累加。TopK固定256，非TopK并集的背景取均值；未训练新读写器，也未加选票补偿。

A在L10 resid_post操作，与C10拟合位置匹配；保持0..10原状态并重新运行11..63。

B先做无问题文档完整Prefill，保存全部原GDN状态，再改写16层FA缓存。合成入口为本层input_layernorm之前的原残差，再经原input_layernorm/k_proj/k_norm/v_proj及组末RoPE同时生成配对K/V。角色前缀原K/V逐位保留；追加问题前断言48层GDN卷积/循环状态逐位等于Full。

指定B分支用本层C_l（拟合在resid_post）作用于FA入口，属于跨激活位置使用。额外MaxAbs控制用C_(l-1)匹配真实入口。均值控制本身不使用ICA改变向量，C仅用于同口径峰值诊断。所有分支共享exp3b/exp4强制分组；少数各段末块吸收余数为5–7词，实际保留率和直方图均记录。

## 复现顺序

使用 `/home/lmxxf/work/interp-curvature-exp/venv/bin/python`：

1. `test_merge.py`：逆变换与正交峰/归一化检查。
2. `prepare_ica.py`：17个主矩阵与逆矩阵及随机往返检查。
3. `run_ica.py`：单模型驻留完成90组，启用0.25秒统一内存看护。
4. `finalize_ica.py`：规则事实、目标路牌候选轴及Full基线核对。
5. `prepare_matched.py`：准备15个新增位置匹配矩阵（C10已有）。
6. `run_matched_site.py`：额外10组位置控制，引用并复核同题Full。
7. `finalize_matched_site.py`。
8. `summarize_comparison.py`：生成总对照表与峰值汇总。

已完成题会跳过。完整复跑前先归档现有结果/重数据，保留或重建ica_cache；不要同时启动两个模型副本。外部模型及旧实验路径见脚本绝对路径。

主实验1组触及100-token上限，原串保留并按未完成回答计分；位置控制无触顶。路牌只是解释候选，不以一根轴定义事实；本实验结论仅针对这组冻结模型、合成法则与考卷。

## 轻量归档索引

提交前已将超过500000字节的JSON及权重移至重数据目录。文中大型文件名为逻辑名称，实际路径、大小、SHA见`large_artifacts.json`；脚本通过`artifact_io.artifact_path`自动解析，包括跨实验引用。summary与outputs等轻量文件留在Git。模型加载器持有跨实验单模型锁，避免重复加载导致统一内存超限。
