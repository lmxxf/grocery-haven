# exp3b 完整greedy输出

字面命中保持原始关键词子串口径；事实匹配采用脚本中列明的同义规则，触及统一100-token预算的未完成回答按0计。Edit Sim为归一化Levenshtein，主要用于exact组。

|设定/题目|分支|KL|字面命中|事实匹配|Edit Sim|结束原因|完整输出|
|---|---|---:|---:|---:|---:|---|---|
|Blind-SelKV__dense_svg0|Full-KV|0.000000|1.000|1.000|0.714|eos|ellipse, #5679d4, 16s|
|Blind-SelKV__dense_svg0|Pure-Eviction|0.098404|0.667|0.667|0.667|eos|ellipse, #5679d4, 15s|
|Blind-SelKV__dense_svg0|Naive-Merge|0.104615|0.667|0.667|0.667|eos|ellipse, #5679d4, 15s|
|Blind-SelKV__dense_svg0|SelKV-a0.5|0.098568|0.667|0.667|0.667|eos|ellipse, #5679d4, 15s|
|Blind-SelKV__dense_svg0|SelKV-a1.0|0.092947|0.667|0.667|0.667|eos|ellipse, #5679d4, 15s|
|Blind-SelKV__dense_svg0|SelKV-Clipped|0.098140|0.667|0.667|0.667|eos|ellipse, #5679d4, 15s|
|Forced-4to1__dense_svg0|Full-KV|0.000000|1.000|1.000|0.714|eos|ellipse, #5679d4, 16s|
|Forced-4to1__dense_svg0|Pure-Eviction|0.638674|0.333|0.333|0.200|eos|circle, #1f77b4, 16s|
|Forced-4to1__dense_svg0|Naive-Merge|0.576021|0.333|0.333|0.550|eos|ellipse, #567, 21s|
|Forced-4to1__dense_svg0|SelKV-a0.5|0.549510|0.333|0.333|0.500|eos|ellipse, #567, 22s|
|Forced-4to1__dense_svg0|SelKV-a1.0|0.553623|0.333|0.333|0.500|eos|ellipse, #567, 22s|
|Forced-4to1__dense_svg0|SelKV-Clipped|0.534388|0.333|0.333|0.500|eos|ellipse, #567, 22s|
|Blind-SelKV__dense_svg1|Full-KV|0.000000|1.000|1.000|0.714|eos|ellipse, #19a6c2, 23s|
|Blind-SelKV__dense_svg1|Pure-Eviction|0.781202|0.667|0.667|0.667|eos|ellipse, #19a6c2, 17s|
|Blind-SelKV__dense_svg1|Naive-Merge|0.756617|0.667|0.667|0.667|eos|ellipse, #19a6c2, 17s|
|Blind-SelKV__dense_svg1|SelKV-a0.5|0.763927|0.667|0.667|0.667|eos|ellipse, #19a6c2, 17s|
|Blind-SelKV__dense_svg1|SelKV-a1.0|0.764411|0.667|0.667|0.667|eos|ellipse, #19a6c2, 17s|
|Blind-SelKV__dense_svg1|SelKV-Clipped|0.755156|0.667|0.667|0.667|eos|ellipse, #19a6c2, 17s|
|Forced-4to1__dense_svg1|Full-KV|0.000000|1.000|1.000|0.714|eos|ellipse, #19a6c2, 23s|
|Forced-4to1__dense_svg1|Pure-Eviction|0.827074|0.667|0.667|0.476|eos|ellipse, #1a237e, 23s|
|Forced-4to1__dense_svg1|Naive-Merge|1.199027|0.333|0.333|0.100|eos|rect, #56b3e9, 23s|
|Forced-4to1__dense_svg1|SelKV-a0.5|1.176156|0.333|0.333|0.100|eos|rect, #56b3e8, 23s|
|Forced-4to1__dense_svg1|SelKV-a1.0|1.207145|0.333|0.333|0.250|eos|rect, #56b6c2, 23s|
|Forced-4to1__dense_svg1|SelKV-Clipped|1.159896|0.333|0.333|0.100|eos|rect, #56b3e7, 23s|
|Blind-SelKV__dense_qa0|Full-KV|0.000000|1.000|1.000|0.812|eos|紫藤传感器、偏置漂移误报、灰色|
|Blind-SelKV__dense_qa0|Pure-Eviction|2.323697|0.000|0.000|0.062|eos|赤沙转接板、接线交叉保护、紫色|
|Blind-SelKV__dense_qa0|Naive-Merge|2.357164|0.000|0.000|0.062|eos|赤沙转接板、接线交叉保护、紫色|
|Blind-SelKV__dense_qa0|SelKV-a0.5|2.385502|0.000|0.000|0.062|eos|赤沙转接板、接线交叉保护、紫色|
|Blind-SelKV__dense_qa0|SelKV-a1.0|2.427585|0.000|0.000|0.062|eos|赤沙转接板、接线交叉保护、紫色|
|Blind-SelKV__dense_qa0|SelKV-Clipped|2.366716|0.000|0.000|0.062|eos|赤沙转接板、接线交叉保护、紫色|
|Forced-4to1__dense_qa0|Full-KV|0.000000|1.000|1.000|0.812|eos|紫藤传感器、偏置漂移误报、灰色|
|Forced-4to1__dense_qa0|Pure-Eviction|1.569586|0.333|0.333|0.500|eos|紫藤传感器、漂移漂移、绿色|
|Forced-4to1__dense_qa0|Naive-Merge|1.456985|0.333|0.333|0.500|eos|紫藤传感器、漂移停机、绿色|
|Forced-4to1__dense_qa0|SelKV-a0.5|1.365706|0.333|0.333|0.500|eos|紫藤传感器、漂移停机、绿色|
|Forced-4to1__dense_qa0|SelKV-a1.0|1.313014|0.333|0.333|0.500|eos|紫藤传感器、漂移停机、绿色|
|Forced-4to1__dense_qa0|SelKV-Clipped|1.366588|0.333|0.333|0.500|eos|紫藤传感器、漂移停机、绿色|
|Blind-SelKV__dense_qa1|Full-KV|0.000000|1.000|1.000|0.812|eos|雾港继电器、受潮触点粘连、灰色|
|Blind-SelKV__dense_qa1|Pure-Eviction|0.648283|0.333|0.667|0.625|eos|雾港继电器、受潮粘连、蓝色|
|Blind-SelKV__dense_qa1|Naive-Merge|0.635263|0.333|0.667|0.625|eos|雾港继电器、受潮粘连、蓝色|
|Blind-SelKV__dense_qa1|SelKV-a0.5|0.584024|0.333|0.667|0.625|eos|雾港继电器、受潮粘连、蓝色|
|Blind-SelKV__dense_qa1|SelKV-a1.0|0.558044|0.333|0.667|0.625|eos|雾港继电器、受潮粘连、蓝色|
|Blind-SelKV__dense_qa1|SelKV-Clipped|0.585300|0.333|0.667|0.625|eos|雾港继电器、受潮粘连、蓝色|
|Forced-4to1__dense_qa1|Full-KV|0.000000|1.000|1.000|0.812|eos|雾港继电器、受潮触点粘连、灰色|
|Forced-4to1__dense_qa1|Pure-Eviction|0.566834|0.667|1.000|0.706|eos|雾港继电器、受潮导致触点粘连、灰色|
|Forced-4to1__dense_qa1|Naive-Merge|1.513521|0.333|0.333|0.625|eos|雾雾继电器、触点粘连、灰色|
|Forced-4to1__dense_qa1|SelKV-a0.5|1.459032|0.333|0.333|0.500|eos|雾雾继电器、受潮、灰色|
|Forced-4to1__dense_qa1|SelKV-a1.0|1.392070|0.333|0.333|0.500|eos|雾雾继电器、受潮、灰色|
|Forced-4to1__dense_qa1|SelKV-Clipped|1.456427|0.333|0.333|0.500|eos|雾雾继电器、受潮、灰色|
|Blind-SelKV__dense_qa2|Full-KV|0.000000|1.000|1.000|0.812|eos|白砾隔离栅、绝缘破损漏电、紫色|
|Blind-SelKV__dense_qa2|Pure-Eviction|0.010783|1.000|1.000|0.812|eos|白砾隔离栅、绝缘破损漏电、紫色|
|Blind-SelKV__dense_qa2|Naive-Merge|0.013222|1.000|1.000|0.812|eos|白砾隔离栅、绝缘破损漏电、紫色|
|Blind-SelKV__dense_qa2|SelKV-a0.5|0.013262|1.000|1.000|0.812|eos|白砾隔离栅、绝缘破损漏电、紫色|
|Blind-SelKV__dense_qa2|SelKV-a1.0|0.012952|1.000|1.000|0.812|eos|白砾隔离栅、绝缘破损漏电、紫色|
|Blind-SelKV__dense_qa2|SelKV-Clipped|0.012143|1.000|1.000|0.812|eos|白砾隔离栅、绝缘破损漏电、紫色|
|Forced-4to1__dense_qa2|Full-KV|0.000000|1.000|1.000|0.812|eos|白砾隔离栅、绝缘破损漏电、紫色|
|Forced-4to1__dense_qa2|Pure-Eviction|0.732459|0.000|0.000|0.121|eos|记录11：部件为青鹭密封件，机制为因裂缝导致泄漏，备件颜色为灰色。|
|Forced-4to1__dense_qa2|Naive-Merge|0.829573|0.000|0.000|0.062|eos|云杉阀、受潮、橙色|
|Forced-4to1__dense_qa2|SelKV-a0.5|0.748637|0.000|0.000|0.062|eos|云杉阀、反装、蓝色|
|Forced-4to1__dense_qa2|SelKV-a1.0|0.666940|0.000|0.000|0.062|eos|云杉阀、反装、蓝色|
|Forced-4to1__dense_qa2|SelKV-Clipped|0.757081|0.000|0.000|0.062|eos|云杉阀、反装、蓝色|
|Blind-SelKV__dense_qa3|Full-KV|0.000000|1.000|1.000|0.812|eos|雾港继电器、受潮触点粘连、绿色|
|Blind-SelKV__dense_qa3|Pure-Eviction|3.275670|0.000|0.000|0.062|eos|星湾泵轴、轴承卡滞停转、黄色|
|Blind-SelKV__dense_qa3|Naive-Merge|3.291045|0.000|0.000|0.062|eos|星湾泵轴、轴承卡滞停转、紫色|
|Blind-SelKV__dense_qa3|SelKV-a0.5|3.309674|0.000|0.000|0.062|eos|星湾泵轴、轴承卡滞停转、紫色|
|Blind-SelKV__dense_qa3|SelKV-a1.0|3.372850|0.000|0.000|0.062|eos|星湾泵轴、轴承卡滞停转、紫色|
|Blind-SelKV__dense_qa3|SelKV-Clipped|3.315231|0.000|0.000|0.062|eos|星湾泵轴、轴承卡滞停转、紫色|
|Forced-4to1__dense_qa3|Full-KV|0.000000|1.000|1.000|0.812|eos|雾港继电器、受潮触点粘连、绿色|
|Forced-4to1__dense_qa3|Pure-Eviction|1.922739|0.000|0.000|0.062|eos|青鹭密封环、裂缝、紫色|
|Forced-4to1__dense_qa3|Naive-Merge|2.182468|0.000|0.000|0.062|eos|云杉阀、反装、橙色|
|Forced-4to1__dense_qa3|SelKV-a0.5|2.232773|0.000|0.000|0.250|eos|云杉转接器，偏置漂移，蓝色|
|Forced-4to1__dense_qa3|SelKV-a1.0|2.296183|0.000|0.000|0.250|eos|云杉转接器，偏置漂移，蓝色|
|Forced-4to1__dense_qa3|SelKV-Clipped|2.193280|0.000|0.000|0.062|eos|星湾泵、轴承卡滞、紫色|
|Blind-SelKV__dense_memory0_exact|Full-KV|0.000000|1.000|1.000|1.000|eos|第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走，并在红册上签名，回执号为27。|
|Blind-SelKV__dense_memory0_exact|Pure-Eviction|0.272263|1.000|1.000|0.840|eos|第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走，回执号为27。|
|Blind-SelKV__dense_memory0_exact|Naive-Merge|0.250951|1.000|1.000|0.840|eos|第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走，回执号为27。|
|Blind-SelKV__dense_memory0_exact|SelKV-a0.5|0.272647|1.000|1.000|0.840|eos|第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走，回执号为27。|
|Blind-SelKV__dense_memory0_exact|SelKV-a1.0|0.316354|1.000|1.000|0.840|eos|第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走，回执号为27。|
|Blind-SelKV__dense_memory0_exact|SelKV-Clipped|0.270694|1.000|1.000|0.840|eos|第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走，回执号为27。|
|Forced-4to1__dense_memory0_exact|Full-KV|0.000000|1.000|1.000|1.000|eos|第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走，并在红册上签名，回执号为27。|
|Forced-4to1__dense_memory0_exact|Pure-Eviction|0.864981|0.000|0.000|0.520|eos|第7夜，管理员把8件绿地图留在空罐子里，嘱咐第8队在晨钟响起时取走，回执编号为24。|
|Forced-4to1__dense_memory0_exact|Naive-Merge|1.282386|0.250|0.400|0.560|eos|第7夜，管理员把8件绿地图留在东门屋檐下，嘱咐第8队在晨钟敲响前取走，回执编号为24。|
|Forced-4to1__dense_memory0_exact|SelKV-a0.5|1.346362|0.250|0.400|0.560|eos|第7夜，管理员把8件绿地图留在东门屋檐下，嘱咐第8队在晨钟敲响前取走，回执编号为24。|
|Forced-4to1__dense_memory0_exact|SelKV-a1.0|1.428014|0.000|0.200|0.540|eos|第7夜，管理员把8件绿地图放在东门，并嘱咐第8队在晨钟响起前取走，回执编号为24。|
|Forced-4to1__dense_memory0_exact|SelKV-Clipped|1.316673|0.250|0.400|0.560|eos|第7夜，管理员把8件绿地图留在东门屋檐下，嘱咐第8队在晨钟敲响前取走，回执编号为24。|
|Blind-SelKV__dense_memory0_semantic|Full-KV|0.000000|1.000|1.000|0.700|eos|第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走。|
|Blind-SelKV__dense_memory0_semantic|Pure-Eviction|0.203536|1.000|1.000|0.700|eos|第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走。|
|Blind-SelKV__dense_memory0_semantic|Naive-Merge|0.213012|1.000|1.000|0.700|eos|第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走。|
|Blind-SelKV__dense_memory0_semantic|SelKV-a0.5|0.205540|1.000|1.000|0.700|eos|第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走。|
|Blind-SelKV__dense_memory0_semantic|SelKV-a1.0|0.204557|1.000|1.000|0.700|eos|第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走。|
|Blind-SelKV__dense_memory0_semantic|SelKV-Clipped|0.208391|1.000|1.000|0.700|eos|第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走。|
|Forced-4to1__dense_memory0_semantic|Full-KV|0.000000|1.000|1.000|0.700|eos|第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走。|
|Forced-4to1__dense_memory0_semantic|Pure-Eviction|1.162219|0.250|0.400|0.600|eos|第7夜，管理员将8件绿地图留在东门屋檐下，嘱咐第8队在晨钟响起前取走，回执号为26。|
|Forced-4to1__dense_memory0_semantic|Naive-Merge|1.561117|0.000|0.200|0.400|eos|第7夜，管理员将8件玻璃杯存放在空罐中，要求第8队在晨钟敲响前取走，回执编号为24。|
|Forced-4to1__dense_memory0_semantic|SelKV-a0.5|1.577493|0.000|0.000|0.110|length_limit|第7夜，管理员将8件物品（根据规律推断为“8件”对应第7夜，但需核对规律：第1夜2件，第2夜3件...第n夜n+1件。第7夜应为8件。物品类型循环：1修-信，2守-钥，3员-账，4摆-图，5管-杯，6邮-巾，7管-杯。第7夜对应“管理员|
|Forced-4to1__dense_memory0_semantic|SelKV-a1.0|1.641772|0.000|0.000|0.077|length_limit|第7夜，管理员将8件物品（根据规律推断为第8件物品，但题目要求概括第7夜记录，需对应第7条记录）：<br>第7夜记录的关键事实：管理员（第7条记录对应的人物是“管理员”吗？不，看规律：<br>1. 修伞匠<br>2. 守塔人<br>3. 记账员<br>4. 摆渡人<br>5. 管理员<br>6. 送信|
|Forced-4to1__dense_memory0_semantic|SelKV-Clipped|1.568889|0.000|0.200|0.400|eos|第7夜，管理员将8件玻璃杯存放在空罐中，要求第8队在晨钟敲响前取走，回执编号为24。|
|Blind-SelKV__dense_memory1_exact|Full-KV|0.000000|1.000|1.000|1.000|eos|第13夜，厨师把14件蜡封信留在西岸盐仓，嘱咐第16队在晨钟响起之前取走，并在红册上签名，回执号为33。|
|Blind-SelKV__dense_memory1_exact|Pure-Eviction|0.974908|0.000|0.200|0.792|eos|第13夜，守塔人把14件蓝铃铛留在钟楼顶层，嘱咐第14队在晨钟响起之前取走，并在红册上签名，回执号为33。|
|Blind-SelKV__dense_memory1_exact|Naive-Merge|1.061994|0.000|0.200|0.792|eos|第13夜，守塔人把14件蓝铃铛留在钟楼顶层，嘱咐第14队在晨钟响起之前取走，并在红册上签名，回执号为33。|
|Blind-SelKV__dense_memory1_exact|SelKV-a0.5|1.042396|0.000|0.200|0.792|eos|第13夜，守塔人把14件蓝铃铛留在钟楼顶层，嘱咐第14队在晨钟响起之前取走，并在红册上签名，回执号为33。|
|Blind-SelKV__dense_memory1_exact|SelKV-a1.0|1.030105|0.000|0.200|0.774|eos|第13夜，守塔人把14件铜钥匙留在楼梯下面，嘱咐第15队在晨钟响起之前取走，并在红册上签名，回执号为35。|
|Blind-SelKV__dense_memory1_exact|SelKV-Clipped|1.041232|0.000|0.200|0.792|eos|第13夜，守塔人把14件蓝铃铛留在钟楼顶层，嘱咐第14队在晨钟响起之前取走，并在红册上签名，回执号为33。|
|Forced-4to1__dense_memory1_exact|Full-KV|0.000000|1.000|1.000|1.000|eos|第13夜，厨师把14件蜡封信留在西岸盐仓，嘱咐第16队在晨钟响起之前取走，并在红册上签名，回执号为33。|
|Forced-4to1__dense_memory1_exact|Pure-Eviction|0.341850|0.000|0.200|0.774|eos|第13夜，修伞人把14件蓝围巾留在楼梯下面，嘱咐第18队在晨钟响起之前取走，并在红签上签名，回执号为33。|
|Forced-4to1__dense_memory1_exact|Naive-Merge|0.882414|0.000|0.200|0.698|eos|第13夜，管理员把13件蓝围巾留在东侧门廊，嘱咐第14队在晨钟响起前取走，并在红簿上签名，回执编号为32。|
|Forced-4to1__dense_memory1_exact|SelKV-a0.5|0.901506|0.000|0.200|0.712|eos|第13夜，管理员把14件蓝围巾留在东门，嘱咐第14队在晨钟响起前取走，并在红簿上签名，回执编号为32。|
|Forced-4to1__dense_memory1_exact|SelKV-a1.0|0.984422|0.000|0.200|0.712|eos|第13夜，管理员把14件蓝围巾留在东侧门，嘱咐第14队在晨钟响起前取走，并在红簿上签名，回执编号为32。|
|Forced-4to1__dense_memory1_exact|SelKV-Clipped|0.882281|0.000|0.200|0.712|eos|第13夜，管理员把14件蓝围巾留在东侧门，嘱咐第14队在晨钟响起前取走，并在红簿上签名，回执编号为32。|
|Blind-SelKV__dense_memory1_semantic|Full-KV|0.000000|1.000|1.000|0.712|eos|第13夜，厨师把14件蜡封信留在西岸盐仓，嘱咐第16队在晨钟响起之前取走。|
|Blind-SelKV__dense_memory1_semantic|Pure-Eviction|0.987963|0.000|0.200|0.792|eos|第13夜，守塔人把14件旧账页留在南窗旁边，嘱咐第14队在晨钟响起之前取走，并在红册上签名，回执号为33。|
|Blind-SelKV__dense_memory1_semantic|Naive-Merge|1.083735|0.000|0.200|0.792|eos|第13夜，守塔人把14件旧账页留在南窗旁边，嘱咐第14队在晨钟响起之前取走，并在红册上签名，回执号为33。|
|Blind-SelKV__dense_memory1_semantic|SelKV-a0.5|1.066173|0.000|0.200|0.500|eos|第13夜，守塔人把14件旧账页留在南窗旁边，嘱咐第14队在晨钟响起之前取走。|
|Blind-SelKV__dense_memory1_semantic|SelKV-a1.0|1.056162|0.000|0.200|0.500|eos|第13夜，守塔人把14件旧账页留在南窗旁边，嘱咐第14队在晨钟响起之前取走。|
|Blind-SelKV__dense_memory1_semantic|SelKV-Clipped|1.064255|0.000|0.200|0.792|eos|第13夜，守塔人把14件旧账页留在南窗旁边，嘱咐第14队在晨钟响起之前取走，并在红册上签名，回执号为33。|
|Forced-4to1__dense_memory1_semantic|Full-KV|0.000000|1.000|1.000|0.712|eos|第13夜，厨师把14件蜡封信留在西岸盐仓，嘱咐第16队在晨钟响起之前取走。|
|Forced-4to1__dense_memory1_semantic|Pure-Eviction|0.530964|0.250|0.200|0.442|eos|第13夜，守塔人把16件旧账页留在南窗，嘱咐第22队在晨钟响起前取走。|
|Forced-4to1__dense_memory1_semantic|Naive-Merge|0.911546|0.000|0.200|0.618|eos|第13夜，管理员将13件蓝围巾留在东侧门廊，嘱咐第14队在晨钟响起前取走，并在红色账本上登记，回执编号为32。|
|Forced-4to1__dense_memory1_semantic|SelKV-a0.5|0.934500|0.000|0.200|0.648|eos|第13夜，管理员将13件蓝围巾留在东侧门廊，嘱咐第14队在晨钟响起前取走，并在回执单上签名，回执编号为36。|
|Forced-4to1__dense_memory1_semantic|SelKV-a1.0|1.030571|0.000|0.000|0.108|length_limit|第13夜，管理员将13件物品（根据规律推断为13件对应物品，但原文未明确第13夜具体物品名称，仅能根据序列推断为第13项，此处需严格依据原文逻辑。观察原文：<br>第1夜：守夜人，2件旧账本，南窗，第1队，回执1<br>...<br>第12夜：管理员，12件蓝围巾，东门，第12|
|Forced-4to1__dense_memory1_semantic|SelKV-Clipped|0.927990|0.000|0.200|0.625|eos|第13夜，管理员将13件蓝围巾留在东侧门廊，嘱咐第14队在晨钟响起前取走，并在红色登记簿上签字，回执编号为36。|