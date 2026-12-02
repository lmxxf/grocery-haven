# OnePlus 13 · macOS 27.2 Finder 桌面验收

设备为 `3B158L0062400000`，目标虚拟机为 DroidVM 中的 `3307dca0-8a10-59af-8abf-1a1501cd5b40`。系统为 26B8125，KC 基于 26B123。沿用原 MMIO ESP 和持久 MMIO Data store、128 MiB DRM pool，保留 Android 硬件分区。

## 登录链路基线

- 读取前序 XNU 和进程记录。中午的自动登录对照中，console 已变为 `droid`，随后从系统环境和 `asuser 501` 执行三个内置 LaunchAgent 的 kickstart 均返回 125，进程表缺 Dock、Finder 和 SystemUIServer。
- 解析中午实际部署版启动盘的 ADT，`/chosen` 无 `ephemeral-storage`，`/arm-io/data-store` 存在。中午 XNU 日志记录 store 数据窗口以 read-write / flushed 模式打开，System 和 Data 分别为 `disk1s1` 和 `disk1s2`。Guest 的四组 firmlink、实际写入读回和 fseventsd 尚待本轮实机验证。
- 中午的 `DroidVMInput` 已枚举五个 virtio-input 功能，触屏匹配 `AppleMultitouchHIDService`，键盘匹配 `IOHIDEventDriver`。保留无 xHCI 和无 PCI MBI 的组合，待本轮验证实际输入。
- 上游 P6 已记录相同系统版本本地登录桌面，同一项目的账户排障记录也没有发现 AppleKeyStore 实例。将 AKS 报错视为线索，等待本机登录链路证据判定。
- 产品配置和设备持久注册从 8 改为 6 vCPU，保留持久盘、渲染和输入相关配置。用此前真机 FDT 去掉 cpu@6/7 生成六核 ADT，确认无 ephemeral 属性且 MMIO store 地址一致。产品部署验证启动盘 SHA-256，旧盘留在 `boot.img.prev`。

## 大页池与 USB

- 开始时三个模块均为 Live，SELinux 为 Enforcing，Clash PID 为 17157。池名义总量 2,688 页，只有 1,314 页可用，另有 1,374 页处于已释放追踪状态，活跃 VM 数为 0。
- 执行模块的回收入口及三种在线 acquire，随后整理部分可安全回收的后台 Android 进程并重试。在线最多得到 1,915 页，VPN 进程保持运行。
- 经用户授权重启一次。新 boot ID 为 `8079c72e-8af2-4c75-bbe3-e8f51d16f6af`，启动早期 Normal zone 有 4,715 个 order-10 块。模块 SHA-256 与清单一致，重载后为 2,688 页启动 mode 1。USB 随后断开，等待恢复后确认真实可用页数。

## 晚间真机结果

- 在随后恢复的 USB 连接上，新 boot ID 分别为 `ad4de179-1fb5-4a17-9b93-b2c2d4bb1765`、`796a9de0-362a-407a-a844-d9a3006c40ba`、`f9f3abbc-c7ba-49fa-8d4e-3610bf0aaf7e`。本轮由 ADB 明确执行的重启只有经授权的第一次。前两次意外断连发生在 mode 1 取页期间，第三次发生在禁用 `alloc_contig_pages`、仅尝试模块初始回收期间。用户确认看到第三次自行重启。最后一次读取的 pstore 为空，无法确认具体内核调用路径或故障机制。
- 已停止模块加载、大页回收及 VM 启动。最后一次只读复核时手机已正常解锁，Android 报 `RUNNING_UNLOCKED`、SELinux `Enforcing`。三枚模块当前均未加载，Clash 与 droidvmd 当时尚未出现进程。宿主的 VPN 配置未更改。
- 解锁后核对 `vms.json`，DroidVM 持久配置仍为 6 vCPU、5,120 MiB、同一 MMIO Data store、原生 GPU 显示。设备端 `boot.img` SHA-256 为 `1f8aadc0625aebb89fa039dea087c6b647ee45d88e1e1b7fef421d2f12613e46`，KC SHA-256 为 `df405ed3fd1e125bf4f2839a6a17b8f3b3879589ac121487d0afeeeacba892f5`。8 vCPU 的原启动盘仍为 `boot.img.prev`，既有 `data-store.img` 保留。
- 本轮未启动六核 macOS VM，无法判定是否消除登录转圈或会话错误 125。Finder、Dock、SystemUIServer、Aqua、四组 firmlink 的实机读写及触屏和键盘交互均未完成晚间验收，因此没有桌面截图。

## 原生 mTHP 路线的追加实测

- 用户整理手机原生空闲页后，本轮只加载了 `udmabuf` 与 `gunyah_host_share`，两枚模块的 SHA-256 符合原清单，两个字符设备均存在。启动时 `shmem_enabled` 为 `always`，设备未加载 `gh_hugepage_reserve`。Gunyah 日志显示 4,970 MiB Guest 主窗口、128 MiB DRM pool 和 8 MiB media pool 均为 100% 大页覆盖，主窗口以一个 parcel 交给 Guest。
- 首次六核 FDT 采用旧树裁掉 CPU 节点，漏掉了与 vCPU 数量相关的 GIC 窗口。和真机重新导出的 FDT 比对后，使用实际 redistributor `0x3ff30000+0xc0000` 和对应的六核中断目标掩码重建启动盘。更新版从原生 DroidVM 显示进入 1920×1080 金门大桥登录界面，loginwindow 选用 Adreno (TM) 830。
- 在原生界面触控聚焦、注入五个键并提交。密码掩码和 Guest HID 报告均出现。首次提交后等待近两分钟仍转圈。随后把停机 Data 的稀疏副本通过 NBD 接到 Slave Guest，只读检查用户记录和配置，再给副本装入诊断 LaunchDaemon。原始 Data 文件保持独立。
- 探针证实 Guest 为 27.2 / 26B8125、6 vCPU。七卷均挂载，`/Users`、`/Library`、`/Applications`、`/private` 各与 Data 中对应路径的设备号和 inode 一致，经过 firmlink 写入并从 Data 侧读回通过，`fseventsd` 在运行。PAM 的必需本地认证模块为 `pam_opendirectory`。实际 Data 副本的 dslocal 密码哈希与 `droid` 一致。
- 登录后出现 AKS 降级提示，但随后 `/dev/console` 从 `root` 切到 `droid`。`launchctl print gui/501` 此时从 112 变为 125，反复观测仍无 Dock、Finder、SystemUIServer，故分界在认证后的 Aqua 会话建立。
- 原有 `/Users/droid` 为 501:20，缺少 staging 代码用于绕过 MiniBuddy 的 `.skipbuddy`。已修正 staging 任务遇到已有 home 就提前退出的逻辑，并在副本上单独加标记复测。初始观测仍有 125，继续采集会话日志。
- `.skipbuddy` 单因素实验中，`gui/501` 至少到 guest uptime 267.7 秒仍返回 125；`user/501` 是 Background。恢复 `AppleVirtualPlatform`、`AppleVirtIO` 和六个自动引入的依赖的对照 KC 也复现 125。
- 对照 KC 上取得 loginwindow 的符号化采样，全部 267 个主线程样本都卡在 `SecKeychainLogin → _SecLookupIndirectUnlockKey → 同步 XPC`。Apple 公开源码的间接查找以当前前台会话为目标，且由 `Security/ProtectLoginKeychainWithDP` 控制。已在诊断副本写入该单项兼容性覆盖并恢复原 MMIO KC，保留本地密码认证及传统密码钥匙串路径。复测采样已离开间接钥匙串查找，进入 `initgroups → ds_grouplist → opendirectoryd`。等待会话结果。 [Apple 间接查找实现](https://github.com/apple-oss-distributions/Security/blob/db15acbe6a7f257a859ad9a3bb86097bfe0679d9/OSX/sec/Security/SecItem.m#L2827) [Apple 开关实现](https://github.com/apple-oss-distributions/Security/blob/db15acbe6a7f257a859ad9a3bb86097bfe0679d9/featureflags/featureflags.c#L110)
- `opendirectoryd` 采样显示 SystemCache 在 `process_getgrouplist → mbr_entry_get_grouplist → _mbr_entry_refresh_memberOf_if_necessary` 等待，和 loginwindow 的 `initgroups` 对应。Guest 的自动搜索策略已只列出 `/Local/Default`。
- 在副本启动时改为 `LSPSearchPath` 并执行 `dscacheutil -flushcache` 后，实测原密码能进入桌面。探针于 guest uptime 143.8 秒报告 `gui/501` 的 `session = Aqua`，进程表包括 WindowServer 153、Dock 522、Finder 525、SystemUIServer 524。DroidVM 原生屏显示菜单栏、Dock、金门大桥壁纸和 macOS 27.2 通知。触控点开 Spotlight 并键入 `Terminal`，搜索结果渲染在 Guest 屏上。Finder 进程首次等待未响应，重新拉起过程也经原生界面触控验过。
- 单独保留 `LSPSearchPath`、去掉启动时应用策略与刷新缓存的步骤后，冷启动又出现 125。这说明策略文件本身不足。随后为正式 Data 安装 `org.droidvm.local-directory`，每次 Guest 启动以标准 `dscl` 应用本地搜索策略并刷新目录缓存。
- 正式路径恢复为 `MacOS/data-store.img`，原盘改名保留为 `data-store.img.pre-directory-fix`。核验正式盘无 `kcpassword` 和自动登录设置，保留原密码。手机始终保留 boot ID `f9f3abbc-c7ba-49fa-8d4e-3610bf0aaf7e` 和 Clash PID 16453，无宿主重启、无载入大页池模块。

## 正式盘验收

- 正式六核启动盘 SHA-256 为 `0f4ac507a44cdb7eb1c57f7704153826e5da5aba48ce4aeab6f58bf03de16fd1`，使用原 MMIO TimeSync KC。手机 VM 仍为 5,120 MiB pseudo-unprotected、128 MiB DRM pool、1920×1080 原生 GPU 显示。启动 job 已记录 `DroidVM: local directory search ready`。
- 通过原生界面提交手工密码后，正式盘再现 Aqua。Guest uptime 67.6 秒取得 `session = Aqua`，实机进程表为 WindowServer 157、Dock 411、Finder 417、SystemUIServer 415。Wallpaper、Finder 菜单栏和 Dock 均渲染在手机屏上。DroidVM 保持 RUNNING，进程 PID 23140。
- 触控和键盘实测包括登录、移动鼠标指针、点开 Spotlight、键入 `Terminal` 并启动应用，以及显示 macOS 的强制退出对话框。Weather 窗口成功渲染。Finder 和 Terminal 各自菜单载入，但在新窗口操作中仍报告未响应。此次验收到交互 Aqua 桌面，单独的 Finder 窗口与可用 Terminal shell 仍未通过。最终保留了桌面及 Spotlight 操作证据。
- 正式盘使用传统密码钥匙串兼容路径，仍要求本地用户认证。保留原 Data 盘和旧八核启动盘，测试用 AppleVirtualPlatform KC 已撤下。Android 无重启、SELinux 仍为 Enforcing，Clash 一直保持 PID 16453。

[正式盘桌面原图](wW_macos_27_2_finder_desktop.png) · [Spotlight 键盘验收](wW_macos_27_2_spotlight.png)

## 20:34 后性能复核

本次连接时手机 boot ID 已变为 45387eb4-3664-4e8c-8389-ffe4656e984f，VM 为 STOPPED，shmem_enabled 为 never。恢复原生 always、drop_caches 与 compact_memory 后，仅加载 udmabuf 和 gunyah_host_share 启动。UI 唤醒后 crosvm 与 App 均位于 cpu/cpuset top-app，未处于 freezer。VPN PID 16776 保持在线。

本轮实际打开了 Terminal zsh，输入 echo WW_INTERACTIVE_OK 并得到同名回显及新提示符。随后执行 open /Users/droid，Finder 新窗口成功渲染侧边栏与工具栏。原图为 wW_terminal_shell.png 和 wW_finder_window_live.png。历史 stderr 有 create_udmabuf ENOMEM，当前启动尚未证明 128 MiB arena 耗尽或 10000 ms fence 超时。窗口可用性已有进展，持续帧率及 WindowServer 实时采样仍待完成。

## 网络和 GPU pool 追加配置

已通过 daemon 的 network_create 创建独立 gVisor L3 用户态网络 macos-net（10.89.0.1/24、DHCP、用户态互联网路由），VM 已绑定 MMIO virtio-net。512 MiB DRM pool 的实际 FDT 已重新获取并据此生成 ADT 和启动盘，Guest RAM 上界同步下移。

现场 udmabuf size_limit_mb 原为 64，daemon memlock 为 unlimited，旧 crosvm 为 64 KiB。设置 gpu_udmabuf_limit_mb 后新 crosvm memlock 为 unlimited。4096 MiB 上限导致 EINVAL，现场模块的整型计算不支持该值。在线设为 1024 后分配恢复，512 MiB pool 下再次进入桌面和 Safari。12:57–12:58 UTC 采集段未见 ERROR。永久 VM 配置的上限仍需在停机时从 4096 修正为 1024。网络 HTTP/DNS、长期零错误及帧率尚未验收。


## 21:05 干净收尾

Safari 实际加载 apple.com.cn，完整显示网页导航、标题和图片，原始屏幕证据保存为 wW_network_live_verified.png。本项验证了浏览器实际 HTTPS 网页访问。

运行中 udmabuf size_limit_mb 为 1024。将设备 vms.json 中该 VM 的 gpu_udmabuf_limit_mb 从 4096 原子改为 1024，写后完整 JSON 与预期一致。修改前副本保存在设备 vms.json.ww-limit-backup。同步修正产品配置与生成脚本，显式保存 MACOS_NET=1、MACOS_NET_BRIDGE=macos-net、MACOS_DRM_HOST_MB=512、MACOS_GPU_UDMABUF_LIMIT_MB=1024。当前 crosvm PID 9763 和 Clash PID 16776 全程存活。

本次未停止 VM。daemon 内存中的配置仍可能保留旧值，磁盘配置会在下次 daemon 加载时生效。下次保存当前运行 VM 设置前须核对上限，避免旧内存配置覆盖。此前零错误片段不能替代持续帧率验收，本次仅完成联网证据和持久上限修正。

临时构建、采样和实验源码集中在已忽略的 macos/out/ 与 artifacts/，保留故障诊断材料和回滚副本。报告与截图集中在 logs/，目录未新增版本化脚本副本。
