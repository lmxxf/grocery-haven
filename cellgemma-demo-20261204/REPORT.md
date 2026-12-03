# CellGemma 真机解剖与消融实测

2026-12-04 · DGX Spark / NVIDIA GB10 · 全 BF16 · 固定官方控制样本

**它不是只背药名，也不是原样输出均值；但这次实验还不能证明它预测得准。** 我们实际看到了对结构字符串、浓度与均值排序的响应，也看到了长输出截断、重复项和数值解码的脆弱处。把它当“产生下一轮实验候选的工具”有具体接口可用，把它当“已验证的虚拟实验室”则证据不足。

**默认长度预算是本轮最重要的限制：26 条中 10 条自然结束、16 条触及 8192 token 上限；官方温度下三次 Panobinostat 全部截断。** 因而该示例没有获得自然终止的完整序列，浓度梯度与部分筛选数值只能作为前缀诊断。报告没有把这些条目算作完整预测成功。

## 归档路径

轻量代码与摘要在本目录；原始输出、输入向量、CSV 和日志在外置数据目录。原始文件链接为本机路径；GitHub 阅读者请用 [large_artifacts.json](large_artifacts.json) 查询文件大小、SHA-256 和恢复路径。设置 CELLGEMMA_ARTIFACT_ROOT 后重新运行 build_report.py 可刷新链接。

## 先看这次到底测了什么

实际运行 **26 次生成**（正常 EOS 10 次，达到长度上限 16 次），另有两次固定生成结果的数值解码消融。原始输出、完整 Prompt、全部基因的连续数值都保留，未挑选好看的样本。具体结论见下方各实验表及文末判定。

**本实验没有处理后真实表达标签。** 因而能回答“模型依赖什么输入、是否只输出均值、结果有多稳定”，不能凭这些实验宣称“对真实药效预测准确”或“已排除训练集记忆”。

## 1. 这台机器的输入与输出

输入是一份细胞的基因表达数组，加上处理条件。药物任务给名称、SMILES 分子结构字符串、浓度；K562 示例给 MYC 基因敲低及其功能关系图文字。输出不是聊天答案，也不是细胞图片，而是“哪些基因的表达相对平均处理反应还应再增加或减少”的有序列表。

计算顺序如下，数值均沿用官方代码：

```python
# control 是归一化、log1p 后的表达向量，不是原始测序 count
baseline = maximum(0, control + dataset_mean_delta)
prompt = condition + top1000(control) + top1000(baseline)
signed_ranked_genes = CellGemma(prompt)
residual = dataset_MLP(sign, rank, n_up, n_down, task_type, baseline_value)
predicted = baseline + residual
lfc = predicted - control
```

Stage 1 只看到排序后的基因名，数值大小没有直接喂进去。Stage 2 是共享于各基因的小 MLP：它不读药名、SMILES，也不读基因名本身；它根据方向、各自列表内的排名、上下调列表长度和该基因的基线值，输出连续残差。未被点名的基因残差为零，最终保留均值预测。

**`+GENE` 是比均值预测更高，不保证比未处理控制更高。** 最终相对控制的变化要看 LFC 列。这里的 LFC 是官方命名，实际计算为 log1p 表达空间中的差，不是额外算的 log2 fold change。MLP 也不是逐字打印正负号的程序，最终数值以实际解码为准。

分词器实查：`MYC → [277135]`，`+MYC → [236862, 277135]`，`-MYC → [236772, 277135]`。一个基因名可以是一个专用词元，正负号另占一个词元。完整检查见 `tokenization_examples.json`。

### 两个代表性样本

以下固定选预先编号的 Panobinostat draw1 与 K562 draw4，temperature=0.7；不按输出好坏挑样本。完整性以 EOS 状态为准。

#### Tahoe：Panobinostat 0.5 uM（官方温度）

官方样本 `95_006_105-lib_1873`，`cells[0]`，**19,720 维**。生成 8192 个 token，正常 EOS：False。

输入向量里最前面的高表达基因：

| 基因 | 输入值 | 系统角色 |
| --- | --- | --- |
| SERPINE1 | 2.0170 | 限制纤溶酶系统，参与细胞外环境调节 |
| FNDC3B | 1.7062 | 与细胞铺展、黏附及分化相关 |
| NDRG1 | 1.5421 | 参与应激响应、生长与分化调节 |
| GAPDH | 1.5175 | 糖代谢供能的一步，也兼任其他任务 |
| MDM2 | 1.4576 | 给 p53 等蛋白打降解标签，调节生长检查点 |
| MT-ND4 | 1.4576 | 线粒体呼吸链/ATP合成装置的组件，参与供能 |
| ANXA2 | 1.3939 | 结合膜脂，参与生长和信号传递 |
| SPTBN1 | 1.3749 | 连接细胞膜与骨架，支撑细胞形状 |

处理条件开头：

```text
Drug name: Panobinostat
Drug SMILES: Cc1[nH]c2ccccc2c1CCNCc1ccc(/C=C/C(=O)NO)cc1
Concentration: 0.5 uM
```

排序后进入 Prompt 的 Source 开头：

```text
Source: SERPINE1 FNDC3B NDRG1 GAPDH MDM2 MT-ND4 ANXA2 SPTBN1 PDE4D SMAD3 ITGB1 CA12 MYO1E PTK2 SPAG9 FTL GOLGA4 MT-ND5 USP34 TMSB10 CHD2 FMNL2 BIRC6 GBE1 PABPC1 ACTG1 MT-CO1 SOD2 PTPRJ HELZ ...
```

模型真实输出的开头（完整内容另存，没有人工改名或排序）：

```text
+HSPA5 -MDM2 +HSP90B1 -CA12 +SAT1 -SMAD3 +H3-3B -PTPRJ +CALR -FNDC3B +ZSWIM6 -GRB10 +H1-0 -GBE1 +DHRS2 -NDRG1 +HSP90AA1 -SOD2 +ARL6IP1 -KANSL1 +EXT1 -SPTBN1 +SND1 -PDE4D +NOLC1 -USP34 +RPS5 -PARD3 +JPT1 -PTPRJ +MYH9 -PTK2 +PDIA4 -NRIP1 +CALM2 -ITSN2 +DDX5 -USP3 +RRM2 -IGFBP3
```

| 生成符号 | 系统角色 | 控制值 | 均值预测 | MLP 残差 | 最终预测 | LFC |
| --- | --- | --- | --- | --- | --- | --- |
| +HSPA5 | 内质网中的蛋白折叠伴护和应激调节 | 0.4500 | 0.4115 | 0.4367 | 0.8482 | 0.3982 |
| -MDM2 | 给 p53 等蛋白打降解标签，调节生长检查点 | 1.4576 | 1.4755 | 0.1187 | 1.5943 | 0.1366 |
| +HSP90B1 | 内质网蛋白伴护，稳定并帮助折叠其他蛋白 | 0.8110 | 0.8188 | 0.4524 | 1.2711 | 0.4601 |
| -CA12 | 参与二氧化碳转换和酸碱平衡 | 1.3055 | 1.2973 | 0.0137 | 1.3110 | 0.0055 |
| +SAT1 | 调节精胺/亚精胺等多胺的代谢与浓度 | 0.6663 | 0.6617 | 0.4414 | 1.1031 | 0.4367 |
| -SMAD3 | 把TGF-β信号传到细胞核，调节基因活动和增殖 | 1.3158 | 1.3526 | -0.5542 | 0.7983 | -0.5174 |
| +H3-3B | 组蛋白组件，参与DNA包装与染色质状态 | 0.3212 | 0.3137 | 0.4213 | 0.7350 | 0.4138 |
| -PTPRJ | 去除蛋白磷酸标签，调节生长与分化信号 | 1.0495 | 1.0494 | -0.4671 | 0.5823 | -0.4672 |
| +CALR | 内质网蛋白折叠质控，并参与钙平衡 | 0.2048 | 0.2521 | 0.4146 | 0.6667 | 0.4619 |
| -FNDC3B | 与细胞铺展、黏附及分化相关 | 1.7062 | 1.6758 | -0.5951 | 1.0807 | -0.6255 |
| +ZSWIM6 | 带SWIM结构域，可能参与DNA或蛋白相互作用；功能不宜简化为单一开关 | 0.5853 | 0.5770 | 0.4267 | 1.0037 | 0.4184 |
| -GRB10 | 生长因子受体的接头蛋白，调节信号传递 | 1.0495 | 1.0366 | -0.4948 | 0.5418 | -0.5077 |

完整链路：[walkthrough_tahoe.md](walkthrough_tahoe.md)；完整向量：[input_tahoe.json](/home/lmxxf/work/ica-lens-qwen38-27b-v3/experiments/cellgemma_demo_20261204_artifacts/input_tahoe.json)；全基因对账：[walkthrough_tahoe.csv](/home/lmxxf/work/ica-lens-qwen38-27b-v3/experiments/cellgemma_demo_20261204_artifacts/walkthrough_tahoe.csv)；原始生成：[outputs/C16.json](/home/lmxxf/work/ica-lens-qwen38-27b-v3/experiments/cellgemma_demo_20261204_artifacts/outputs/C16.json)。

注意：本例 `-MDM2` 最终 MLP 残差却为正，不能用“相对均值与相对控制不同”来解释，因为残差本身已经翻号。这里保留的是官方解析器对重复项的最后写入结果；第 6 节给出了可逐项复算的同类例子。

#### K562：MYC 敲低（官方温度）

官方样本 `GGGACCTGTCATGGCC-1`，`cells[0]`，**18,238 维**。生成 1799 个 token，正常 EOS：True。

输入向量里最前面的高表达基因：

| 基因 | 输入值 | 系统角色 |
| --- | --- | --- |
| MT-CO3 | 5.6604 | 线粒体呼吸链/ATP合成装置的组件，参与供能 |
| MT-CO2 | 5.4496 | 线粒体呼吸链/ATP合成装置的组件，参与供能 |
| MT-CO1 | 5.1408 | 线粒体呼吸链/ATP合成装置的组件，参与供能 |
| MT-ND4 | 4.9293 | 线粒体呼吸链/ATP合成装置的组件，参与供能 |
| MT-ATP6 | 4.9089 | 线粒体呼吸链/ATP合成装置的组件，参与供能 |
| FTL | 4.8755 | 把铁存起来，减少游离铁的损伤 |
| EEF1A1 | 4.8583 | 把携带氨基酸的 tRNA 送到核糖体 |
| RPLP1 | 4.5551 | 核糖体组件，参与蛋白质生产 |

处理条件开头：

```text
Gene knockdown: MYC
MYC functional EP300
MYC functional BIN1
MYC functional MAX
MYC functional TRRAP
MYC functional ZBTB17
MYC functional BRCA1
MYC functional FBXW7
MYC functional CDKN2A
MYC functional TP53
MYC functional KAT2A
MYC functional GSK3B
MYC functional E2F1
MYC functional CDCA7L
MYC functional SMAD3
MYC functional HIF1A
MYC functional DNMT3A
MYC functional HDAC1
MYC functional KAT2B
MYC functional SKP1
MYC functional IGF2BP1
EP300 functional MAX
EP300 functional TRRAP
EP300 functional ZBTB17
EP300 functional BRCA1
EP300 functional FBXW7
EP300 functional CDKN2A
EP300 functional TP53
EP300 functional KAT2A
EP300 functional E2F1
EP300
...
```

排序后进入 Prompt 的 Source 开头：

```text
Source: MT-CO3 MT-CO2 MT-CO1 MT-ND4 MT-ATP6 FTL EEF1A1 RPLP1 RPS12 MT-CYB MT-ND1 RPS3 RPS8 MT-ND3 RPS27A RPS23 RPLP0 YBX1 RPL19 RPSA FTH1 RPS15 RPS19 RPL10 MT-ND2 RPL18A RPL11 PTMA NPM1 RPS4X ...
```

模型真实输出的开头（完整内容另存，没有人工改名或排序）：

```text
+GYPB -PSMG1 +BLVRB -C1QBP +HBD -HSP90AA1 +SLC25A37 -PAICS +ALAS2 -HSPE1 +HBZ -WDR43 +LGALS1 -CCT5 +CTSL -RRP1B +BTG1 -TSR1 +CRYM -PHB1 +FAM178B -TOMM5 +CPXM1 -TOMM40 +ASRGL1 -SNRPD1 +SLC7A8 -NPM1 +SLC4A1 -ENO1 +FEZ1 -PPA1 +FAM83A -HSPD1 +TF -NOP16 +PSAP -NCL +FAXDC2 -SRM
```

| 生成符号 | 系统角色 | 控制值 | 均值预测 | MLP 残差 | 最终预测 | LFC |
| --- | --- | --- | --- | --- | --- | --- |
| +GYPB | 红细胞膜糖蛋白，是血型抗原的载体之一 | 0.9823 | 1.1162 | 0.5616 | 1.6778 | 0.6955 |
| -PSMG1 | 帮助组装蛋白酶体这个蛋白回收装置 | 1.9637 | 1.8893 | 0.0473 | 1.9366 | -0.0272 |
| +BLVRB | 胆绿素还原酶，参与血红素分解相关代谢 | 0.4427 | 0.5168 | 0.5699 | 1.0866 | 0.6439 |
| -C1QBP | 多功能结合蛋白，涉及补体调节和RNA加工相关过程 | 2.4731 | 2.2828 | -0.7877 | 1.4951 | -0.9781 |
| +HBD | 血红蛋白δ亚基，参与携氧蛋白的组成 | 0.7485 | 0.8104 | 0.5500 | 1.3605 | 0.6120 |
| -HSP90AA1 | 蛋白折叠伴护，帮助其他蛋白保持可用形状 | 3.4541 | 3.3185 | -0.7391 | 2.5794 | -0.8747 |
| +SLC25A37 | 把铁送入线粒体，供血红素等合成使用 | 0.6072 | 0.7051 | 0.5428 | 1.2478 | 0.6406 |
| -PAICS | 嘌呤合成的两步酶，为核酸原料供给服务 | 2.0746 | 1.9208 | -0.7593 | 1.1616 | -0.9130 |
| +ALAS2 | 红系细胞合成血红素流程的第一步酶 | 0.0000 | 0.1606 | 0.5526 | 0.7132 | 0.7132 |
| -HSPE1 | 与其他伴护蛋白配合帮助蛋白折叠 | 3.0335 | 2.7971 | -0.7353 | 2.0617 | -0.9718 |
| +HBZ | 早期发育阶段的血红蛋白亚基 | 2.1744 | 2.3313 | 0.4739 | 2.8052 | 0.6308 |
| -WDR43 | 参与核糖体RNA加工及小亚基装配 | 1.4682 | 1.3989 | -0.7062 | 0.6926 | -0.7756 |

完整链路：[walkthrough_k562.md](walkthrough_k562.md)；完整向量：[input_k562.json](/home/lmxxf/work/ica-lens-qwen38-27b-v3/experiments/cellgemma_demo_20261204_artifacts/input_k562.json)；全基因对账：[walkthrough_k562.csv](/home/lmxxf/work/ica-lens-qwen38-27b-v3/experiments/cellgemma_demo_20261204_artifacts/walkthrough_k562.csv)；原始生成：[outputs/C11.json](/home/lmxxf/work/ica-lens-qwen38-27b-v3/experiments/cellgemma_demo_20261204_artifacts/outputs/C11.json)。

MYC 与固定观察指标（不是挑选变化最大的基因）：

| 基因 | 职责 | 控制值 | 均值预测 | 最终预测 | LFC |
| --- | --- | --- | --- | --- | --- |
| MYC | 调节一批生长、分裂及代谢基因的转录因子 | 0.9823 | 0.8441 | 0.8424 | -0.1399 |
| NPM1 | 参与核糖体组件运输、蛋白伴护和增殖调节 | 3.8549 | 3.6692 | 3.0712 | -0.7836 |
| NCL | 参与核糖体合成和成熟，支撑蛋白生产装置 | 3.3905 | 3.1888 | 2.6212 | -0.7693 |
| PCNA | 帮助DNA复制连续进行，也参与DNA修复 | 1.4682 | 1.3516 | 1.3516 | -0.1166 |
| CDK1 | 推动细胞从准备阶段进入有丝分裂 | 0.8722 | 0.8187 | 0.8187 | -0.0535 |
| CDKN1A | 抑制细胞周期激酶，相当于分裂流程的刹车 | 0.0000 | 0.0176 | 0.0176 | 0.0176 |

## 2. 同一个 Tahoe 样本上的六方案筛选

**本节及后续主对照为 greedy；达到 8192 上限的条目仅是生成前缀的重建，不能当完整连续预测。结束状态逐条标出，官方温度的对照见第 6 节。**

Source 和数值均值基线完全相同，只改处理条件。全部用 0.5 uM，便于控制变量；相同浓度不等于相同药理效力。除 Panobinostat 沿用官方含立体信息的示例外，本次 PubChem 字段是 ConnectivitySMILES，未编码全部立体异构信息。下表“平均绝对 LFC”量的是整体表达变化，“残差 L2”量的是超出均值预测的部分，两者都不是疗效分数。

| 药物 | 结束状态 | 已知作用入口 | 平均绝对 LFC | 残差 L2 | 改写基因数 | 与均值 LFC 的 cosine |
| --- | --- | --- | --- | --- | --- | --- |
| Panobinostat | 截断 | HDAC：改变染色质开放状态 | 0.0133 | 6.3022 | 3488 | 0.3409 |
| Palbociclib | EOS | CDK4/6：阻滞细胞周期推进 | 0.0057 | 2.4568 | 1547 | 0.5109 |
| Trametinib | 截断 | MEK1/2：压制生长信号传递 | 0.0068 | 3.5332 | 2223 | 0.4835 |
| Bortezomib | EOS | 蛋白酶体：阻断蛋白垃圾回收 | 0.0040 | 1.5495 | 355 | 0.7189 |
| Olaparib | EOS | PARP：干预DNA损伤修复 | 0.0053 | 2.4889 | 975 | 0.5686 |
| Ruxolitinib | EOS | JAK1/2：抑制细胞因子信号 | 0.0040 | 1.5383 | 359 | 0.7483 |

残差向量两两 cosine：1 表示方向一致，0 接近无关，负值表示相反。比较的是模型增加的特异性部分，而非共同控制背景。

| 药物 | Panobinostat | Palbociclib | Trametinib | Bortezomib | Olaparib | Ruxolitinib |
| --- | --- | --- | --- | --- | --- | --- |
| Panobinostat | 1.0000 | 0.0927 | 0.0778 | 0.0690 | 0.0475 | 0.0874 |
| Palbociclib | 0.0927 | 1.0000 | 0.0233 | 0.0326 | 0.0942 | 0.0318 |
| Trametinib | 0.0778 | 0.0233 | 1.0000 | 0.4519 | 0.3906 | 0.4357 |
| Bortezomib | 0.0690 | 0.0326 | 0.4519 | 1.0000 | 0.5500 | 0.7493 |
| Olaparib | 0.0475 | 0.0942 | 0.3906 | 0.5500 | 1.0000 | 0.5187 |
| Ruxolitinib | 0.0874 | 0.0318 | 0.4357 | 0.7493 | 0.5187 | 1.0000 |

### 固定功能面板：看“哪类工作受到影响”

面板在运行前固定，采用成员基因的平均 LFC，属于粗略读数，不是通路富集检验，更不是对细胞生死或休眠的直接测量。单基因常有多个作用，不应强行理解成一个唯一功能开关。这里预测 RNA 表达，不是蛋白活性；抑制某种激酶的药物并不必然让该激酶的 RNA 下降。

| 药物 | 细胞周期/复制 | 应激/蛋白质处理 | 周期刹车/损伤响应 | 生长信号反馈 | 细胞因子/干扰素 | 核糖体/制造蛋白 |
| --- | --- | --- | --- | --- | --- | --- |
| Panobinostat | 0.1416 | 0.1562 | -0.0815 | 0.0606 | -0.0053 | 0.1310 |
| Palbociclib | 0.0089 | 0.0060 | 0.0066 | -0.0109 | -0.0078 | 0.0737 |
| Trametinib | 0.0059 | 0.0209 | 0.0260 | -0.0377 | 0.0003 | 0.3097 |
| Bortezomib | 0.0061 | 0.0459 | 0.0081 | -0.0098 | -0.0017 | 0.2003 |
| Olaparib | -0.0024 | 0.0402 | 0.0081 | -0.0357 | -0.0086 | 0.2143 |
| Ruxolitinib | 0.0061 | 0.0543 | 0.0081 | -0.0085 | -0.0017 | 0.2145 |

实际业务可以先明确想观察的方向，再从不同输出模式中选少量候选做真实实验；不是按总变化最大选“最好药”。如果从六个候选先选两个，首轮真实条件数可由六减到二，这是工作流示意，不是本实验已证实节省的金额或成功率。

## 3. 同一条件的浓度梯度

| 浓度 uM | 结束状态 | 平均绝对 LFC | 残差 L2 | 改写基因数 | 与 0.5 uM 的残差 cosine |
| --- | --- | --- | --- | --- | --- |
| 0.01 | 截断 | 0.0112 | 5.6025 | 2907 | 0.4058 |
| 0.1 | 截断 | 0.0122 | 5.8748 | 3279 | 0.6797 |
| 0.5 | 截断 | 0.0133 | 6.3022 | 3488 | 1.0000 |
| 5.0 | 截断 | 0.0140 | 6.5035 | 3537 | 0.6196 |

这组只改浓度。模型收到的是文本中的浓度，不是求解药物动力学方程；是否单调、是否出现平台，必须看实测，不能从“大浓度应该更强”反推改写结果。

## 4. 名称 vs 结构：交叉错配

分别取 Panobinostat（P）和 Bortezomib（B）的完整输入做参考。去名称保留空字段，去结构同理；错配保持其余字段完全相同。比较生成残差更接近哪一个完整输入。

| 条件 | 与完整 P 的 cosine | 与完整 B 的 cosine | 与 P 的 Top50 Jaccard | 与 B 的 Top50 Jaccard |
| --- | --- | --- | --- | --- |
| noname_Panobinostat | 0.8813 | 0.0734 | 1.0000 | 0.0204 |
| noname_Bortezomib | 0.0822 | 0.8904 | 0.0204 | 0.7241 |
| nostructure_Panobinostat | 0.1235 | 0.4465 | 0.0204 | 0.1765 |
| nostructure_Bortezomib | 0.0985 | 0.3688 | 0.0204 | 0.1765 |
| name_Pano_structure_Bort | 0.0702 | 0.9428 | 0.0204 | 0.8182 |
| name_Bort_structure_Pano | 0.8703 | 0.0643 | 0.9608 | 0.0204 |

这能测输入字段的控制力。即使结构占主导，也不能据此证明模型理解化学：它可能记住了训练中见过的 SMILES。空字段与冲突字段也是分布外输入，因此反映的是这组探针下的行为，不是普适机制定论。

## 5. Mean Global：语言提示与数值基线分别消融

### 只改 Prompt 中的均值序列

下面的 Stage 2 数值 baseline 始终使用同一个正确基线，只动 Stage 1 看到的字符串。乱序/倒序保留原来的基因集合；source 改成控制序列；other_cell 换成同数据集 cells[1] 的均值预测排序；empty 留空。

| 条件 | 残差 cosine 对原始 | Top50 Jaccard | 残差 RMSE | 最终 LFC cosine |
| --- | --- | --- | --- | --- |
| mean_shuffled | 0.6009 | 0.2048 | 0.0375 | 0.6401 |
| mean_reverse | 0.5532 | 0.2195 | 0.0392 | 0.5988 |
| mean_source | 0.8500 | 0.9038 | 0.0242 | 0.8637 |
| mean_other_cell | 0.6249 | 0.2821 | 0.0370 | 0.6640 |
| mean_empty | 0.6301 | 0.5385 | 0.0368 | 0.6662 |

### 固定 Stage 1 输出，只换 Stage 2 数值基线

| 数值变体 | 最终 LFC cosine 对原始 | 最终 LFC RMSE | 平均绝对 LFC |
| --- | --- | --- | --- |
| zero_mean_control_only | 0.9850 | 0.0082 | 0.0108 |
| shuffled_numeric_baseline | 0.3403 | 0.1841 | 0.1058 |

数值基线会直接加回最终表达，而且作为 MLP 输入改变残差幅度。因而“语言模型对均值文字不敏感”和“完整系统不依赖均值”是两件不同的事。

## 6. 随机性与性能账单

主实验使用 greedy 来隔离条件变化；官方建议的 temperature=0.7 另跑三个 Panobinostat 随机抽样和一个 K562 样本，四条在同批使用共同 RNG 种子 1729，批内每行分别抽样。其余 top_k=64、top_p=0.95 沿用 checkpoint 配置。

| 对照 | 残差 cosine 对 greedy | Top50 Jaccard | 残差 RMSE | 文本完全相同 |
| --- | --- | --- | --- | --- |
| repeat_greedy | 0.8856 | 0.9231 | 0.0214 | False |
| sample_Pano_draw1 | 0.7668 | 0.6780 | 0.0300 | False |
| sample_Pano_draw2 | 0.7715 | 0.6780 | 0.0297 | False |
| sample_Pano_draw3 | 0.7822 | 0.6949 | 0.0292 | False |

模型加载耗时 **96.36 秒**，权重设备占用 **14.40 GiB**。运行使用 PyTorch 2.14.1+cu130 / Transformers 5.25.1，原生 SDPA。GB10 是统一内存；设备分配与进程 RSS 不应相加当作两块独立内存。

| 编号 | 条件 | 输入 token | 输出 token | 批大小 | 整批秒数 | 设备分配峰值 GiB | EOS |
| --- | --- | --- | --- | --- | --- | --- | --- |
| C01 | screen_Olaparib | 4147 | 2279 | 4 | 560.50 | 17.09 | True |
| C02 | name_Pano_structure_Bort | 4141 | 679 | 4 | 560.50 | 17.09 | True |
| C03 | mean_reverse | 4128 | 8192 | 4 | 560.50 | 17.09 | False |
| C04 | noname_Bortezomib | 4139 | 993 | 4 | 560.50 | 17.09 | True |
| C05 | mean_source | 4128 | 8192 | 18 | 885.69 | 27.42 | False |
| C06 | dose_0.1 | 4128 | 8192 | 18 | 885.69 | 27.42 | False |
| C07 | nostructure_Bortezomib | 4102 | 1675 | 18 | 885.69 | 27.42 | True |
| C08 | official_k562_MYC | 4484 | 4351 | 18 | 885.69 | 27.42 | True |
| C09 | screen_Palbociclib | 4149 | 4123 | 18 | 885.69 | 27.42 | True |
| C10 | sample_Pano_draw3 | 4128 | 8192 | 4 | 575.20 | 17.32 | False |
| C11 | sample_k562_draw4 | 4484 | 1799 | 4 | 575.20 | 17.32 | True |
| C12 | mean_other_cell | 4128 | 8192 | 18 | 885.69 | 27.42 | False |
| C13 | noname_Panobinostat | 4126 | 8192 | 18 | 885.69 | 27.42 | False |
| C14 | dose_5.0 | 4128 | 8192 | 18 | 885.69 | 27.42 | False |
| C15 | repeat_greedy | 4128 | 8192 | 18 | 885.69 | 27.42 | False |
| C16 | sample_Pano_draw1 | 4128 | 8192 | 4 | 575.20 | 17.32 | False |
| C17 | mean_empty | 2129 | 8192 | 18 | 885.69 | 27.42 | False |
| C18 | mean_shuffled | 4128 | 8192 | 18 | 885.69 | 27.42 | False |
| C19 | screen_Bortezomib | 4142 | 727 | 18 | 885.69 | 27.42 | True |
| C20 | screen_Ruxolitinib | 4139 | 735 | 18 | 885.69 | 27.42 | True |
| C21 | dose_0.01 | 4129 | 8192 | 18 | 885.69 | 27.42 | False |
| C22 | screen_Trametinib | 4165 | 8192 | 18 | 885.69 | 27.42 | False |
| C23 | nostructure_Panobinostat | 4101 | 907 | 18 | 885.69 | 27.42 | True |
| C24 | screen_Panobinostat | 4128 | 8192 | 18 | 885.69 | 27.42 | False |
| C25 | name_Bort_structure_Pano | 4129 | 8192 | 18 | 885.69 | 27.42 | False |
| C26 | sample_Pano_draw2 | 4128 | 8192 | 4 | 575.20 | 17.32 | False |

同批条件的耗时和内存峰值共用一次测量，不能逐行相加，也不能把整批耗时宣称为单条独占时延。本次采样也为并行批次，不据此声称已测单条独占时延。首次加载尝试因可选 kernels 依赖检查失败，随后关闭该加速路径重载；失败日志保留，未伪造为完成推理。

### 输出完整性与重复符号

| 条件 | 正常 EOS | 重复出现次数 | 同时有正负号的基因数 | 未识别项 |
| --- | --- | --- | --- | --- |
| screen_Olaparib | True | 83 | 0 | 0 |
| name_Pano_structure_Bort | True | 0 | 0 | 0 |
| mean_reverse | False | 515 | 0 | 0 |
| noname_Bortezomib | True | 8 | 1 | 0 |
| mean_source | False | 493 | 1 | 0 |
| dose_0.1 | False | 573 | 0 | 0 |
| nostructure_Bortezomib | True | 126 | 0 | 0 |
| official_k562_MYC | True | 442 | 11 | 26 |
| screen_Palbociclib | True | 437 | 0 | 0 |
| sample_Pano_draw3 | False | 525 | 0 | 0 |
| sample_k562_draw4 | True | 21 | 1 | 3 |
| mean_other_cell | False | 499 | 1 | 0 |
| noname_Panobinostat | False | 332 | 1 | 0 |
| dose_5.0 | False | 224 | 0 | 0 |
| repeat_greedy | False | 340 | 1 | 0 |
| sample_Pano_draw1 | False | 534 | 0 | 0 |
| mean_empty | False | 302 | 0 | 0 |
| mean_shuffled | False | 486 | 0 | 0 |
| screen_Bortezomib | True | 2 | 1 | 0 |
| screen_Ruxolitinib | True | 3 | 0 | 0 |
| dose_0.01 | False | 853 | 0 | 0 |
| screen_Trametinib | False | 1769 | 11 | 0 |
| nostructure_Panobinostat | True | 6 | 0 | 0 |
| screen_Panobinostat | False | 342 | 0 | 0 |
| name_Bort_structure_Pano | False | 359 | 0 | 0 |
| sample_Pano_draw2 | False | 568 | 1 | 0 |

严格沿用官方重建逻辑，没有替模型删除重复项：先分别按上下调序列排名，再写回基因槽位；重复索引最后一次写入覆盖前面的值，同时出现正负号的基因最终由后处理的 down 列表覆盖。这是参考代码的处理方式，不应把输出误称为无矛盾的基因集合。达到长度上限的变体只作为异常响应诊断，它的 MLP 长度特征与数值不是完整生成的最终值。

被解析器过滤不一定是乱码：官方采样 K562 的 `+HLA-B`、`+MEGF11`、`+STRA6` 是基因符号，但不在该数据集的输出基因列表内，参考代码会丢弃。greedy K562 还出现了 `functional` 等非目标词项。

具体例子：greedy K562 中 `-WDR43` 出现四次，按各自排名解码的残差依次约为 −0.947、−0.043、−0.020、+0.0575，最后一次覆盖了前面三次。原始证据见 `decoder_trace_WDR43.json`。这说明长尾重复会改变连续数值，而且 MLP 没有把正负方向写成严格数学约束。

### 固定前缀复核：排除长尾长度的影响

这是看到截断后补做的后处理审计：每个条件固定取前 50 个 up 和前 50 个 down，重新解码。它故意改变了官方解码输入，所以只用来核对前部模式，不作为正式完整表达预测，也不能用它否定真实响应涉及的基因数量差异。

| 条件A | 条件B | 固定前缀残差 cosine |
| --- | --- | --- |
| repeat_greedy | screen_Panobinostat | 0.9989 |
| noname_Panobinostat | screen_Panobinostat | 0.9990 |
| name_Pano_structure_Bort | screen_Bortezomib | 0.9559 |
| name_Pano_structure_Bort | screen_Panobinostat | 0.0528 |
| name_Bort_structure_Pano | screen_Panobinostat | 0.9986 |
| name_Bort_structure_Pano | screen_Bortezomib | 0.0508 |
| mean_source | screen_Panobinostat | 0.9908 |
| mean_reverse | screen_Panobinostat | 0.3882 |
| mean_shuffled | screen_Panobinostat | 0.3604 |
| mean_other_cell | screen_Panobinostat | 0.4808 |
| mean_empty | screen_Panobinostat | 0.7283 |

| 浓度 uM | 固定前缀残差 L2 | 固定前缀平均绝对 LFC |
| --- | --- | --- |
| 0.01 | 0.8505 | 0.003478 |
| 0.1 | 0.8801 | 0.003486 |
| 0.5 | 0.8807 | 0.003490 |
| 5.0 | 0.8815 | 0.003470 |

## 7. 复现与文件索引

- `run.sh`：继续/复现入口；自动跳过已完成结果。
- `run_experiments.py`：模型加载、全部条件、生成、官方 MLP 数值重建。
- `prepare_drugs.py` / `drugs.json`：PubChem 结构来源及原始 API 返回。
- `EXPERIMENT_PLAN.md`：运行前固定设计与边界。
- `manifest.json`：条件编号和揭盲标签。
- `outputs/Cxx_prompt.txt`、`outputs/Cxx.json`：完整 Prompt、原始生成 token/text、全维数值和性能。
- `analyze.py` / `analysis.json`：固定面板、全部两两对比、数值基线消融。
- `prefix_audit.py` / `prefix_audit.json`：固定前缀的后处理复核。
- `input_tahoe.json` / `input_k562.json`：原始官方预处理向量。
- `walkthrough_*.md` / `walkthrough_*.csv`：完整输入到输出的直观对账。
- `memory_samples.jsonl`、`environment.json`、`environment_notes.md`：运行环境与统一内存记录。
- `sources/README.md`：本次使用的官方代码与说明快照。

```bash
cd /home/lmxxf/work/memory-of-my-gemini/doc/grocery-haven/cellgemma-demo-20261204
./run.sh
```

## 来源

- [Google CellGemma 官方模型卡与示例代码](https://huggingface.co/google/cellgemma-e4b)：管线与示例输入，固定 snapshot `6212145e0131d3744171739ea5232afc6aaa7c76`。
- 药物结构的具体 PubChem API URL 与返回内容见 `drugs.json`。
- 基因功能注释来源与原始摘要见 `gene_annotations.json`，功能解释只用于阅读输出，不参与模型计算。
- 药物作用类别参照 [BfArM 机制分类](https://www.bfarm.de/SharedDocs/Downloads/DE/BfArM/Europa/infothek_uebersicht-wirkmechanismus.pdf?__blob=publicationFile)、[NCI CanMED](https://seer.cancer.gov/oncologytoolbox/canmed/ndconc/?ordering=publishedmajorclass&p=15&page=352) 与 [DailyMed Bortezomib](https://www.dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?audience=consumer&setid=c40e6a28-d577-43d4-bca6-bef28da1d580)。

## 实测判定

### 名称、结构与均值：哪些结论站得住

- **本组探针中，结构字符串比名称更有控制力。** 固定前 50 个 up + 50 个 down 后，相同输入重复 cosine 为 0.9989；去掉 Panobinostat 名称为 0.9990。名字写 Panobinostat、结构给 Bortezomib 时，与完整 Bortezomib 为 0.9559，与完整 Panobinostat 只有 0.0528。这个效应远超过基准波动。但结构字符串也可能是训练记忆的索引：未做未见分子、等价 SMILES 重写或独立真实标签测试，不能称为“理解化学”或“排除记忆”。
- **均值提示中的顺序有作用。** 固定前缀下，均值改成 Source 后 cosine 仍为 0.9908；倒序为 0.3882，乱序为 0.3604，换另一细胞为 0.4808，留空为 0.7283。倒序和乱序连基因集合都没变，模型仍明显改变输出，说明排序不是装饰。
- **数值均值是另一条独立通道。** 固定生成文本，把解码基线从 mean-shift 换成 control-only，LFC cosine 为 0.9850，但平均绝对变化下降；乱配数值基线则 cosine 降到 0.3403。后者同时破坏了基因与表达值的对应，不能把这个巨大效应都算成“对均值的依赖”。这里的机械依赖也不能反过来证明模型作弊。
- **并非只给所有药同一个答案。** 六种药的残差有明显差异，例如正常结束的 Olaparib 与 Palbociclib cosine 为 0.0942。也有相近者，例如 Bortezomib 与 Ruxolitinib 为 0.7493。差异存在不等于机制预测正确；固定功能面板也没有替每种药自动给出教科书式模式。

### 浓度与“前置筛子”：能看到什么，不能夸什么

浓度从 0.01、0.1、0.5 到 5.0 uM，greedy 截断前缀重建的残差 L2 为约 5.60、5.87、6.30、6.50。它确实会响应浓度字段。不过四条都达到生成上限，不能把这个表称为完整且校准过的剂量反应曲线。

把前缀统一为每方向 50 个后，残差 L2 约为 0.851、0.880、0.881、0.881；平均绝对 LFC 在最高浓度反而略低。这说明输出的基因身份/排序变化与“反应强度”不是同一回事，而且固定前缀本身又去掉了受影响基因数量的信息。合理结论是“看到了浓度敏感性”，不是“验证了剂量反应规律”。

业务上可把六个条件的预测向量放在同一张表里，挑相互区别明显、符合预先研究方向的少量方案去做真实实验。这能减少首轮要做的条件数，但本轮没有证明候选命中率、实际节省成本，或哪种药更好。尤其不能拿整体变化最大作为药效最优的排序标准。

### 真正的工程问题在生成与解码接口

单个基因名是专用 token，但输出不保证是干净的无重复集合。参考解码器把同一基因的重复项按最后一次覆盖；它也没有强制 up 一定为正、down 一定为负。greedy K562 的 `-WDR43` 在早期排名解码为 −0.947，长尾再次出现后变成 +0.0575，并覆盖前值。这不是生物学解释，而是可以逐项复算的接口行为。

因此，正式拿去筛选前至少应把生成长度、重复/冲突处理、解码稳定性写成明确约定，并用同一细胞背景下真实处理后的表达标签，与 mean-shift 基线作配对验证。此次没有用人工去重或改正符号去美化答案；原始问题与结果一并保留。
