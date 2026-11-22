# 同考卷比较

相同8份文档、10问题、目标序列、Full基线。全FA KV比为追加问题前的真实槽位数；不包括ICA矩阵/逆矩阵等额外内存。A路径还改变后段GDN所读序列，不能将路径差异仅归为K/V配对。

|系列|分支|FA KV比|KL|字面命中|规则事实|全对率|逐字Edit Sim|逐字全匹配|ICA末词L2偏差|
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
|Full reference|Full-KV|100.00%|0.000000|100.00%|100.00%|100.00%|1.0000|100.00%|0.00%|
|SelKV Forced4|Pure-Eviction|25.48%|0.915738|25.00%|31.33%|10.00%|0.6468|0.00%|43.32%|
|SelKV Forced4|Naive-Merge|25.48%|1.239506|15.83%|23.33%|0.00%|0.6291|0.00%|43.04%|
|SelKV Forced4|SelKV-a0.5|25.48%|1.229167|15.83%|21.33%|0.00%|0.6358|0.00%|42.25%|
|SelKV Forced4|SelKV-a1.0|25.48%|1.251375|13.33%|17.33%|0.00%|0.6258|0.00%|42.36%|
|SelKV Forced4|SelKV-Clipped|25.48%|1.216349|15.83%|23.33%|0.00%|0.6358|0.00%|42.11%|
|ASTC L10 controls|L10-Forced-4to1-Merge|34.79%|2.596295|2.50%|2.00%|0.00%|0.2258|0.00%|59.07%|
|ASTC L10 controls|L10-Eviction-25%|34.79%|3.278091|3.33%|3.33%|0.00%|0.2258|0.00%|62.77%|
|ICA primary / radius control|L10-ICA-MaxAbs-4to1|34.79%|2.501213|8.33%|7.33%|0.00%|0.1481|0.00%|59.37%|
|ICA primary / radius control|L10-ICA-TopK256-4to1|34.79%|2.743771|10.00%|8.00%|0.00%|0.3327|0.00%|59.52%|
|ICA primary / radius control|FA-NaiveMean-KV-4to1|25.48%|1.611914|3.33%|3.33%|0.00%|0.1565|0.00%|50.60%|
|ICA primary / radius control|FA-ICA-MaxAbs-KV-4to1|25.48%|1.875227|2.50%|2.00%|0.00%|0.2462|0.00%|52.14%|
|ICA primary / radius control|FA-ICA-TopK256-KV-4to1|25.48%|2.167013|2.50%|2.00%|0.00%|0.1565|0.00%|51.81%|
|ICA primary / radius control|FA-ICA-Power-KV-4to1|25.48%|1.582010|2.50%|2.00%|0.00%|0.2931|0.00%|49.18%|
|ICA primary / radius control|L10-Mean-RadiusMatched-4to1|34.79%|2.585903|2.50%|2.00%|0.00%|0.2146|0.00%|59.07%|
|ICA primary / radius control|FA-Mean-RadiusMatched-KV-4to1|25.48%|1.605378|3.33%|3.33%|0.00%|0.1565|0.00%|50.57%|
|ICA matched-site control|FA-ICA-MaxAbs-MatchedSite-KV-4to1|25.48%|1.951654|0.00%|0.00%|0.00%|0.1862|0.00%|55.83%|