# exp7 SVD × 低比特量化（2026-11-23）

同exp6的8份密集文档、10问题。六个新压缩分支共60组，Full基线完整分布/隐藏状态引用exp6，并为每题重测未压缩首词分布确认差为0。先文档、再压缩、最后问题；所有文档位置与GDN原状态保持。

## 六分支的实际编码（不冒称vLLM/llama.cpp端到端实现）

- Quant-Only-INT8：raw KV每行group128，signed [-127,127]，FP16 scale，实际50.78125%。
- Quant-Only-INT4：raw KV group32，q4_0风格signed [-8,7]，按最大绝对值的带符号端点设置scale，uint8真正打包两个4bit，FP16 scale，实际28.125%。不声称GGUF二进制布局兼容。
- Quant-Only-INT2：raw KV group128，完整四级对称midrise [-3,-1,1,3]×scale，uint8打包4个2bit，FP16 scale，实际13.28125%。不使用浪费一态的3级“2bit”，也不漏算scale后硬称12.5%。
- SVD-INT8-Strict12.5%：标准A=U Sigma、B=Vh，不做列均衡，A和B各per-row signed INT8与FP16 scale，按实际数据/scale字节解最大秩。当前S1153/1154/1157用r134，S1177用135，S1402用146。
- SVD-FP8-Strict12.5%：同秩与同scale开销，每行maxabs/448缩放并存torch.float8_e4m3fn真实1字节payload，量化使用实际FP16 scale，避免scale取整后溢出。解码转FP32、重构BF16 KV，不宣称原生FP8 Tensor Core前向性能。
- SVD-INT4-Strict12.5%：标准A/B各per-row q4风格与FP16 scale，包括奇数宽度末nibble padding。当前r268/270/292；不是强行取r512漏算B。相比INT8增加秩但每因子精度降低，是否更好交给数据。

## 严格预算和复用

每个K或V原字节2*S*1024。INT8/FP8总量r(S+1024)+2(S+r)；INT4总量S*ceil(r/2)+512r+2(S+r)。逐整数取最大满足<=原量12.5%的r，K与V都检查。

exp6缓存只存前256个右奇异向量，不能假装有高于256的基底。8bit完全复用；INT4需要时保留原256方向，在正交残差上作FP64 Gram eig+QR补齐额外方向，不重跑gesvd；断言捕获能量与exp6完整奇异谱对应秩相差<1e-8。扩展另存exp7重数据，原文件不改。

编码前不额外改标准因子的尺度分配，避免悄悄将简单逐行量化换成其他策略。FP16 scale逐字节计入，全部packed payload与scale为独立紧凑storage，检查底层字节。没有藏零点数组。

沿用exp6实际常驻压缩侧缓存与逐层临时重构后端，原FA缓存只留精确prefix/tail，切片clone，不保留Full storage view。每分支重新Full文档Prefill；测量后清理。标准attention的256维缩放与原RoPE不变。临时反量化/FP32重构/GQA工作区、权重、GDN和验证快照不包含在文档12.5%承诺中，另记实测CUDA峰值。

## 检查与交付

test_quant.py：真实INT4/INT2打包、奇数宽度、零group、三种严格编码按实际字节扣rank均通过。所有主实验启用0.25秒MemAvailable<20GiB/已用>100GiB看护。

用户追加授权：完成后逐文件du -sh审查exp3–7；所有>500000字节JSON与权重/激活移到各自experiments重数据目录，索引/读取路径同步更新。轻量归档及doc/short/20261122定向commit/push。grocery-haven实际为独立git子模块，需先推子模块，再推父仓库gitlink与short，不触碰无关变更，不强推，不加Co-Authored-By。

2026-11-23 01:34:00 dense_svg0 Quant-Only-INT8 factor=0.5078 globalB=0 KL=0.000320 hit=1.00 edit=0.71 output=ellipse, #5679d4, 16s

2026-11-23 01:34:09 dense_svg0 Quant-Only-INT4 factor=0.2812 globalB=0 KL=0.000441 hit=1.00 edit=0.71 output=ellipse, #5679d4, 16s

2026-11-23 01:34:17 dense_svg0 Quant-Only-INT2 factor=0.1328 globalB=0 KL=5.430795 hit=0.00 edit=0.00 output=1. 类型：圆形(第200

2026-11-23 01:34:27 dense_svg0 SVD-INT8-Strict12.5% factor=0.1244 globalB=0 KL=0.000908 hit=1.00 edit=0.71 output=ellipse, #5679d4, 16s

2026-11-23 01:34:36 dense_svg0 SVD-FP8-Strict12.5% factor=0.1244 globalB=0 KL=0.001475 hit=1.00 edit=0.71 output=ellipse, #5679d4, 16s

2026-11-23 01:34:48 dense_svg0 SVD-INT4-Strict12.5% factor=0.1245 globalB=0 KL=0.008683 hit=1.00 edit=0.71 output=ellipse, #5679d4, 16s

2026-11-23 01:34:58 dense_svg1 Quant-Only-INT8 factor=0.5078 globalB=0 KL=0.000992 hit=1.00 edit=0.71 output=ellipse, #19a6c2, 23s

2026-11-23 01:35:07 dense_svg1 Quant-Only-INT4 factor=0.2812 globalB=0 KL=0.000457 hit=1.00 edit=0.71 output=ellipse, #19a6c2, 23s

2026-11-23 01:35:16 dense_svg1 Quant-Only-INT2 factor=0.1328 globalB=0 KL=5.178402 hit=0.00 edit=0.14 output=处理_ry.properties 的1921_c_hText: "检查"

2026-11-23 01:35:26 dense_svg1 SVD-INT8-Strict12.5% factor=0.1244 globalB=0 KL=0.002823 hit=1.00 edit=0.71 output=ellipse, #19a6c2, 23s

2026-11-23 01:35:35 dense_svg1 SVD-FP8-Strict12.5% factor=0.1244 globalB=0 KL=0.003151 hit=1.00 edit=0.71 output=ellipse, #19a6c2, 23s

2026-11-23 01:35:46 dense_svg1 SVD-INT4-Strict12.5% factor=0.1245 globalB=0 KL=0.002584 hit=1.00 edit=0.71 output=ellipse, #19a6c2, 23s

2026-11-23 01:35:53 dense_qa0 Quant-Only-INT8 factor=0.5078 globalB=0 KL=0.000067 hit=1.00 edit=0.81 output=紫藤传感器、偏置漂移误报、灰色

2026-11-23 01:36:01 dense_qa0 Quant-Only-INT4 factor=0.2812 globalB=0 KL=0.000606 hit=1.00 edit=0.81 output=紫藤传感器、偏置漂移误报、灰色

2026-11-23 01:36:05 dense_qa0 Quant-Only-INT2 factor=0.1328 globalB=0 KL=7.964331 hit=0.00 edit=0.00 output=

2026-11-23 01:36:13 dense_qa0 SVD-INT8-Strict12.5% factor=0.1246 globalB=0 KL=0.001761 hit=1.00 edit=0.81 output=紫藤传感器、偏置漂移误报、灰色

2026-11-23 01:36:20 dense_qa0 SVD-FP8-Strict12.5% factor=0.1246 globalB=0 KL=0.001861 hit=1.00 edit=0.81 output=紫藤传感器、偏置漂移误报、灰色

2026-11-23 01:36:30 dense_qa0 SVD-INT4-Strict12.5% factor=0.1247 globalB=0 KL=0.008573 hit=1.00 edit=0.81 output=紫藤传感器、偏置漂移误报、灰色

2026-11-23 01:36:36 dense_qa1 Quant-Only-INT8 factor=0.5078 globalB=0 KL=0.000033 hit=1.00 edit=0.81 output=雾港继电器、受潮触点粘连、灰色

2026-11-23 01:36:43 dense_qa1 Quant-Only-INT4 factor=0.2812 globalB=0 KL=0.000255 hit=1.00 edit=0.81 output=雾港继电器、受潮触点粘连、灰色

2026-11-23 01:36:54 dense_qa1 Quant-Only-INT2 factor=0.1328 globalB=0 KL=8.221373 hit=0.00 edit=0.03 output= 记录 问题名称与备件，各记录对应如下：
1 青子金雾 设备故障：复发（复测2

2026-11-23 01:37:03 dense_qa1 SVD-INT8-Strict12.5% factor=0.1246 globalB=0 KL=0.001239 hit=1.00 edit=0.81 output=雾港继电器、受潮触点粘连、灰色

2026-11-23 01:37:09 dense_qa1 SVD-FP8-Strict12.5% factor=0.1246 globalB=0 KL=0.000940 hit=1.00 edit=0.81 output=雾港继电器、受潮触点粘连、灰色

2026-11-23 01:37:17 dense_qa1 SVD-INT4-Strict12.5% factor=0.1247 globalB=0 KL=0.001634 hit=1.00 edit=0.81 output=雾港继电器、受潮触点粘连、灰色

2026-11-23 01:37:24 dense_qa2 Quant-Only-INT8 factor=0.5078 globalB=0 KL=0.000164 hit=1.00 edit=0.81 output=白砾隔离栅、绝缘破损漏电、紫色

2026-11-23 01:37:31 dense_qa2 Quant-Only-INT4 factor=0.2812 globalB=0 KL=0.000685 hit=1.00 edit=0.81 output=白砾隔离栅、绝缘破损漏电、紫色

2026-11-23 01:37:42 dense_qa2 Quant-Only-INT2 factor=0.1328 globalB=0 KL=8.400610 hit=0.00 edit=0.11 output=复生第11复复，复，复。
记录20，第第复第第第第，复。

2026-11-23 01:37:49 dense_qa2 SVD-INT8-Strict12.5% factor=0.1246 globalB=0 KL=0.001540 hit=1.00 edit=0.81 output=白砾隔离栅、绝缘破损漏电、紫色

2026-11-23 01:37:56 dense_qa2 SVD-FP8-Strict12.5% factor=0.1246 globalB=0 KL=0.001740 hit=1.00 edit=0.81 output=白砾隔离栅、绝缘破损漏电、紫色

2026-11-23 01:38:05 dense_qa2 SVD-INT4-Strict12.5% factor=0.1247 globalB=0 KL=0.005738 hit=1.00 edit=0.81 output=白砾隔离栅、绝缘破损漏电、紫色

2026-11-23 01:38:12 dense_qa3 Quant-Only-INT8 factor=0.5078 globalB=0 KL=0.000186 hit=1.00 edit=0.81 output=雾港继电器、受潮触点粘连、绿色

2026-11-23 01:38:18 dense_qa3 Quant-Only-INT4 factor=0.2812 globalB=0 KL=0.000437 hit=1.00 edit=0.81 output=雾港继电器、受潮触点粘连、绿色

2026-11-23 01:38:24 dense_qa3 Quant-Only-INT2 factor=0.1328 globalB=0 KL=9.978803 hit=0.00 edit=0.06 output=记录为2分，无

2026-11-23 01:38:30 dense_qa3 SVD-INT8-Strict12.5% factor=0.1244 globalB=0 KL=0.003951 hit=1.00 edit=0.81 output=雾港继电器、受潮触点粘连、绿色

2026-11-23 01:38:37 dense_qa3 SVD-FP8-Strict12.5% factor=0.1244 globalB=0 KL=0.003896 hit=1.00 edit=0.81 output=雾港继电器、受潮触点粘连、绿色

2026-11-23 01:38:46 dense_qa3 SVD-INT4-Strict12.5% factor=0.1245 globalB=0 KL=0.008235 hit=1.00 edit=0.81 output=雾港继电器、受潮触点粘连、绿色

2026-11-23 01:39:07 dense_memory0_exact Quant-Only-INT8 factor=0.5078 globalB=0 KL=0.000000 hit=1.00 edit=1.00 output=第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走，并在红册上签名，回执号为27。

2026-11-23 01:39:25 工程纠正：FP8序列化验证后误重复启动第二模型加载进程3309560；发现后立即SIGTERM，只保留原3306906。终止前MemAvailable约36GiB，未触及20GiB看护线，无OOM。第二实例尚在加载、未进入任何考题；原任务已运行到qa3，原数据与DevHistory完整。两个启动共享run.log导致空洞，结束后整理日志，保留诊断。

2026-11-23 01:39:28 dense_memory0_exact Quant-Only-INT4 factor=0.2812 globalB=0 KL=0.000000 hit=1.00 edit=1.00 output=第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走，并在红册上签名，回执号为27。

2026-11-23 01:39:46 dense_memory0_exact Quant-Only-INT2 factor=0.1328 globalB=0 KL=7.713947 hit=0.00 edit=0.12 output=第1夜：第17协集，第17第，第第第第第一：蜡封

2026-11-23 01:40:07 dense_memory0_exact SVD-INT8-Strict12.5% factor=0.1244 globalB=0 KL=0.000004 hit=1.00 edit=1.00 output=第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走，并在红册上签名，回执号为27。

2026-11-23 01:40:27 dense_memory0_exact SVD-FP8-Strict12.5% factor=0.1244 globalB=0 KL=0.000003 hit=1.00 edit=1.00 output=第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走，并在红册上签名，回执号为27。

2026-11-23 01:40:50 dense_memory0_exact SVD-INT4-Strict12.5% factor=0.1245 globalB=0 KL=0.000009 hit=1.00 edit=1.00 output=第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走，并在红册上签名，回执号为27。

2026-11-23 01:41:08 dense_memory0_semantic Quant-Only-INT8 factor=0.5078 globalB=0 KL=0.000038 hit=1.00 edit=0.70 output=第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走。

2026-11-23 01:41:26 dense_memory0_semantic Quant-Only-INT4 factor=0.2812 globalB=0 KL=0.000385 hit=1.00 edit=0.70 output=第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走。

2026-11-23 01:41:47 dense_memory0_semantic Quant-Only-INT2 factor=0.1328 globalB=0 KL=8.015310 hit=0.00 edit=0.12 output=第1夜：第1罗，第1科，第1夜。
第11728，第1夜，修紫文，第第第第第第第第

2026-11-23 01:42:05 dense_memory0_semantic SVD-INT8-Strict12.5% factor=0.1244 globalB=0 KL=0.001459 hit=1.00 edit=0.70 output=第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走。

2026-11-23 01:42:23 dense_memory0_semantic SVD-FP8-Strict12.5% factor=0.1244 globalB=0 KL=0.001600 hit=1.00 edit=0.70 output=第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走。

2026-11-23 01:42:41 dense_memory0_semantic SVD-INT4-Strict12.5% factor=0.1245 globalB=0 KL=0.005031 hit=1.00 edit=0.70 output=第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走。

2026-11-23 01:43:04 dense_memory1_exact Quant-Only-INT8 factor=0.5078 globalB=0 KL=0.000000 hit=1.00 edit=1.00 output=第13夜，厨师把14件蜡封信留在西岸盐仓，嘱咐第16队在晨钟响起之前取走，并在红册上签名，回执号为33。

2026-11-23 01:43:26 dense_memory1_exact Quant-Only-INT4 factor=0.2812 globalB=0 KL=0.000002 hit=1.00 edit=1.00 output=第13夜，厨师把14件蜡封信留在西岸盐仓，嘱咐第16队在晨钟响起之前取走，并在红册上签名，回执号为33。

2026-11-23 01:43:37 dense_memory1_exact Quant-Only-INT2 factor=0.1328 globalB=0 KL=7.076597 hit=0.00 edit=0.00 output=

2026-11-23 01:44:00 dense_memory1_exact SVD-INT8-Strict12.5% factor=0.1244 globalB=0 KL=0.000004 hit=1.00 edit=1.00 output=第13夜，厨师把14件蜡封信留在西岸盐仓，嘱咐第16队在晨钟响起之前取走，并在红册上签名，回执号为33。

2026-11-23 01:44:22 dense_memory1_exact SVD-FP8-Strict12.5% factor=0.1244 globalB=0 KL=0.000005 hit=1.00 edit=1.00 output=第13夜，厨师把14件蜡封信留在西岸盐仓，嘱咐第16队在晨钟响起之前取走，并在红册上签名，回执号为33。

2026-11-23 01:44:46 dense_memory1_exact SVD-INT4-Strict12.5% factor=0.1245 globalB=0 KL=0.000047 hit=1.00 edit=1.00 output=第13夜，厨师把14件蜡封信留在西岸盐仓，嘱咐第16队在晨钟响起之前取走，并在红册上签名，回执号为33。

2026-11-23 01:45:06 dense_memory1_semantic Quant-Only-INT8 factor=0.5078 globalB=0 KL=0.000055 hit=1.00 edit=0.71 output=第13夜，厨师把14件蜡封信留在西岸盐仓，嘱咐第16队在晨钟响起之前取走。

2026-11-23 01:45:25 dense_memory1_semantic Quant-Only-INT4 factor=0.2812 globalB=0 KL=0.000156 hit=1.00 edit=0.71 output=第13夜，厨师把14件蜡封信留在西岸盐仓，嘱咐第16队在晨钟响起之前取走。

2026-11-23 01:45:47 dense_memory1_semantic Quant-Only-INT2 factor=0.1328 globalB=0 KL=6.820460 hit=0.00 edit=0.12 output=第11次，蓝赩，蓝22. 红夜进度，蓝钟战雨10，第3第1019第27夜第20第

2026-11-23 01:46:06 dense_memory1_semantic SVD-INT8-Strict12.5% factor=0.1244 globalB=0 KL=0.000857 hit=1.00 edit=0.71 output=第13夜，厨师把14件蜡封信留在西岸盐仓，嘱咐第16队在晨钟响起之前取走。

2026-11-23 01:46:25 dense_memory1_semantic SVD-FP8-Strict12.5% factor=0.1244 globalB=0 KL=0.001230 hit=1.00 edit=0.71 output=第13夜，厨师把14件蜡封信留在西岸盐仓，嘱咐第16队在晨钟响起之前取走。

2026-11-23 01:46:45 dense_memory1_semantic SVD-INT4-Strict12.5% factor=0.1245 globalB=0 KL=0.002127 hit=1.00 edit=0.71 output=第13夜，厨师把14件蜡封信留在西岸盐仓，嘱咐第16队在晨钟响起之前取走。

2026-11-23 01:46:46 全部60组模型测量完成，开始ICA投影。

2026-11-23 01:46:47 Traceback (most recent call last):
  File "/home/lmxxf/work/memory-of-my-gemini/doc/grocery-haven/icalens-v3-exp7-svd-quant-20261123/run_quant.py", line 144, in <module>
    with torch.inference_mode():main()
                                ^^^^^^
  File "/home/lmxxf/work/memory-of-my-gemini/doc/grocery-haven/icalens-v3-exp7-svd-quant-20261123/run_quant.py", line 115, in main
    del model;S.update(factors={},q={});gc.collect();torch.cuda.empty_cache();note('全部60组模型测量完成，开始ICA投影。');analyze(records,tok,cases)
                                                                                                                          ^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/lmxxf/work/memory-of-my-gemini/doc/grocery-haven/icalens-v3-exp7-svd-quant-20261123/run_quant.py", line 125, in analyze
    np.savez(D/r['id']/f'L{l}_z.npz',**zs);full=zs['Full-KV'];axes=np.argsort(-np.abs(full.mean(0)))[:8]
                                                ~~^^^^^^^^^^^
KeyError: 'Full-KV'


2026-11-23 01:56:46 COMPLETE：模型测量与ICA已落盘。

## 最终结果（2026-11-23T02:05:22.659453）

六个新分支60组完成，另引用10份exp6 Full基线；每题重新运行未压缩首词全分布，最大logprob差=0。所有文档位置与GDN原状态保持，exact/semantic换问题时压缩payload哈希完全相同。

|分支|payload占比|scale占比|实际总比|平均KL|字面命中|规则事实|全对|逐字Edit Sim|逐字全匹配|ICA L2偏差|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|Full-KV|100.00000%|0.00000%|100.00000%|0.000000|100.00%|100.00%|10/10|1.0000|100.00%|0.0000%|
|Quant-Only-INT8|50.00000%|0.78125%|50.78125%|0.000185|100.00%|100.00%|10/10|1.0000|100.00%|2.4680%|
|Quant-Only-INT4|25.00000%|3.12500%|28.12500%|0.000342|100.00%|100.00%|10/10|1.0000|100.00%|4.6056%|
|Quant-Only-INT2|12.50000%|0.78125%|13.28125%|7.480063|0.00%|0.00%|0/10|0.0600|0.00%|145.5708%|
|SVD-INT8-Strict12.5%|12.33688%|0.10871%|12.44559%|0.001455|100.00%|100.00%|10/10|1.0000|100.00%|8.5114%|
|SVD-FP8-Strict12.5%|12.33688%|0.10871%|12.44559%|0.001590|100.00%|100.00%|10/10|1.0000|100.00%|8.6036%|
|SVD-INT4-Strict12.5%|12.33688%|0.11975%|12.45664%|0.004266|100.00%|100.00%|10/10|1.0000|100.00%|18.9634%|

### 硬账与结果解释

- SVD+INT8、SVD+FP8平均总比分别12.4456%（含A/B全payload与FP16 scales），SVD+INT4为12.4566%。960次逐K/V矩阵严格12.5%检查通过，最大实际比例12.474252%。数据不是未打包int32张量，也不是漏计scale。
- 三组SVD+量化均10/10全事实齐全，逐字均2/2、Edit Sim=1。在本批同模型盲压题上实现了>=87.5%的持久文档FA KV数据字节节省；不代表权重/GDN/角色前缀/精确新tail/临时反量化工作区也减87.5%。
- INT8与FP8小差异：KL0.001455 vs0.001590，ICA偏差8.5107% vs8.6043%；8bit更接近Full。高秩4bit虽然也全对，KL0.004266、ICA18.963%，保真度略弱；仅在当前标准因子/逐行codec配置下作此对比。
- 纯INT8 group128为50.78125%、纯INT4 group32为28.125%，均10/10；纯INT2 group128用完整四级对称码本，含scale实际13.28125%，0/10且KL7.480063。不能把这个简单INT2 codec扩张成所有2bit KV方案必败；分组/码本/按通道策略都会影响结果。
- FP8是torch.float8_e4m3fn的真实1byte存储，逐行scale FP16；模型仍BF16，反量化/重构FP32后供BF16注意力，不宣称已实现vLLM/llama.cpp或FP8融合内核的速度。
- INT4高秩268/270/292超过exp6保留的256右基底，因此只在正交残差上补缺失方向。没有重跑gesvd；追加子空间捕获能量与完整谱目标秩相差<1e-8。8bit分支完整复用原FP64分解，标准A=UΣ、B=Vᵀ，不做额外均衡。
- 完整输出见outputs.md，35行跨实验同表见comparison_all.md。所有60次新输出正常EOS，未触及100token上限。

### 工程纠正与交付

- FP8序列化验证后误重复启动第二个加载实例，发现时约36GiB可用内存，即时SIGTERM停止新实例；它未完成模型加载，未写任何考题。原模型/结构化数据未受影响，无OOM。原日志有空洞，保留原副本并整理；完整事件同时记录于本DevHistory。加载器将增加全局单模型租约锁。
- 主模型测量全部完成后，离线ICA分析因未把引用Full纳入投影列表而报KeyError；已只修正离线循环并重跑CPU投影，未重复模型测量。
- 0.25秒水位线未触发；最低可用内存23634608 KiB（22.54GiB），反映上述短暂重复加载期间的实际水位；GPU模型已退出。
- 按用户授权，交付前将exp3..7所有>500000字节JSON及权重移重数据目录，du逐文件审查，更新索引/读写路径；git先提交并推grocery-haven子模块，再提交并推memory父仓的gitlink与指定short。实际Git推送回执保存重数据目录git_delivery.json，避免提交后又改已提交日志。
