# DevHistory

## 2026-12-04：真机实验

26 条生成与对应两阶段表达重建，另有数值基线和固定前缀审计。10 条正常 EOS，16 条达到长度上限。完整结论与局限见 REPORT.md；没有把截断结果写成完整预测成功。

## 2026-12-04：轻量归档

- 从 `~/work/cellgemma-demo` 迁移到本目录；原目录已移除，无重复副本。
- outputs/（原始 JSON 与 Prompt）、input_*.json、walkthrough_*.csv、日志与水位记录外置到 `~/work/ica-lens-qwen38-27b-v3/experiments/cellgemma_demo_20261204_artifacts/`。67 份原始外置文件的 SHA-256 与迁移前清单完全一致。
- venv 仅保留在外置 runtime/.venv；删除原 __pycache__，Git 内不放运行环境、权重或大文件。原始逐文件 du/字节/SHA 检查保存在外置 original_inventory.json。
- artifact_io.py 统一读写目录；原始文件链接改为可解析的本机外置路径，large_artifacts.json 为 GitHub 读者提供恢复索引。支持 CELLGEMMA_ARTIFACT_ROOT、CELLGEMMA_MODEL_DIR 与 CELLGEMMA_PYTHON。
- run.sh 从新路径跳过已完成推理，完成 CPU 分析、全维数值核验、CSV 与报告重建。未重跑 GPU 模型。
- 新增 model_guard：共享 DGX 模型锁、已有 GPU compute 任务检查、启动至少 40 GiB 可用内存、运行每 0.25 秒检查，低于 20 GiB 退出自身进程。既有原实验 10 秒采样记录保持不变；以后运行采用新保护。
- verify_archive.py 验证体积上限、无软链接/运行环境/缓存、外置哈希、原始文件完整性与报告链接；独立子进程夹具验证锁互斥、低水位拒绝及退出码 73。全部通过。
- 本次提交范围仅此实验目录；父仓仅更新对应 gitlink，不夹带 short 或其他内容。无 Co-Authored-By。
