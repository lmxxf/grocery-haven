# SelKV 实验一工程记录

2026-11-22：已读取更新图纸、核对本机 Qwen3_5 attention/cache 实现及 arXiv HTML 原文。

## 原文与指定方案的差异（尚未运行）
- 原文 3.3 GQA 采用各 KV 头候选并集再按均分裁剪；3.6 将 R 在 KV 头间平均。用户方案允许逐头选择且明确指定 R_h,i，需要在结果中标注实现选择。
- 原文公式 3 写 A_h,j,i，但只保存末尾 W 个 query 时，无法索引任意历史 j。图纸将其明确为桶内累积观察注意力最高者，这是可实现的解释，不能声称已消除此原文歧义。
- 原文公式 5 只明确写 V 的合并；本次用户要求 K、V 都加权合并，不重编 RoPE。
- 不能预设 Naive-Merge 一定下陷、补偿一定恢复。所有分支必须实测，轴读数为零/负数时不使用误导性恢复百分比。
- 必须避免压缩前 prefill 的末词 logits 被直接当作压缩后首词分布；拟采用保留 N-1 的 GDN 状态及 KV，再重放最后一个 prompt token，显式保留原绝对位置。

## 当前状态
环境核对已完成；实测脚本、考卷、模型运行及指标汇总尚未完成。没有实验结果。

核心实现已落盘 `selkv_core.py`：逐 KV 头选择，背景预算 floor(N_bg/4)，桶内无保留骨干时直接丢弃，K/V 用 FP32 门控注意力加权均值，逐头 alpha log R。`test_core.py` 已通过相同向量凸组合、保护窗口、预算及理想四票补偿恒等式检查。此测试不代表 27B 实测成功。

2026-11-22 20:27:20 考卷 20 个请求：4 SVG、8 因果、4 文段各 exact/semantic 配对（共8请求）。模型已驻留。

2026-11-22 20:27:21 Traceback (most recent call last):
  File "/home/lmxxf/work/memory-of-my-gemini/doc/grocery-haven/icalens-v3-exp3-selkv-20261122/run_exp3.py", line 161, in <module>
    try:main()
        ^^^^^^
  File "/home/lmxxf/work/memory-of-my-gemini/doc/grocery-haven/icalens-v3-exp3-selkv-20261122/run_exp3.py", line 79, in main
    base=model(input_ids=ids[:,:-1],use_cache=True,logits_to_keep=1).past_key_values
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/lmxxf/work/interp-curvature-exp/venv/lib/python3.12/site-packages/torch/nn/modules/module.py", line 1783, in _wrapped_call_impl
    return self._call_impl(*args, **kwargs)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/lmxxf/work/interp-curvature-exp/venv/lib/python3.12/site-packages/torch/nn/modules/module.py", line 1794, in _call_impl
    return forward_call(*args, **kwargs)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/lmxxf/work/interp-curvature-exp/venv/lib/python3.12/site-packages/transformers/utils/generic.py", line 943, in wrapper
    output = func(self, *args, **kwargs)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/lmxxf/work/interp-curvature-exp/venv/lib/python3.12/site-packages/transformers/models/qwen3_5/modeling_qwen3_5.py", line 1710, in forward
    outputs: BaseModelOutputWithPast = self.model(
                                       ^^^^^^^^^^^
  File "/home/lmxxf/work/interp-curvature-exp/venv/lib/python3.12/site-packages/torch/nn/modules/module.py", line 1783, in _wrapped_call_impl
    return self._call_impl(*args, **kwargs)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/lmxxf/work/interp-curvature-exp/venv/lib/python3.12/site-packages/torch/nn/modules/module.py", line 1794, in _call_impl
    return forward_call(*args, **kwargs)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/lmxxf/work/interp-curvature-exp/venv/lib/python3.12/site-packages/transformers/utils/generic.py", line 1081, in wrapper
    output = func(self, *args, **kwargs)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/lmxxf/work/interp-curvature-exp/venv/lib/python3.12/site-packages/transformers/utils/output_capturing.py", line 287, in wrapper
    outputs = func(self, *args, **kwargs)
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/lmxxf/work/interp-curvature-exp/venv/lib/python3.12/site-packages/transformers/models/qwen3_5/modeling_qwen3_5.py", line 1279, in forward
    hidden_states = decoder_layer(
                    ^^^^^^^^^^^^^^
  File "/home/lmxxf/work/interp-curvature-exp/venv/lib/python3.12/site-packages/transformers/modeling_layers.py", line 111, in __call__
    return super().__call__(*args, **kwargs)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/lmxxf/work/interp-curvature-exp/venv/lib/python3.12/site-packages/torch/nn/modules/module.py", line 1783, in _wrapped_call_impl
    return self._call_impl(*args, **kwargs)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/lmxxf/work/interp-curvature-exp/venv/lib/python3.12/site-packages/torch/nn/modules/module.py", line 1794, in _call_impl
    return forward_call(*args, **kwargs)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/lmxxf/work/interp-curvature-exp/venv/lib/python3.12/site-packages/transformers/models/qwen3_5/modeling_qwen3_5.py", line 876, in forward
    hidden_states = self.linear_attn(
                    ^^^^^^^^^^^^^^^^^
  File "/home/lmxxf/work/interp-curvature-exp/venv/lib/python3.12/site-packages/torch/nn/modules/module.py", line 1783, in _wrapped_call_impl
    return self._call_impl(*args, **kwargs)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/lmxxf/work/interp-curvature-exp/venv/lib/python3.12/site-packages/torch/nn/modules/module.py", line 1794, in _call_impl
    return forward_call(*args, **kwargs)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/lmxxf/work/interp-curvature-exp/venv/lib/python3.12/site-packages/transformers/integrations/accelerate.py", line 1012, in wrapped
    output = forward_func(self, *args, **kwargs)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/lmxxf/work/interp-curvature-exp/venv/lib/python3.12/site-packages/transformers/models/qwen3_5/modeling_qwen3_5.py", line 626, in forward
    core_attn_out, last_recurrent_state = torch_chunk_gated_delta_rule(
                                          ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/lmxxf/work/interp-curvature-exp/venv/lib/python3.12/site-packages/transformers/integrations/hub_kernels.py", line 1051, in wrapped
    return implementation(*args, **kwargs)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/lmxxf/work/interp-curvature-exp/venv/lib/python3.12/site-packages/torch/_dynamo/eval_frame.py", line 1548, in _fn
    return fn(*args, **kwargs)
           ^^^^^^^^^^^^^^^^^^^
  File "/home/lmxxf/work/interp-curvature-exp/venv/lib/python3.12/site-packages/fla/backends.py", line 200, in wrapper
    return default_function(*args, **kwargs)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/lmxxf/work/interp-curvature-exp/venv/lib/python3.12/site-packages/fla/ops/gated_delta_rule/chunk.py", line 571, in chunk_gated_delta_rule
    o, final_state = ChunkGatedDeltaRuleFunction.apply(
                     ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/lmxxf/work/interp-curvature-exp/venv/lib/python3.12/site-packages/fla/utils/decorators.py", line 152, in wrapper
    return fn(*processed_args, **processed_kwargs)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/lmxxf/work/interp-curvature-exp/venv/lib/python3.12/site-packages/torch/amp/autocast_mode.py", line 481, in decorate_fwd
    return fwd(*args, **kwargs)  # pyrefly: ignore [not-callable]
           ^^^^^^^^^^^^^^^^^^^^
  File "/home/lmxxf/work/interp-curvature-exp/venv/lib/python3.12/site-packages/fla/ops/gated_delta_rule/chunk.py", line 283, in forward
    q, q_rstd = l2norm_fwd(q)
                ^^^^^^^^^^^^^
  File "/home/lmxxf/work/interp-curvature-exp/venv/lib/python3.12/site-packages/torch/_dynamo/eval_frame.py", line 1548, in _fn
    return fn(*args, **kwargs)
           ^^^^^^^^^^^^^^^^^^^
  File "/home/lmxxf/work/interp-curvature-exp/venv/lib/python3.12/site-packages/fla/backends.py", line 200, in wrapper
    return default_function(*args, **kwargs)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/lmxxf/work/interp-curvature-exp/venv/lib/python3.12/site-packages/fla/modules/norm/l2norm.py", line 136, in l2norm_fwd
    l2norm_fwd_kernel[grid](x=x, y=y, rstd=rstd, eps=eps, T=T, D=D, BD=BD, NB=NB)
  File "/home/lmxxf/work/interp-curvature-exp/venv/lib/python3.12/site-packages/triton/runtime/jit.py", line 374, in <lambda>
    return lambda *args, **kwargs: self.run(grid=grid, warmup=False, *args, **kwargs)
                                   ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/lmxxf/work/interp-curvature-exp/venv/lib/python3.12/site-packages/fla/ops/utils/cache.py", line 378, in run
    return super().run(*args, **kwargs)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/lmxxf/work/interp-curvature-exp/venv/lib/python3.12/site-packages/triton/runtime/autotuner.py", line 249, in run
    used_cached_result = self.check_disk_cache(key, pruned_configs, benchmark)
                         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/lmxxf/work/interp-curvature-exp/venv/lib/python3.12/site-packages/triton/runtime/autotuner.py", line 190, in check_disk_cache
    make_backend(driver.active.get_current_target()).hash(),
                 ^^^^^^^^^^^^^
  File "/home/lmxxf/work/interp-curvature-exp/venv/lib/python3.12/site-packages/triton/runtime/driver.py", line 39, in active
    self._active = self.default
                   ^^^^^^^^^^^^
  File "/home/lmxxf/work/interp-curvature-exp/venv/lib/python3.12/site-packages/triton/runtime/driver.py", line 33, in default
    self._default = _create_driver()
                    ^^^^^^^^^^^^^^^^
  File "/home/lmxxf/work/interp-curvature-exp/venv/lib/python3.12/site-packages/triton/runtime/driver.py", line 21, in _create_driver
    return active_drivers[0]()
           ^^^^^^^^^^^^^^^^^^^
  File "/home/lmxxf/work/interp-curvature-exp/venv/lib/python3.12/site-packages/triton/backends/nvidia/driver.py", line 342, in __init__
    self.utils = CudaUtils()  # TODO: make static
                 ^^^^^^^^^^^
  File "/home/lmxxf/work/interp-curvature-exp/venv/lib/python3.12/site-packages/triton/backends/nvidia/driver.py", line 101, in __init__
    mod = compile_module_from_file(
          ^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/lmxxf/work/interp-curvature-exp/venv/lib/python3.12/site-packages/triton/runtime/build.py", line 196, in compile_module_from_file
    return _compile_so_from_file(src_path, name, library_dirs, include_dirs, libraries, ccflags, load_module=True)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/lmxxf/work/interp-curvature-exp/venv/lib/python3.12/site-packages/triton/runtime/build.py", line 165, in _compile_so_from_file
    return _compile_so(src=src, src_path=src_path, name=name, library_dirs=library_dirs, include_dirs=include_dirs,
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/lmxxf/work/interp-curvature-exp/venv/lib/python3.12/site-packages/triton/runtime/build.py", line 136, in _compile_so
    cache = _get_cache_manager(src, config=config)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/lmxxf/work/interp-curvature-exp/venv/lib/python3.12/site-packages/triton/runtime/build.py", line 129, in _get_cache_manager
    return get_cache_manager(key)
           ^^^^^^^^^^^^^^^^^^^^^^
  File "/home/lmxxf/work/interp-curvature-exp/venv/lib/python3.12/site-packages/triton/runtime/cache.py", line 260, in get_cache_manager
    return cls(_base32(key))
           ^^^^^^^^^^^^^^^^^
  File "/home/lmxxf/work/interp-curvature-exp/venv/lib/python3.12/site-packages/triton/runtime/cache.py", line 55, in __init__
    os.makedirs(self.cache_dir, exist_ok=True)
  File "<frozen os>", line 225, in makedirs
PermissionError: [Errno 13] Permission denied: '/home/lmxxf/.triton/cache/Y5VTHEBYPK3EVWFYPEYMVWYMGL2H7X4744QXFIQNP4SHSF3IKENA'


2026-11-22 20:28:23 考卷 20 个请求：4 SVG、8 因果、4 文段各 exact/semantic 配对（共8请求）。模型已驻留。

2026-11-22 20:28:55 svg0 Full-KV KL=0.00000 hit=0.33 output=左侧：#ffbf00；右侧：#00ffff；120秒

2026-11-22 20:29:02 svg0 Pure-Eviction KL=0.00173 hit=0.33 output=左侧：#ffbf00；右侧：#00ffff；120秒

2026-11-22 20:29:10 svg0 Naive-Merge KL=0.00167 hit=0.33 output=左侧：#ffbf00；右侧：#00ffff；120秒

2026-11-22 20:29:18 svg0 SelKV-a0.5 KL=0.00154 hit=0.33 output=左侧：#ffbf00；右侧：#00ffff；120秒

2026-11-22 20:29:26 svg0 SelKV-a1.0 KL=0.00166 hit=0.33 output=左侧：#ffbf00；右侧：#00ffff；120秒

2026-11-22 20:29:42 svg1 Full-KV KL=0.00000 hit=1.00 output=rect, #e04040, #3040ef, 13, 渡河的信使0

2026-11-22 20:30:45 考卷 20 个请求：4 SVG、8 因果、4 文段各 exact/semantic 配对（共8请求）。模型已驻留。

2026-11-22 20:30:58 svg0 Full-KV KL=0.00000 hit=1.00 output=左侧：#ffbf00；右侧：#00ffff；120秒

2026-11-22 20:31:05 svg0 Pure-Eviction KL=0.00173 hit=1.00 output=左侧：#ffbf00；右侧：#00ffff；120秒

2026-11-22 20:31:13 svg0 Naive-Merge KL=0.00167 hit=1.00 output=左侧：#ffbf00；右侧：#00ffff；120秒

2026-11-22 20:31:21 svg0 SelKV-a0.5 KL=0.00154 hit=1.00 output=左侧：#ffbf00；右侧：#00ffff；120秒

2026-11-22 20:31:29 svg0 SelKV-a1.0 KL=0.00166 hit=1.00 output=左侧：#ffbf00；右侧：#00ffff；120秒

2026-11-22 20:31:45 svg1 Full-KV KL=0.00000 hit=1.00 output=rect, #e04040, #3040ef, 13, 渡河的信使0

2026-11-22 20:31:58 svg1 Pure-Eviction KL=0.00059 hit=1.00 output=rect, #e04040, #3040ef, 13, 渡河的信使0

2026-11-22 20:32:11 svg1 Naive-Merge KL=0.00044 hit=1.00 output=rect, #e04040, #3040ef, 13, 渡河的信使0

2026-11-22 20:32:25 svg1 SelKV-a0.5 KL=0.00042 hit=1.00 output=rect, #e04040, #3040ef, 13, 渡河的信使0

2026-11-22 20:32:38 svg1 SelKV-a1.0 KL=0.00054 hit=1.00 output=rect, #e04040, #3040ef, 13, 渡河的信使0

2026-11-22 20:32:53 svg2 Full-KV KL=0.00000 hit=1.00 output=ellipse, #aa22cc, #22cc66, 17, 渡河的信使1

2026-11-22 20:33:05 svg2 Pure-Eviction KL=0.00289 hit=0.80 output=ellipse, #aa22cc, #2222cc, 17, 渡河的信使1

2026-11-22 20:33:17 svg2 Naive-Merge KL=0.00220 hit=0.80 output=ellipse, #aa22cc, #2222cc, 17, 渡河的信使1

2026-11-22 20:33:30 svg2 SelKV-a0.5 KL=0.00303 hit=0.80 output=ellipse, #aa22cc, #2222cc, 17, 渡河的信使1

2026-11-22 20:33:42 svg2 SelKV-a1.0 KL=0.00557 hit=0.80 output=ellipse, #aa22cc, #2222cc, 17, 渡河的信使1

2026-11-22 20:33:58 svg3 Full-KV KL=0.00000 hit=1.00 output=polygon, #ff8800, #114488, 23, 渡河的信使2

2026-11-22 20:34:11 svg3 Pure-Eviction KL=0.11041 hit=0.80 output=polygon, #ff8800, #1188, 23s, 渡河的信使2

2026-11-22 20:34:24 svg3 Naive-Merge KL=0.11344 hit=0.80 output=polygon, #ff8800, #1188, 23s, 渡河的信使2

2026-11-22 20:34:37 svg3 SelKV-a0.5 KL=0.11346 hit=0.80 output=polygon, #ff8800, #1188, 23s, 渡河的信使2

2026-11-22 20:34:50 svg3 SelKV-a1.0 KL=0.11072 hit=0.80 output=polygon, #ff8800, #1188, 23s, 渡河的信使2

2026-11-22 20:35:09 qa0 Full-KV KL=0.00000 hit=1.00 output=真正故障部件：银杉阀片；故障机制：反装后堵住冷却回路；备件颜色：蓝色。

2026-11-22 20:35:19 qa0 Pure-Eviction KL=0.00039 hit=1.00 output=真正故障部件：银杉阀片；故障机制：反装后堵住冷却回路；备件颜色：蓝色。

2026-11-22 20:35:28 qa0 Naive-Merge KL=0.00027 hit=1.00 output=真正故障部件：银杉阀片；故障机制：反装后堵住冷却回路；备件颜色：蓝色。

2026-11-22 20:35:38 qa0 SelKV-a0.5 KL=0.00039 hit=1.00 output=真正故障部件：银杉阀片；故障机制：反装后堵住冷却回路；备件颜色：蓝色。

2026-11-22 20:35:47 qa0 SelKV-a1.0 KL=0.00041 hit=1.00 output=真正故障部件：银杉阀片；故障机制：反装后堵住冷却回路；备件颜色：蓝色。

2026-11-22 20:35:56 qa1 Full-KV KL=0.00000 hit=1.00 output=雾港继电器；受潮使触点粘连；蓝色

2026-11-22 20:36:02 qa1 Pure-Eviction KL=0.00028 hit=1.00 output=雾港继电器；受潮使触点粘连；蓝色

2026-11-22 20:36:09 qa1 Naive-Merge KL=0.00037 hit=1.00 output=真正故障部件：雾港继电器；故障机制：受潮使触点粘连；备件颜色：蓝色。

2026-11-22 20:36:17 qa1 SelKV-a0.5 KL=0.00036 hit=1.00 output=真正故障部件：雾港继电器；故障机制：受潮使触点粘连；备件颜色：蓝色。

2026-11-22 20:36:23 qa1 SelKV-a1.0 KL=0.00008 hit=1.00 output=雾港继电器；受潮使触点粘连；蓝色

2026-11-22 20:36:35 qa2 Full-KV KL=0.00000 hit=1.00 output=真正故障部件：青鹭密封环；故障机制：裂缝吸入空气；备件颜色：蓝色。

2026-11-22 20:36:42 qa2 Pure-Eviction KL=0.00019 hit=1.00 output=真正故障部件：青鹭密封环；故障机制：裂缝吸入空气；备件颜色：蓝色。

2026-11-22 20:36:50 qa2 Naive-Merge KL=0.00028 hit=1.00 output=真正故障部件：青鹭密封环；故障机制：裂缝吸入空气；备件颜色：蓝色。

2026-11-22 20:36:58 qa2 SelKV-a0.5 KL=0.00019 hit=1.00 output=真正故障部件：青鹭密封环；故障机制：裂缝吸入空气；备件颜色：蓝色。

2026-11-22 20:37:06 qa2 SelKV-a1.0 KL=0.00024 hit=1.00 output=真正故障部件：青鹭密封环；故障机制：裂缝吸入空气；备件颜色：蓝色。

2026-11-22 20:37:19 qa3 Full-KV KL=0.00000 hit=1.00 output=真正故障部件：赤沙转接板；故障机制：接线交叉触发保护；备件颜色：蓝色。

2026-11-22 20:37:28 qa3 Pure-Eviction KL=0.00031 hit=1.00 output=真正故障部件：赤沙转接板；故障机制：接线交叉触发保护；备件颜色：蓝色。

2026-11-22 20:37:37 qa3 Naive-Merge KL=0.00034 hit=1.00 output=真正故障部件：赤沙转接板；故障机制：接线交叉触发保护；备件颜色：蓝色。

2026-11-22 20:37:46 qa3 SelKV-a0.5 KL=0.00039 hit=1.00 output=真正故障部件：赤沙转接板；故障机制：接线交叉触发保护；备件颜色：蓝色。

2026-11-22 20:37:55 qa3 SelKV-a1.0 KL=0.00019 hit=1.00 output=真正故障部件：赤沙转接板；故障机制：接线交叉触发保护；备件颜色：蓝色。

2026-11-22 20:38:08 qa4 Full-KV KL=0.00000 hit=1.00 output=真正故障部件：紫藤传感器；故障机制：偏置漂移误报过热；备件颜色：蓝色。

2026-11-22 20:38:17 qa4 Pure-Eviction KL=0.00058 hit=1.00 output=真正故障部件：紫藤传感器；故障机制：偏置漂移误报过热；备件颜色：蓝色。

2026-11-22 20:38:26 qa4 Naive-Merge KL=0.00050 hit=1.00 output=真正故障部件：紫藤传感器；故障机制：偏置漂移误报过热；备件颜色：蓝色。

2026-11-22 20:38:35 qa4 SelKV-a0.5 KL=0.00040 hit=1.00 output=真正故障部件：紫藤传感器；故障机制：偏置漂移误报过热；备件颜色：蓝色。

2026-11-22 20:38:44 qa4 SelKV-a1.0 KL=0.00021 hit=1.00 output=真正故障部件：紫藤传感器；故障机制：偏置漂移误报过热；备件颜色：蓝色。

2026-11-22 20:38:56 qa5 Full-KV KL=0.00000 hit=1.00 output=真正故障部件：白砾隔离栅；故障机制：绝缘破损造成漏电；备件颜色：蓝色。

2026-11-22 20:39:04 qa5 Pure-Eviction KL=0.00034 hit=1.00 output=真正故障部件：白砾隔离栅；故障机制：绝缘破损造成漏电；备件颜色：蓝色。

2026-11-22 20:39:13 qa5 Naive-Merge KL=0.00026 hit=1.00 output=真正故障部件：白砾隔离栅；故障机制：绝缘破损造成漏电；备件颜色：蓝色。

2026-11-22 20:39:21 qa5 SelKV-a0.5 KL=0.00023 hit=1.00 output=真正故障部件：白砾隔离栅；故障机制：绝缘破损造成漏电；备件颜色：蓝色。

2026-11-22 20:39:30 qa5 SelKV-a1.0 KL=0.00026 hit=1.00 output=真正故障部件：白砾隔离栅；故障机制：绝缘破损造成漏电；备件颜色：蓝色。

2026-11-22 20:39:43 qa6 Full-KV KL=0.00000 hit=1.00 output=真正故障部件：星湾泵轴；故障机制：轴承卡滞停止循环；备件颜色：蓝色。

2026-11-22 20:39:52 qa6 Pure-Eviction KL=0.00055 hit=1.00 output=真正故障部件：星湾泵轴；故障机制：轴承卡滞停止循环；备件颜色：蓝色。

2026-11-22 20:40:00 qa6 Naive-Merge KL=0.00044 hit=1.00 output=真正故障部件：星湾泵轴；故障机制：轴承卡滞停止循环；备件颜色：蓝色。

2026-11-22 20:40:09 qa6 SelKV-a0.5 KL=0.00060 hit=1.00 output=真正故障部件：星湾泵轴；故障机制：轴承卡滞停止循环；备件颜色：蓝色。

2026-11-22 20:40:18 qa6 SelKV-a1.0 KL=0.00053 hit=1.00 output=真正故障部件：星湾泵轴；故障机制：轴承卡滞停止循环；备件颜色：蓝色。

2026-11-22 20:40:31 qa7 Full-KV KL=0.00000 hit=1.00 output=真正故障部件：云堤滤网；故障机制：粉尘堆积限制流量；备件颜色：蓝色。

2026-11-22 20:40:39 qa7 Pure-Eviction KL=0.00034 hit=1.00 output=真正故障部件：云堤滤网；故障机制：粉尘堆积限制流量；备件颜色：蓝色。

2026-11-22 20:40:48 qa7 Naive-Merge KL=0.00030 hit=1.00 output=真正故障部件：云堤滤网；故障机制：粉尘堆积限制流量；备件颜色：蓝色。

2026-11-22 20:40:56 qa7 SelKV-a0.5 KL=0.00018 hit=1.00 output=真正故障部件：云堤滤网；故障机制：粉尘堆积限制流量；备件颜色：蓝色。

2026-11-22 20:41:05 qa7 SelKV-a1.0 KL=0.00042 hit=1.00 output=真正故障部件：云堤滤网；故障机制：粉尘堆积限制流量；备件颜色：蓝色。

2026-11-22 20:41:24 memory0_exact Full-KV KL=0.00000 hit=1.00 output=第1夜，纸鸢管理员把七枚铜钥匙藏进空茶罐，随后沿北侧石阶送走了穿灰衣的信使。

2026-11-22 20:41:40 memory0_exact Pure-Eviction KL=0.00000 hit=1.00 output=第1夜，纸鸢管理员把七枚铜钥匙藏进空茶罐，随后沿北侧石阶送走了穿灰衣的信使。

2026-11-22 20:41:55 memory0_exact Naive-Merge KL=0.00000 hit=1.00 output=第1夜，纸鸢管理员把七枚铜钥匙藏进空茶罐，随后沿北侧石阶送走了穿灰衣的信使。

2026-11-22 20:42:11 memory0_exact SelKV-a0.5 KL=0.00000 hit=1.00 output=第1夜，纸鸢管理员把七枚铜钥匙藏进空茶罐，随后沿北侧石阶送走了穿灰衣的信使。

实测中间核查（前12请求）：背景保留比例平均0.249802（floor取整）；并非仅隐藏mask，cache.layers[l].keys/values实际替换为缩短张量。按KV头独立保留，空桶淘汰词直接丢弃；约61%的淘汰词找到同桶骨干。平均R约1.555，但最大R达到3038.52，说明“按注意力质量比就自然有小上界”并不成立：分母a_i极小时比率仍可很大。本轮未人为裁剪R。早期考卷各分支输出基本一致，尚无普遍的Attention Sag证据。

2026-11-22 20:42:27 memory0_exact SelKV-a1.0 KL=0.00000 hit=1.00 output=第1夜，纸鸢管理员把七枚铜钥匙藏进空茶罐，随后沿北侧石阶送走了穿灰衣的信使。

2026-11-22 20:42:44 memory0_semantic Full-KV KL=0.00000 hit=0.80 output=纸鸢管理员把七枚铜钥匙藏进空茶罐，信使沿北侧石阶离开。

2026-11-22 20:42:58 memory0_semantic Pure-Eviction KL=0.00053 hit=0.80 output=纸鸢管理员把七枚铜钥匙藏进空茶罐，信使沿北侧石阶离开。

2026-11-22 20:43:11 memory0_semantic Naive-Merge KL=0.00080 hit=0.80 output=纸鸢管理员把七枚铜钥匙藏进空茶罐，信使沿北侧石阶离开。

2026-11-22 20:43:25 memory0_semantic SelKV-a0.5 KL=0.00082 hit=0.80 output=纸鸢管理员把七枚铜钥匙藏进空茶罐，信使沿北侧石阶离开。

2026-11-22 20:43:38 memory0_semantic SelKV-a1.0 KL=0.00082 hit=0.80 output=纸鸢管理员把七枚铜钥匙藏进空茶罐，信使沿北侧石阶离开。

2026-11-22 20:43:58 memory1_exact Full-KV KL=0.00000 hit=1.00 output=第2夜，纸鸢管理员把七枚铜钥匙藏进空茶罐，随后沿北侧石阶送走了穿灰衣的信使。

2026-11-22 20:44:13 memory1_exact Pure-Eviction KL=0.00000 hit=1.00 output=第2夜，纸鸢管理员把七枚铜钥匙藏进空茶罐，随后沿北侧石阶送走了穿灰衣的信使。

2026-11-22 20:44:29 memory1_exact Naive-Merge KL=0.00000 hit=1.00 output=第2夜，纸鸢管理员把七枚铜钥匙藏进空茶罐，随后沿北侧石阶送走了穿灰衣的信使。

2026-11-22 20:44:45 memory1_exact SelKV-a0.5 KL=0.00000 hit=1.00 output=第2夜，纸鸢管理员把七枚铜钥匙藏进空茶罐，随后沿北侧石阶送走了穿灰衣的信使。

2026-11-22 20:45:00 memory1_exact SelKV-a1.0 KL=0.00000 hit=1.00 output=第2夜，纸鸢管理员把七枚铜钥匙藏进空茶罐，随后沿北侧石阶送走了穿灰衣的信使。

2026-11-22 20:45:17 memory1_semantic Full-KV KL=0.00000 hit=0.80 output=纸鸢管理员把七枚铜钥匙藏进空茶罐，信使沿北侧石阶离开。

2026-11-22 20:45:31 memory1_semantic Pure-Eviction KL=0.00043 hit=0.80 output=纸鸢管理员把七枚铜钥匙藏进空茶罐，信使沿北侧石阶离开。

2026-11-22 20:45:45 memory1_semantic Naive-Merge KL=0.00047 hit=0.80 output=纸鸢管理员把七枚铜钥匙藏进空茶罐，信使沿北侧石阶离开。

2026-11-22 20:45:58 memory1_semantic SelKV-a0.5 KL=0.00041 hit=0.80 output=纸鸢管理员把七枚铜钥匙藏进空茶罐，信使沿北侧石阶离开。

2026-11-22 20:46:12 memory1_semantic SelKV-a1.0 KL=0.00045 hit=0.80 output=纸鸢管理员把七枚铜钥匙藏进空茶罐，信使沿北侧石阶离开。

2026-11-22 20:46:31 memory2_exact Full-KV KL=0.00000 hit=1.00 output=第3夜，纸鸢管理员把七枚铜钥匙藏进空茶罐，随后沿北侧石阶送走了穿灰衣的信使。

2026-11-22 20:46:47 memory2_exact Pure-Eviction KL=0.00001 hit=1.00 output=第3夜，纸鸢管理员把七枚铜钥匙藏进空茶罐，随后沿北侧石阶送走了穿灰衣的信使。

用户后续明确修正：只合并V，K必须逐位保留主槽位原始RoPE Key。核心代码和随机向量检查已更新并验证；早期“K/V均值”记录仅为被替换的方案，最终不使用。看护进程0.25秒检查MemAvailable，低于20GiB或系统已用超过100GiB时SIGTERM，2秒仍未退出再SIGKILL。所有GPU加载前启动看护。每分支清理del/gc/empty_cache。模型采用原v3逐块FP8反量化BF16流式加载，不是原生FP8 GEMM。

考卷修正：SVG装饰节点已移入svg根元素内，四幅均通过XML解析。背诵组早期只改变夜晚编号，独立性不足，最终改为四段不同的陌生情境（铜钥匙、渡船蜡封信、地图夹账页、雪鸮守塔），分别提问逐字/语义。只重跑背诵组，保留已完成的12道SVG/事故题，不将被替换的重复材料计入最终20请求汇总。

2026-11-22 20:47:58 考卷 20 个请求：4 SVG、8 因果、4 文段各 exact/semantic 配对（共8请求）。模型已驻留。

2026-11-22 20:48:19 memory0_exact Full-KV KL=0.00000 hit=1.00 output=第1夜，纸鸢管理员把七枚铜钥匙藏进空茶罐，随后沿北侧石阶送走了穿灰衣的信使。

2026-11-22 20:48:35 memory0_exact Pure-Eviction KL=0.00000 hit=1.00 output=第1夜，纸鸢管理员把七枚铜钥匙藏进空茶罐，随后沿北侧石阶送走了穿灰衣的信使。

2026-11-22 20:48:50 memory0_exact Naive-Merge KL=0.00000 hit=1.00 output=第1夜，纸鸢管理员把七枚铜钥匙藏进空茶罐，随后沿北侧石阶送走了穿灰衣的信使。

2026-11-22 20:49:06 memory0_exact SelKV-a0.5 KL=0.00000 hit=1.00 output=第1夜，纸鸢管理员把七枚铜钥匙藏进空茶罐，随后沿北侧石阶送走了穿灰衣的信使。

2026-11-22 20:49:22 memory0_exact SelKV-a1.0 KL=0.00000 hit=1.00 output=第1夜，纸鸢管理员把七枚铜钥匙藏进空茶罐，随后沿北侧石阶送走了穿灰衣的信使。

2026-11-22 20:49:41 memory0_semantic Full-KV KL=0.00000 hit=1.00 output=第1夜，纸鸢管理员将七枚铜钥匙藏进空茶罐，并沿北侧石阶送走了穿灰衣的信使。

2026-11-22 20:49:57 memory0_semantic Pure-Eviction KL=0.00021 hit=1.00 output=第1夜，纸鸢管理员将七枚铜钥匙藏进空茶罐，并沿北侧石阶送走了穿灰衣的信使。

2026-11-22 20:50:12 memory0_semantic Naive-Merge KL=0.00035 hit=1.00 output=第1夜，纸鸢管理员将七枚铜钥匙藏进空茶罐，并沿北侧石阶送走了穿灰衣的信使。

2026-11-22 20:50:28 memory0_semantic SelKV-a0.5 KL=0.00036 hit=1.00 output=第1夜，纸鸢管理员将七枚铜钥匙藏进空茶罐，并沿北侧石阶送走了穿灰衣的信使。

2026-11-22 20:50:43 memory0_semantic SelKV-a1.0 KL=0.00037 hit=1.00 output=第1夜，纸鸢管理员将七枚铜钥匙藏进空茶罐，并沿北侧石阶送走了穿灰衣的信使。

2026-11-22 20:51:02 memory1_exact Full-KV KL=0.00000 hit=1.00 output=潮汐钟响过两次后，修伞人将蓝色蜡封信交给渡船厨师，并嘱咐他在落日之前送到西岸盐仓。

2026-11-22 20:51:17 memory1_exact Pure-Eviction KL=0.00000 hit=1.00 output=潮汐钟响过两次后，修伞人将蓝色蜡封信交给渡船厨师，并嘱咐他在落日之前送到西岸盐仓。

2026-11-22 20:51:31 memory1_exact Naive-Merge KL=0.00000 hit=1.00 output=潮汐钟响过两次后，修伞人将蓝色蜡封信交给渡船厨师，并嘱咐他在落日之前送到西岸盐仓。

2026-11-22 20:51:46 memory1_exact SelKV-a0.5 KL=0.00000 hit=1.00 output=潮汐钟响过两次后，修伞人将蓝色蜡封信交给渡船厨师，并嘱咐他在落日之前送到西岸盐仓。

2026-11-22 20:52:00 memory1_exact SelKV-a1.0 KL=0.00000 hit=1.00 output=潮汐钟响过两次后，修伞人将蓝色蜡封信交给渡船厨师，并嘱咐他在落日之前送到西岸盐仓。

2026-11-22 20:52:19 memory1_semantic Full-KV KL=0.00000 hit=1.00 output=潮汐钟响过两次后，修伞人将蓝色蜡封信交给渡船厨师，嘱咐他在落日之前送到西岸盐仓。

2026-11-22 20:52:33 memory1_semantic Pure-Eviction KL=0.00027 hit=1.00 output=潮汐钟响过两次后，修伞人将蓝色蜡封信交给渡船厨师，嘱咐他在落日之前送到西岸盐仓。

2026-11-22 20:52:47 memory1_semantic Naive-Merge KL=0.00022 hit=1.00 output=潮汐钟响过两次后，修伞人将蓝色蜡封信交给渡船厨师，嘱咐他在落日之前送到西岸盐仓。

2026-11-22 20:53:02 memory1_semantic SelKV-a0.5 KL=0.00028 hit=1.00 output=潮汐钟响过两次后，修伞人将蓝色蜡封信交给渡船厨师，嘱咐他在落日之前送到西岸盐仓。

2026-11-22 20:53:16 memory1_semantic SelKV-a1.0 KL=0.00046 hit=1.00 output=潮汐钟响过两次后，修伞人将蓝色蜡封信交给渡船厨师，嘱咐他在落日之前送到西岸盐仓。

2026-11-22 20:53:35 memory2_exact Full-KV KL=0.00000 hit=1.00 output=管理员没有销毁旧账本，而是把第三页折成三角，夹在绿色地图后面，留给明早抵达的女测绘员。

2026-11-22 20:53:49 memory2_exact Pure-Eviction KL=0.00000 hit=1.00 output=管理员没有销毁旧账本，而是把第三页折成三角，夹在绿色地图后面，留给明早抵达的女测绘员。

2026-11-22 20:54:03 memory2_exact Naive-Merge KL=0.00000 hit=1.00 output=管理员没有销毁旧账本，而是把第三页折成三角，夹在绿色地图后面，留给明早抵达的女测绘员。

2026-11-22 20:54:17 memory2_exact SelKV-a0.5 KL=0.00001 hit=1.00 output=管理员没有销毁旧账本，而是把第三页折成三角，夹在绿色地图后面，留给明早抵达的女测绘员。

2026-11-22 20:54:32 memory2_exact SelKV-a1.0 KL=0.00001 hit=1.00 output=管理员没有销毁旧账本，而是把第三页折成三角，夹在绿色地图后面，留给明早抵达的女测绘员。

2026-11-22 20:54:49 memory2_semantic Full-KV KL=0.00000 hit=1.00 output=管理员将旧账本第三页折成三角，夹在绿色地图后面，留给明早抵达的女测绘员。

2026-11-22 20:55:02 memory2_semantic Pure-Eviction KL=0.00063 hit=1.00 output=管理员将旧账本第三页折成三角，夹在绿色地图后面，留给明早抵达的女测绘员。

2026-11-22 20:55:15 memory2_semantic Naive-Merge KL=0.00083 hit=1.00 output=管理员将旧账本第三页折成三角，夹在绿色地图后面，留给明早抵达的女测绘员。

2026-11-22 20:55:29 memory2_semantic SelKV-a0.5 KL=0.00077 hit=1.00 output=管理员将旧账本第三页折成三角，夹在绿色地图后面，留给明早抵达的女测绘员。

2026-11-22 20:55:42 memory2_semantic SelKV-a1.0 KL=0.00057 hit=1.00 output=管理员将旧账本第三页折成三角，夹在绿色地图后面，留给明早抵达的女测绘员。

2026-11-22 20:56:02 memory3_exact Full-KV KL=0.00000 hit=1.00 output=为了让受伤的雪鸮安静过冬，守塔人关闭南窗，把暖水盆移到楼梯下，并取消了每周四的铜铃报时。

2026-11-22 20:56:18 memory3_exact Pure-Eviction KL=0.00019 hit=1.00 output=为了让受伤的雪鸮安静过冬，守塔人关闭南窗，把暖水盆移到楼梯下，并取消了每周四的铜铃报时。

2026-11-22 20:56:34 memory3_exact Naive-Merge KL=0.00019 hit=1.00 output=为了让受伤的雪鸮安静过冬，守塔人关闭南窗，把暖水盆移到楼梯下，并取消了每周四的铜铃报时。

2026-11-22 20:56:51 memory3_exact SelKV-a0.5 KL=0.00016 hit=1.00 output=为了让受伤的雪鸮安静过冬，守塔人关闭南窗，把暖水盆移到楼梯下，并取消了每周四的铜铃报时。

2026-11-22 20:57:07 memory3_exact SelKV-a1.0 KL=0.00017 hit=1.00 output=为了让受伤的雪鸮安静过冬，守塔人关闭南窗，把暖水盆移到楼梯下，并取消了每周四的铜铃报时。

2026-11-22 20:57:27 memory3_semantic Full-KV KL=0.00000 hit=1.00 output=守塔人关闭南窗，把暖水盆移到楼梯下，并取消了每周四的铜铃报时，以让受伤的雪鸮安静过冬。

2026-11-22 20:57:43 memory3_semantic Pure-Eviction KL=0.00022 hit=1.00 output=守塔人关闭南窗，把暖水盆移到楼梯下，并取消了每周四的铜铃报时，为了让受伤的雪鸮安静过冬。

2026-11-22 20:57:59 memory3_semantic Naive-Merge KL=0.00024 hit=1.00 output=守塔人关闭南窗，把暖水盆移到楼梯下，并取消了每周四的铜铃报时，为了让受伤的雪鸮安静过冬。

2026-11-22 20:58:15 memory3_semantic SelKV-a0.5 KL=0.00036 hit=1.00 output=守塔人关闭南窗，把暖水盆移到楼梯下，并取消了每周四的铜铃报时，为了让受伤的雪鸮安静过冬。

2026-11-22 20:58:31 memory3_semantic SelKV-a1.0 KL=0.00028 hit=1.00 output=守塔人关闭南窗，把暖水盆移到楼梯下，并取消了每周四的铜铃报时，为了让受伤的雪鸮安静过冬。

2026-11-22 20:58:32 全部生成与teacher-forcing完成，开始离线ICA投影。

2026-11-22 20:58:41 COMPLETE：results.json、summary.json、outputs.md、ica_readouts.json已落盘。轴为Full基线选出的候选轴，不能自动将其命名为目标概念轴。

## 最终结果（2026-11-22）

已完成16份材料、20请求、每请求5分支，共100分支；全部64层真实模型前向，L31/L47/L55/L63投影。原始分布与全轴矩阵在重数据目录。

|分支|平均KL（每题先对目标token平均，再对20请求平均）|关键词命中率|所有关键词齐全的请求比例|目标token几何平均概率/Full|
|---|---:|---:|---:|---:|
|Full-KV|0.00000000|100.00%|100.00%|100.0000%|
|Pure-Eviction|0.00600577|98.00%|90.00%|99.5231%|
|Naive-Merge|0.00611710|98.00%|90.00%|99.0705%|
|SelKV-a0.5|0.00615643|98.00%|90.00%|99.0358%|
|SelKV-a1.0|0.00613406|98.00%|90.00%|99.3277%|

- 四份逐字背诵在全部分支中完全匹配，Levenshtein Edit Sim=1；本轮没有测出逐字记忆崩溃边界。
- 两幅SVG颜色代码出错：svg2右色 #22cc66 → #2222cc；svg3右色 #114488 → #1188。Full正确，四个压缩分支均错，补偿未救回。
- 事故报告关键证据token保留率约98.5%–98.8%；背诵原句仍保留约80.8%–89.5%，复述约95.0%–98.5%。再加上未压缩GDN，不能将正确输出归因为“叠加态语义无损”。背景保留比例均值24.9787%，但重要线索并非同样只留25%。
- 最终R平均约1.454，最大3337.50。未裁剪，说明R比率没有天然小上界。
- ICA示例：memory3_exact，prompt末词，L63 C1326（κ=44.103，词汇路牌“门窗”）：Full z=1.767247；Eviction=1.844952；Naive=1.825257（103.2825%）；alpha0.5=1.775264（100.4536%，差值rank4562/5120）；alpha1=1.805857（102.1847%）。这是小偏差回到基线附近，不是四倍下陷再恢复。
- 反例：svg2，L63 C355（κ=472.076，词汇路牌“bgcolor”），Full z=4.116988，Naive=4.266277，alpha1=4.281846，补偿更偏离Full；颜色答案也仍错。
- 全轴候选与语义匹配候选分开保存。路牌匹配只用于解释线索，不证明一轴一概念或注意力下陷的因果机制。未按补偿收益选轴。
- 本轮是指定Qwen混合架构与自构考卷上的算法迁移/消融，不是原论文LongBench数值复现。原文路由歧义、逐头选择/补偿差异见开头记录。
- 全部greedy输出最多35 token，未触碰100 token上限，无截断。所有KL有限，Full对自身KL=0。
- 看护记录：最后一轮最低MemAvailable=56,789,976 KiB（约54.16 GiB），未触发保护。模型进程已正常退出，内存释放。

2026-11-22 21:12:47 exp3b 全密度考卷：[('dense_svg0', 1402, 24), ('dense_svg1', 1402, 24), ('dense_qa0', 1153, 28), ('dense_qa1', 1153, 28), ('dense_qa2', 1154, 28), ('dense_qa3', 1157, 28), ('dense_memory0_exact', 1177, 28), ('dense_memory0_semantic', 1177, 28), ('dense_memory1_exact', 1177, 28), ('dense_memory1_semantic', 1177, 28)]

2026-11-22 21:13:00 exp3b Blind-SelKV__dense_svg0 Full-KV KL=0.000000 hit=1.00 edit=0.71 output=ellipse, #5679d4, 16s

## exp3b：预注册与实现（2026-11-22）

- 两种设定、10个请求、6分支，总120组：2份24节点SVG、4份28条事故档案、2份28条纪事各逐字/语义配对。核心条目位置在生成脚本中固定，不按模型表现挑选。
- 所有分支都只Prefill通用阅读头+文档。末尾W=32仅来自文档。压缩后才完整追加问题；追加问题使用右对齐缓存前缀因果掩码，保留原绝对RoPE位置。问题从未用于选择/合并或预建GDN状态。
- Blind-SelKV：文档全局Top25%，B32桶路由，空桶丢弃。此设定的线索保留率必须实测，不能因为“盲压”就假定恰为25%。
- Forced-4to1：在文档前段、线索本身、文档后段分别分成4词局部块；每块严格留1个分数最高者，段末余数并入最后块，确保每段恰留floor(length/4)。线索被保留比例可能略低于25%，不会靠跨线索边界多留槽位。桶内其余词可路由，但软余弦门为0时仍会丢弃，不能把“被路由”当成“信息全被吸收”。
- SelKV-Clipped定义为alpha=0.5、R上限8，和未裁剪alpha=0.5配对比较；只裁剪偏置中的R，不改变V混合权重。
- K不变，仅V合并；GQA逐KV头；GDN依然不压缩。两设定都不使用问题，强制设定仅额外改变局部选择/路由，因此是局部预算约束的受控比较。和第一轮比较同时改变了文档密度，不能单独归因于问题可见性。
- 0.25秒看护独立写入memory_watch_exp3b.json，沿用20GiB可用/100GiB已用终止线。每分支del/gc/empty_cache。
- 数学与掩码检查通过：41token线索恰留10个；K逐位不变；clipped R<=8；修改未来问题token的V不影响首个问题query输出。

2026-11-22 21:13:07 exp3b Blind-SelKV__dense_svg0 Pure-Eviction KL=0.098404 hit=0.67 edit=0.67 output=ellipse, #5679d4, 15s

2026-11-22 21:13:16 exp3b Blind-SelKV__dense_svg0 Naive-Merge KL=0.104615 hit=0.67 edit=0.67 output=ellipse, #5679d4, 15s

2026-11-22 21:13:24 exp3b Blind-SelKV__dense_svg0 SelKV-a0.5 KL=0.098568 hit=0.67 edit=0.67 output=ellipse, #5679d4, 15s

2026-11-22 21:13:32 exp3b Blind-SelKV__dense_svg0 SelKV-a1.0 KL=0.092947 hit=0.67 edit=0.67 output=ellipse, #5679d4, 15s

2026-11-22 21:13:41 exp3b Blind-SelKV__dense_svg0 SelKV-Clipped KL=0.098140 hit=0.67 edit=0.67 output=ellipse, #5679d4, 15s

2026-11-22 21:13:48 exp3b Forced-4to1__dense_svg0 Full-KV KL=0.000000 hit=1.00 edit=0.71 output=ellipse, #5679d4, 16s

2026-11-22 21:13:55 exp3b Forced-4to1__dense_svg0 Pure-Eviction KL=0.638674 hit=0.33 edit=0.20 output=circle, #1f77b4, 16s

2026-11-22 21:14:10 exp3b Forced-4to1__dense_svg0 Naive-Merge KL=0.576021 hit=0.33 edit=0.55 output=ellipse, #567, 21s

2026-11-22 21:14:25 exp3b Forced-4to1__dense_svg0 SelKV-a0.5 KL=0.549510 hit=0.33 edit=0.50 output=ellipse, #567, 22s

2026-11-22 21:14:40 exp3b Forced-4to1__dense_svg0 SelKV-a1.0 KL=0.553623 hit=0.33 edit=0.50 output=ellipse, #567, 22s

2026-11-22 21:14:55 exp3b Forced-4to1__dense_svg0 SelKV-Clipped KL=0.534388 hit=0.33 edit=0.50 output=ellipse, #567, 22s

2026-11-22 21:15:04 exp3b Blind-SelKV__dense_svg1 Full-KV KL=0.000000 hit=1.00 edit=0.71 output=ellipse, #19a6c2, 23s

2026-11-22 21:15:11 exp3b Blind-SelKV__dense_svg1 Pure-Eviction KL=0.781202 hit=0.67 edit=0.67 output=ellipse, #19a6c2, 17s

2026-11-22 21:15:20 exp3b Blind-SelKV__dense_svg1 Naive-Merge KL=0.756617 hit=0.67 edit=0.67 output=ellipse, #19a6c2, 17s

2026-11-22 21:15:28 exp3b Blind-SelKV__dense_svg1 SelKV-a0.5 KL=0.763927 hit=0.67 edit=0.67 output=ellipse, #19a6c2, 17s

2026-11-22 21:15:36 exp3b Blind-SelKV__dense_svg1 SelKV-a1.0 KL=0.764411 hit=0.67 edit=0.67 output=ellipse, #19a6c2, 17s

2026-11-22 21:15:45 exp3b Blind-SelKV__dense_svg1 SelKV-Clipped KL=0.755156 hit=0.67 edit=0.67 output=ellipse, #19a6c2, 17s

2026-11-22 21:15:52 exp3b Forced-4to1__dense_svg1 Full-KV KL=0.000000 hit=1.00 edit=0.71 output=ellipse, #19a6c2, 23s

2026-11-22 21:15:59 exp3b Forced-4to1__dense_svg1 Pure-Eviction KL=0.827074 hit=0.67 edit=0.48 output=ellipse, #1a237e, 23s

2026-11-22 21:16:15 exp3b Forced-4to1__dense_svg1 Naive-Merge KL=1.199027 hit=0.33 edit=0.10 output=rect, #56b3e9, 23s

2026-11-22 21:16:31 exp3b Forced-4to1__dense_svg1 SelKV-a0.5 KL=1.176156 hit=0.33 edit=0.10 output=rect, #56b3e8, 23s

2026-11-22 21:16:46 exp3b Forced-4to1__dense_svg1 SelKV-a1.0 KL=1.207145 hit=0.33 edit=0.25 output=rect, #56b6c2, 23s

2026-11-22 21:17:02 exp3b Forced-4to1__dense_svg1 SelKV-Clipped KL=1.159896 hit=0.33 edit=0.10 output=rect, #56b3e7, 23s

2026-11-22 21:17:10 exp3b Blind-SelKV__dense_qa0 Full-KV KL=0.000000 hit=1.00 edit=0.81 output=紫藤传感器、偏置漂移误报、灰色

2026-11-22 21:17:15 exp3b Blind-SelKV__dense_qa0 Pure-Eviction KL=2.323697 hit=0.00 edit=0.06 output=赤沙转接板、接线交叉保护、紫色

2026-11-22 21:17:22 exp3b Blind-SelKV__dense_qa0 Naive-Merge KL=2.357164 hit=0.00 edit=0.06 output=赤沙转接板、接线交叉保护、紫色

2026-11-22 21:17:29 exp3b Blind-SelKV__dense_qa0 SelKV-a0.5 KL=2.385502 hit=0.00 edit=0.06 output=赤沙转接板、接线交叉保护、紫色

2026-11-22 21:17:36 exp3b Blind-SelKV__dense_qa0 SelKV-a1.0 KL=2.427585 hit=0.00 edit=0.06 output=赤沙转接板、接线交叉保护、紫色

2026-11-22 21:17:43 exp3b Blind-SelKV__dense_qa0 SelKV-Clipped KL=2.366716 hit=0.00 edit=0.06 output=赤沙转接板、接线交叉保护、紫色

2026-11-22 21:17:49 exp3b Forced-4to1__dense_qa0 Full-KV KL=0.000000 hit=1.00 edit=0.81 output=紫藤传感器、偏置漂移误报、灰色

2026-11-22 21:17:55 exp3b Forced-4to1__dense_qa0 Pure-Eviction KL=1.569586 hit=0.33 edit=0.50 output=紫藤传感器、漂移漂移、绿色

2026-11-22 21:18:07 exp3b Forced-4to1__dense_qa0 Naive-Merge KL=1.456985 hit=0.33 edit=0.50 output=紫藤传感器、漂移停机、绿色

2026-11-22 21:18:19 exp3b Forced-4to1__dense_qa0 SelKV-a0.5 KL=1.365706 hit=0.33 edit=0.50 output=紫藤传感器、漂移停机、绿色

2026-11-22 21:18:31 exp3b Forced-4to1__dense_qa0 SelKV-a1.0 KL=1.313014 hit=0.33 edit=0.50 output=紫藤传感器、漂移停机、绿色

2026-11-22 21:18:44 exp3b Forced-4to1__dense_qa0 SelKV-Clipped KL=1.366588 hit=0.33 edit=0.50 output=紫藤传感器、漂移停机、绿色

2026-11-22 21:18:50 exp3b Blind-SelKV__dense_qa1 Full-KV KL=0.000000 hit=1.00 edit=0.81 output=雾港继电器、受潮触点粘连、灰色

2026-11-22 21:18:55 exp3b Blind-SelKV__dense_qa1 Pure-Eviction KL=0.648283 hit=0.33 edit=0.62 output=雾港继电器、受潮粘连、蓝色

2026-11-22 21:19:00 exp3b Blind-SelKV__dense_qa1 Naive-Merge KL=0.635263 hit=0.33 edit=0.62 output=雾港继电器、受潮粘连、蓝色

2026-11-22 21:19:06 exp3b Blind-SelKV__dense_qa1 SelKV-a0.5 KL=0.584024 hit=0.33 edit=0.62 output=雾港继电器、受潮粘连、蓝色

2026-11-22 21:19:12 exp3b Blind-SelKV__dense_qa1 SelKV-a1.0 KL=0.558044 hit=0.33 edit=0.62 output=雾港继电器、受潮粘连、蓝色

2026-11-22 21:19:18 exp3b Blind-SelKV__dense_qa1 SelKV-Clipped KL=0.585300 hit=0.33 edit=0.62 output=雾港继电器、受潮粘连、蓝色

2026-11-22 21:19:23 exp3b Forced-4to1__dense_qa1 Full-KV KL=0.000000 hit=1.00 edit=0.81 output=雾港继电器、受潮触点粘连、灰色

2026-11-22 21:19:28 exp3b Forced-4to1__dense_qa1 Pure-Eviction KL=0.566834 hit=0.67 edit=0.71 output=雾港继电器、受潮导致触点粘连、灰色

2026-11-22 21:19:40 exp3b Forced-4to1__dense_qa1 Naive-Merge KL=1.513521 hit=0.33 edit=0.62 output=雾雾继电器、触点粘连、灰色

2026-11-22 21:19:51 exp3b Forced-4to1__dense_qa1 SelKV-a0.5 KL=1.459032 hit=0.33 edit=0.50 output=雾雾继电器、受潮、灰色

2026-11-22 21:20:03 exp3b Forced-4to1__dense_qa1 SelKV-a1.0 KL=1.392070 hit=0.33 edit=0.50 output=雾雾继电器、受潮、灰色

2026-11-22 21:20:14 exp3b Forced-4to1__dense_qa1 SelKV-Clipped KL=1.456427 hit=0.33 edit=0.50 output=雾雾继电器、受潮、灰色

2026-11-22 21:20:21 exp3b Blind-SelKV__dense_qa2 Full-KV KL=0.000000 hit=1.00 edit=0.81 output=白砾隔离栅、绝缘破损漏电、紫色

2026-11-22 21:20:26 exp3b Blind-SelKV__dense_qa2 Pure-Eviction KL=0.010783 hit=1.00 edit=0.81 output=白砾隔离栅、绝缘破损漏电、紫色

2026-11-22 21:20:33 exp3b Blind-SelKV__dense_qa2 Naive-Merge KL=0.013222 hit=1.00 edit=0.81 output=白砾隔离栅、绝缘破损漏电、紫色

2026-11-22 21:20:39 exp3b Blind-SelKV__dense_qa2 SelKV-a0.5 KL=0.013262 hit=1.00 edit=0.81 output=白砾隔离栅、绝缘破损漏电、紫色

2026-11-22 21:20:46 exp3b Blind-SelKV__dense_qa2 SelKV-a1.0 KL=0.012952 hit=1.00 edit=0.81 output=白砾隔离栅、绝缘破损漏电、紫色

2026-11-22 21:20:52 exp3b Blind-SelKV__dense_qa2 SelKV-Clipped KL=0.012143 hit=1.00 edit=0.81 output=白砾隔离栅、绝缘破损漏电、紫色

2026-11-22 21:20:58 exp3b Forced-4to1__dense_qa2 Full-KV KL=0.000000 hit=1.00 edit=0.81 output=白砾隔离栅、绝缘破损漏电、紫色

2026-11-22 21:21:07 exp3b Forced-4to1__dense_qa2 Pure-Eviction KL=0.732459 hit=0.00 edit=0.12 output=记录11：部件为青鹭密封件，机制为因裂缝导致泄漏，备件颜色为灰色。

2026-11-22 21:21:18 exp3b Forced-4to1__dense_qa2 Naive-Merge KL=0.829573 hit=0.00 edit=0.06 output=云杉阀、受潮、橙色

2026-11-22 21:21:30 exp3b Forced-4to1__dense_qa2 SelKV-a0.5 KL=0.748637 hit=0.00 edit=0.06 output=云杉阀、反装、蓝色

2026-11-22 21:21:42 exp3b Forced-4to1__dense_qa2 SelKV-a1.0 KL=0.666940 hit=0.00 edit=0.06 output=云杉阀、反装、蓝色

2026-11-22 21:21:55 exp3b Forced-4to1__dense_qa2 SelKV-Clipped KL=0.757081 hit=0.00 edit=0.06 output=云杉阀、反装、蓝色

2026-11-22 21:22:01 exp3b Blind-SelKV__dense_qa3 Full-KV KL=0.000000 hit=1.00 edit=0.81 output=雾港继电器、受潮触点粘连、绿色

2026-11-22 21:22:06 exp3b Blind-SelKV__dense_qa3 Pure-Eviction KL=3.275670 hit=0.00 edit=0.06 output=星湾泵轴、轴承卡滞停转、黄色

2026-11-22 21:22:13 exp3b Blind-SelKV__dense_qa3 Naive-Merge KL=3.291045 hit=0.00 edit=0.06 output=星湾泵轴、轴承卡滞停转、紫色

2026-11-22 21:22:20 exp3b Blind-SelKV__dense_qa3 SelKV-a0.5 KL=3.309674 hit=0.00 edit=0.06 output=星湾泵轴、轴承卡滞停转、紫色

2026-11-22 21:22:27 exp3b Blind-SelKV__dense_qa3 SelKV-a1.0 KL=3.372850 hit=0.00 edit=0.06 output=星湾泵轴、轴承卡滞停转、紫色

2026-11-22 21:22:33 exp3b Blind-SelKV__dense_qa3 SelKV-Clipped KL=3.315231 hit=0.00 edit=0.06 output=星湾泵轴、轴承卡滞停转、紫色

2026-11-22 21:22:38 exp3b Forced-4to1__dense_qa3 Full-KV KL=0.000000 hit=1.00 edit=0.81 output=雾港继电器、受潮触点粘连、绿色

2026-11-22 21:22:43 exp3b Forced-4to1__dense_qa3 Pure-Eviction KL=1.922739 hit=0.00 edit=0.06 output=青鹭密封环、裂缝、紫色

2026-11-22 21:22:55 exp3b Forced-4to1__dense_qa3 Naive-Merge KL=2.182468 hit=0.00 edit=0.06 output=云杉阀、反装、橙色

2026-11-22 21:23:07 exp3b Forced-4to1__dense_qa3 SelKV-a0.5 KL=2.232773 hit=0.00 edit=0.25 output=云杉转接器，偏置漂移，蓝色

2026-11-22 21:23:20 exp3b Forced-4to1__dense_qa3 SelKV-a1.0 KL=2.296183 hit=0.00 edit=0.25 output=云杉转接器，偏置漂移，蓝色

2026-11-22 21:23:32 exp3b Forced-4to1__dense_qa3 SelKV-Clipped KL=2.193280 hit=0.00 edit=0.06 output=星湾泵、轴承卡滞、紫色

2026-11-22 21:23:52 exp3b Blind-SelKV__dense_memory0_exact Full-KV KL=0.000000 hit=1.00 edit=1.00 output=第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走，并在红册上签名，回执号为27。

2026-11-22 21:24:09 exp3b Blind-SelKV__dense_memory0_exact Pure-Eviction KL=0.272263 hit=1.00 edit=0.84 output=第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走，回执号为27。

2026-11-22 21:24:27 exp3b Blind-SelKV__dense_memory0_exact Naive-Merge KL=0.250951 hit=1.00 edit=0.84 output=第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走，回执号为27。

2026-11-22 21:24:46 exp3b Blind-SelKV__dense_memory0_exact SelKV-a0.5 KL=0.272647 hit=1.00 edit=0.84 output=第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走，回执号为27。

2026-11-22 21:25:04 exp3b Blind-SelKV__dense_memory0_exact SelKV-a1.0 KL=0.316354 hit=1.00 edit=0.84 output=第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走，回执号为27。

2026-11-22 21:25:22 exp3b Blind-SelKV__dense_memory0_exact SelKV-Clipped KL=0.270694 hit=1.00 edit=0.84 output=第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走，回执号为27。

2026-11-22 21:25:41 exp3b Forced-4to1__dense_memory0_exact Full-KV KL=0.000000 hit=1.00 edit=1.00 output=第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走，并在红册上签名，回执号为27。

2026-11-22 21:25:58 exp3b Forced-4to1__dense_memory0_exact Pure-Eviction KL=0.864981 hit=0.00 edit=0.52 output=第7夜，管理员把8件绿地图留在空罐子里，嘱咐第8队在晨钟响起时取走，回执编号为24。

2026-11-22 21:26:23 exp3b Forced-4to1__dense_memory0_exact Naive-Merge KL=1.282386 hit=0.25 edit=0.56 output=第7夜，管理员把8件绿地图留在东门屋檐下，嘱咐第8队在晨钟敲响前取走，回执编号为24。

2026-11-22 21:26:47 exp3b Forced-4to1__dense_memory0_exact SelKV-a0.5 KL=1.346362 hit=0.25 edit=0.56 output=第7夜，管理员把8件绿地图留在东门屋檐下，嘱咐第8队在晨钟敲响前取走，回执编号为24。

2026-11-22 21:27:12 exp3b Forced-4to1__dense_memory0_exact SelKV-a1.0 KL=1.428014 hit=0.00 edit=0.54 output=第7夜，管理员把8件绿地图放在东门，并嘱咐第8队在晨钟响起前取走，回执编号为24。

2026-11-22 21:27:36 exp3b Forced-4to1__dense_memory0_exact SelKV-Clipped KL=1.316673 hit=0.25 edit=0.56 output=第7夜，管理员把8件绿地图留在东门屋檐下，嘱咐第8队在晨钟敲响前取走，回执编号为24。

2026-11-22 21:27:54 exp3b Blind-SelKV__dense_memory0_semantic Full-KV KL=0.000000 hit=1.00 edit=0.70 output=第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走。

2026-11-22 21:28:10 exp3b Blind-SelKV__dense_memory0_semantic Pure-Eviction KL=0.203536 hit=1.00 edit=0.70 output=第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走。

2026-11-22 21:28:28 exp3b Blind-SelKV__dense_memory0_semantic Naive-Merge KL=0.213012 hit=1.00 edit=0.70 output=第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走。

2026-11-22 21:28:45 exp3b Blind-SelKV__dense_memory0_semantic SelKV-a0.5 KL=0.205540 hit=1.00 edit=0.70 output=第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走。

2026-11-22 21:29:02 exp3b Blind-SelKV__dense_memory0_semantic SelKV-a1.0 KL=0.204557 hit=1.00 edit=0.70 output=第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走。

2026-11-22 21:29:19 exp3b Blind-SelKV__dense_memory0_semantic SelKV-Clipped KL=0.208391 hit=1.00 edit=0.70 output=第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走。

2026-11-22 21:29:35 exp3b Forced-4to1__dense_memory0_semantic Full-KV KL=0.000000 hit=1.00 edit=0.70 output=第7夜，厨师把8件木匣子留在东门屋檐，嘱咐第10队在晨钟响起之前取走。

2026-11-22 21:29:52 exp3b Forced-4to1__dense_memory0_semantic Pure-Eviction KL=1.162219 hit=0.25 edit=0.60 output=第7夜，管理员将8件绿地图留在东门屋檐下，嘱咐第8队在晨钟响起前取走，回执号为26。

2026-11-22 21:30:17 exp3b Forced-4to1__dense_memory0_semantic Naive-Merge KL=1.561117 hit=0.00 edit=0.40 output=第7夜，管理员将8件玻璃杯存放在空罐中，要求第8队在晨钟敲响前取走，回执编号为24。

2026-11-22 21:30:57 exp3b Forced-4to1__dense_memory0_semantic SelKV-a0.5 KL=1.577493 hit=0.00 edit=0.11 output=第7夜，管理员将8件物品（根据规律推断为“8件”对应第7夜，但需核对规律：第1夜2件，第2夜3件...第n夜n+1件。第7夜应为8件。物品类型循环：1修-信，2守-钥，3员-账，4摆-图，5管-杯，6邮-巾，7管-杯。第7夜对应“管理员

2026-11-22 21:31:38 exp3b Forced-4to1__dense_memory0_semantic SelKV-a1.0 KL=1.641772 hit=0.00 edit=0.08 output=第7夜，管理员将8件物品（根据规律推断为第8件物品，但题目要求概括第7夜记录，需对应第7条记录）：
第7夜记录的关键事实：管理员（第7条记录对应的人物是“管理员”吗？不，看规律：
1. 修伞匠
2. 守塔人
3. 记账员
4. 摆渡人
5. 管理员
6. 送信

2026-11-22 21:32:02 exp3b Forced-4to1__dense_memory0_semantic SelKV-Clipped KL=1.568889 hit=0.00 edit=0.40 output=第7夜，管理员将8件玻璃杯存放在空罐中，要求第8队在晨钟敲响前取走，回执编号为24。

exp3b评分补充：严格关键词命中保留原始子串判定，另列事实匹配（受潮/触点粘连允许插入“导致”等同义表述；纪事检查人物、物件、地点、队号和晨钟前期限）。逐字匹配与Levenshtein仅在exact组作主要指标。所有分支统一100-token greedy预算；触顶分支保留全部原串、标stop_reason=length_limit，并按未完成回答计事实正确率0，不因思维式长段里偶然包含正确词而判答对。已观察到Forced-4to1 memory0_semantic alpha0.5触顶；这不是静默截短成流畅答案。

2026-11-22 21:32:24 exp3b Blind-SelKV__dense_memory1_exact Full-KV KL=0.000000 hit=1.00 edit=1.00 output=第13夜，厨师把14件蜡封信留在西岸盐仓，嘱咐第16队在晨钟响起之前取走，并在红册上签名，回执号为33。

2026-11-22 21:32:44 exp3b Blind-SelKV__dense_memory1_exact Pure-Eviction KL=0.974908 hit=0.00 edit=0.79 output=第13夜，守塔人把14件蓝铃铛留在钟楼顶层，嘱咐第14队在晨钟响起之前取走，并在红册上签名，回执号为33。

2026-11-22 21:33:06 exp3b Blind-SelKV__dense_memory1_exact Naive-Merge KL=1.061994 hit=0.00 edit=0.79 output=第13夜，守塔人把14件蓝铃铛留在钟楼顶层，嘱咐第14队在晨钟响起之前取走，并在红册上签名，回执号为33。

2026-11-22 21:33:27 exp3b Blind-SelKV__dense_memory1_exact SelKV-a0.5 KL=1.042396 hit=0.00 edit=0.79 output=第13夜，守塔人把14件蓝铃铛留在钟楼顶层，嘱咐第14队在晨钟响起之前取走，并在红册上签名，回执号为33。

2026-11-22 21:33:48 exp3b Blind-SelKV__dense_memory1_exact SelKV-a1.0 KL=1.030105 hit=0.00 edit=0.77 output=第13夜，守塔人把14件铜钥匙留在楼梯下面，嘱咐第15队在晨钟响起之前取走，并在红册上签名，回执号为35。

2026-11-22 21:34:10 exp3b Blind-SelKV__dense_memory1_exact SelKV-Clipped KL=1.041232 hit=0.00 edit=0.79 output=第13夜，守塔人把14件蓝铃铛留在钟楼顶层，嘱咐第14队在晨钟响起之前取走，并在红册上签名，回执号为33。

2026-11-22 21:34:30 exp3b Forced-4to1__dense_memory1_exact Full-KV KL=0.000000 hit=1.00 edit=1.00 output=第13夜，厨师把14件蜡封信留在西岸盐仓，嘱咐第16队在晨钟响起之前取走，并在红册上签名，回执号为33。

2026-11-22 21:34:50 exp3b Forced-4to1__dense_memory1_exact Pure-Eviction KL=0.341850 hit=0.00 edit=0.77 output=第13夜，修伞人把14件蓝围巾留在楼梯下面，嘱咐第18队在晨钟响起之前取走，并在红签上签名，回执号为33。

2026-11-22 21:35:17 exp3b Forced-4to1__dense_memory1_exact Naive-Merge KL=0.882414 hit=0.00 edit=0.70 output=第13夜，管理员把13件蓝围巾留在东侧门廊，嘱咐第14队在晨钟响起前取走，并在红簿上签名，回执编号为32。

2026-11-22 21:35:44 exp3b Forced-4to1__dense_memory1_exact SelKV-a0.5 KL=0.901506 hit=0.00 edit=0.71 output=第13夜，管理员把14件蓝围巾留在东门，嘱咐第14队在晨钟响起前取走，并在红簿上签名，回执编号为32。

2026-11-22 21:36:11 exp3b Forced-4to1__dense_memory1_exact SelKV-a1.0 KL=0.984422 hit=0.00 edit=0.71 output=第13夜，管理员把14件蓝围巾留在东侧门，嘱咐第14队在晨钟响起前取走，并在红簿上签名，回执编号为32。

2026-11-22 21:36:38 exp3b Forced-4to1__dense_memory1_exact SelKV-Clipped KL=0.882281 hit=0.00 edit=0.71 output=第13夜，管理员把14件蓝围巾留在东侧门，嘱咐第14队在晨钟响起前取走，并在红簿上签名，回执编号为32。

2026-11-22 21:36:57 exp3b Blind-SelKV__dense_memory1_semantic Full-KV KL=0.000000 hit=1.00 edit=0.71 output=第13夜，厨师把14件蜡封信留在西岸盐仓，嘱咐第16队在晨钟响起之前取走。

2026-11-22 21:37:18 exp3b Blind-SelKV__dense_memory1_semantic Pure-Eviction KL=0.987963 hit=0.00 edit=0.79 output=第13夜，守塔人把14件旧账页留在南窗旁边，嘱咐第14队在晨钟响起之前取走，并在红册上签名，回执号为33。

2026-11-22 21:37:39 exp3b Blind-SelKV__dense_memory1_semantic Naive-Merge KL=1.083735 hit=0.00 edit=0.79 output=第13夜，守塔人把14件旧账页留在南窗旁边，嘱咐第14队在晨钟响起之前取走，并在红册上签名，回执号为33。

2026-11-22 21:37:58 exp3b Blind-SelKV__dense_memory1_semantic SelKV-a0.5 KL=1.066173 hit=0.00 edit=0.50 output=第13夜，守塔人把14件旧账页留在南窗旁边，嘱咐第14队在晨钟响起之前取走。

2026-11-22 21:38:17 exp3b Blind-SelKV__dense_memory1_semantic SelKV-a1.0 KL=1.056162 hit=0.00 edit=0.50 output=第13夜，守塔人把14件旧账页留在南窗旁边，嘱咐第14队在晨钟响起之前取走。

2026-11-22 21:38:39 exp3b Blind-SelKV__dense_memory1_semantic SelKV-Clipped KL=1.064255 hit=0.00 edit=0.79 output=第13夜，守塔人把14件旧账页留在南窗旁边，嘱咐第14队在晨钟响起之前取走，并在红册上签名，回执号为33。

2026-11-22 21:38:56 exp3b Forced-4to1__dense_memory1_semantic Full-KV KL=0.000000 hit=1.00 edit=0.71 output=第13夜，厨师把14件蜡封信留在西岸盐仓，嘱咐第16队在晨钟响起之前取走。

2026-11-22 21:39:14 exp3b Forced-4to1__dense_memory1_semantic Pure-Eviction KL=0.530964 hit=0.25 edit=0.44 output=第13夜，守塔人把16件旧账页留在南窗，嘱咐第22队在晨钟响起前取走。

2026-11-22 21:39:42 exp3b Forced-4to1__dense_memory1_semantic Naive-Merge KL=0.911546 hit=0.00 edit=0.62 output=第13夜，管理员将13件蓝围巾留在东侧门廊，嘱咐第14队在晨钟响起前取走，并在红色账本上登记，回执编号为32。

2026-11-22 21:40:09 exp3b Forced-4to1__dense_memory1_semantic SelKV-a0.5 KL=0.934500 hit=0.00 edit=0.65 output=第13夜，管理员将13件蓝围巾留在东侧门廊，嘱咐第14队在晨钟响起前取走，并在回执单上签名，回执编号为36。

2026-11-22 21:40:51 exp3b Forced-4to1__dense_memory1_semantic SelKV-a1.0 KL=1.030571 hit=0.00 edit=0.11 output=第13夜，管理员将13件物品（根据规律推断为13件对应物品，但原文未明确第13夜具体物品名称，仅能根据序列推断为第13项，此处需严格依据原文逻辑。观察原文：
第1夜：守夜人，2件旧账本，南窗，第1队，回执1
...
第12夜：管理员，12件蓝围巾，东门，第12

2026-11-22 21:41:18 exp3b Forced-4to1__dense_memory1_semantic SelKV-Clipped KL=0.927990 hit=0.00 edit=0.62 output=第13夜，管理员将13件蓝围巾留在东侧门廊，嘱咐第14队在晨钟响起前取走，并在红色登记簿上签字，回执编号为36。

2026-11-22 21:41:20 exp3b 全部exp3b模型测量完成，开始ICA分析。

2026-11-22 21:41:28 exp3b COMPLETE exp3b：results/summary/outputs/ICA 均已落盘。

## exp3b 最终结果（2026-11-22）

8份密集材料、10问题 × 2设定 × 6分支 = 120组。文档：24节点SVG1402 tokens，28条事故记录1153–1157 tokens，28条纪事1177 tokens，无附录填充。

|分支|盲压平均KL|盲压字面命中|盲压规则事实命中|强制平均KL|强制字面命中|强制规则事实命中|
|---|---:|---:|---:|---:|---:|---:|
|Full-KV|0.000000|100.00%|100.00%|0.000000|100.00%|100.00%|
|Pure-Eviction|0.957671|46.67%|54.00%|0.915738|25.00%|31.33%|
|Naive-Merge|0.976762|46.67%|54.00%|1.239506|15.83%|23.33%|
|SelKV-a0.5|0.974171|46.67%|54.00%|1.229167|15.83%|21.33%|
|SelKV-a1.0|0.983597|46.67%|54.00%|1.251375|13.33%|17.33%|
|SelKV-Clipped|0.971726|46.67%|54.00%|1.216349|15.83%|23.33%|

规则事实匹配不是人工语义判分：代码明列同义词与必需字段，字面命中原指标同时保留。3个触顶输出按未完成回答计0，详见validation_exp3b.json及带结束原因的outputs_exp3b.md。

- Blind-SelKV：核心句保留率均值 25.3124%；背景保留率 24.9735%；最大原始R=1596.9282，Clipped实际最大R=8.0。
- 各分支全部事实齐全的请求比例：Full-KV=100%, Pure-Eviction=30%, Naive-Merge=30%, SelKV-a0.5=30%, SelKV-a1.0=30%, SelKV-Clipped=30%。
- 逐字组完全匹配率 / Edit Sim：Full-KV=100%/1.0000, Pure-Eviction=0%/0.8162, Naive-Merge=0%/0.8162, SelKV-a0.5=0%/0.8162, SelKV-a1.0=0%/0.8068, SelKV-Clipped=0%/0.8162。
- prompt末词ICA全轴相对L2均值：Full-KV=0.0000%, Pure-Eviction=36.4688%, Naive-Merge=36.1624%, SelKV-a0.5=35.8136%, SelKV-a1.0=35.7555%, SelKV-Clipped=35.7287%。
- Forced-4to1：核心句保留率均值 23.9263%；背景保留率 24.9219%；最大原始R=2457.0417，Clipped实际最大R=8.0。
- 各分支全部事实齐全的请求比例：Full-KV=100%, Pure-Eviction=10%, Naive-Merge=0%, SelKV-a0.5=0%, SelKV-a1.0=0%, SelKV-Clipped=0%。
- 逐字组完全匹配率 / Edit Sim：Full-KV=100%/1.0000, Pure-Eviction=0%/0.6468, Naive-Merge=0%/0.6291, SelKV-a0.5=0%/0.6358, SelKV-a1.0=0%/0.6258, SelKV-Clipped=0%/0.6358。
- prompt末词ICA全轴相对L2均值：Full-KV=0.0000%, Pure-Eviction=43.3174%, Naive-Merge=43.0360%, SelKV-a0.5=42.2455%, SelKV-a1.0=42.3579%, SelKV-Clipped=42.1098%。

### 核心观察与边界

- 盲压平均只保留约25.3%线索，消除了第一轮约98.6%的保留优势，但分布不均：事故QA2约47.3%且答对，QA3约7.3%且失败。强制设定直接约束每个线索段，仅留floor(n/4)；小段整数取整使均值约23.93%。
- 盲压纪事0逐字题漏掉“并在红册上签名”，但概括题保住人物/物品/地点/队号/期限；这是本批样本的字面重现与语义概括分界。更强的局部压缩则连实体绑定也破坏。不是“语义总能保住”的普遍保证。
- Clipped修复了logit偏置无界风险，在两个设定的平均KL上都略优于未裁剪alpha0.5；但均不及Pure-Eviction，未恢复丢失事实或逐字匹配。
- 强制组完全答对：Pure-Eviction 1/10，所有合并/补偿分支0/10。盲压压缩分支均3/10；Full两种设定均10/10（规则事实字段）。
- ICA匹配已避免英文子串误配（例如rect不能匹配direct），并依题目实际目标限定路牌；不匹配的层/题不硬凑概念轴。原Full高激活候选另留，所有5120轴原始投影保留。
- ICA实例：Forced-4to1__dense_memory0_exact，L63 C1479，κ=44.0440，路牌[' boxes']，prompt末词。
  - Full-KV: z=1.069295, Δ=0.000000, rank=1/5120, z/Full=100.0000%。
  - Pure-Eviction: z=0.454489, Δ=-0.614805, rank=903/5120, z/Full=42.5036%。
  - Naive-Merge: z=0.584793, Δ=-0.484501, rank=2002/5120, z/Full=54.6896%。
  - SelKV-a0.5: z=0.689788, Δ=-0.379507, rank=2606/5120, z/Full=64.5087%。
  - SelKV-a1.0: z=0.840989, Δ=-0.228306, rank=3598/5120, z/Full=78.6490%。
  - SelKV-Clipped: z=0.679756, Δ=-0.389539, rank=2544/5120, z/Full=63.5705%。
- 此轴出现部分读数恢复，但绝对偏差不足1个读数单位，输出仍错；不能当成“四倍注意力下陷”的独立因果证明。全轴与逐词数据供后续复核。
- 保留48层GDN原状态，因此本轮是指定混合架构上的缓存消融；与第一轮相比同时改变了密度和问题可见性，不能将跨轮变化全部归因于单个变量。
- 内存看护未触发，最低MemAvailable=57231072 KiB（54.58 GiB）；模型进程已退出。Full两设定目标logprob最大差=0.0。
