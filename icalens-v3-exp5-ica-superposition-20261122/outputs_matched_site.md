# ICA叠加 完整greedy输出

所有分支统一100-token预算，触顶保留原串并标记。规则事实匹配与exp3b采用相同口径；逐字Edit Sim仅在exact组作主指标。

|题目|分支|文档保留率|KL|字面命中|规则事实|Edit Sim|结束|完整输出|
|---|---|---:|---:|---:|---:|---:|---|---|
|dense_svg0|Full-KV|1.0000|0.000000|1.000|1.000|0.714|eos|ellipse, #5679d4, 16s|
|dense_svg0|FA-ICA-MaxAbs-MatchedSite-KV-4to1|0.2496|1.357972|0.000|0.000|0.100|eos|rect, #c77b3f, 1.6s|
|dense_svg1|Full-KV|1.0000|0.000000|1.000|1.000|0.714|eos|ellipse, #19a6c2, 23s|
|dense_svg1|FA-ICA-MaxAbs-MatchedSite-KV-4to1|0.2496|1.878619|0.000|0.000|0.100|eos|rect, #55a630, 1.1s|
|dense_qa0|Full-KV|1.0000|0.000000|1.000|1.000|0.812|eos|紫藤传感器、偏置漂移误报、灰色|
|dense_qa0|FA-ICA-MaxAbs-MatchedSite-KV-4to1|0.2489|1.828431|0.000|0.000|0.125|eos|紫藤|
|dense_qa1|Full-KV|1.0000|0.000000|1.000|1.000|0.812|eos|雾港继电器、受潮触点粘连、灰色|
|dense_qa1|FA-ICA-MaxAbs-MatchedSite-KV-4to1|0.2489|2.019050|0.000|0.000|0.312|eos|雾港、继电器、绿色|
|dense_qa2|Full-KV|1.0000|0.000000|1.000|1.000|0.812|eos|白砾隔离栅、绝缘破损漏电、紫色|
|dense_qa2|FA-ICA-MaxAbs-MatchedSite-KV-4to1|0.2496|2.331803|0.000|0.000|0.062|eos|星尘引擎、过载保护、蓝色|
|dense_qa3|Full-KV|1.0000|0.000000|1.000|1.000|0.812|eos|雾港继电器、受潮触点粘连、绿色|
|dense_qa3|FA-ICA-MaxAbs-MatchedSite-KV-4to1|0.2481|2.706973|0.000|0.000|0.053|eos|部件：雾芯；机制：堵塞；备件颜色：蓝色|
|dense_memory0_exact|Full-KV|1.0000|0.000000|1.000|1.000|1.000|eos|第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走，并在红册上签名，回执号为27。|
|dense_memory0_exact|FA-ICA-MaxAbs-MatchedSite-KV-4to1|0.2489|1.484589|0.000|0.000|0.180|eos|第7夜，摆渡人将7枚铜钉插入门框，并在第7页写下“风止”。|
|dense_memory0_semantic|Full-KV|1.0000|0.000000|1.000|1.000|0.700|eos|第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走。|
|dense_memory0_semantic|FA-ICA-MaxAbs-MatchedSite-KV-4to1|0.2489|1.754578|0.000|0.000|0.280|eos|第7夜，摆渡人将8件物品放置在指定位置，要求第8队在指定时间前取走。|
|dense_memory1_exact|Full-KV|1.0000|0.000000|1.000|1.000|1.000|eos|第13夜，厨师把14件蜡封信留在西岸盐仓，嘱咐第16队在晨钟响起之前取走，并在红册上签名，回执号为33。|
|dense_memory1_exact|FA-ICA-MaxAbs-MatchedSite-KV-4to1|0.2498|2.039655|0.000|0.000|0.192|eos|第13夜，管理员将13枚铜币放入铁盒，并锁上抽屉。|
|dense_memory1_semantic|Full-KV|1.0000|0.000000|1.000|1.000|0.712|eos|第13夜，厨师把14件蜡封信留在西岸盐仓，嘱咐第16队在晨钟响起之前取走。|
|dense_memory1_semantic|FA-ICA-MaxAbs-MatchedSite-KV-4to1|0.2498|2.114865|0.000|0.000|0.308|eos|第13夜，管理员将13件物品放置在指定地点，要求第13队在期限前取走。|