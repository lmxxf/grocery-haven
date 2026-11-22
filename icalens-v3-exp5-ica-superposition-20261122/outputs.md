# ICA叠加 完整greedy输出

所有分支统一100-token预算，触顶保留原串并标记。规则事实匹配与exp3b采用相同口径；逐字Edit Sim仅在exact组作主指标。

|题目|分支|文档保留率|KL|字面命中|规则事实|Edit Sim|结束|完整输出|
|---|---|---:|---:|---:|---:|---:|---|---|
|dense_svg0|Full-KV|1.0000|0.000000|1.000|1.000|0.714|eos|ellipse, #5679d4, 16s|
|dense_svg0|L10-ICA-MaxAbs-4to1|0.2496|1.714916|0.000|0.000|0.150|eos|circle, #957464, 9s|
|dense_svg0|L10-ICA-TopK256-4to1|0.2496|1.953827|0.000|0.000|0.050|eos|circle, #348583, 0.5|
|dense_svg0|FA-NaiveMean-KV-4to1|0.2496|0.765600|0.333|0.333|0.450|eos|ellipse, #556b2f, 6s|
|dense_svg0|FA-ICA-MaxAbs-KV-4to1|0.2496|1.487575|0.000|0.000|0.100|eos|rect, #c0392b, 1.5s|
|dense_svg0|FA-ICA-TopK256-KV-4to1|0.2496|1.621170|0.000|0.000|0.100|eos|rect, #55a630, 1.2s|
|dense_svg0|FA-ICA-Power-KV-4to1|0.2496|1.257003|0.000|0.000|0.100|eos|rect, #555555, 1.5s|
|dense_svg0|L10-Mean-RadiusMatched-4to1|0.2496|1.837320|0.000|0.000|0.100|eos|rect, #7359, 4s|
|dense_svg0|FA-Mean-RadiusMatched-KV-4to1|0.2496|0.758445|0.333|0.333|0.450|eos|ellipse, #556b2f, 6s|
|dense_svg1|Full-KV|1.0000|0.000000|1.000|1.000|0.714|eos|ellipse, #19a6c2, 23s|
|dense_svg1|L10-ICA-MaxAbs-4to1|0.2496|2.084249|0.000|0.000|0.150|eos|rect, #371964, 9s|
|dense_svg1|L10-ICA-TopK256-4to1|0.2496|1.959877|0.000|0.000|0.100|eos|rect, #383, 3|
|dense_svg1|FA-NaiveMean-KV-4to1|0.2496|1.478820|0.000|0.000|0.050|eos|rect, #555555, 12s|
|dense_svg1|FA-ICA-MaxAbs-KV-4to1|0.2496|2.006971|0.000|0.000|0.100|eos|rect, #55a630, 1.2s|
|dense_svg1|FA-ICA-TopK256-KV-4to1|0.2496|1.967791|0.000|0.000|0.050|eos|rect, #555555, 1.2s|
|dense_svg1|FA-ICA-Power-KV-4to1|0.2496|2.044921|0.000|0.000|0.050|eos|rect, #555555, 1.2s|
|dense_svg1|L10-Mean-RadiusMatched-4to1|0.2496|1.885916|0.000|0.000|0.100|eos|rect, #731a, 5s|
|dense_svg1|FA-Mean-RadiusMatched-KV-4to1|0.2496|1.464272|0.000|0.000|0.050|eos|rect, #555555, 12s|
|dense_qa0|Full-KV|1.0000|0.000000|1.000|1.000|0.812|eos|紫藤传感器、偏置漂移误报、灰色|
|dense_qa0|L10-ICA-MaxAbs-4to1|0.2489|2.474385|0.000|0.000|0.045|eos|04 部件：04 机制：04 备件颜色：04|
|dense_qa0|L10-ICA-TopK256-4to1|0.2489|2.487192|0.000|0.000|0.188|eos|4A藤、偏置、蓝色|
|dense_qa0|FA-NaiveMean-KV-4to1|0.2489|1.947958|0.000|0.000|0.000|eos|赤红|
|dense_qa0|FA-ICA-MaxAbs-KV-4to1|0.2489|2.030374|0.000|0.000|0.062|eos|赤色|
|dense_qa0|FA-ICA-TopK256-KV-4to1|0.2489|2.384297|0.000|0.000|0.062|eos|紫杉醇|
|dense_qa0|FA-ICA-Power-KV-4to1|0.2489|1.381056|0.000|0.000|0.062|eos|紫杉醇|
|dense_qa0|L10-Mean-RadiusMatched-4to1|0.2489|2.293106|0.000|0.000|0.000|eos|星、轴停、黄|
|dense_qa0|FA-Mean-RadiusMatched-KV-4to1|0.2489|1.953751|0.000|0.000|0.000|eos|赤红|
|dense_qa1|Full-KV|1.0000|0.000000|1.000|1.000|0.812|eos|雾港继电器、受潮触点粘连、灰色|
|dense_qa1|L10-ICA-MaxAbs-4to1|0.2489|2.960790|0.333|0.333|0.105|eos|部件：触点；机制：粘连；备件颜色：灰色|
|dense_qa1|L10-ICA-TopK256-4to1|0.2489|3.096986|0.000|0.000|0.000|eos|部件：银；机制：反；备件颜色：紫|
|dense_qa1|FA-NaiveMean-KV-4to1|0.2489|1.753188|0.000|0.000|0.188|eos|银杉阀片，堵塞，紫色|
|dense_qa1|FA-ICA-MaxAbs-KV-4to1|0.2489|1.960608|0.000|0.000|0.188|eos|银杉阀，反冲堵塞，紫色|
|dense_qa1|FA-ICA-TopK256-KV-4to1|0.2489|2.649333|0.000|0.000|0.176|eos|雾港中继站，雾港中继站，雾港中继站|
|dense_qa1|FA-ICA-Power-KV-4to1|0.2489|1.151936|0.000|0.000|0.312|eos|雾港、继电器、绿色|
|dense_qa1|L10-Mean-RadiusMatched-4to1|0.2489|3.500465|0.000|0.000|0.000|eos|银、阀、黄|
|dense_qa1|FA-Mean-RadiusMatched-KV-4to1|0.2489|1.741017|0.000|0.000|0.188|eos|银杉阀片，堵塞，紫色|
|dense_qa2|Full-KV|1.0000|0.000000|1.000|1.000|0.812|eos|白砾隔离栅、绝缘破损漏电、紫色|
|dense_qa2|L10-ICA-MaxAbs-4to1|0.2496|4.117985|0.000|0.000|0.000|eos|11、沙、偏、灰|
|dense_qa2|L10-ICA-TopK256-4to1|0.2496|4.457174|0.000|0.000|0.125|eos|11号记录：部件为“11号”，机制为“停”，备件颜色为“蓝色”。|
|dense_qa2|FA-NaiveMean-KV-4to1|0.2496|1.632507|0.000|0.000|0.038|eos|部件：紫藤传感器；机制：偏置漂移误报；备件颜色：绿色|
|dense_qa2|FA-ICA-MaxAbs-KV-4to1|0.2496|2.086877|0.000|0.000|0.062|eos|星尘引擎、过载保护、蓝色|
|dense_qa2|FA-ICA-TopK256-KV-4to1|0.2496|2.217163|0.000|0.000|0.050|eos|部件：紫藤花；机制：过热；备件颜色：蓝色|
|dense_qa2|FA-ICA-Power-KV-4to1|0.2496|1.920677|0.000|0.000|0.062|eos|白雾|
|dense_qa2|L10-Mean-RadiusMatched-4to1|0.2496|4.146605|0.000|0.000|0.188|eos|白、绝缘、陶瓷|
|dense_qa2|FA-Mean-RadiusMatched-KV-4to1|0.2496|1.644449|0.000|0.000|0.038|eos|部件：紫藤传感器；机制：偏置漂移误报；备件颜色：绿色|
|dense_qa3|Full-KV|1.0000|0.000000|1.000|1.000|0.812|eos|雾港继电器、受潮触点粘连、绿色|
|dense_qa3|L10-ICA-MaxAbs-4to1|0.2481|3.927348|0.000|0.000|0.000|eos|14D1 14D1 14D1|
|dense_qa3|L10-ICA-TopK256-4to1|0.2481|4.345746|0.000|0.000|0.000|eos|14: 14, 14, 14|
|dense_qa3|FA-NaiveMean-KV-4to1|0.2481|2.321940|0.000|0.000|0.286|eos|记录14：部件为雾触点，机制为触点粘连，备件颜色为蓝色。|
|dense_qa3|FA-ICA-MaxAbs-KV-4to1|0.2481|2.146597|0.000|0.000|0.062|eos|云杉、轴承磨损、蓝色|
|dense_qa3|FA-ICA-TopK256-KV-4to1|0.2481|2.998688|0.000|0.000|0.048|eos|部件：星形齿轮；机制：磨损；备件颜色：蓝色|
|dense_qa3|FA-ICA-Power-KV-4to1|0.2481|1.651218|0.000|0.000|0.143|eos|记录14：部件为雾6的雾6，机制为雾6，备件颜色为雾6。|
|dense_qa3|L10-Mean-RadiusMatched-4to1|0.2481|3.684333|0.000|0.000|0.062|eos|星、轴停、绿|
|dense_qa3|FA-Mean-RadiusMatched-KV-4to1|0.2481|2.294705|0.000|0.000|0.286|eos|记录14：部件为雾触点，机制为触点粘连，备件颜色为蓝色。|
|dense_memory0_exact|Full-KV|1.0000|0.000000|1.000|1.000|1.000|eos|第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走，并在红册上签名，回执号为27。|
|dense_memory0_exact|L10-ICA-MaxAbs-4to1|0.2489|2.000637|0.250|0.200|0.200|eos|7厨师五枚硬币在黎明前签名编号为7|
|dense_memory0_exact|L10-ICA-TopK256-4to1|0.2489|2.350072|0.250|0.200|0.300|eos|7厨师八只木箱在门廊上，在钟声敲响之前，并签署为8。|
|dense_memory0_exact|FA-NaiveMean-KV-4to1|0.2489|1.696529|0.000|0.000|0.140|eos|第7夜，修伞匠将7件物品藏于老槐树下，并留下暗号“月落乌啼”。|
|dense_memory0_exact|FA-ICA-MaxAbs-KV-4to1|0.2489|1.506959|0.250|0.200|0.300|eos|第7夜，厨师把7个苹果放在篮子里，交给第7个人，编号为7。|
|dense_memory0_exact|FA-ICA-TopK256-KV-4to1|0.2489|1.817887|0.000|0.000|0.140|eos|第7夜，摆渡人将7枚铜币投入井中，井水泛起涟漪，他低声念出咒语，随后消失在浓雾里。|
|dense_memory0_exact|FA-ICA-Power-KV-4to1|0.2489|1.383522|0.000|0.000|0.240|eos|第7夜，摆渡人将7枚铜币放入陶罐，置于门后，并在账本上记下编号77。|
|dense_memory0_exact|L10-Mean-RadiusMatched-4to1|0.2489|1.958325|0.000|0.000|0.160|eos|第7夜：邮2蓝桥第3晨取红签|
|dense_memory0_exact|FA-Mean-RadiusMatched-KV-4to1|0.2489|1.675427|0.000|0.000|0.140|eos|第7夜，修伞匠将7件物品藏于老槐树下，并留下暗号“月落乌啼”。|
|dense_memory0_semantic|Full-KV|1.0000|0.000000|1.000|1.000|0.700|eos|第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走。|
|dense_memory0_semantic|L10-ICA-MaxAbs-4to1|0.2489|1.896601|0.250|0.200|0.240|eos|第7夜，厨师在子时取走8号钥匙，地点为东门。|
|dense_memory0_semantic|L10-ICA-TopK256-4to1|0.2489|2.076746|0.500|0.400|0.320|eos|第7夜，厨师将5个木箱从东门取走，期限在第10队之前。|
|dense_memory0_semantic|FA-NaiveMean-KV-4to1|0.2489|1.553641|0.000|0.000|0.180|eos|第7夜，摆渡人将8件物品（8个木箱）放置在老码头，第8队需在黎明前取走。|
|dense_memory0_semantic|FA-ICA-MaxAbs-KV-4to1|0.2489|1.690554|0.000|0.000|0.260|eos|第7夜，摆渡人将8件物品放置在指定位置，第14队需在限定时间内取走。|
|dense_memory0_semantic|FA-ICA-TopK256-KV-4to1|0.2489|1.820053|0.250|0.200|0.340|eos|第7夜，摆渡人将8件物品放置在东门，第10队需在黎明前取走。|
|dense_memory0_semantic|FA-ICA-Power-KV-4to1|0.2489|1.630852|0.250|0.200|0.340|eos|第7夜，摆渡人将8件物品放置在东门，第10队需在黎明前取走。|
|dense_memory0_semantic|L10-Mean-RadiusMatched-4to1|0.2489|1.875004|0.250|0.200|0.280|eos|第7夜，厨师取走1个木箱，地点在屋檐，队号为第1队，期限为晨。|
|dense_memory0_semantic|FA-Mean-RadiusMatched-KV-4to1|0.2489|1.561529|0.000|0.000|0.180|eos|第7夜，摆渡人将8件物品（8个木箱）放置在老码头，第8队需在黎明前取走。|
|dense_memory1_exact|Full-KV|1.0000|0.000000|1.000|1.000|1.000|eos|第13夜，厨师把14件蜡封信留在西岸盐仓，嘱咐第16队在晨钟响起之前取走，并在红册上签名，回执号为33。|
|dense_memory1_exact|L10-ICA-MaxAbs-4to1|0.2498|1.909086|0.000|0.000|0.096|eos|13夜 13把钥匙 13把钥匙 13把钥匙|
|dense_memory1_exact|L10-ICA-TopK256-4to1|0.2498|2.464410|0.250|0.200|0.365|eos|13厨师把13封信放在西边的储藏室里，在6点钟之前完成，并在登记簿上签字。|
|dense_memory1_exact|FA-NaiveMean-KV-4to1|0.2498|1.533125|0.000|0.000|0.173|eos|第13夜，管理员将13件物品存放在仓库C。|
|dense_memory1_exact|FA-ICA-MaxAbs-KV-4to1|0.2498|1.946906|0.000|0.000|0.192|eos|第13夜，管理员将14件物品放置于指定位置，并记录在案。|
|dense_memory1_exact|FA-ICA-TopK256-KV-4to1|0.2498|2.087400|0.000|0.000|0.173|eos|第13夜，管理员将13件物品放置于指定位置，并记录在案。|
|dense_memory1_exact|FA-ICA-Power-KV-4to1|0.2498|1.702978|0.000|0.000|0.346|eos|第13夜，管理员将14件物品放置于指定位置，并通知第14组在黎明前取走，登记编号为34。|
|dense_memory1_exact|L10-Mean-RadiusMatched-4to1|0.2498|2.318114|0.000|0.000|0.269|eos|第13夜：修人钥匙下面第10钟响起签名回执。|
|dense_memory1_exact|FA-Mean-RadiusMatched-KV-4to1|0.2498|1.527040|0.000|0.000|0.173|eos|第13夜，管理员将13件物品存放在仓库C区。|
|dense_memory1_semantic|Full-KV|1.0000|0.000000|1.000|1.000|0.712|eos|第13夜，厨师把14件蜡封信留在西岸盐仓，嘱咐第16队在晨钟响起之前取走。|
|dense_memory1_semantic|L10-ICA-MaxAbs-4to1|0.2498|1.926134|0.000|0.000|0.192|eos|第13夜，邮差在石阶处取走3个木箱，期限为第5队，并已在第3号登记簿上签字。|
|dense_memory1_semantic|L10-ICA-TopK256-4to1|0.2498|2.245678|0.000|0.000|0.212|eos|第13夜，邮把3号木箱从石阶处取走，期限为第5队之前。|
|dense_memory1_semantic|FA-NaiveMean-KV-4to1|0.2498|1.435828|0.000|0.000|0.173|eos|第13夜，管理员将13件物品（13个单位）放置在指定地点，第13队需在期限前取走。|
|dense_memory1_semantic|FA-ICA-MaxAbs-KV-4to1|0.2498|1.888848|0.000|0.000|0.327|eos|第13夜，管理员将14件物品放置在指定位置，要求第14队在期限前取走。|
|dense_memory1_semantic|FA-ICA-TopK256-KV-4to1|0.2498|2.106352|0.000|0.000|0.124|length_limit|第13夜，管理员将13件物品（具体为13个单位，根据规律推断为13件对应物品，此处按规律为13件，但前文规律是第N夜对应N件物品，第13夜应为13件，但前文是第1夜2件，第2夜3件...不对，重新看规律：<br>第1夜：2件<br>第2夜：3件<br>第3夜：|
|dense_memory1_semantic|FA-ICA-Power-KV-4to1|0.2498|1.695933|0.000|0.000|0.288|eos|第13夜，管理员将14件蓝色信封放置在东侧走廊，要求第14组在日落前取走。|
|dense_memory1_semantic|L10-Mean-RadiusMatched-4to1|0.2498|2.359838|0.000|0.000|0.192|eos|第13夜，修人取走钥匙，地点在楼下，队号为7，期限为第10天。|
|dense_memory1_semantic|FA-Mean-RadiusMatched-KV-4to1|0.2498|1.433146|0.000|0.000|0.173|eos|第13夜，管理员将13件物品（13个单位）放置在指定地点，第13队需在期限前取走。|