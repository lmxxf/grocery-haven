# exp6 特征宽度SVD压缩：预注册与工程日志

2026-11-22：同exp3b/exp4/exp5的cases文件逐字复制，8份密集文档、10问题、6分支，先文档后问题。保留100%文档位置，只修改16个FA层post-RoPE K与原V的特征宽度，不重编RoPE，不重新做k_norm，不改变GDN文档状态。

## 来源与公式核对

- EigenAttention https://arxiv.org/html/2408.05646 ，4.1/4.2。原文含Q/K联合、逐头基底和权重融合。本轮按用户指定做4头联合K-only与V独立固定基底，post-RoPE，r=256；属于控制变量迁移，不冒称整套原优化复现。
- AttSVD https://arxiv.org/html/2610.06927 ，式3/4、3.3。先Full prefill，因子常驻，逐层临时重构给注意力，生成token精确追加（accumulating）。观察W=32不等于保护最近32个文档词；本实验文档精确尾窗w=0，整篇全部做宽度压缩。
- Palu仅采用M-LRD/J-LRD分头与跨头低秩的风格，实际分解对象为当前文档post-RoPE缓存，不是直接改动模型权重。
- 不把“横向必然正确”“高能量必然保事实”当前提，均按实测记录。

## 六分支

1. Full-KV：原BF16缓存，对账exp3b Full完整目标序列logprob与输出。
2. EigenAttn-Offline-25%：复用exp4独立2英2中各768 tokens（总3072），全64层正常Prefill采集post-RoPE K与V，各FA层展平S×1024，FP64 exact SVD冻结前256方向，无中心化，不使用测试文档/问题、不更新权重。动态A为BF16、严格25%；共享固定B也为BF16，但明确另报全局16MiB，不算进每文档动态预算。在单文档运行时加上共享B的实际比例也另报。
3. SVD-PerHead-Strict25%：每KV头S×256，r=floor(0.25*S*256/(S+256))，A/B均BF16，4头和K/V合计实际字节<=25%。
4. SVD-JointHead-Strict25%：S×1024，r=floor(0.25*S*1024/(S+1024))，A/B均BF16，实际字节<=25%。
5. AttSVD-Weighted-Strict25%：选单头预算，r同分支3。每KV头共享6个query头，C_Q=mean over 6*32 (q q^T)+1e-4 I；a_i为6头平均的32-query累积注意力，只取文档行。K加权后SVD并映回原坐标，V按sqrt(a+1e-6)行加权并除回。K的A/B随后作QR重参数化（FP64重构差<1e-8），仅改善BF16因子数值尺度，不改变加权低秩结果或预算。
6. SVD-JointHead-Latent25%：r=256，A严格25%，每文档B另外计入，当前短文档总比约43%–47%，不可标成含B总比25%。

所有分解是torch.linalg.svd FP64 exact gesvd，不用随机SVD。每层/每头保留完整奇异谱、截断谱能量、实际BF16因子重构的原空间Frobenius误差；加权分支额外报加权空间误差，不能将加权能量当成原空间能量。固定基底能量的sigma来自校准集，测试文档的重构误差另列。

## 实际压缩存储后端

- 压缩后原FA缓存仅保存精确角色前缀和新追加问题/答案的K/V；文档区只保存BF16 A/B侧缓存，切前缀时显式clone，避免小view暗中保留整块Full storage。
- 注意力每次只临时重构当前层的S×1024 K/V，拼接prefix→文档全部S行→精确tail，断言逻辑长度与原绝对位置一致；原head_dim=256 scaling不变。所有门牌号、顺序和post-RoPE位置仍在，没有删行或合行。
- 不持久保存完整重构KV。记录因子逻辑字节、底层storage字节、共享B、精确prefix/tail、逐层重构文档缓冲与实际CUDA测量峰值；GQA展开与SDPA还有额外瞬时工作区，因此因子25%不等于总进程或峰值25%。
- 每个分支独立重跑Full文档Prefill，避免保留另一个Full文档cache给压缩分支当隐藏备份。teacher forcing与greedy各自使用同一问题后快照，侧因子只读共享；快照和测量属于验证开销，CUDA进程峰值会包含它们。
- 当前文档SVD的右基底和谱只缓存到磁盘，按输入矩阵字节SHA验证，以复用相同doc的strict/latent分支及exact/semantic配对。该磁盘计算缓存不是常驻推理KV，也未使用问题；不会据此宣称在线SVD延迟收益。

## 安全与检查

0.25秒看护：MemAvailable<20GiB或已用>100GiB终止。每层/分支清理临时张量。模型用相同逐块FP8→BF16流式加载器。

bench_svd.py已测FP64 gesvd可行。test_svd.py通过：恒等因子逐位还原行、真实BF16 A+B字节严格<=25%、GQA注意力加权形状、QR代数不变。首题将另验证真实模型Full-rank恒等因子后端的完整首词logprob与Full一致。

2026-11-22 23:49:54 OFFLINE_BASIS L3 K energy=0.932171

2026-11-22 23:49:55 OFFLINE_BASIS L3 V energy=0.890812

2026-11-22 23:49:56 OFFLINE_BASIS L7 K energy=0.924853

2026-11-22 23:49:56 OFFLINE_BASIS L7 V energy=0.908238

2026-11-22 23:49:57 OFFLINE_BASIS L11 K energy=0.920045

2026-11-22 23:49:57 OFFLINE_BASIS L11 V energy=0.917400

2026-11-22 23:49:58 OFFLINE_BASIS L15 K energy=0.910294

2026-11-22 23:49:58 OFFLINE_BASIS L15 V energy=0.908442

2026-11-22 23:49:59 OFFLINE_BASIS L19 K energy=0.912151

2026-11-22 23:50:00 OFFLINE_BASIS L19 V energy=0.865944

2026-11-22 23:50:00 OFFLINE_BASIS L23 K energy=0.925493

2026-11-22 23:50:01 OFFLINE_BASIS L23 V energy=0.880465

2026-11-22 23:50:01 OFFLINE_BASIS L27 K energy=0.940607

2026-11-22 23:50:02 OFFLINE_BASIS L27 V energy=0.928661

2026-11-22 23:50:02 OFFLINE_BASIS L31 K energy=0.942584

2026-11-22 23:50:03 OFFLINE_BASIS L31 V energy=0.918618

2026-11-22 23:50:04 OFFLINE_BASIS L35 K energy=0.953359

2026-11-22 23:50:04 OFFLINE_BASIS L35 V energy=0.890141

2026-11-22 23:50:05 OFFLINE_BASIS L39 K energy=0.955292

2026-11-22 23:50:05 OFFLINE_BASIS L39 V energy=0.881253

2026-11-22 23:50:06 OFFLINE_BASIS L43 K energy=0.942288

2026-11-22 23:50:06 OFFLINE_BASIS L43 V energy=0.921273

2026-11-22 23:50:07 OFFLINE_BASIS L47 K energy=0.955056

2026-11-22 23:50:08 OFFLINE_BASIS L47 V energy=0.894167

2026-11-22 23:50:08 OFFLINE_BASIS L51 K energy=0.960589

2026-11-22 23:50:09 OFFLINE_BASIS L51 V energy=0.890249

2026-11-22 23:50:09 OFFLINE_BASIS L55 K energy=0.971831

2026-11-22 23:50:10 OFFLINE_BASIS L55 V energy=0.904576

2026-11-22 23:50:10 OFFLINE_BASIS L59 K energy=0.972418

2026-11-22 23:50:11 OFFLINE_BASIS L59 V energy=0.957063

2026-11-22 23:50:12 OFFLINE_BASIS L63 K energy=0.953681

2026-11-22 23:50:12 OFFLINE_BASIS L63 V energy=0.982124

2026-11-22 23:50:12 离线固定PCA基底完成，测试文档/问题未参与。

2026-11-22 23:50:15 IDENTITY_BACKEND full rank first-token logprob gap=0.0

2026-11-22 23:50:22 dense_svg0 Full-KV factor=1.0000 globalB=0 KL=0.000000 hit=1.00 edit=0.71 output=ellipse, #5679d4, 16s

2026-11-22 23:50:31 dense_svg0 EigenAttn-Offline-25% factor=0.2500 globalB=16777216 KL=0.331658 hit=0.33 edit=0.38 output=ellipse, #8d31b7, 13s

2026-11-22 23:50:45 dense_svg0 SVD-PerHead-Strict25% factor=0.2495 globalB=0 KL=0.186599 hit=1.00 edit=0.71 output=ellipse, #5679d4, 16s

2026-11-22 23:51:07 dense_svg0 SVD-JointHead-Strict25% factor=0.2484 globalB=0 KL=0.000942 hit=1.00 edit=0.71 output=ellipse, #5679d4, 16s

2026-11-22 23:51:21 dense_svg0 AttSVD-Weighted-Strict25% factor=0.2495 globalB=0 KL=0.008906 hit=1.00 edit=0.71 output=ellipse, #5679d4, 16s

2026-11-22 23:51:31 dense_svg0 SVD-JointHead-Latent25% factor=0.4326 globalB=0 KL=0.000996 hit=1.00 edit=0.71 output=ellipse, #5679d4, 16s

2026-11-22 23:51:39 dense_svg1 Full-KV factor=1.0000 globalB=0 KL=0.000000 hit=1.00 edit=0.71 output=ellipse, #19a6c2, 23s

2026-11-22 23:51:49 dense_svg1 EigenAttn-Offline-25% factor=0.2500 globalB=16777216 KL=0.123532 hit=1.00 edit=0.71 output=ellipse, #19a6c2, 23s

2026-11-22 23:52:03 dense_svg1 SVD-PerHead-Strict25% factor=0.2495 globalB=0 KL=0.089848 hit=1.00 edit=0.71 output=ellipse, #19a6c2, 23s

2026-11-22 23:52:25 dense_svg1 SVD-JointHead-Strict25% factor=0.2484 globalB=0 KL=0.002226 hit=1.00 edit=0.71 output=ellipse, #19a6c2, 23s

2026-11-22 23:52:39 dense_svg1 AttSVD-Weighted-Strict25% factor=0.2495 globalB=0 KL=0.352276 hit=0.67 edit=0.67 output=ellipse, #19a2c2, 23s

2026-11-22 23:52:48 dense_svg1 SVD-JointHead-Latent25% factor=0.4326 globalB=0 KL=0.001072 hit=1.00 edit=0.71 output=ellipse, #19a6c2, 23s

2026-11-22 23:52:55 dense_qa0 Full-KV factor=1.0000 globalB=0 KL=0.000000 hit=1.00 edit=0.81 output=紫藤传感器、偏置漂移误报、灰色

2026-11-22 23:53:03 dense_qa0 EigenAttn-Offline-25% factor=0.2500 globalB=16777216 KL=0.241977 hit=1.00 edit=0.81 output=紫藤传感器、偏置漂移误报、灰色

2026-11-22 23:53:15 dense_qa0 SVD-PerHead-Strict25% factor=0.2482 globalB=0 KL=0.250557 hit=1.00 edit=0.81 output=紫藤传感器、偏置漂移误报、灰色

2026-11-22 23:53:35 dense_qa0 SVD-JointHead-Strict25% factor=0.2489 globalB=0 KL=0.001416 hit=1.00 edit=0.81 output=紫藤传感器、偏置漂移误报、灰色

2026-11-22 23:53:47 dense_qa0 AttSVD-Weighted-Strict25% factor=0.2482 globalB=0 KL=0.946868 hit=0.33 edit=0.38 output=紫藤传感器、电压波动、红色

2026-11-22 23:53:55 dense_qa0 SVD-JointHead-Latent25% factor=0.4720 globalB=0 KL=0.000309 hit=1.00 edit=0.81 output=紫藤传感器、偏置漂移误报、灰色

2026-11-22 23:54:01 dense_qa1 Full-KV factor=1.0000 globalB=0 KL=0.000000 hit=1.00 edit=0.81 output=雾港继电器、受潮触点粘连、灰色

2026-11-22 23:54:08 dense_qa1 EigenAttn-Offline-25% factor=0.2500 globalB=16777216 KL=0.052880 hit=1.00 edit=0.81 output=雾港继电器、受潮触点粘连、灰色

2026-11-22 23:54:19 dense_qa1 SVD-PerHead-Strict25% factor=0.2482 globalB=0 KL=0.196149 hit=1.00 edit=0.81 output=雾港继电器、受潮触点粘连、灰色

2026-11-22 23:54:38 dense_qa1 SVD-JointHead-Strict25% factor=0.2489 globalB=0 KL=0.001330 hit=1.00 edit=0.81 output=雾港继电器、受潮触点粘连、灰色

2026-11-22 23:54:49 dense_qa1 AttSVD-Weighted-Strict25% factor=0.2482 globalB=0 KL=0.823246 hit=0.33 edit=0.50 output=雾港继电器、受潮短路、绿色

2026-11-22 23:54:56 dense_qa1 SVD-JointHead-Latent25% factor=0.4720 globalB=0 KL=0.000349 hit=1.00 edit=0.81 output=雾港继电器、受潮触点粘连、灰色

2026-11-22 23:55:02 dense_qa2 Full-KV factor=1.0000 globalB=0 KL=0.000000 hit=1.00 edit=0.81 output=白砾隔离栅、绝缘破损漏电、紫色

2026-11-22 23:55:13 dense_qa2 EigenAttn-Offline-25% factor=0.2500 globalB=16777216 KL=0.279677 hit=0.00 edit=0.12 output=记录11：部件为紫藤传感器，机制为偏置漂移误报停机，备件颜色为绿色。

2026-11-22 23:55:25 dense_qa2 SVD-PerHead-Strict25% factor=0.2482 globalB=0 KL=0.243338 hit=1.00 edit=0.81 output=白砾隔离栅、绝缘破损漏电、紫色

2026-11-22 23:55:44 dense_qa2 SVD-JointHead-Strict25% factor=0.2488 globalB=0 KL=0.001364 hit=1.00 edit=0.81 output=白砾隔离栅、绝缘破损漏电、紫色

2026-11-22 23:55:57 dense_qa2 AttSVD-Weighted-Strict25% factor=0.2482 globalB=0 KL=0.110784 hit=1.00 edit=0.81 output=白砾隔离栅、绝缘破损漏电、紫色

2026-11-22 23:56:04 dense_qa2 SVD-JointHead-Latent25% factor=0.4718 globalB=0 KL=0.000475 hit=1.00 edit=0.81 output=白砾隔离栅、绝缘破损漏电、紫色

2026-11-22 23:56:10 dense_qa3 Full-KV factor=1.0000 globalB=0 KL=0.000000 hit=1.00 edit=0.81 output=雾港继电器、受潮触点粘连、绿色

2026-11-22 23:56:17 dense_qa3 EigenAttn-Offline-25% factor=0.2500 globalB=16777216 KL=0.347529 hit=0.00 edit=0.00 output=赤沙转接板、接线交叉保护停机、灰色

2026-11-22 23:56:29 dense_qa3 SVD-PerHead-Strict25% factor=0.2481 globalB=0 KL=0.359357 hit=1.00 edit=0.81 output=雾港继电器、受潮触点粘连、绿色

2026-11-22 23:56:48 dense_qa3 SVD-JointHead-Strict25% factor=0.2485 globalB=0 KL=0.004114 hit=1.00 edit=0.81 output=雾港继电器、受潮触点粘连、绿色

2026-11-22 23:57:01 dense_qa3 AttSVD-Weighted-Strict25% factor=0.2481 globalB=0 KL=2.121509 hit=0.00 edit=0.13 output=记录14：星湾泵轴，轴承卡滞停转，黄色陶瓷备件

2026-11-22 23:57:08 dense_qa3 SVD-JointHead-Latent25% factor=0.4713 globalB=0 KL=0.001796 hit=1.00 edit=0.81 output=雾港继电器、受潮触点粘连、绿色

2026-11-22 23:57:28 dense_memory0_exact Full-KV factor=1.0000 globalB=0 KL=0.000000 hit=1.00 edit=1.00 output=第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走，并在红册上签名，回执号为27。

2026-11-22 23:57:49 dense_memory0_exact EigenAttn-Offline-25% factor=0.2500 globalB=16777216 KL=0.091761 hit=1.00 edit=1.00 output=第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走，并在红册上签名，回执号为27。

2026-11-22 23:58:15 dense_memory0_exact SVD-PerHead-Strict25% factor=0.2473 globalB=0 KL=0.195933 hit=0.75 edit=0.96 output=第7夜，厨师把8件木匣子留在东门廊下，嘱咐第10队在晨钟响起之前取走，并在红册上签名，回执号为27。

2026-11-22 23:58:48 dense_memory0_exact SVD-JointHead-Strict25% factor=0.2484 globalB=0 KL=0.000003 hit=1.00 edit=1.00 output=第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走，并在红册上签名，回执号为27。

2026-11-22 23:59:13 dense_memory0_exact AttSVD-Weighted-Strict25% factor=0.2473 globalB=0 KL=0.002656 hit=1.00 edit=1.00 output=第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走，并在红册上签名，回执号为27。

2026-11-22 23:59:35 dense_memory0_exact SVD-JointHead-Latent25% factor=0.4675 globalB=0 KL=0.000000 hit=1.00 edit=1.00 output=第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走，并在红册上签名，回执号为27。

2026-11-22 23:59:52 dense_memory0_semantic Full-KV factor=1.0000 globalB=0 KL=0.000000 hit=1.00 edit=0.70 output=第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走。

2026-11-23 00:00:10 dense_memory0_semantic EigenAttn-Offline-25% factor=0.2500 globalB=16777216 KL=0.127639 hit=1.00 edit=0.70 output=第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走。

2026-11-23 00:00:29 dense_memory0_semantic SVD-PerHead-Strict25% factor=0.2473 globalB=0 KL=0.242832 hit=0.75 edit=0.66 output=第7夜，厨师把8件木匣子留在东门廊下，嘱咐第10队在晨钟响起之前取走。

2026-11-23 00:00:47 dense_memory0_semantic SVD-JointHead-Strict25% factor=0.2484 globalB=0 KL=0.001662 hit=1.00 edit=0.70 output=第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走。

2026-11-23 00:01:05 dense_memory0_semantic AttSVD-Weighted-Strict25% factor=0.2473 globalB=0 KL=0.071232 hit=1.00 edit=0.70 output=第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走。

2026-11-23 00:01:23 dense_memory0_semantic SVD-JointHead-Latent25% factor=0.4675 globalB=0 KL=0.001003 hit=1.00 edit=0.70 output=第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走。

2026-11-23 00:01:45 dense_memory1_exact Full-KV factor=1.0000 globalB=0 KL=0.000000 hit=1.00 edit=1.00 output=第13夜，厨师把14件蜡封信留在西岸盐仓，嘱咐第16队在晨钟响起之前取走，并在红册上签名，回执号为33。

2026-11-23 00:02:07 dense_memory1_exact EigenAttn-Offline-25% factor=0.2500 globalB=16777216 KL=0.035246 hit=1.00 edit=1.00 output=第13夜，厨师把14件蜡封信留在西岸盐仓，嘱咐第16队在晨钟响起之前取走，并在红册上签名，回执号为33。

2026-11-23 00:02:34 dense_memory1_exact SVD-PerHead-Strict25% factor=0.2473 globalB=0 KL=0.208632 hit=0.50 edit=0.92 output=第13夜，厨师把14件蜡封信留在西墙角落，嘱咐第14队在晨钟响起之前取走，并在红册上签名，回执号为33。

2026-11-23 00:03:09 dense_memory1_exact SVD-JointHead-Strict25% factor=0.2484 globalB=0 KL=0.000004 hit=1.00 edit=1.00 output=第13夜，厨师把14件蜡封信留在西岸盐仓，嘱咐第16队在晨钟响起之前取走，并在红册上签名，回执号为33。

2026-11-23 00:03:35 dense_memory1_exact AttSVD-Weighted-Strict25% factor=0.2473 globalB=0 KL=0.606964 hit=0.00 edit=0.77 output=第13夜，修伞匠把14件铜钥匙留在楼梯下面，嘱咐第15队在晨钟响起之前取走，并在红册上签名，回执号为34。

2026-11-23 00:03:58 dense_memory1_exact SVD-JointHead-Latent25% factor=0.4675 globalB=0 KL=0.000001 hit=1.00 edit=1.00 output=第13夜，厨师把14件蜡封信留在西岸盐仓，嘱咐第16队在晨钟响起之前取走，并在红册上签名，回执号为33。

2026-11-23 00:04:17 dense_memory1_semantic Full-KV factor=1.0000 globalB=0 KL=0.000000 hit=1.00 edit=0.71 output=第13夜，厨师把14件蜡封信留在西岸盐仓，嘱咐第16队在晨钟响起之前取走。

2026-11-23 00:04:37 dense_memory1_semantic EigenAttn-Offline-25% factor=0.2500 globalB=16777216 KL=0.087340 hit=1.00 edit=0.71 output=第13夜，厨师把14件蜡封信留在西岸盐仓，嘱咐第16队在晨钟响起之前取走。

2026-11-23 00:04:56 dense_memory1_semantic SVD-PerHead-Strict25% factor=0.2473 globalB=0 KL=0.215817 hit=0.50 edit=0.65 output=第13夜，厨师把14件蜡封信留在西岸仓库，嘱咐第14队在晨钟响起之前取走。

2026-11-23 00:05:15 dense_memory1_semantic SVD-JointHead-Strict25% factor=0.2484 globalB=0 KL=0.000782 hit=1.00 edit=0.71 output=第13夜，厨师把14件蜡封信留在西岸盐仓，嘱咐第16队在晨钟响起之前取走。

2026-11-23 00:05:35 dense_memory1_semantic AttSVD-Weighted-Strict25% factor=0.2473 globalB=0 KL=0.581457 hit=0.00 edit=0.50 output=第13夜，修伞匠把14件铜钥匙留在楼梯下面，嘱咐第15队在晨钟响起之前取走。

2026-11-23 00:05:55 dense_memory1_semantic SVD-JointHead-Latent25% factor=0.4675 globalB=0 KL=0.000367 hit=1.00 edit=0.71 output=第13夜，厨师把14件蜡封信留在西岸盐仓，嘱咐第16队在晨钟响起之前取走。

2026-11-23 00:05:56 全部60组模型测量完成，开始ICA投影。

2026-11-23 00:06:03 COMPLETE：模型测量与ICA已落盘。

## 最终结果（2026-11-23 00:24:26，目录沿用指定20261122）

10问题×6分支=60组完整完成，全部正常EOS，未触及100-token输出上限。源cases逐字节一致，全部Full逐token logprob与exp3b差为0；真实模型恒等因子后端首词全分布差也为0。同一文档换exact/semantic问题时，各分支因子字节哈希一致。

|分支|文档动态因子A+B比|固定共享B|平均KL|字面命中|规则事实|全事实齐全|逐字Edit Sim|逐字完全匹配|ICA末词L2偏差|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|Full-KV|100.0000%|0.00 MiB|0.000000|100.00%|100.00%|100.00%|1.0000|100.00%|0.0000%|
|EigenAttn-Offline-25%|25.0000%|16.00 MiB|0.171924|73.33%|73.33%|70.00%|1.0000|100.00%|46.4373%|
|SVD-PerHead-Strict25%|24.8083%|0.00 MiB|0.218906|85.00%|88.00%|60.00%|0.9415|0.00%|19.2723%|
|SVD-JointHead-Strict25%|24.8543%|0.00 MiB|0.001384|100.00%|100.00%|100.00%|1.0000|100.00%|8.2476%|
|AttSVD-Weighted-Strict25%|24.8083%|0.00 MiB|0.562590|53.33%|57.33%|40.00%|0.8868|50.00%|37.7694%|
|SVD-JointHead-Latent25%|46.2236%|0.00 MiB|0.000637|100.00%|100.00%|100.00%|1.0000|100.00%|4.8091%|

### 存储硬账

- A和B均以BF16常驻，与原BF16缓存按真实字节比较，实际底层storage未保留多余Full视图。960个逐矩阵严格预算检查通过（10题×3严格分支×16层×K/V）。
- 严格单头r_h：SVG两题54，其余52。严格联合r_joint：SVG两题147，4份事故QA135，两对纪事136。不是将256维潜向量再称成含B总比25%。
- 严格联合的文档因子平均24.8543%；保留角色前缀后，全FA持久KV比例约25.4108%。新问题与答案随后精确追加，比例会随生成长度变化。
- 离线固定基底：每文档A确实25%，全局BF16 B另需16MiB。当前单请求把B也计入，连前缀实际平均46.6211%，不能当总量25%。
- 联合r=256：A恰25%，B是每文档动态基底，A+B平均46.2236%；连前缀平均46.6211%。单请求时恰与离线固定r256的A+共享B相同大小，质量却显著不同。
- 只保存因子和精确prefix/tail，不持久保存重构文档KV；逐层重构、FP32 matmul、GQA展开和SDPA仍有临时工作区。记录逐层重构文档K/V缓冲字节及CUDA实测峰值；该峰值含模型、验证快照等开销，不称作25%总进程显存。
- 原GDN状态保留，同样有固定历史内存；本实验的预算对象是16层FA文档KV，不是全部模型/全部历史状态。

### 奇异谱与实际误差

|分支|拟合空间K能量均值|拟合空间V能量均值|实际BF16重构原K相对Frob误差|实际BF16重构原V相对Frob误差|
|---|---:|---:|---:|---:|
|Full-KV|100.0000%|100.0000%|0.000000|0.000000|
|EigenAttn-Offline-25%|94.2044%|90.8714%|0.425261|0.520180|
|SVD-PerHead-Strict25%|90.6056%|87.8780%|0.305760|0.337079|
|SVD-JointHead-Strict25%|96.2473%|95.0243%|0.191963|0.212366|
|AttSVD-Weighted-Strict25%|99.6215%|91.6777%|0.374492|0.380147|
|SVD-JointHead-Latent25%|98.7476%|98.2438%|0.108405|0.122038|

上述为层/头平均。离线能量来自独立校准矩阵；在线raw能量来自当前文档；AttSVD能量来自不同的加权空间，不能拿99.62%加权K能量直接声称保住99.62%原K或未来问题的信息。各层各头的全部谱与比率在energy_by_layer.json及重数据*_spectra.json。

### 核心结果及限制

- 在本套盲压考卷上，在线联合Strict25%达到10/10，逐字2/2、Edit Sim=1，KL=0.001384，ICA全轴偏差8.2476%；保持全词位置且压宽度的这一个工作点跑通。
- 单头同严格预算只有6/10，KL=0.218906，逐字0/2；跨头联合在支付更大基底开销后仍明显占优。
- r=256联合达到10/10，KL=0.000637，ICA偏差4.8091%，但实际A+B约46.22%，作为较宽预算对照，不能混入严格25%结论。
- 离线固定r256为7/10、KL=0.171924。在单请求含B相同总量时，当前文档在线r256明显更好；这是指定4篇自然语料K/V-only联合基底的迁移结果，不是所有EigenAttention配置的判决。
- 加权单头同预算只有4/10，KL=0.562590，弱于普通单头。观测窗口在文档末尾、未见问题；当前窗口拟合能量高，不保证未来问题的方向也被保住。没有因此调窗口、调秩或偷偷把问题放进prefill。
- 所有模型GDN文档状态保持Full，槽位与顺序全部保留；不宣称这是任意模型、任意长文档或任意未来问题的无损定理。矩阵范数最优也不等于下游任务必然最优。
- 29行comparison_all.md/json同时列Full、SelKV盲压/强制、ASTC默认/强制、ICA及本轮。字段使用相同规则评分与同一个Full；不同预算、共享B成本和过往方法额外参数开销明确区分。
- Strict联合有10/10个greedy输出全文与Full逐字一致；r256联合为10/10（全事实匹配均10/10）。

### 深层轴实例

样本dense_memory0_exact，L63 C1479，κ=44.0440，正向词汇路牌boxes，prompt末词；轴按Full目标词路牌选取，不按压缩收益挑选。

|分支|z|Δz|差值绝对排名|z/Full|
|---|---:|---:|---:|---:|
|Full-KV|1.069295|0.000000|1/5120|100.0000%|
|EigenAttn-Offline-25%|-0.221121|-1.290416|348/5120|-20.6791%|
|SVD-PerHead-Strict25%|1.072448|0.003153|5088/5120|100.2949%|
|SVD-JointHead-Strict25%|0.895103|-0.174191|1449/5120|83.7097%|
|AttSVD-Weighted-Strict25%|1.093405|0.024110|4862/5120|102.2547%|
|SVD-JointHead-Latent25%|1.061727|-0.007568|4815/5120|99.2923%|

单轴路牌不是事实本身：单头该轴接近Full但整体任务仍差于联合，因此不按某一轴吻合替代全答题/全轴验收。完整L31/L47/L55/L63与关键答案token位置数据都已保留。

### 完成状态

60个分布文件、40个全轴文件、50个BF16因子文件存在，全部KL有限；所有输出正常结束；盲问因子哈希、Full基线、存储账本和后端恒等控制通过。
0.25秒看护未触发，最低MemAvailable=57480528 KiB（54.82GiB）；模型已正常退出。
