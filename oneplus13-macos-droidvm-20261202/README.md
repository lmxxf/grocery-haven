# OnePlus 13 上的 macOS 27.2

本目录保存 OnePlus 13 的 DroidVM 接线、k27 构建、IPSW 单容器系统盘和真机验收记录。目标是通过 Gunyah 启动 macOS 27.2 并在 DroidVM 原生显示界面验证桌面。

- [k27 构建报告](logs/wV_k27_build_report.md)
- [IPSW 与 APFS 制盘报告](logs/wW_ipsw_inputs_report.md)
- [真机宿主与 DroidVM 基线](logs/wN_host_phone_report.md)
- [内核模块构建和 ABI 审计](logs/wV_kmods_build_report.md)
- [真机启动验收](logs/wV_final_boot_report.md)
- [Finder 桌面排障与验收状态](logs/wW_finder_desktop_report.md)

一加 13 上已实测 **macOS 27.2（26B8125）进入 Aqua 桌面**。正式 DroidVM 配置为 6 vCPU、5,120 MiB、持久 MMIO Data store 和 Adreno 830 加速的 1920×1080 原生显示。WindowServer、Dock、Finder、SystemUIServer 都已运行，触控和键盘已在登录与 Spotlight 操作中验证。

正式盘启用了传统密码钥匙串兼容路径，并在 Guest 启动时应用本地目录搜索策略和刷新缓存。原 Data 盘保存在 `data-store.img.pre-directory-fix`。Android 宿主使用原生 mTHP，加载 `udmabuf` 与 `gunyah_host_share`。Finder 和 Terminal 的新建窗口仍可能卡住，详见验收报告。

[正式盘桌面截图](logs/wW_macos_27_2_finder_desktop.png) · [Spotlight 交互截图](logs/wW_macos_27_2_spotlight.png) · [前序登录界面](logs/wV_phone_restored_login.png)

20:34 后复核已取得 [Terminal 命令回显](logs/wW_terminal_shell.png) 和 [Finder 新窗口](logs/wW_finder_window_live.png)。持续帧率尚待量化，详见排障报告。

联网已实机验证，Safari 完整加载 Apple 官网。[联网原图](logs/wW_network_live_verified.png)。正式配置采用 gVisor 用户态网络、512 MiB DRM pool 和 1024 MiB udmabuf 上限。

外接便携显示器实测备注：虽然手机本机屏幕已跑通桌面、窗口与联网，但外接副屏时虚拟鼠标与宿主投屏坐标映射很快发生偏移（如网页确认按钮无法点中），现阶段仅适合作为底层虚拟化技术实验，尚不足以充当日常随身电脑。
