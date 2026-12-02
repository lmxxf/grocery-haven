# OnePlus 13 macOS 27.2 真机验收

目标手机为 `3B158L0062400000`，内核运行为 `6.6.66-android15-8-g29d86c5fc9dd-abogki428889875-4k`。使用 DroidVM、Android 15 的 libc++ 薄兼容层、26B8125 系统盘与基于 26B123 的 k27 KC。应用 UID 为 10598，磁盘使用 `10598:media_rw`。

## 宿主模块与内存

三枚模块先通过离线验证，随后推入 `/data/local/tmp/wV-kmods-428889875/`，真机逐枚 SHA256 与本地一致。三次正常 `insmod` 后，`/proc/modules` 报三者均为 Live。SELinux 保持 Enforcing，`/dev/udmabuf`、`/dev/gunyah_share`、`/dev/gh_pinprobe` 均成功创建。

`gunyah_share` 日志显示 v6 dmabuf+gup、RM 引用启用，vmid/rm 偏移为 0/504。大页模块的 serve/create/destroy/reclaim/exit hook 全部挂接，可选 free hook 缺席。未观察到模块加载相关的 CRC、CFI 或 loader 报错。原始日志见同目录 `wV_phone_*.txt`。

初始宿主 Normal zone 的 order-9 为空。目标 2,688 页等于 5,376 MiB。在线 v1 停在 8 页，v2 扫完所有物理内存后仍为 8 页，v3 扫完后为 9 页。期间 VPN 主进程 PID 保持 6217，系统 always-on VPN 为 `com.github.metacubex.clash.meta`。

## 系统盘与启动盘准备

现有 APFS store 为 51,541,188,608 字节逻辑长度、6 个有效载荷区间，总传输 21,826,973,696 字节。通过产品 `install` 写入共享存储。宿主脚本支持本轮 `MACOS_OWNER=10598:media_rw`，通过 root 写入底层 sparse store，普通 ADB push/pull 经 Android FUSE 路径进入共享存储。

PCI 模式需要从 SHNGDATA 的 1,581,056 字节窗口提取 APFS 数据，在独立 GPT 镜像的 1 MiB 开始位置落盘。分区种类为 Apple_APFS_ISC，保留系统盘卷 UUID。GPT 用 `sgdisk --verify` 验证。启动盘生成入口先用仓内样例 FDT 通过，FAT 中七个 payload 的对照一致。样例镜像仅用于本地验收，正式部署使用目标 VM 导出的 FDT。

产品 `install` 已退出 0。设备上 PCI 镜像为 51,541,704,704 字节，owner 10598:1023，保留源 store。源 store APFS 首块和 GPT 内 APFS 首块 SHA256 都是 `fc0482eb440b9a04b334765d80185cfc8d520290b13cf0a6e8b5647c3ffa1106`。

## 重启后

在线三种取页方式均未达到目标，因此在磁盘落盘后按授权执行一次 Android 重启。boot ID 已变更，三枚模块重载前重新核对了设备端 SHA256。重启早期 Normal zone 有 4,162 个 order-10 块，随后 v1 到达 2,688 个 2 MiB 页，`acquire_stop_reason=reached target`。DroidVM 的凭据加密数据在首次解锁前尚未挂载，`am get-started-user-state 0` 回报 `RUNNING_LOCKED`。已请求用户正常解锁，保留大页池以便继续启动。实机桌面证据仍待取得。

用户解锁并恢复 VPN 后，DroidVM daemon 以原 App 参数恢复运行。采集了 5,120 MiB pseudo-unprotected 目标 VM 的 FDT。Crosvm 与 `gunyah_share` 将主内存映射为 1 个 parcel，固件确认 accept。首轮 ESP 作为 PCI 磁盘时 UEFI 无可启动项，切换 ESP 到 virtio-mmio 后，固件实际启动 UniXNU 0.1.0，DarwinBoot 接受启动输入并交棒 XNU。读取 XNU msgbuf 证实 k27 运行、Apple APFS kext 加载、DroidVMDisplay 建立控制和光标队列，Adreno renderer 识别芯片 ID `0x44050001`。实机 FDT 的 PCI 节点无 MBI 描述，系统卷未挂载。

备用 KC 在 Slave 构建，增加 NativeRamBlock 与 NativeVirtioBlock，检查 IOBlockStorageDevice、IOPartitionScheme 和 GPU 相关 vtable 均为零问题槽。SHA256 `38bf19070f3c53d83acfd4bf56764976aa2cd0723ad07bb449f9462cf002072c`。它以完整的原 SHNGDATA store 为 MMIO 第一个块设备，ESP 放在第二个，保留已生成的 PCI GPT 镜像。

## XNU 与原生 GPU 输出

- MMIO 系统盘首次以 `Macintosh HD` 成为 boot device，XNU 启动 PID 1，并挂载 Data、Preboot、VM、Update、Hardware、xART。原生 App 的 `gpu-0` 已连接 1920×1080。
- 无 guest 网络时 TimeSync 要用以太接口确定 clock ID。备用 KC 加入 DroidVMEthernet 的无后端模式，发布 en0 后 `IOTimeSyncClockManager::start registered service`。最终 KC SHA256 为 `df405ed3fd1e125bf4f2839a6a17b8f3b3879589ac121487d0afeeeacba892f5`。guest 无网络，Clash VPN 仍在 Android 侧运行。
- WindowServer 的初始循环退出可从 APFS Data 的隐藏 `.WindowServer*.ips` 读取，报告头验证系统是 `macOS 27.2 (26B8125)`。打开 `stderr-log=1` 后定位到正确 Metal 插件打开 DRM 上下文时得到 `0xe00002c7`。对应 crosvm 没有分配 `drm2kgsl_host`，guest 的 Host3D shmem map 因缺 ADT pool 被拒绝。
- 在启动参数合并 `drm-host-mb=128,media-host-mb=8` 并重采 FDT 后，128 MiB pool 位于 `0x1b7800000`。GPU 自检返回 GPU ID 6850，WindowServer 选择 `Adreno (TM) 830 (raytracing disabled)`。Host 日志记录 udmabuf 扫描输出导入，手机截到 macOS 登录界面。该配置设为 120 Hz，未作持续帧率验收。
- 常规密码提交后 guest 停在登录转圈，authorizationhost 记录 `_aks_verify_password: aks connection failed`。按项目已有记录，在副本上用预置账号临时启用 macOS 自动登录并设置 Finder 启动后清理的任务。原盘保留在 `data-store.img.pre-autologin`。Master 内核拒绝加载 APFS 模块，副本在 Slave Guest 上编辑，卸载并以只读重挂复查后才上机。手机宿主的锁屏与 VPN 配置没有改动。

## 最终验收状态

**真机已稳定进入硬件加速的 macOS 27.2 登录界面。Finder 桌面未完成验收。** 最后一轮截图为 [wV_phone_restored_login.png](wV_phone_restored_login.png)，DroidVM 原生显示保持前台，VM 保持 RUNNING。

临时自动登录的对照中，`/dev/console` 已切换到 `droid`，但画面为黑，进程表有 launchd、WindowServer、loginwindow 和 usermanagerd，缺 Finder、Dock、SystemUIServer。系统上下文的 `launchctl print gui/501` 返回 125。系统上下文与 `launchctl asuser 501` 对三个内置 LaunchAgent 的 kickstart 都返回同一个错误 `Domain does not support specified action`。保留了 [launchd 错误及 loginwindow 采样](wV_gui_control_xnu.txt) 和 [进程表](wV_gui_control_processes.txt)。这些证据把剩余问题收窄到 guest 图形用户会话的建立或激活。

原 SHNGDATA 盘已恢复到 `data-store.img`，临时自动登录副本及手机端 APFS 编辑辅助程序已清理。最终配置为 `product-k27-oneplus-mmio.json`，使用 MMIO ESP、MMIO APFS store、DroidVMEthernet 的无后端模式和 128 MiB DRM pool。Clash VPN 进程仍在，SELinux 为 Enforcing。未刷写设备分区。最终 VM、大页及模块状态见 [wV_phone_final_state.txt](wV_phone_final_state.txt)。
