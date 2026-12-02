# OnePlus 13 上的 macOS 27.2

本目录保存 OnePlus 13 的 DroidVM 接线、k27 构建、IPSW 单容器系统盘和真机验收记录。目标是通过 Gunyah 启动 macOS 27.2 并在 DroidVM 原生显示界面验证桌面。

- [k27 构建报告](logs/wV_k27_build_report.md)
- [IPSW 与 APFS 制盘报告](logs/wW_ipsw_inputs_report.md)
- [真机宿主与 DroidVM 基线](logs/wN_host_phone_report.md)
- [内核模块构建和 ABI 审计](logs/wV_kmods_build_report.md)
- [真机启动验收](logs/wV_final_boot_report.md)

三枚宿主模块及离线校验材料位于 `host-phone/built-kmods/`，目前已在设备加载，重启后已取得 5,376 MiB 大页。系统盘已落盘。XNU、launchd 和 WindowServer 已在真机运行，DroidVM 原生显示已实测 1920×1080 的 GPU 加速登录界面。Finder 桌面受 guest `gui/501` 会话错误 125 阻塞。

[真机登录界面截图](logs/wV_phone_restored_login.png)
