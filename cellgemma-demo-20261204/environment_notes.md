# 归档后的运行环境

代码在本目录，数据默认在 `~/work/ica-lens-qwen38-27b-v3/experiments/cellgemma_demo_20261204_artifacts/`，可用 `CELLGEMMA_ARTIFACT_ROOT` 覆盖。大文件逐项大小与 SHA-256 见 `large_artifacts.json`。GitHub 不包含这些本机原始数据。

原实验 venv 已移至外置目录的 `runtime/.venv`，不进 Git。`run.sh` 直接使用其中的 Python 解释器，避免搬迁后旧 console-script shebang 的影响；也可通过 `CELLGEMMA_PYTHON` 指定另一套兼容环境。移位的 venv 只用于保留本机已验证的解释器与依赖，不承诺 pip 等旧入口可直接使用。

这套 venv 通过 `cuda_runtime.pth` 只读复用已有 CUDA PyTorch 和系统依赖：

- `~/work/interp-curvature-exp/venv/lib/python3.12/site-packages`
- `~/.local/lib/python3.12/site-packages`
- `/usr/local/lib/python3.12/dist-packages`
- `/usr/lib/python3/dist-packages`

最终版本见 `requirements.txt`、`runtime_versions.json`、`environment.json`。异机需创建自己的环境并安装兼容 CUDA 的 PyTorch；不要直接复制本机 venv。

模型仍在 Hugging Face 缓存；可设 `CELLGEMMA_MODEL_DIR`，或运行 `download.py` 下载固定 snapshot。指针写在外置数据目录的 `model-path.txt`，不会写回 Git 归档目录。

运行 `./run.sh` 会跳过已有的 26 份推理结果，只重新执行 CPU 分析、核验及报告生成。缺失结果才会加载模型；加载前取得共享 `model_guard` 锁并检查已有 GPU compute 进程。启动要求 MemAvailable ≥40 GiB，运行时每 0.25 秒检查，低于 20 GiB 退出自身进程。水位记录以追加模式写到外置目录，避免截断已有日志。

这次归档没有重跑 GPU 实验。新的 0.25 秒保护不追溯为原实验已有配置；原始实验的 10 秒内存采样记录完整保留。
