# exp4 ASTC L10→L11 实测记录

2026-11-22：用户授权完成5分支、10问题，考卷逐字复制exp3b cases_exp3b.json，不改文档、问题或目标答案。重数据目录为 /home/lmxxf/work/ica-lens-qwen38-27b-v3/experiments/exp4_astc_soft_token/。

## 原始来源与核对

- 论文 https://arxiv.org/html/2610.41291v2 ，公式2–5，算法1，附录M.1/M.2/M.4。
- 官方仓 https://github.com/RISE-X-Lab/Agentic-Soft-Token ，锁定commit cbb6eef1e3f9feb86136ebbef4e869b3bc50be46。已保存树与关键源文件于重数据目录upstream/。
- QA8阈值chi<0.55、psi<0.75、postcast merge error<=0.50，16软槽。不能混为AppWorld默认0.60/0.80/0.50。
- 原代码adaptive_pool逐项复用：均值方向最近成员作锚→一次剔除离群→FP32均值并转运行dtype→最大相对重构误差检查；拒绝或单例保留原词。保留官方最小提交门槛：max(ceil(256/53),ceil(eligible*0.05))。
- 固定reader不是无数据：论文用独立Train/Dev端点状态的trace-normalized cov谱基。官方9B校准不能直接当27B校准。本实验迁移使用既有ICA训练集前2份英文和2份中文文章各768tokens（不含本次测试文档/问题），以L10端点S S^T平均归一化协方差的前16特征向量冻结Q；无梯度，无模型权重更新。输入与谱基另存，明确是27B迁移而非原基准分数复现。

## 物理一致性

- 模型原生GDN前向完全保留，仅在L10原chunk调用外侧捕获原生key/value/decay/beta/final_state；额外FP32递推计算未乘beta的新息delta，保存递推末状态相对原生chunk末状态误差。psi从原生末状态与冻结Q作ridge回读，lambda=1e-4，epsilon=1e-6。
- 手动逐层前向：文档L0..L10完整处理，缓存只复制下段状态；L10边界替换残差序列，然后在新建的上段缓存上跑L11..L63。软词元逻辑位置=max(G)，原词位置不重编，RoPE按该位置计算。
- 之后整段追加问题，从L0到L63运行，使用原文档长度N后的绝对位置。问题全程未用于选择。每层注意力掩码以该层实际缓存长度右对齐，不能让L3/L7原长与上段短长串台。
- 每分支断言：L3/L7 cache长度=N；其余14个Full Attention层长度=边界实际长度。除后段保留比外另报全16层KV比例。即便后段25%，总KV也约34.375%，不能与SelKV全16层25%当成完全相同内存成本。

## 五个分支及约束冲突处理

1. Full-KV：无变动，需与exp3b Full基线对账。
2. ASTC-Native：QA8阈值、数字/带数字或下划线标识符/精确十六进制颜色/文档边界保护、16槽、bounded pooling和提交门槛均不放宽。记录真实rho和线索原词/软组数。
3. ASTC-GDN-25%：严格预算消融，不冒充Native。按max(chi/0.55,psi/0.75)从最可消化位置开始，P=0优先，选择足够位置池化至16组达到floor(n/4)；若不够则进一步纳入低分保护词。记录protected_override、保护词被合并数、超过误差界的幅度。保护下限大于预算时不能声称同时保护且25%。
4. L10-Forced-4to1-Merge：与exp3b强制组相同分段（线索前/线索/线索后）及4词块边界，余数并入末块，FP32均值、组末位置；放宽Native判据/保护，单列违例。
5. L10-Eviction-25%：与分支4精确同预算、同组末逻辑位置，只留组末原残差、不平均，隔离混合操作本身；这不是原SelKV逐KV头的注意力选拔。

## 环境与检查

- 同一逐块FP8→BF16流式加载器；64层全模型；ICA L31/L47/L55/L63全5120轴。
- 0.25秒独立内存看护，MemAvailable<20GiB或系统已用>100GiB则终止，日志memory_watch.json；分支结束del/gc/empty_cache。
- test_astc.py通过：Native保护词不变、postcast bound、严格25%预算、强制线索floor(n/4)、逻辑位置单调。

2026-11-22 22:17:57 独立语料谱基校准完成：4×768 tokens，48×128×16，无测试问题、无梯度更新。

2026-11-22 22:18:06 dense_svg0 Full-KV rho=1.0000 protected_override=0 KL=0.000000 hit=1.00 edit=0.71 output=ellipse, #5679d4, 16s

2026-11-22 22:18:14 dense_svg0 ASTC-Native rho=0.5157 protected_override=0 KL=0.444017 hit=0.33 edit=0.35 output=rect, #5679d4, 0.9

2026-11-22 22:18:21 dense_svg0 ASTC-GDN-25% rho=0.2496 protected_override=257 KL=1.064077 hit=0.00 edit=0.25 output=5, #679d40, 0.1

2026-11-22 22:18:28 dense_svg0 L10-Forced-4to1-Merge rho=0.2496 protected_override=591 KL=1.850755 hit=0.00 edit=0.10 output=rect, #7359, 4s

2026-11-22 22:18:34 dense_svg0 L10-Eviction-25% rho=0.2496 protected_override=432 KL=2.118158 hit=0.00 edit=0.10 output=rect, #9, 92s

2026-11-22 22:18:43 dense_svg1 Full-KV rho=1.0000 protected_override=0 KL=0.000000 hit=1.00 edit=0.71 output=ellipse, #19a6c2, 23s

2026-11-22 22:18:50 dense_svg1 ASTC-Native rho=0.5171 protected_override=0 KL=0.913041 hit=0.33 edit=0.35 output=rect, #19a6c2, 0.9

2026-11-22 22:18:57 dense_svg1 ASTC-GDN-25% rho=0.2496 protected_override=257 KL=1.044751 hit=0.00 edit=0.10 output=11, #47329, 1

2026-11-22 22:19:04 dense_svg1 L10-Forced-4to1-Merge rho=0.2496 protected_override=591 KL=1.950554 hit=0.00 edit=0.10 output=rect, #731a, 5s

2026-11-22 22:19:10 dense_svg1 L10-Eviction-25% rho=0.2496 protected_override=436 KL=2.227165 hit=0.33 edit=0.35 output=ellipse, #3, 1s

2026-11-22 22:19:17 dense_qa0 Full-KV rho=1.0000 protected_override=0 KL=0.000000 hit=1.00 edit=0.81 output=紫藤传感器、偏置漂移误报、灰色

2026-11-22 22:19:23 dense_qa0 ASTC-Native rho=0.4788 protected_override=0 KL=1.360414 hit=0.33 edit=0.62 output=藤传感器、偏置漂移、灰色

2026-11-22 22:19:28 dense_qa0 ASTC-GDN-25% rho=0.2498 protected_override=0 KL=5.565247 hit=0.00 edit=0.00 output=04-04因75

2026-11-22 22:19:33 dense_qa0 L10-Forced-4to1-Merge rho=0.2489 protected_override=238 KL=2.324777 hit=0.00 edit=0.06 output=星、轴停、灰

2026-11-22 22:19:39 dense_qa0 L10-Eviction-25% rho=0.2489 protected_override=180 KL=4.283135 hit=0.00 edit=0.06 output=04-藤置停机，陶瓷测，无

2026-11-22 22:19:45 dense_qa1 Full-KV rho=1.0000 protected_override=0 KL=0.000000 hit=1.00 edit=0.81 output=雾港继电器、受潮触点粘连、灰色

2026-11-22 22:19:50 dense_qa1 ASTC-Native rho=0.4761 protected_override=0 KL=0.787612 hit=0.33 edit=0.56 output=继电器、受潮触点粘连、11

2026-11-22 22:19:55 dense_qa1 ASTC-GDN-25% rho=0.2498 protected_override=0 KL=5.305032 hit=0.00 edit=0.00 output=08-08

2026-11-22 22:19:59 dense_qa1 L10-Forced-4to1-Merge rho=0.2489 protected_override=238 KL=3.434970 hit=0.00 edit=0.00 output=银、阀、黄

2026-11-22 22:20:03 dense_qa1 L10-Eviction-25% rho=0.2489 protected_override=174 KL=4.485175 hit=0.00 edit=0.12 output=触点、更换、1

2026-11-22 22:20:10 dense_qa2 Full-KV rho=1.0000 protected_override=0 KL=0.000000 hit=1.00 edit=0.81 output=白砾隔离栅、绝缘破损漏电、紫色

2026-11-22 22:20:15 dense_qa2 ASTC-Native rho=0.4662 protected_override=0 KL=2.593409 hit=0.33 edit=0.44 output=隔离栅、破损、紫色

2026-11-22 22:20:19 dense_qa2 ASTC-GDN-25% rho=0.2496 protected_override=0 KL=6.900830 hit=0.00 edit=0.00 output=00-00环

2026-11-22 22:20:24 dense_qa2 L10-Forced-4to1-Merge rho=0.2496 protected_override=238 KL=4.187800 hit=0.00 edit=0.19 output=白、绝缘、陶瓷

2026-11-22 22:20:30 dense_qa2 L10-Eviction-25% rho=0.2496 protected_override=177 KL=5.441076 hit=0.00 edit=0.00 output=部件：星；机制：误；备件颜色：未提及

2026-11-22 22:20:36 dense_qa3 Full-KV rho=1.0000 protected_override=0 KL=0.000000 hit=1.00 edit=0.81 output=雾港继电器、受潮触点粘连、绿色

2026-11-22 22:20:41 dense_qa3 ASTC-Native rho=0.4745 protected_override=0 KL=1.565955 hit=0.33 edit=0.62 output=港继电器、受潮触点粘连、无

2026-11-22 22:20:47 dense_qa3 ASTC-GDN-25% rho=0.2498 protected_override=0 KL=4.925128 hit=0.00 edit=0.00 output=14-141715

2026-11-22 22:20:51 dense_qa3 L10-Forced-4to1-Merge rho=0.2481 protected_override=238 KL=3.686885 hit=0.00 edit=0.06 output=星、轴停、绿

2026-11-22 22:20:57 dense_qa3 L10-Eviction-25% rho=0.2481 protected_override=176 KL=4.232685 hit=0.00 edit=0.00 output=部件：星；机制：停；备件颜色：未提及

2026-11-22 22:21:17 dense_memory0_exact Full-KV rho=1.0000 protected_override=0 KL=0.000000 hit=1.00 edit=1.00 output=第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走，并在红册上签名，回执号为27。

2026-11-22 22:21:36 dense_memory0_exact ASTC-Native rho=0.5905 protected_override=0 KL=0.000055 hit=1.00 edit=1.00 output=第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走，并在红册上签名，回执号为27。

2026-11-22 22:21:48 dense_memory0_exact ASTC-GDN-25% rho=0.2498 protected_override=0 KL=3.136114 hit=0.25 edit=0.16 output=7把81027。

2026-11-22 22:22:03 dense_memory0_exact L10-Forced-4to1-Merge rho=0.2489 protected_override=203 KL=1.954488 hit=0.00 edit=0.24 output=第7夜：邮4条蓝裙，第6天早晨，在红色签名簿上签字。

2026-11-22 22:22:15 dense_memory0_exact L10-Eviction-25% rho=0.2489 protected_override=157 KL=2.447516 hit=0.00 edit=0.24 output=7留在，队在之前并在签名

2026-11-22 22:22:32 dense_memory0_semantic Full-KV rho=1.0000 protected_override=0 KL=0.000000 hit=1.00 edit=0.70 output=第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走。

2026-11-22 22:22:49 dense_memory0_semantic ASTC-Native rho=0.5905 protected_override=0 KL=0.004702 hit=1.00 edit=0.70 output=第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走。

2026-11-22 22:23:01 dense_memory0_semantic ASTC-GDN-25% rho=0.2498 protected_override=0 KL=2.981908 hit=0.25 edit=0.22 output=第7夜，把81027。

2026-11-22 22:23:17 dense_memory0_semantic L10-Forced-4to1-Merge rho=0.2489 protected_override=203 KL=1.874737 hit=0.25 edit=0.28 output=第7夜，厨师取走1个木箱，地点在屋檐，队号为第1队，期限为晨。

2026-11-22 22:23:29 dense_memory0_semantic L10-Eviction-25% rho=0.2489 protected_override=157 KL=2.277402 hit=0.00 edit=0.30 output=第7夜：7留在，队在之前并在签名。

2026-11-22 22:23:51 dense_memory1_exact Full-KV rho=1.0000 protected_override=0 KL=0.000000 hit=1.00 edit=1.00 output=第13夜，厨师把14件蜡封信留在西岸盐仓，嘱咐第16队在晨钟响起之前取走，并在红册上签名，回执号为33。

2026-11-22 22:24:07 dense_memory1_exact ASTC-Native rho=0.6831 protected_override=0 KL=0.051194 hit=0.75 edit=0.50 output=第13厨师把14蜡封信留在岸盐仓，嘱咐16并在33。

2026-11-22 22:24:20 dense_memory1_exact ASTC-GDN-25% rho=0.2498 protected_override=0 KL=2.875610 hit=0.25 edit=0.17 output=131416昼33。

2026-11-22 22:24:36 dense_memory1_exact L10-Forced-4to1-Merge rho=0.2498 protected_override=203 KL=2.331416 hit=0.00 edit=0.21 output=第13夜：修人钥匙下面第7声钟响时，在登记簿上签字确认。

2026-11-22 22:24:49 dense_memory1_exact L10-Eviction-25% rho=0.2498 protected_override=150 KL=2.695998 hit=0.00 edit=0.21 output=34把围巾，队在之前并在签名

2026-11-22 22:25:08 dense_memory1_semantic Full-KV rho=1.0000 protected_override=0 KL=0.000000 hit=1.00 edit=0.71 output=第13夜，厨师把14件蜡封信留在西岸盐仓，嘱咐第16队在晨钟响起之前取走。

2026-11-22 22:25:24 dense_memory1_semantic ASTC-Native rho=0.6831 protected_override=0 KL=0.055729 hit=0.75 edit=0.54 output=第13夜，厨师把14件蜡封信留在岸盐仓，嘱咐16在33。

2026-11-22 22:25:40 dense_memory1_semantic ASTC-GDN-25% rho=0.2498 protected_override=0 KL=2.795823 hit=0.25 edit=0.31 output=第13夜，14人把16留在，取走23，期限33。

2026-11-22 22:25:56 dense_memory1_semantic L10-Forced-4to1-Merge rho=0.2498 protected_override=203 KL=2.366567 hit=0.00 edit=0.19 output=第13夜，修人取走钥匙，地点在楼下，队号为7，期限为第7日。

2026-11-22 22:26:10 dense_memory1_semantic L10-Eviction-25% rho=0.2498 protected_override=150 KL=2.572598 hit=0.00 edit=0.21 output=第13夜：信盐，晨取红。

2026-11-22 22:26:11 全部50组模型测量完成，开始ICA投影。

2026-11-22 22:26:17 COMPLETE：模型测量与ICA已落盘。

## 最终结果（2026-11-22）

全部10问题×5分支=50组完成；40个全5120轴投影文件、50个全词表分布文件在重数据目录，轻量统计在本目录。原exp3b考卷文件逐字节一致，全部Full目标logprob差=0、greedy输出一致；同文异题输入与选位哈希一致。

|分支|文档后段保留率|全16层FA KV保留率|平均KL|字面命中|规则事实命中|全事实齐全|ICA末词全轴相对L2|
|---|---:|---:|---:|---:|---:|---:|---:|
|Full-KV|100.0000%|100.0000%|0.000000|100.00%|100.00%|100.00%|0.0000%|
|ASTC-Native|54.7557%|60.7042%|0.777613|55.00%|48.00%|20.00%|40.5370%|
|ASTC-GDN-25%|24.9735%|34.8380%|3.659452|10.00%|0.00%|0.00%|69.2361%|
|L10-Forced-4to1-Merge|24.9219%|34.7932%|2.596295|2.50%|2.00%|0.00%|59.0680%|
|L10-Eviction-25%|24.9219%|34.7932%|3.278091|3.33%|3.33%|0.00%|62.7737%|

全KV比例为追加问题之前的实际缓存槽位比例；源文档前缀也保留，故严格后段25%时总比例约34.8%，不是25%。规则事实匹配与exp3b相同代码口径，不冒充人工语义裁判；原字面命中和完整输出并列。

### Native实际压缩及线索

- dense_svg0：rho=51.5692%，保护下限=42.1541%，线索原词保留=53.4483%，计入重叠软组的线索槽位比=56.8966%，候选=695，软组=16，最大组误差=0.372626。
- dense_svg1：rho=51.7118%，保护下限=42.1541%，线索原词保留=46.5517%，计入重叠软组的线索槽位比=50.0000%，候选=693，软组=16，最大组误差=0.371065。
- dense_qa0：rho=47.8751%，保护下限=20.6418%，线索原词保留=51.2821%，计入重叠软组的线索槽位比=53.8462%，候选=620，软组=16，最大组误差=0.457601。
- dense_qa1：rho=47.6149%，保护下限=20.6418%，线索原词保留=52.6316%，计入重叠软组的线索槽位比=55.2632%，候选=621，软组=16，最大组误差=0.475899。
- dense_qa2：rho=46.6205%，保护下限=20.6239%，线索原词保留=47.5000%，计入重叠软组的线索槽位比=52.5000%，候选=634，软组=16，最大组误差=0.471481。
- dense_qa3：rho=47.4503%，保护下限=20.5704%，线索原词保留=46.1538%，计入重叠软组的线索槽位比=51.2821%，候选=624，软组=16，最大组误差=0.489738。
- dense_memory0_exact：rho=59.0484%，保护下限=17.2472%，线索原词保留=100.0000%，计入重叠软组的线索槽位比=100.0000%，候选=654，软组=13，最大组误差=0.496228。
- dense_memory0_semantic：rho=59.0484%，保护下限=17.2472%，线索原词保留=100.0000%，计入重叠软组的线索槽位比=100.0000%，候选=654，软组=13，最大组误差=0.496228。
- dense_memory1_exact：rho=68.3093%，保护下限=17.2472%，线索原词保留=51.2195%，计入重叠软组的线索槽位比=56.0976%，候选=650，软组=10，最大组误差=0.498276。
- dense_memory1_semantic：rho=68.3093%，保护下限=17.2472%，线索原词保留=51.2195%，计入重叠软组的线索槽位比=56.0976%，候选=650，软组=10，最大组误差=0.498276。

线索有效槽位比将每个包含线索成员的软组计一次，组也可能同时包含其他位置；该比率不是“线索信息量比例”。Native全部保护词保持原残差，未越过0.50误差界。

### 严格预算变体的放宽

- dense_svg0：保护成员被合并=257；最大组误差=0.4531（Native界0.50）。
- dense_svg1：保护成员被合并=257；最大组误差=0.4595（Native界0.50）。
- dense_qa0：保护成员被合并=0；最大组误差=0.5653（Native界0.50）。
- dense_qa1：保护成员被合并=0；最大组误差=0.5401（Native界0.50）。
- dense_qa2：保护成员被合并=0；最大组误差=0.5519（Native界0.50）。
- dense_qa3：保护成员被合并=0；最大组误差=0.5442（Native界0.50）。
- dense_memory0_exact：保护成员被合并=0；最大组误差=0.6540（Native界0.50）。
- dense_memory0_semantic：保护成员被合并=0；最大组误差=0.6540（Native界0.50）。
- dense_memory1_exact：保护成员被合并=0；最大组误差=0.6623（Native界0.50）。
- dense_memory1_semantic：保护成员被合并=0；最大组误差=0.6623（Native界0.50）。

这组是强制预算消融，不能用其结果称“原版ASTC默认判据失败”。尤其SVG的原保护下限超过25%，严格保护与25%目标不可兼得。

### 外部结果与解释

- Native平均保留54.76%，全事实齐全2/10。逐字组1/2完全复现，平均Edit Sim=0.75：纪事0保留约59%并完整复现；纪事1保留约68%仍缺字截句。
- Native的SVG两题均保住十六进制颜色，却把图形/时长读错，时长答成opacity值0.9。这是字面值保护不保证属性绑定的实例，不是保护词自身被改写。
- 严格25%的三个残差分支均无全事实齐全请求、均无逐字完全匹配；GDN分支甚至只输出数字串。
- 同层同位置同预算下，Forced平均合并KL=2.5963优于Eviction的3.2781，但仍严重失真。重算匹配K/V不是充分条件。
- 与SelKV Forced-4to1的Naive-Merge（KL=1.2395）相比，L10 Forced平均合并（KL=2.5963）在本批题上更差；即使其全FA KV保留约34.8%而非SelKV约25.6%。同时改变了后段GDN所读序列，不能把差异仅归因于Key/Value匹配。横向原始总表为selkv_comparison.json。
- 本次是在27B、独立自然语料谱基校准、密集自构盲问考卷上的迁移复现，不是原9B AppWorld/QA8原基准复现。Native结果不能直接等同论文报告的平均分。

### 数值与状态审计

- 新息独立FP32递推相对原生chunk末状态最大偏差=0.179384%。前向输出始终用原生chunk结果，额外递推只影响判据估计，保存每题偏差与分位数。
- 每分支检查L3/L7原长、14个后段Full Attention短长，问题/答案使用原连续绝对位置。所有KL有限，50个分布与40个全轴文件存在，无输出触及100-token上限。
- 内存看护未触发，最低可用=57506412 KiB（54.84 GiB）；模型已退出。

### ICA候选轴实例

- L63 C1326，κ=44.1032，词汇路牌=['屋檐']，prompt末词：
  - Full-KV: z=2.079814, Δ=0.000000, rank=1/5120, z/Full=100.0%。
  - ASTC-Native: z=0.966460, Δ=-1.113354, rank=78/5120, z/Full=46.468569891157905%。
  - ASTC-GDN-25%: z=0.919732, Δ=-1.160081, rank=1304/5120, z/Full=44.22186102138726%。
  - L10-Forced-4to1-Merge: z=1.614818, Δ=-0.464996, rank=3126/5120, z/Full=77.64242745149782%。
  - L10-Eviction-25%: z=2.156758, Δ=0.076944, rank=4831/5120, z/Full=103.69956751810739%。
- L63 C1479，κ=44.0440，词汇路牌=[' boxes']，prompt末词：
  - Full-KV: z=1.069295, Δ=0.000000, rank=1/5120, z/Full=100.0%。
  - ASTC-Native: z=1.069132, Δ=-0.000162, rank=5118/5120, z/Full=99.9848270224821%。
  - ASTC-GDN-25%: z=0.957122, Δ=-0.112172, rank=4677/5120, z/Full=89.50969208777718%。
  - L10-Forced-4to1-Merge: z=0.025458, Δ=-1.043836, rank=1378/5120, z/Full=2.380857636110304%。
  - L10-Eviction-25%: z=0.892393, Δ=-0.176902, rank=4429/5120, z/Full=83.45620918151319%。

候选按目标词汇路牌与Full激活选取，不按某分支恢复收益挑选；路牌是解释候选，不证明一轴一概念。完整关键答案token和全轴投影可复查。
