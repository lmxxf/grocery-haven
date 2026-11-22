# exp7 SVD × 8bit/4bit与纯量化：严格实际字节对决

同exp6的8份密集文档、10问题。六个新分支60组，另引用10份Full完整分布/隐藏状态；各题重新核对未压缩首词全分布，差为0。主结论和存储账本见DevHistory.md，全部35种条件同表在comparison_all.md。

## 结果入口

- `summary.json`：分组KL、规则事实/字面/全对、逐字Edit Sim、ICA偏差，以及payload/scale/总字节。
- `outputs.md`：六分支和引用Full的完整greedy输出。
- `comparison_all.md/json`：与今晚所有前轮同考卷对比。
- `validation.json`：1920次矩阵字节检查、960次严格12.5%检查、Full首词零差、盲问payload一致性、正常EOS等。
- `large_artifacts.json`（归档后生成）：大JSON和重数据的逻辑名称→本地路径、大小、SHA索引。
- `DevHistory.md`：原始设计、数值细节、重复加载纠正、离线分析修复与交付记录。

重数据：`/home/lmxxf/work/ica-lens-qwen38-27b-v3/experiments/exp7_svd_quant/`。
逐题目录含预测全分布、隐藏状态、全部5120轴z、真实量化payload和scales、缓存账本。大results/ICA JSON在归档后移至archive_exports；轻量索引与artifact_io自动解析，Git不存它们。

## 编码规则

1. 纯INT8：group128，signed对称[-127,127]，FP16 scale，实际50.78125%。
2. 纯INT4：group32，q4_0风格signed[-8,7]，FP16 scale，真实两nibble/byte，实际28.125%。不是直接跑llama.cpp或兼容GGUF二进制布局的性能测评。
3. 纯INT2：group128，完整四级对称[-3,-1,1,3]×scale，FP16 scale，真实4code/byte，实际13.28125%。本次简单codec失败不代表所有优化2bit方案都失败。
4. SVD+INT8：标准A=UΣ与B=Vᵀ各per-row量化，payload和FP16 scales全计入；rank按实际<=12.5%取最大整数。
5. SVD+FP8：同秩同scale字节，真实torch.float8_e4m3fn，maxabs/448，FP16 scale，先用存下的scale量化避免溢出。只保证存储类型，推理反量化/重构FP32后交BF16注意力，不宣称FP8 TensorCore融合性能。
6. SVD+INT4：因子per-row q4风格，含scale与奇数宽度padding；rank268/270/292，约双倍8bit秩，在同<=12.5%总预算内比较精度/秩权衡。

标准SVD因子不额外均衡。8bit复用exp6已存FP64右基底；4bit所需秩超过原256右基底时，在正交残差上用FP64 Gram eig/QR补缺失方向，能量与exp6完整谱对应秩差<1e-8，不重复gesvd。新扩展不覆盖exp6数据。

保留全部词元行与原绝对位置；16层FA只常驻量化侧缓存+精确prefix/tail，逐层临时反量化重构。所有scale、packed padding、基底均算实际字节；权重、GDN、前缀、新tail、工作区与验证快照不包含在文档12.5%比例里。

## 运行

使用 `/home/lmxxf/work/interp-curvature-exp/venv/bin/python`：

- `test_quant.py`：编码、打包、零group、奇数宽度、严格rank账本。
- `run_quant.py`：六分支，0.25秒水位看护；加载器的跨实验model_guard租约拒绝重复大模型。
- `finalize_quant.py`：规则评分、逻辑位置与字节审计、目标路牌候选、35行同表。
- `archive_lightweight.py`：用户授权的exp3..7交付体积审查与迁移；实际du逐文件记录在重数据archive_audit中。

已有完成记录会跳过；完整复跑前先归档现有结果并配置新重数据路径。Full基线与SVD原分解依赖exp6路径，脚本中已给出。所有大文件由本目录large_artifacts.json定位，不应复制回Git。

原模型已退出，无后台等待任务。曾误重复启动加载器，已在实验数据不受影响且未OOM时终止；记录在DevHistory，并用全局单模型锁防止重发。

## 轻量归档索引

提交前已将超过500000字节的JSON及权重移至重数据目录。文中大型文件名为逻辑名称，实际路径、大小、SHA见`large_artifacts.json`；脚本通过`artifact_io.artifact_path`自动解析，包括跨实验引用。summary与outputs等轻量文件留在Git。模型加载器持有跨实验单模型锁，避免重复加载导致统一内存超限。
