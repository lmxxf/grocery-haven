# 一加 13 DroidVM 宿主验收

2026-12-02，ADB serial `3B158L0062400000`。已安装 dev APK，root daemon 的配置事务和 macOS 包装脚本的状态查询均在真机通过。已构建并推送 macOS 固件。crosvm 的 Android 15 动态链接和该内核的大页模块兼容性仍阻塞 VM 启动验收。

## 上游核对与安装

- 七个上游仓位于 `host-phone/repos/`。核对官方 `installation.md`、`setup.md`、`hugepage.md`、`requirements.md`，以及 App、两个 prebuilts 仓、大页模块、gunyah_host_mod、固件仓。App 源码为 `54005d71`，原生 daemon 子模块为 `9989d1bb5f541d1637aca491d1901c64af8ce193`。
- 对比了两个 APK 和各自的运行时清单。0.0.6 release 的启动链使用 Java `app_process64`。`0.0.6.r566.54005d71-dev.apk` 包含原生 `droidvmd` 和 macOS 脚本所需的 revisioned `vm_config_status` / `vm_config_apply`。两个 crosvm 清单哈希不同。dev 的 daemon 源码会展开 `extra_options`，并为 native DRM 配置 `context-types=drm,...,udmabuf=true`。dev crosvm 二进制中确认有 `virtio-mmio-gpu`、`virtio-mmio-media`、`virtio-mmio-snd`、`dump-device-tree-blob`、`udmabuf`、`vidc` 字符串。字符串和源码验证只覆盖所需接口的存在。
- `adb install -r` 安装 dev 成功，包名 `cn.classfun.droidvm`，实装 `versionName=0.0.6.r566.g54005d71`，UID `10598`。APK SHA-256 为 `31b8e02b824ae4a281045b56b07d53961b0cea96097b1e6ec6543ebda490918a`。打开 App 后，检查到运行时已解包，文件访问 AppOp 为 `allow`。
- 按 App 的 `DaemonHelper.java` 启动内置 `bin/daemon bin/droidvmd --data-dir … --apk … --configuration-owner`。daemon PID `12719`、UID 0，日志确认 ready。初始化日志有 `audio port layout or bounds mismatch`，IPC 可用。创建了 `/storage/emulated/0/DroidVM/MacOS`，设备存储可用 708G。

## 宿主体检

- PJZ110 / SM8750 / Android 15 API 35 / `6.6.66-android15-8-g29d86c5fc9dd-abogki428889875-4k`，SELinux Enforcing。现有 `/dev/gunyah` 为 `0666`，`gunyah_loader` 和 `gh_rm_drv` 已加载。
- `gh_hugepage_reserve` 和 `gunyah_host_mod` 未加载。官方 gunyah_host_mod Releases 无发布资产。官方 gh-hugepage-reserve v12 和 dev APK 内的 Android 15 6.6 udmabuf 候选经 `modinfo` 均为 `6.6.127-4k-g46a034eca005-dirty SMP preempt mod_unload modversions aarch64`。将两者 `nm -u` 的符号名与真机 `/proc/kallsyms` 比对，未发现缺名，符号名存在无法证明模块 ABI/CRC 兼容。因 vermagic 不符，均未加载。
- 5120 MiB 相当于 2560 个 2 MiB 页，未计任何额外内存池。采样 `MemAvailable=6367304 kB`，`ShmemHugePages=0 kB`，shmem THP 当前为 `never`，一个 buddyinfo 样本中 order-9/10 都是 0。现有读数不能证明可供 5120 MiB Gunyah 分配，实际分配未通过验收。
- `/dev/kgsl-3d0`、`/dev/dri/renderD128` 和自带 `libvirglrenderer.so` 存在，`/dev/udmabuf` 缺失。已加载 `msm_video`，现有 video 节点不足以确认 DroidVM 的 `msm_vidc` 路径。以 daemon 源码指定的 `LD_LIBRARY_PATH`、`libsimpledump.so` 和 `libcompat_a15.so` 实测 `crosvm run --help`，Android linker 报 `cannot locate symbol "__cxa_init_primary_exception"`。ELF 的该符号确为 UND。GPU native context、实际 VM 启动和客体 FDT dump 均未通过运行验收。

## 固件

官方 edk2-gunyah 和 DroidVM-Prebuilts Releases 无匹配产物。根据只读 macOS 工程日志，选用 edk2-gunyah `pr/cpu-topology` 的 `59aca6fa1d3368fb288b4d70d8472890d39357ef`，其 edk2 子模块为 `b7a715f7c03c45c6b4575bf88596bfd79658b8ce`。该公开提交缺少该宏的内置开关，在本地克隆为 DSC 和 FDF 的 GunyahVirtioGpu 条目加上同名条件。OpenSSL 子模块 Git 拉取停滞，改用 GitHub codeload 上与 gitlink 对应的 `aea7aaf2abb04789f5868cbabec406ea43aa84bf` 源码归档。本机安装 iasl（`acpica-tools`），以 GCC / AARCH64 / RELEASE 构建，参数为 `-n 8 -D VIRTIO_GPU_ENABLE=FALSE`，日志位于 `host-phone/downloads/edk2-build-local.log`。

FV 清单验证 SimpleFbDxe 已打包、GunyahVirtioGpu DXE 已排除。产物 `host-phone/downloads/edk2-macos.fd` 为 4,194,304 字节，已推送到 `/storage/emulated/0/DroidVM/MacOS/edk2-macos.fd`，内部路径的文件权限为 `u0_a598:media_rw 0660`。主机、手机共享存储路径及内部路径 SHA-256 一致，均为 `c37b6b6dcfcbb6c234746020cfb7d6808426d020e146d37220cbfc530736fb61`。

## 桥接验证

- `ios/tools/droidvm-app.py` 提供 macOS 包装脚本引用的全部接口。实现 root shell、短生命周期 ADB TCP 转发、token 认证、little-endian 长度前缀 JSON、请求 ID 校验、VM 查询及启停、revisioned create/replace。配置交给 daemon 写入 `files/vms.json`。FDT 由 crosvm 的 `--dump-device-tree-blob` 产生，macOS 包装脚本负责等待、停止和拉取。
- 实测 `ping` 返回 `HELLO`，`vm_list` 与 `vm_config_status` 成功。通过 macOS 脚本对临时实例执行两次 `register` 和一次 `status`，覆盖 create、replace 和 STOPPED 查询。随后按 revision 删除临时实例，事务回报 `persisted=true, durability_uncertain=false`，真机 `vms.json` 恢复为空，ADB 无残留转发。
- 工作区仍缺 `macos/artifacts/27.2/disk/disk.json`。只读状态查询使用 `MACOS_ROOT_UUID=00000000-0000-0000-0000-000000000000 python3 macos/scripts/droidvm-app.py status`，退出码 0，回报 `not registered (droidvmd reachable)`。该变量只用于绕过导入时的非空检查，实际 VM 需要真实 System UUID。
- 只读 macOS 脚本还有两个设备差异。`run-macos-vm.py` 固定使用 `u0_a258:media_rw`，本机 DroidVM 是 `u0_a598`。默认网络要求的 `br-wifi` 未配置，临时事务用 `MACOS_NET=0`。旧脚本的直跑路径依赖 `crosvm-mmio`，dev APK 的 daemon 路径使用 `usr/bin/crosvm`。
- 本路未写入 `macos/`，未刷写设备分区，未加载任何内核模块。

## 上游链接

- [安装和设置文档](https://github.com/Droid-VM/Droid-VM.github.io/tree/main/docs/guide)
- [DroidVM releases](https://github.com/Droid-VM/DroidVM/releases)
- [DroidVM-Daemon revision](https://github.com/Droid-VM/DroidVM-Daemon/tree/9989d1bb5f541d1637aca491d1901c64af8ce193)
- [edk2-gunyah CPU topology revision](https://github.com/Droid-VM/edk2-gunyah/tree/59aca6fa1d3368fb288b4d70d8472890d39357ef)
- [gh-hugepage-reserve v12](https://github.com/Droid-VM/gh-hugepage-reserve/releases/tag/v12)

## 第二轮真机验证

### Android 15 链接及 FDT

- 真实 daemon 启动的无兼容层对照，`vm_start` 回报接受，子进程却因 `__cxa_init_primary_exception` 缺失退出，未产 FDT。crosvm 的 ELF `DT_NEEDED` 直接指向平台 `libc++.so`。DroidVM daemon 默认设 `LD_LIBRARY_PATH=APP/usr/lib` 和 `LD_PRELOAD=libsimpledump.so:libcompat_a15.so`。APK 的 `a15.S` 只沿用 a16/a17 兼容层，手机平台 libc++ 符号表也没有该入口。补上第一项后，确认还缺 `std::exception_ptr::__from_native_exception_pointer(void*)`。
- 根据 LLVM libc++abi 实现和手机平台库反汇编，实现两个符号的薄兼容层，复用手机平台的 exception allocation、refcount 和 handler ABI，未替换平台 libc++。源码、构建脚本及真机日志在 `host-phone/runtime-a15/`。设备上的 App 私有运行时新增 `usr/lib/libdroidvm-cxa-a15.so`，SHA-256 `05827ae76791578cc2b909c38a8f07dd5f89fff72eeb642668b15c90f32ef1fa`，root:root 0644。该库仅由带 `DROIDVM_A15_COMPAT=1` 注册的 VM 使用，通过 daemon 支持的逐 VM `environment_variables` 附加到原有 preload 链。手动 `crosvm run --help` 和真实 daemon 启动均通过动态链接。
- 默认 `pseudo_unprotected` 在 256 MiB 与 1024 MiB 生成过 5,955 字节 FDT。1024 MiB 真机日志随后报 VM 初始化 `ENOENT` 且没有 UEFI 串口。上游 crosvm `849e05f1` 的 `GunyahVm::start → share_guest_ram_window → share_blob` 依赖 `/dev/gunyah_share`，真机无此节点。改用 `protected_without_firmware` 后，UEFI 上机运行。此模式可通过 `DROIDVM_PROTECTED_VM=protected_without_firmware` 选择，保留默认模式供具备对应驱动的宿主。
- 官方 daemon 在启动过程中可发送 event。桥接现在跳过这种帧，仍对响应校验请求 ID。临时 VM 全部停止并删除。使用只读 macOS 包装脚本测试一次临时注册，确认 5120 MiB、保护模式、preload 和 br-wifi ID 均持久化，随后删除。真实 System UUID 仍待对应磁盘工序提供。
- 代码参考 [LLVM 主异常初始化](https://github.com/llvm/llvm-project/blob/llvmorg-20.1.8/libcxxabi/src/cxa_exception.cpp)、[LLVM exception_ptr](https://github.com/llvm/llvm-project/blob/llvmorg-20.1.8/libcxx/src/support/runtime/exception_pointer_cxxabi.ipp)、[crosvm Gunyah 实现](https://github.com/Droid-VM/crosvm/blob/849e05f12d5c8d4c36af8e15763986d242cd43b5/hypervisor/src/gunyah/mod.rs)。

### 5120 MiB 结果与宿主模块

- 256、2048、4096、5120 MiB 用 `protected_without_firmware` 启动至 UEFI。4096、5120 MiB 含 MMIO 网卡且保持 RUNNING 10 秒后主动停止。5120 MiB FDT 为 6,249 字节，`/memory/reg` 为 `0 80000000 1 40000000`，即起始 `0x80000000`、长度 `0x140000000`。FDT SHA-256 `72712b4ae4285508a59974b2cb9f8dfd6324fb03bce356d423b621f8ea755392`。串口显示 UEFI 版本 `0.1.r54.59aca6f`。
- 5120 MiB VM 的 5,048 MiB LEND 主区通过 mlock 和 MADV_POPULATE_READ 校验。crosvm 报告其中 **154 MiB 是 2 MiB folio，4,894 MiB 是 1 MiB folio**。当前 shmem THP 为 `advise`，运行时由 daemon 设置。该结果验证固件级 5120 MiB 分配，纯 2 MiB 预留池和 k27 真实负载尚未验收。原始日志 `host-phone/runtime-a15/daemon-protected-5120.log`。
- 读出真机 `/proc/config.gz`、`/sys/kernel/btf/vmlinux`、`/proc/kallsyms` 及系统、vendor 目录 495 份现有模块副本，保存在 `host-phone/downloads/oneplus13-kabi/`。配置启用 THP、MODVERSIONS、CFI 和 MODULE_SIG_PROTECT，`CONFIG_UDMABUF` 未启用。现有 ko 提取到 4,998 个不同符号的 CRC。
- `readelf -SW` 与 `modprobe --show-modversions` 证实，两份官方候选的 `__versions` 段长度均为 **0**。大页模块 72 个未定义符号中，67 个在现有 ko CRC 表中出现。udmabuf 为 53 个中 51 个，缺 `vm_map_ram`、`vm_unmap_ram` 的 CRC 参考。候选端没有 CRC 值可逐项核对。大页和 share 模块还会使用私有内核接口，须核对对应 BTF 及实际行为。公开 OnePlus A15 分支存在，查询运行内核的确切 `29d86c5fc9dd` 提交在 OnePlusOSS common 和 AOSP common 均返回 404，本轮没有取得可复现该运行内核的构建基线与符号表。未改模块元数据、未加载候选模块，当前无 `/dev/udmabuf` 及 `/dev/gunyah_share`。
- 依赖核对：k27 的 DRM2KGSL/virgl native 路径由 daemon 明确加入 `udmabuf=true`，这里需要 udmabuf provider。当前默认的 pseudo-unprotected RAM 交接另外需要 `gunyah_host_share`，它属于 `gunyah_host_mod` 仓。大页 reserve 负责保证 2 MiB 页供给。普通 protected 固件 VM 可用现有 Gunyah 和混合 mTHP 运行。没有把 gfxstream 小 blob 的 `gh_unmovable` 列作 DRM2KGSL 的必需项。
- 资料 [Android GKI 模块 ABI](https://source.android.com/docs/core/architecture/kernel/abi-monitor)、[DroidVM 宿主模块](https://github.com/Droid-VM/gunyah_host_mod)。

### 网络和所有权

- 按 App `NetworkPresets.wifiPseudoBridge` 做同构配置，通过 `network_create` 持久化 `br-wifi`，再用 `network_start` 拉起。ID 为 `944f00fd-35ef-48ed-8546-74f1fd006192`，`auto_up=true`，`bridge_type=linux` / `uplink_mode=l2` / `uplink=WiFi` / `pseudo_bridge=true`。daemon 报 RUNNING、`pbridge` helper 运行。手机 `br-wifi` 和 `wlan0` 均 UP，4096 和 5120 MiB 临时 VM 的 FDT 带 `virtio_mmio@a000000`。客体 DHCP 需要有网络栈的客体镜像验证。隔离复测可用 `MACOS_NET=0`。
- App UID 为 `10598`（`u0_a598:media_rw`）。桥接模块直接使用 `stat -c %u /data/data/cn.classfun.droidvm`。只读 macOS 包装脚本目前覆写了桥接的 owner helper，硬编码位置为 `macos/scripts/run-macos-vm.py` 的 `OWNER`。若调用方通过 importlib 加载 `macos/scripts/droidvm-app.py`，可在调用 `module.main()` 前设 `module.run.OWNER = '10598:media_rw'`。已有固件属主已经正确。
- 真机保留兼容库和 br-wifi，测试 VM 与 ADB 转发已清理。手机分区未刷写，`macos/` 未修改。

复现已验收的固件路径：

```sh
PYTHONDONTWRITEBYTECODE=1 python3 host-phone/runtime-a15/probe.py \
  --shim --protected --network --memory 5120 --hold 10
```

## 第三轮真机图形、音频、媒体与 PCIe 验收

全部矩阵测试使用同一台一加 13、5120 MiB、`protected_without_firmware`、A15 兼容层、占位盘。每项单独注册、启动、观察后清理。FDT 和 UEFI 串口只证明设备创建与固件启动，实际客体工作负载另有验收条件。

| 配置 | 5120 MiB 真机结果 |
| --- | --- |
| `MACOS_VIRTIO_GPU=1` 的 native DRM 配置，同时明确设 `gpu_udmabuf=false` | daemon 依然下发 `udmabuf=true`。crosvm 打开 `/dev/udmabuf` 时得到 ENOENT，退出且没有 FDT。该字段只控制 gfxstream 分支。 |
| extra_options 手工注入 `--gpu virglrenderer,context-types=drm,...,udmabuf=false --virtio-mmio-gpu` | 7,381 字节 FDT、UEFI、KGSL 芯片 ID `0x44050001`、DRM renderer probe 及 VBO 分配均通过。此对照使用 simplefb exporter，GPU 没有绑定 exporter，日志为 stub display。k27 的 virtio GPU scanout 依赖 guest-handle blob，crosvm 对该路径显式要求 udmabuf driver，宿主 renderer 初始化不代表客体可提交或呈现。 |
| simplefb native、GPU 关闭 | 7,129 字节 FDT、UEFI、native display service 建立。App 实测显示已连接 1920×1080，其画布仍为黑底，出现 lent-memory 弹窗。另测 `transport_cap=cpu` 证实走 CPU 路径，仍有存储 DMA 错误。 |
| `MACOS_SND=1`、AAudio | 7,381 字节 FDT、UEFI 运行。客体播放或录制未发生。 |
| `MACOS_MEDIA=1 MACOS_MEDIA_VIDC=0` | 7,919 字节 FDT、UEFI。8 MiB `media_host` 建立，Android codec 枚举完成。客体队列、解码及编码未发生。 |
| `MACOS_MEDIA=1 MACOS_MEDIA_VIDC=1` | 7,919 字节 FDT、UEFI。记录 `msm_vidc (/dev/video32) first` 并保留 MediaCodec 后备路径。USERPTR/CAPTURE 转 DMA-BUF 仍受保护内存与缺少 udmabuf 阻塞，未通过客体流验证。 |
| 显式 `--mbi-spis 64` | APK 内建 crosvm 报 `Unrecognized argument: --mbi-spis`，退出且无 FDT。 |
| 默认 PCIe、PCI `--block` 与 PCI 网卡、无 MBI | 7,053 字节 FDT，进入 UEFI，daemon 明确选择 INTx。ESP 及客体 PCI 数据、网卡传输仍有保护内存约束。 |

注意 `MACOS_PCIE=1` 的效果取决于动作。`droidvm-app.py pcie` 显式注入 MBI 参数，daemon 的兼容自动探测可以省略 MBI。原始输出位于 `host-phone/runtime-a15/graphics/`。源代码参考 [crosvm virtio GPU](https://github.com/Droid-VM/crosvm/blob/849e05f12d5c8d4c36af8e15763986d242cd43b5/devices/src/virtio/gpu/virtio_gpu.rs)。

### WindowServer 与 CPU Metal

当前 `NativeAdrenoMetalDevice` 调用 Turnip 连接 `AGXAccelerator`，在没有可用设备时返回 nil，本身没有 lavapipe 后备。其源码所述的 SkyLight 软件合成分支是存在 device 后 accelerator port 为零的情形。项目 `docs/TODO-gpu.md` 的既往实测在 IOMFB 打开后遭遇 SkyLight `No suitable Metal devices present` abort。该历史观测和现源码均不足以承诺本机 k27 去掉 GPU 就能登录。

Slave 实际源码位于 `~/work/xnulinux/gpu/xnu-cpu-metal`。我取到官方 CI 成功产物 `XnuCpuMetal.bundle.tar.gz`，SHA-256 `602ecdd297a02d962ff449f73bc5a2ffbdbe7f3e10a53926618b481567618626`，包含 arm64/arm64e bundle、lavapipe、Vulkan loader 和 `libxnu_m2v.dylib`。放到 `host-phone/runtime-a15/graphics/cpu-metal/`。CPU Metal 的完整依赖链可以直接从该产物核验。要在 k27 中验收，还需在 KC 加入匹配 `xnulinux,gpu` ADT Provider 的 `XnuCpuMetalAccelerator`，布置 `/Library/GPUBundles` 和为可执行文件及依赖生成 trust cache，并实际验证 Metal 设备枚举、WindowServer 存活和显示帧。这轮保留原 APFS 系统盘，没有提前改写。上游 README 的已验收目标是 hosted macOS 的 Metal 设备与 Xcode 渲染。 [CPU Metal 源码](https://github.com/AFK-surf/xnulinux/tree/099ed6dea71439f6be987fd6e3de39086c3fdb6d/gpu/xnu-cpu-metal) · [CI 构建记录](https://github.com/AFK-surf/xnulinux/actions/runs/46569146077)

### 从真 ESP 到 App 出画面

- 使用 Master 已生成的 `disk.json` System UUID、k27 KC、base trust cache、UniXNU/DarwinBoot 和 scratch seed。在 `host-phone/runtime-a15/graphics/` 根据实测 FDT 生成 ADT 和 ESP，所有派生文件均写到该目录。APFS 系统盘只读检查，启动验证用独立 64 MiB 空盘占位，因此即使 XNU 到了根盘探测，也不能观察完整系统。
- 原固件 + PCI ESP 与原固件 + MMIO ESP 两条路径都在 UniXNU 之前触发 `host access to lent memory region`。配置 `swiotlb_mb=256` 产生了真实的 `restricted-dma-pool`，但原固件的 DSC 把 MMIO 选到了通用 OVMF 实现。切换到上游已有 Gunyah MMIO 实现后，队列可读，数据仍报 `failed to read message: invalid data`，该实现把 request/data 地址按恒等映射交给 crosvm。随后在本地固件副本给瞬态映射加入 restricted pool bounce，写端提交前复制，读端 unmap 后回写，并复用现有位图 allocator。
- 新固件 `edk2-macos-pvm-bounce.fd` 的 SHA-256 为 `09bda3a6caefdfa32398d52a21b5a4106529a6639364e6968c48603f5111606c`。对应 `edk2-pvm-bounce.patch` 基于上游 `59aca6f`，含无 Virtio GPU DXE、选择 Gunyah MMIO 实现和 bounce 修正。它作为实验固件单独使用。
- 真实 ESP 已经在该固件下从第二个 MMIO 槽读取。串口记录 `UNIXNU: config: loaded`、`DARWINBOOT: loader v2 installed EL1`、`UNIXNU: ui: graphics 1920x1080`。DroidVM App 真机截图 `graphics/k27-unixnu-menu.png` 显示 UniXNU 图形菜单。菜单里的 14.6.1 是上游 ESP 构建脚本固定标题，ESP 内核是本轮 k27 KC。
- 源码澄清：`GunyahBootPkg/XnuPlatform` 和 `Platform` 的 restricted DMA 拒绝条件属于板级独立探针。常规 ESP 所用的 `DarwinBoot.efi` 已用串口证明在该 FDT 下启动。因此应依据真实交接日志判断当前阻塞。
- 已验收的图形启动模式使用 `DROIDVM_A15_COMPAT=1 DROIDVM_PROTECTED_VM=protected_without_firmware MACOS_DISPLAY=1 MACOS_GPU=0 MACOS_VIRTIO_GPU=0 MACOS_SND=0 MACOS_MEDIA=0 MACOS_MEDIA_VIDC=0 MACOS_PCIE=0 MACOS_DATA_PCI=0 MACOS_NET=0`。通过外部 wrapper 设置 `boot.uefi.firmware` 为实验固件、`swiotlb_mb=256`、`screens.simplefb={enabled:true,exporter:native,transport_cap:cpu,input_enabled:false,…}`。将数据盘保留为第一 MMIO block（`0xa000000`），ESP 改挂第二 MMIO block（`0xa001000`）。ADT 的可用 RAM 上界取 framebuffer/pool 的最低起点。未验证 k27 的这些 DMA 队列能从 guest restricted pool 分配，以此组合作为固件和 bootloader 诊断基线。
- DarwinBoot 交接复测仍未到 XNU。5120 MiB 在 `UNIXNU: xnu: handing off` 后，宿主 `gunyah_vm_mgr` 对 GPA `0x8480d000` 报 map status 10 和 provide-folio `-12`。3072 MiB 同样在交接处复现，在 GPA `0x12c17f000` 报同样的两个错误。两个 GPA 均在给客体的 LEND 范围内。停止以切换 RAM 值继续试探，实际失败点是 guest 执行时的 Gunyah folio 映射，不能由显示开关或用户态插件消除。需要先核实 stock Gunyah RM 的内存映射限制及精确 ABI 的大页/共享模块路线，或为 protected 方式继续实现并验收客体 restricted DMA。仅把 49 GiB 系统盘复制上手机不会推进到当前故障之后，因此保留原盘与已有构建。WindowServer 尚未执行。
- 临时 VM 已删除，ADB 转发表为空。保留实验固件副本和原始真机日志，无分区写入、无模块加载、无 `macos/` 改动。
