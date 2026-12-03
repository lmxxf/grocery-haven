# CellGemma 2026-12-04 轻量归档

入口：[实测报告](REPORT.md)。包含两种任务的输入到连续表达重建、六药对照、浓度梯度、名称/结构和均值消融，共 26 份实际生成。

原始数据不在 Git：见 [large_artifacts.json](large_artifacts.json)，默认位于 `~/work/ica-lens-qwen38-27b-v3/experiments/cellgemma_demo_20261204_artifacts/`。该索引提供每个文件的真实路径、字节数与 SHA-256；报告中的外置链接为本机文件链接，GitHub 不托管这些原始数据。迁移到其他机器后可用 `CELLGEMMA_ARTIFACT_ROOT` 指定数据目录，再运行 `build_report.py` 刷新报告链接。

`./run.sh` 自动选择外置 `runtime/.venv/bin/python`（或 `CELLGEMMA_PYTHON`），跳过已有生成结果，执行分析、固定前缀复核、数值核验、报告和索引生成。依赖及替代环境见 [environment_notes.md](environment_notes.md)。只重建报告可用兼容解释器运行 `build_report.py`；重建外置数据之后运行 `artifact_io.py` 更新索引。

`verify_archive.py` 不运行 GPU 模型，只验证 500000 字节上限、原始数据哈希、报告链接，以及模型锁/水位保护。执行时使用 `python -B verify_archive.py`，不生成 `__pycache__`。

模型加载前使用与其他 DGX 实验相同的 `model_guard` 单进程锁，拒绝已有 GPU compute 任务，并启用 0.25 秒内存水位检查。原始实验记录仍按当时配置保留；历史日志和 runtime_versions.json 中旧工作目录属于历史记录，不是当前脚本路径。
