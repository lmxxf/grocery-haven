# exp5 ICA最强轴叠加实测

2026-11-22：按用户要求完成两物理路径，复用exp3b同一cases文件，不改文档、问题、目标答案。主分支Full+L10 MaxAbs/TopK256+FA mean/MaxAbs/TopK256/Power共7个，另加L10与FA各一个同模长均值控制，共10问题×9分支=90组。

## 数学与预注册

- C、center均为现有v3文件的原值，前向z=(h/||h||-center)C.T，逆向u=z inv(C.T)+center。17层（L10及16个FA层）各自读取独立矩阵。
- 原定FP32 inv/投影的随机向量还原误差1.5967e-4～2.0971e-4，未过1e-5。全部切到FP64计算C/inv/ICA几何；当前随机最大误差4.052e-13，详细inverse_validation.json。模型仍BF16，均值对照先FP32累加，所有合成向量最后转BF16。每题每层再用真实h验证还原误差<1e-5。
- MaxAbs逐轴取最大绝对值的带符号原值；TopK固定256，4词任一词入选的轴取MaxAbs，其余轴取均值，不事后调K或背景策略；Power按z^2/(sum z^2+1e-8)加权。
- 逆变换后归一化单位方向，乘组内原h模长均值，再转BF16。保存u_raw范数、合成后的真实ICA轴峰值比/符号一致率和样例，不能把归一化前峰值当最终峰值。
- 独立数学检查：四个正交单位峰取MaxAbs后范数2，归一化回范数1使各峰0.5；半径匹配均值也为0.5。因此新增两个radius-matched mean控制，避免将径向标定的收益误算为峰值选择收益。
- 分组沿用exp3b/exp4强制控制：线索前/线索/线索后按4词划分，各段余数并入末块（因此少数边界块为5–7词），所有路径完全同分组、同组末位置。记录组大小直方图，不将边界例外隐去。文档保留率因取整略低于25%；未压缩角色前缀使全FA缓存比略高于文档25%。

## 路径A

L10 resid_post与C10拟合位置精确匹配。先完整文档Prefill，保存L10输出及此时0..10层缓存；对L10输出合并，再从该早段快照开始重新运行11..63层。原绝对位置取组末，不重编成0..m。对照exp4已实测L10原始FP32均值分支；额外半径匹配均值也重跑。

## 路径B

- 先对无问题文档做原始完整Prefill，捕获16个FA层input_layernorm之前的原残差输入。此阶段所有主干和48层GDN状态与Full完全相同。
- 然后离线在每层各自入口残差上构造同一4:1分组的合成向量，经过本层原input_layernorm→k_proj/k_norm与v_proj→组末原RoPE，替换该层缓存文档区K/V。角色前缀K/V逐位保留原值。每个缓存列的K和V来自同一合成输入。
- 文档注意力计算本身用原完整K/V，不用压缩K/V反过来改变Prefill主干。缓存改写完成后才追加问题。每个B分支在追加问题前断言48层卷积与recurrent state逐位等于Full。
- v3的C_l拟合在本层resid_post，而本次按用户指定在FA入口应用本层C_l，因此B为跨激活位置应用；可逆代数仍成立，但不把该入口的轴读数称为已验证语义轴。A路径无此错位。本实验不偷偷替换为C_{l-1}。
- A后段14层缓存压缩（另2层原长），B全部16层压缩；分别记录真实全FA缓存比例，不能混称相同模型显存成本。全部使用原绝对问题位置和每层右对齐因果掩码。

## 安全与输出

独立0.25秒看护：MemAvailable<20GiB或系统已用>100GiB终止。实际C/inv均为FP64，占用高于最初FP32估算，加载前与全程均受监控。每题每分支清理临时张量。输出预算与前两轮相同100 token，触顶保存原串并标记；KL为目标序列teacher forcing、greedy另跑。ICA观察L31/47/55/63全5120轴及关键答案token。

2026-11-22 22:50:17 ICA_READY L3 float64

2026-11-22 22:50:18 ICA_READY L7 float64

2026-11-22 22:50:18 ICA_READY L10 float64

2026-11-22 22:50:18 ICA_READY L11 float64

2026-11-22 22:50:18 ICA_READY L15 float64

2026-11-22 22:50:18 ICA_READY L19 float64

2026-11-22 22:50:18 ICA_READY L23 float64

2026-11-22 22:50:18 ICA_READY L27 float64

2026-11-22 22:50:18 ICA_READY L31 float64

2026-11-22 22:50:18 ICA_READY L35 float64

2026-11-22 22:50:18 ICA_READY L39 float64

2026-11-22 22:50:18 ICA_READY L43 float64

2026-11-22 22:50:18 ICA_READY L47 float64

2026-11-22 22:50:18 ICA_READY L51 float64

2026-11-22 22:50:18 ICA_READY L55 float64

2026-11-22 22:50:18 ICA_READY L59 float64

2026-11-22 22:50:18 ICA_READY L63 float64

2026-11-22 22:51:19 dense_svg0 Full-KV KL=0.000000 hit=1.00 edit=0.71 output=ellipse, #5679d4, 16s

2026-11-22 22:51:26 dense_svg0 L10-ICA-MaxAbs-4to1 KL=1.714916 hit=0.00 edit=0.15 output=circle, #957464, 9s

2026-11-22 22:51:33 dense_svg0 L10-ICA-TopK256-4to1 KL=1.953827 hit=0.00 edit=0.05 output=circle, #348583, 0.5

2026-11-22 22:51:40 dense_svg0 FA-NaiveMean-KV-4to1 KL=0.765600 hit=0.33 edit=0.45 output=ellipse, #556b2f, 6s

2026-11-22 22:51:47 dense_svg0 FA-ICA-MaxAbs-KV-4to1 KL=1.487575 hit=0.00 edit=0.10 output=rect, #c0392b, 1.5s

2026-11-22 22:51:54 dense_svg0 FA-ICA-TopK256-KV-4to1 KL=1.621170 hit=0.00 edit=0.10 output=rect, #55a630, 1.2s

2026-11-22 22:52:01 dense_svg0 FA-ICA-Power-KV-4to1 KL=1.257003 hit=0.00 edit=0.10 output=rect, #555555, 1.5s

2026-11-22 22:52:08 dense_svg0 L10-Mean-RadiusMatched-4to1 KL=1.837320 hit=0.00 edit=0.10 output=rect, #7359, 4s

2026-11-22 22:52:14 dense_svg0 FA-Mean-RadiusMatched-KV-4to1 KL=0.758445 hit=0.33 edit=0.45 output=ellipse, #556b2f, 6s

2026-11-22 22:52:32 dense_svg1 Full-KV KL=0.000000 hit=1.00 edit=0.71 output=ellipse, #19a6c2, 23s

2026-11-22 22:52:39 dense_svg1 L10-ICA-MaxAbs-4to1 KL=2.084249 hit=0.00 edit=0.15 output=rect, #371964, 9s

2026-11-22 22:52:45 dense_svg1 L10-ICA-TopK256-4to1 KL=1.959877 hit=0.00 edit=0.10 output=rect, #383, 3

2026-11-22 22:52:52 dense_svg1 FA-NaiveMean-KV-4to1 KL=1.478820 hit=0.00 edit=0.05 output=rect, #555555, 12s

2026-11-22 22:52:59 dense_svg1 FA-ICA-MaxAbs-KV-4to1 KL=2.006971 hit=0.00 edit=0.10 output=rect, #55a630, 1.2s

2026-11-22 22:53:06 dense_svg1 FA-ICA-TopK256-KV-4to1 KL=1.967791 hit=0.00 edit=0.05 output=rect, #555555, 1.2s

2026-11-22 22:53:13 dense_svg1 FA-ICA-Power-KV-4to1 KL=2.044921 hit=0.00 edit=0.05 output=rect, #555555, 1.2s

2026-11-22 22:53:20 dense_svg1 L10-Mean-RadiusMatched-4to1 KL=1.885916 hit=0.00 edit=0.10 output=rect, #731a, 5s

2026-11-22 22:53:27 dense_svg1 FA-Mean-RadiusMatched-KV-4to1 KL=1.464272 hit=0.00 edit=0.05 output=rect, #555555, 12s

2026-11-22 22:53:42 dense_qa0 Full-KV KL=0.000000 hit=1.00 edit=0.81 output=紫藤传感器、偏置漂移误报、灰色

2026-11-22 22:53:49 dense_qa0 L10-ICA-MaxAbs-4to1 KL=2.474385 hit=0.00 edit=0.05 output=04 部件：04 机制：04 备件颜色：04

2026-11-22 22:53:55 dense_qa0 L10-ICA-TopK256-4to1 KL=2.487192 hit=0.00 edit=0.19 output=4A藤、偏置、蓝色

2026-11-22 22:53:58 dense_qa0 FA-NaiveMean-KV-4to1 KL=1.947958 hit=0.00 edit=0.00 output=赤红

2026-11-22 22:54:02 dense_qa0 FA-ICA-MaxAbs-KV-4to1 KL=2.030374 hit=0.00 edit=0.06 output=赤色

2026-11-22 22:54:06 dense_qa0 FA-ICA-TopK256-KV-4to1 KL=2.384297 hit=0.00 edit=0.06 output=紫杉醇

2026-11-22 22:54:10 dense_qa0 FA-ICA-Power-KV-4to1 KL=1.381056 hit=0.00 edit=0.06 output=紫杉醇

2026-11-22 22:54:15 dense_qa0 L10-Mean-RadiusMatched-4to1 KL=2.293106 hit=0.00 edit=0.00 output=星、轴停、黄

2026-11-22 22:54:18 dense_qa0 FA-Mean-RadiusMatched-KV-4to1 KL=1.953751 hit=0.00 edit=0.00 output=赤红

2026-11-22 22:54:32 dense_qa1 Full-KV KL=0.000000 hit=1.00 edit=0.81 output=雾港继电器、受潮触点粘连、灰色

2026-11-22 22:54:38 dense_qa1 L10-ICA-MaxAbs-4to1 KL=2.960790 hit=0.33 edit=0.11 output=部件：触点；机制：粘连；备件颜色：灰色

2026-11-22 22:54:44 dense_qa1 L10-ICA-TopK256-4to1 KL=3.096986 hit=0.00 edit=0.00 output=部件：银；机制：反；备件颜色：紫

2026-11-22 22:54:48 dense_qa1 FA-NaiveMean-KV-4to1 KL=1.753188 hit=0.00 edit=0.19 output=银杉阀片，堵塞，紫色

2026-11-22 22:54:53 dense_qa1 FA-ICA-MaxAbs-KV-4to1 KL=1.960608 hit=0.00 edit=0.19 output=银杉阀，反冲堵塞，紫色

2026-11-22 22:54:59 dense_qa1 FA-ICA-TopK256-KV-4to1 KL=2.649333 hit=0.00 edit=0.18 output=雾港中继站，雾港中继站，雾港中继站

2026-11-22 22:55:03 dense_qa1 FA-ICA-Power-KV-4to1 KL=1.151936 hit=0.00 edit=0.31 output=雾港、继电器、绿色

2026-11-22 22:55:07 dense_qa1 L10-Mean-RadiusMatched-4to1 KL=3.500465 hit=0.00 edit=0.00 output=银、阀、黄

2026-11-22 22:55:12 dense_qa1 FA-Mean-RadiusMatched-KV-4to1 KL=1.741017 hit=0.00 edit=0.19 output=银杉阀片，堵塞，紫色

2026-11-22 22:55:26 dense_qa2 Full-KV KL=0.000000 hit=1.00 edit=0.81 output=白砾隔离栅、绝缘破损漏电、紫色

2026-11-22 22:55:31 dense_qa2 L10-ICA-MaxAbs-4to1 KL=4.117985 hit=0.00 edit=0.00 output=11、沙、偏、灰

2026-11-22 22:55:40 dense_qa2 L10-ICA-TopK256-4to1 KL=4.457174 hit=0.00 edit=0.12 output=11号记录：部件为“11号”，机制为“停”，备件颜色为“蓝色”。

2026-11-22 22:55:47 dense_qa2 FA-NaiveMean-KV-4to1 KL=1.632507 hit=0.00 edit=0.04 output=部件：紫藤传感器；机制：偏置漂移误报；备件颜色：绿色

2026-11-22 22:55:52 dense_qa2 FA-ICA-MaxAbs-KV-4to1 KL=2.086877 hit=0.00 edit=0.06 output=星尘引擎、过载保护、蓝色

2026-11-22 22:55:58 dense_qa2 FA-ICA-TopK256-KV-4to1 KL=2.217163 hit=0.00 edit=0.05 output=部件：紫藤花；机制：过热；备件颜色：蓝色

2026-11-22 22:56:02 dense_qa2 FA-ICA-Power-KV-4to1 KL=1.920677 hit=0.00 edit=0.06 output=白雾

2026-11-22 22:56:06 dense_qa2 L10-Mean-RadiusMatched-4to1 KL=4.146605 hit=0.00 edit=0.19 output=白、绝缘、陶瓷

2026-11-22 22:56:13 dense_qa2 FA-Mean-RadiusMatched-KV-4to1 KL=1.644449 hit=0.00 edit=0.04 output=部件：紫藤传感器；机制：偏置漂移误报；备件颜色：绿色

2026-11-22 22:56:27 dense_qa3 Full-KV KL=0.000000 hit=1.00 edit=0.81 output=雾港继电器、受潮触点粘连、绿色

2026-11-22 22:56:33 dense_qa3 L10-ICA-MaxAbs-4to1 KL=3.927348 hit=0.00 edit=0.00 output=14D1 14D1 14D1

2026-11-22 22:56:40 dense_qa3 L10-ICA-TopK256-4to1 KL=4.345746 hit=0.00 edit=0.00 output=14: 14, 14, 14

2026-11-22 22:56:47 dense_qa3 FA-NaiveMean-KV-4to1 KL=2.321940 hit=0.00 edit=0.29 output=记录14：部件为雾触点，机制为触点粘连，备件颜色为蓝色。

2026-11-22 22:56:51 dense_qa3 FA-ICA-MaxAbs-KV-4to1 KL=2.146597 hit=0.00 edit=0.06 output=云杉、轴承磨损、蓝色

2026-11-22 22:56:57 dense_qa3 FA-ICA-TopK256-KV-4to1 KL=2.998688 hit=0.00 edit=0.05 output=部件：星形齿轮；机制：磨损；备件颜色：蓝色

2026-11-22 22:57:05 dense_qa3 FA-ICA-Power-KV-4to1 KL=1.651218 hit=0.00 edit=0.14 output=记录14：部件为雾6的雾6，机制为雾6，备件颜色为雾6。

2026-11-22 22:57:10 dense_qa3 L10-Mean-RadiusMatched-4to1 KL=3.684333 hit=0.00 edit=0.06 output=星、轴停、绿

2026-11-22 22:57:17 dense_qa3 FA-Mean-RadiusMatched-KV-4to1 KL=2.294705 hit=0.00 edit=0.29 output=记录14：部件为雾触点，机制为触点粘连，备件颜色为蓝色。

2026-11-22 22:57:45 dense_memory0_exact Full-KV KL=0.000000 hit=1.00 edit=1.00 output=第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走，并在红册上签名，回执号为27。

2026-11-22 22:57:57 dense_memory0_exact L10-ICA-MaxAbs-4to1 KL=2.000637 hit=0.25 edit=0.20 output=7厨师五枚硬币在黎明前签名编号为7

2026-11-22 22:58:12 dense_memory0_exact L10-ICA-TopK256-4to1 KL=2.350072 hit=0.25 edit=0.30 output=7厨师八只木箱在门廊上，在钟声敲响之前，并签署为8。

2026-11-22 22:58:28 dense_memory0_exact FA-NaiveMean-KV-4to1 KL=1.696529 hit=0.00 edit=0.14 output=第7夜，修伞匠将7件物品藏于老槐树下，并留下暗号“月落乌啼”。

2026-11-22 22:58:42 dense_memory0_exact FA-ICA-MaxAbs-KV-4to1 KL=1.506959 hit=0.25 edit=0.30 output=第7夜，厨师把7个苹果放在篮子里，交给第7个人，编号为7。

2026-11-22 22:59:00 dense_memory0_exact FA-ICA-TopK256-KV-4to1 KL=1.817887 hit=0.00 edit=0.14 output=第7夜，摆渡人将7枚铜币投入井中，井水泛起涟漪，他低声念出咒语，随后消失在浓雾里。

2026-11-22 22:59:16 dense_memory0_exact FA-ICA-Power-KV-4to1 KL=1.383522 hit=0.00 edit=0.24 output=第7夜，摆渡人将7枚铜币放入陶罐，置于门后，并在账本上记下编号77。

2026-11-22 22:59:29 dense_memory0_exact L10-Mean-RadiusMatched-4to1 KL=1.958325 hit=0.00 edit=0.16 output=第7夜：邮2蓝桥第3晨取红签

2026-11-22 22:59:45 dense_memory0_exact FA-Mean-RadiusMatched-KV-4to1 KL=1.675427 hit=0.00 edit=0.14 output=第7夜，修伞匠将7件物品藏于老槐树下，并留下暗号“月落乌啼”。

2026-11-22 23:00:10 dense_memory0_semantic Full-KV KL=0.000000 hit=1.00 edit=0.70 output=第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走。

2026-11-22 23:00:24 dense_memory0_semantic L10-ICA-MaxAbs-4to1 KL=1.896601 hit=0.25 edit=0.24 output=第7夜，厨师在子时取走8号钥匙，地点为东门。

2026-11-22 23:00:39 dense_memory0_semantic L10-ICA-TopK256-4to1 KL=2.076746 hit=0.50 edit=0.32 output=第7夜，厨师将5个木箱从东门取走，期限在第10队之前。

2026-11-22 23:00:56 dense_memory0_semantic FA-NaiveMean-KV-4to1 KL=1.553641 hit=0.00 edit=0.18 output=第7夜，摆渡人将8件物品（8个木箱）放置在老码头，第8队需在黎明前取走。

2026-11-22 23:01:11 dense_memory0_semantic FA-ICA-MaxAbs-KV-4to1 KL=1.690554 hit=0.00 edit=0.26 output=第7夜，摆渡人将8件物品放置在指定位置，第14队需在限定时间内取走。

2026-11-22 23:01:26 dense_memory0_semantic FA-ICA-TopK256-KV-4to1 KL=1.820053 hit=0.25 edit=0.34 output=第7夜，摆渡人将8件物品放置在东门，第10队需在黎明前取走。

2026-11-22 23:01:41 dense_memory0_semantic FA-ICA-Power-KV-4to1 KL=1.630852 hit=0.25 edit=0.34 output=第7夜，摆渡人将8件物品放置在东门，第10队需在黎明前取走。

2026-11-22 23:01:57 dense_memory0_semantic L10-Mean-RadiusMatched-4to1 KL=1.875004 hit=0.25 edit=0.28 output=第7夜，厨师取走1个木箱，地点在屋檐，队号为第1队，期限为晨。

2026-11-22 23:02:13 dense_memory0_semantic FA-Mean-RadiusMatched-KV-4to1 KL=1.561529 hit=0.00 edit=0.18 output=第7夜，摆渡人将8件物品（8个木箱）放置在老码头，第8队需在黎明前取走。

2026-11-22 23:02:43 dense_memory1_exact Full-KV KL=0.000000 hit=1.00 edit=1.00 output=第13夜，厨师把14件蜡封信留在西岸盐仓，嘱咐第16队在晨钟响起之前取走，并在红册上签名，回执号为33。

2026-11-22 23:02:57 dense_memory1_exact L10-ICA-MaxAbs-4to1 KL=1.909086 hit=0.00 edit=0.10 output=13夜 13把钥匙 13把钥匙 13把钥匙

2026-11-22 23:03:14 dense_memory1_exact L10-ICA-TopK256-4to1 KL=2.464410 hit=0.25 edit=0.37 output=13厨师把13封信放在西边的储藏室里，在6点钟之前完成，并在登记簿上签字。

2026-11-22 23:03:27 dense_memory1_exact FA-NaiveMean-KV-4to1 KL=1.533125 hit=0.00 edit=0.17 output=第13夜，管理员将13件物品存放在仓库C。

2026-11-22 23:03:42 dense_memory1_exact FA-ICA-MaxAbs-KV-4to1 KL=1.946906 hit=0.00 edit=0.19 output=第13夜，管理员将14件物品放置于指定位置，并记录在案。

2026-11-22 23:03:58 dense_memory1_exact FA-ICA-TopK256-KV-4to1 KL=2.087400 hit=0.00 edit=0.17 output=第13夜，管理员将13件物品放置于指定位置，并记录在案。

2026-11-22 23:04:16 dense_memory1_exact FA-ICA-Power-KV-4to1 KL=1.702978 hit=0.00 edit=0.35 output=第13夜，管理员将14件物品放置于指定位置，并通知第14组在黎明前取走，登记编号为34。

2026-11-22 23:04:30 dense_memory1_exact L10-Mean-RadiusMatched-4to1 KL=2.318114 hit=0.00 edit=0.27 output=第13夜：修人钥匙下面第10钟响起签名回执。

2026-11-22 23:04:44 dense_memory1_exact FA-Mean-RadiusMatched-KV-4to1 KL=1.527040 hit=0.00 edit=0.17 output=第13夜，管理员将13件物品存放在仓库C区。

2026-11-22 23:05:11 dense_memory1_semantic Full-KV KL=0.000000 hit=1.00 edit=0.71 output=第13夜，厨师把14件蜡封信留在西岸盐仓，嘱咐第16队在晨钟响起之前取走。

2026-11-22 23:05:29 dense_memory1_semantic L10-ICA-MaxAbs-4to1 KL=1.926134 hit=0.00 edit=0.19 output=第13夜，邮差在石阶处取走3个木箱，期限为第5队，并已在第3号登记簿上签字。

2026-11-22 23:05:45 dense_memory1_semantic L10-ICA-TopK256-4to1 KL=2.245678 hit=0.00 edit=0.21 output=第13夜，邮把3号木箱从石阶处取走，期限为第5队之前。

2026-11-22 23:06:02 dense_memory1_semantic FA-NaiveMean-KV-4to1 KL=1.435828 hit=0.00 edit=0.17 output=第13夜，管理员将13件物品（13个单位）放置在指定地点，第13队需在期限前取走。

2026-11-22 23:06:18 dense_memory1_semantic FA-ICA-MaxAbs-KV-4to1 KL=1.888848 hit=0.00 edit=0.33 output=第13夜，管理员将14件物品放置在指定位置，要求第14队在期限前取走。

2026-11-22 23:06:52 dense_memory1_semantic FA-ICA-TopK256-KV-4to1 KL=2.106352 hit=0.00 edit=0.12 output=第13夜，管理员将13件物品（具体为13个单位，根据规律推断为13件对应物品，此处按规律为13件，但前文规律是第N夜对应N件物品，第13夜应为13件，但前文是第1夜2件，第2夜3件...不对，重新看规律：
第1夜：2件
第2夜：3件
第3夜：

2026-11-22 23:07:09 dense_memory1_semantic FA-ICA-Power-KV-4to1 KL=1.695933 hit=0.00 edit=0.29 output=第13夜，管理员将14件蓝色信封放置在东侧走廊，要求第14组在日落前取走。

2026-11-22 23:07:25 dense_memory1_semantic L10-Mean-RadiusMatched-4to1 KL=2.359838 hit=0.00 edit=0.19 output=第13夜，修人取走钥匙，地点在楼下，队号为7，期限为第10天。

2026-11-22 23:07:43 dense_memory1_semantic FA-Mean-RadiusMatched-KV-4to1 KL=1.433146 hit=0.00 edit=0.17 output=第13夜，管理员将13件物品（13个单位）放置在指定地点，第13队需在期限前取走。

2026-11-22 23:07:44 全部90组测量完成，开始ICA投影。

2026-11-22 23:07:51 COMPLETE：模型测量与ICA已落盘。

2026-11-22 23:10:18 ICA_READY L3 float64

2026-11-22 23:10:18 ICA_READY L7 float64

2026-11-22 23:10:18 ICA_READY L10 float64

2026-11-22 23:10:19 ICA_READY L11 float64

2026-11-22 23:10:19 ICA_READY L15 float64

2026-11-22 23:10:19 ICA_READY L19 float64

2026-11-22 23:10:19 ICA_READY L23 float64

2026-11-22 23:10:19 ICA_READY L27 float64

2026-11-22 23:10:19 ICA_READY L31 float64

2026-11-22 23:10:19 ICA_READY L35 float64

2026-11-22 23:10:19 ICA_READY L39 float64

2026-11-22 23:10:19 ICA_READY L43 float64

2026-11-22 23:10:19 ICA_READY L47 float64

2026-11-22 23:10:19 ICA_READY L51 float64

2026-11-22 23:10:19 ICA_READY L55 float64

2026-11-22 23:10:19 ICA_READY L59 float64

2026-11-22 23:10:19 ICA_READY L63 float64

2026-11-22 23:11:19 dense_svg0 FA-ICA-MaxAbs-MatchedSite-KV-4to1 KL=1.357972 hit=0.00 edit=0.10 output=rect, #c77b3f, 1.6s

2026-11-22 23:11:35 dense_svg1 FA-ICA-MaxAbs-MatchedSite-KV-4to1 KL=1.878619 hit=0.00 edit=0.10 output=rect, #55a630, 1.1s

2026-11-22 23:11:46 dense_qa0 FA-ICA-MaxAbs-MatchedSite-KV-4to1 KL=1.828431 hit=0.00 edit=0.12 output=紫藤

2026-11-22 23:11:58 dense_qa1 FA-ICA-MaxAbs-MatchedSite-KV-4to1 KL=2.019050 hit=0.00 edit=0.31 output=雾港、继电器、绿色

2026-11-22 23:12:10 dense_qa2 FA-ICA-MaxAbs-MatchedSite-KV-4to1 KL=2.331803 hit=0.00 edit=0.06 output=星尘引擎、过载保护、蓝色

## 主实验90组已完成

10份请求的Full目标logprob与exp3b差为0，考卷文件逐字节一致。所有B分支在追加问题前断言48层GDN卷积/循环状态逐位等于Full。

|分支|平均KL|字面命中|规则事实命中|全对率|逐字Edit Sim|逐字完全匹配|ICA末词L2偏差|
|---|---:|---:|---:|---:|---:|---:|---:|
|Full-KV|0.000000|100.00%|100.00%|100.00%|1.0000|100.00%|0.0000%|
|L10-ICA-MaxAbs-4to1|2.501213|8.33%|7.33%|0.00%|0.1481|0.00%|59.3669%|
|L10-ICA-TopK256-4to1|2.743771|10.00%|8.00%|0.00%|0.3327|0.00%|59.5236%|
|FA-NaiveMean-KV-4to1|1.611914|3.33%|3.33%|0.00%|0.1565|0.00%|50.5986%|
|FA-ICA-MaxAbs-KV-4to1|1.875227|2.50%|2.00%|0.00%|0.2462|0.00%|52.1446%|
|FA-ICA-TopK256-KV-4to1|2.167013|2.50%|2.00%|0.00%|0.1565|0.00%|51.8141%|
|FA-ICA-Power-KV-4to1|1.582010|2.50%|2.00%|0.00%|0.2931|0.00%|49.1844%|
|L10-Mean-RadiusMatched-4to1|2.585903|2.50%|2.00%|0.00%|0.2146|0.00%|59.0741%|
|FA-Mean-RadiusMatched-KV-4to1|1.605378|3.33%|3.33%|0.00%|0.1565|0.00%|50.5677%|

### 额外位置对齐控制（不替换主结果）

在主实验已明确披露C_l resid_post→FA入口的错位后，增加单一MaxAbs控制，使用C_{l-1}作用于本层input_layernorm之前的残差，其他步骤、分组、模长、位置、K/V生成全部不变。新增15个逆矩阵（C10已在主实验中准备）。该控制10组新模型测量，Full的全目标分布与隐藏状态引用主实验同题记录；每题重新运行未压缩问题前向，断言首词完整logprob最大差<1e-5，另存baseline_reuse_check.json。

主要结果与位置控制分开命名，避免事后挑较好基底覆盖指定C_l结果；不扫K、不选特定题、不按收益挑轴。

2026-11-22 23:12:23 dense_qa3 FA-ICA-MaxAbs-MatchedSite-KV-4to1 KL=2.706973 hit=0.00 edit=0.05 output=部件：雾芯；机制：堵塞；备件颜色：蓝色

2026-11-22 23:12:46 dense_memory0_exact FA-ICA-MaxAbs-MatchedSite-KV-4to1 KL=1.484589 hit=0.00 edit=0.18 output=第7夜，摆渡人将7枚铜钉插入门框，并在第7页写下“风止”。

2026-11-22 23:13:08 dense_memory0_semantic FA-ICA-MaxAbs-MatchedSite-KV-4to1 KL=1.754578 hit=0.00 edit=0.28 output=第7夜，摆渡人将8件物品放置在指定位置，要求第8队在指定时间前取走。

2026-11-22 23:13:31 dense_memory1_exact FA-ICA-MaxAbs-MatchedSite-KV-4to1 KL=2.039655 hit=0.00 edit=0.19 output=第13夜，管理员将13枚铜币放入铁盒，并锁上抽屉。

2026-11-22 23:13:55 dense_memory1_semantic FA-ICA-MaxAbs-MatchedSite-KV-4to1 KL=2.114865 hit=0.00 edit=0.31 output=第13夜，管理员将13件物品放置在指定地点，要求第13队在期限前取走。

2026-11-22 23:13:56 位置对齐MaxAbs控制10组测量完成（Full引用同题原数据），开始ICA投影。

2026-11-22 23:14:01 COMPLETE：模型测量与ICA已落盘。

## 最终汇总：主90组＋位置控制10组新测量

- 位置对齐控制使用真实C_{l-1}与FA入口匹配；每题重测Full首词分布最大logprob差=0，完整teacher-forcing分布与Full隐藏状态引用主实验。没有把10份引用基线重复计为新测量。
- 对齐后MaxAbs：KL=1.951654，字面=0.00%，规则事实=0.00%，全对=0.00%，逐字Edit Sim=0.1862，ICA末词全轴相对L2=55.8287%。没有改变主实验无完整正确请求的结果。

### 峰值确实更多，但任务未恢复

下列“最终峰值比”是每层固定前最多8个合并块、每词Top256轴并集内，合成后重新归一化并转BF16，再按对应C投影的绝对值比；不是整篇文档或目标语义信息量估计。u_raw范数与输出半径指标则覆盖所有合并块。

|分支|u_raw无量纲范数均值|输出模长/组内均值|抽查最终强轴绝对峰值比|强轴符号一致率|实际往返最大误差|
|---|---:|---:|---:|---:|---:|
|FA-ICA-MaxAbs-KV-4to1|1.3838|1.0000|76.5216%|99.9804%|3.570e-13|
|FA-ICA-MaxAbs-MatchedSite-KV-4to1|1.3736|1.0000|75.9830%|99.9687%|3.648e-13|
|FA-ICA-Power-KV-4to1|1.2197|1.0000|69.7164%|99.5331%|3.570e-13|
|FA-ICA-TopK256-KV-4to1|1.2481|1.0000|84.3171%|99.9939%|3.570e-13|
|FA-Mean-RadiusMatched-KV-4to1|0.8930|1.0000|49.0505%|97.5786%|3.570e-13|
|FA-NaiveMean-KV-4to1|0.8930|0.8930|49.0484%|97.5792%|3.570e-13|
|L10-ICA-MaxAbs-4to1|1.1112|1.0000|88.6672%|99.9913%|1.221e-13|
|L10-ICA-TopK256-4to1|1.0761|1.0000|92.8488%|100.0000%|1.221e-13|
|L10-Mean-RadiusMatched-4to1|0.9814|1.0000|42.4971%|96.7935%|1.221e-13|

- FA均值抽查峰值约49.0%，MaxAbs约76.5%，TopK256约84.3%，Power约69.7%；但本轮所有新压缩分支均0/10全事实齐全，逐字完全匹配也均0/2。不能把几何峰值保留率当成可读事实保留率。
- L10 MaxAbs KL2.5012略优于ASTC原均值2.5963；FA Power KL1.5820略优于本轮FA均值1.6119，但均未恢复正确答案。半径匹配均值控制分别约2.5859和1.6054，无法将所有差异混为“仅模长因素”。
- 与SelKVForced直接比较还同时改变了选位、Value门控和配对Key的生成方式，不能把差异全归为旧Key/新Key。A与B还改变了后段GDN状态是否重建。
- B的FA文档KV实际占Full约25.48%，A约34.79%（角色前缀保留、A早段两层KV原长）。这仅是槽位比例，不包括常驻C/逆矩阵约6.64GiB开销，不宣称总显存减少75%。
- 17个主矩阵及15个新增对齐矩阵的FP32往返均未满足1e-5，改用FP64；实际h往返误差仍远小于阈值。模型权重与前向保持BF16，Full全token对账为0。
- 仅测试指定MaxAbs、TopK256（背景均值）、Power、组末位置与冻结原模型，不把这些结果扩大为“所有软词元/所有ICA方法不可能”。本轮未叠加选票补偿或训练新的读写器。

### 深层目标路牌实例

样本dense_memory0_exact，L63 C1479，κ=44.0440，正向词汇路牌含boxes；prompt末词，Full基准选轴，未按分支收益选轴。

|分支|z|Δz|差值绝对排名|z/Full|
|---|---:|---:|---:|---:|
|Full-KV|1.069295|0.000000|1/5120|100.0000%|
|L10-ICA-MaxAbs-4to1|0.452012|-0.617283|2685/5120|42.2719%|
|L10-ICA-TopK256-4to1|0.703518|-0.365777|3710/5120|65.7927%|
|FA-NaiveMean-KV-4to1|0.572857|-0.496438|2174/5120|53.5733%|
|FA-ICA-MaxAbs-KV-4to1|0.063524|-1.005770|955/5120|5.9408%|
|FA-ICA-TopK256-KV-4to1|0.201073|-0.868222|1318/5120|18.8042%|
|FA-ICA-Power-KV-4to1|-0.060969|-1.130264|653/5120|-5.7018%|
|L10-Mean-RadiusMatched-4to1|0.010674|-1.058621|1353/5120|0.9982%|
|FA-Mean-RadiusMatched-KV-4to1|0.582076|-0.487219|2205/5120|54.4355%|

路牌仍只作候选解释，不以单轴定义事实或声称单轴变化是错误的因果证明。全5120轴、关键答案token及所有κ/rank保留于各ICA文件。

### 文件与结束状态

- comparison.md/json：Full、SelKV Forced的五个压缩分支、ASTC L10均值/驱逐、本轮八个压缩分支、位置对齐MaxAbs，共17行同表；含KL、字面/规则事实、全对率、逐字Edit Sim/完全匹配、ICA偏差、真实KV预算。
- 主结果90组，位置控制10组新测量；重数据中另有10份引用Full分布副本，已明确标记。
- 主实验1组FA TopK末题触及统一100-token上限，保留完整原串并按未完成回答计分；位置控制无触顶。所有KL有限。
- 内存看护未触发，最低可用49856060 KiB（47.55GiB），两个模型进程均已退出。
