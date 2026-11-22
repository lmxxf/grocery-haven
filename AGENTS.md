# 实验轻量归档交付规范

- 新实验交付前先用du -sh逐文件审查；Git归档单文件不超过500000字节。
- 大JSON、权重、激活、缓存、分布一律放~/work/ica-lens-qwen38-27b-v3/experiments/对应目录；用large_artifacts.json索引，修复读写路径。不要用大文件视图或绝对软链接绕过体积检查。
- 此处只留轻量代码、摘要JSON、输出表、DevHistory和索引；不提交__pycache__。
- 统一内存机器运行大模型须启用0.25秒水位看护和model_guard单进程锁；检查已有任务，避免重复加载和截断活跃日志。
- 完成当前用户授权的实验后，检查scope与体积，定向git add/commit/push；不夹带其他修改、不强推、不加Co-Authored-By。
- 本目录是grocery-haven独立子模块：先推本仓内容，再提交并推父仓库gitlink及用户指定的short文档。
