# k27 Slave 构建报告

构建在 Slave `192.168.31.172` 的 Linux arm64 KVM Guest `/home/admin/w/dvm` 执行。Guest 和 Master 的仓库提交均为 `524d27bf57ae92375aa39e3a81e11727c08973ff`，Guest 的 `git pull --ff-only` 返回 `Already up to date`。Guest 有 10 个 vCPU、14 GiB 内存，开始时工作盘可用 133 GiB。

## 输入与构建环境

- 该提交的 `setup-env.py` CLI 没有 `check` 子命令。我以 `configs/env.lock.json` 和实际构建入口核对环境，用 `sources --part kernel/bridge/turnip/image` 补齐固定提交。锁定的 k27 XNU Git 树是 `632705336e4926496a8594ace957b0271b1cd7be`。
- 保留既有 LLVM 21.1.8、SDK、KDK 和 x12377 适配器。Guest 加装缺失的系统构建工具。Python 3.12 虚拟环境安装锁定的 Meson 1.10.1、Mako 1.3.10、PyYAML 6.0.3、packaging 26.0；Rust 是 `nightly-2026-09-05`，`rustc 1.100.0-nightly (0ed41eb41 2026-09-04)`，已安装 `rust-src`。
- 26B123 输入采用 Slave 已解包的 `~/mac27_ipsw_stage/images/kernelcache.release.vma2.macho`。宿主和 Guest 的输入 SHA256 一致，为 `01332067965f721b7e6984348510b717ff346d253d7639212dcd9f6c6161afaf`。Guest 将其放在 `out/kc/kc27.bin`。
- 首轮增量内核用了 Guest 原有的 xnulinux 工作树。该工作树相对锁定提交有 192 个已跟踪文件差异，已通过 `git worktree move` 原样保存在 Guest 的 `out/wV/preexisting-k27/`，并保留其构建输出。随后用锁定提交的干净工作树和新的对象目录重编。
- kext 首次尝试缺少 PATH 上的 `llvm-cxxfilt`，加入 `/usr/lib/llvm-21/bin` 后通过，显示驱动重新生成的 IOMobileFramebuffer ABI 与仓库一致。首轮 KC 的 `__KLDDATA` 起址比仓库值早 64 KiB，prelink plist 空间校验失败。把数据段布局恢复到仓库值后，该检查通过。
- Guest 原有环境缺少 Darling/Apple `ld-classic`。LLVM 21 的 `ld64.lld` 在 arm64e 探针中拒绝 authenticated pointer relocation。我在 Guest 用已安装的 Apple libtapi 1300.6.5 重新构建 cctools-port ld64-711，并在 `scripts/apple-ld.py` 加了仅在设置 `DROIDVM_NATIVE_LD` 时触发的本地入口，使用 `-adhoc_codesign -no_fixup_chains`。该路径通过 arm64e 重定位、26.1 SDK 的 TBD 解析、签名与 dyld-info 格式验证。

## Master 接续输入

| Master 存放位置（相对 `macos/`） | 消费入口与路径 |
| --- | --- |
| `out/k27/kernel-k27.macho`、`out/k27/kc-k27.bin` | `product.py kc` 使用独立内核；`product.py boot` 使用已链接的 KC。 |
| `out/x12377/native-kexts/` | `product.py kc` 的板级对象。重建 KC 也需要第三路准备的 `out/kc/kc27.bin`。 |
| `out/metal/plugin/NativeAdrenoMetal.bundle`、`out/metal/shader-cache/Shader Cache.app` | `product.py boot` 读取签名，`product.py stage` 把包写入 Data。 |
| `out/boot-inputs/` | 两份 AArch64 EFI 和来源记录。当前 boot 脚本读取 `artifacts/boot-inputs/`。 |
| `toolchains/k27-board/` | 锁定的 `board.toml` 与 ADT 生成脚本。当前 boot 脚本从 `sources/UniXNU-droidvm/` 读取对应文件。 |
| `toolchains/k27-apfs/` | `mkapfs`、`apfsck`、按 Master 头文件编译的 `apfs.ko`。当前 disk 脚本读取 `sources/apfsprogs/mkapfs/mkapfs` 和 `sources/linux-apfs-rw/apfs.ko`。 |
| `toolchains/k27-darwinboot/Test/packed_ramdisk.py` | `disk`、`stage`、`boot` 的 Python 依赖。可通过 `PYTHONPATH=$PWD/toolchains/k27-darwinboot/Test` 提供。 |

产品脚本读取上表所列的固定路径。EFI 与 APFS、ADT 文件先放在授权回传目录中。APFS 模块的 `vermagic` 在 Master 校验为 `6.17.0-1014-nvidia SMP preempt mod_unload modversions aarch64`。EFI 已验证分别是 AArch64 EFI 应用和 EFI Boot Service Driver。端到端验证止于构建、链接、文件格式、签名和回传字节校验，尚无实际挂载、启动或渲染结果。

## 最终构建与验证

| 构建 | 墙钟耗时 |
| --- | ---: |
| 干净 XNU 工作树，`product.py kernel` | 139.6 s |
| `product.py kexts`，11 个目标、34 个 Mach-O 对象 | 68 s |
| `product.py kc` | 7 s |
| KC 重建对照 | 6 s |
| Turnip 冷编 | 38 s |
| Rust Metal bridge 冷编 | 299 s |
| `product.py gpu --deps` 完整入口 | 143 s |
| `setup-env.py sources --part image`，含 EFI 和 Guest APFS 工具 | 143 s |
| 按 Master 头文件构建 APFS 模块 | 9 s |

干净 XNU 工作树在构建后仍通过 `git status --porcelain`。最终内核使用仓库原始段布局，覆盖 Master 的首轮副本。KC 解析出 79 个 fileset 条目、411,462 个 chained pointers，连续两次链接的 SHA256 相同。ArmCpu 与 ArmDTPlatform 链入内核，其余九个板级目标作为 KC 独立条目。首轮回传包含 Guest 原有的十个 xnulinux kext 目录，已移到 Master `out/wV/preexisting-native-kexts/`，最终 `native-kexts/` 只有本次重编的 11 个目标。

Master 的 `mkapfs` 和 `apfsck` 已在 64 MiB 临时镜像上通过格式化和文件系统检查。同步使用定向 rsync，未使用 `--delete`，写入限定于授权路径。

### SHA256

Master 端用 Guest 生成的清单逐个复验，共 67 个文件全部匹配。完整清单与逐文件结果见 `macos/out/wV/SHA256SUMS` 和 `macos/out/wV/SHA256-check.log`。主要二进制如下。

| 产物（相对 `macos/`） | 字节 | SHA256 |
| --- | ---: | --- |
| `out/k27/kernel-k27.macho` | 23,817,512 | `491123b6355e2e4289dc30b6134d23c198ae5a4dec3a5a07b49dcddf417b2d0f` |
| `out/k27/kc-k27.bin` | 89,784,320 | `6bb51aaa5d5c4002e97831606a1523e044c0684baaa64a637c5055547e12686f` |
| `out/metal/bridge/libnative_metal_bridge.a` | 273,633,824 | `2d778c9ec28579efffe4e6a4b02b41cb041ae39bc6f2c4f2b1ec371e6f813550` |
| `out/metal/mesa-tu/src/freedreno/vulkan/libvulkan_freedreno.dylib` | 17,726,662 | `15f506781f1de353c9a060569b0c5452ea5ab501a1c4babe082810aa5ad87c98` |
| `out/metal/plugin/NativeAdrenoMetal.bundle/Contents/MacOS/NativeAdrenoMetal` | 32,067,742 | `2e81567408eae5f9004a115819863dbb13483f2437c1cde05eda932cc0097d55` |
| `out/metal/plugin/NativeAdrenoMetal.bundle/Contents/MacOS/libvulkan_freedreno.dylib` | 17,726,662 | `15f506781f1de353c9a060569b0c5452ea5ab501a1c4babe082810aa5ad87c98` |
| `out/metal/shader-cache/Shader Cache.app/Contents/MacOS/ShaderCache` | 74,392 | `abee7ccddefc0e7692b696f628d3ad71f1b7ce56e7ec6572516eac4d57bd5e53` |
| `out/metal/shader-cache/Shader Cache.app/Contents/MacOS/ShaderCacheWorker` | 102,702 | `c507dcc41f8616a4f6345bed9fee329979bf3d3797812cdb4df39a74ff09bd81` |
| `out/boot-inputs/DarwinBoot.efi` | 36,864 | `3a4bda732c46f4ce7f2d41ffd4ec192d34dbe43e36febbaab6e624d1e927b43c` |
| `out/boot-inputs/UniXNU.efi` | 93,184 | `d891ab602f1bcd0383798de5ff0f99b47e464f91c3b6f62db7e33043c2c11ba7` |
| `toolchains/k27-apfs/apfs.ko` | 5,958,304 | `1eaccbac65998458c9450a214896498f04a32f9d24b725c6f3ea75c69aaf800d` |

### CDHash

Guest 与 Master 都运行了产品的 `bundle_hashes`，四个 CDHash 完全一致。独立检查核验了 arm64e 标头、ad-hoc SHA-256 CodeDirectory 和全部 12,107 个代码页。包的 `Info.plist` 入口及 `gpu-build.json` 合并摘要也通过校验。

| 用户态 Mach-O | CDHash | 校验页数 |
| --- | --- | ---: |
| `NativeAdrenoMetal` | `84d170e05d5dda204e6b6f799f7a90690f0e4a7b` | 7769 |
| `libvulkan_freedreno.dylib` | `25341a862d16c920a9e9e3e2675f2126ea016a68` | 4295 |
| `ShaderCache` | `866a1b0940e80e686e13edd4fa2461bbcaaffd1a` | 18 |
| `ShaderCacheWorker` | `3e1d10b907f941dc5dc3cb467b7844cf6204d2ff` | 25 |

`kernel-k27.macho`、KC 和板级可重定位对象用文件 SHA256 校验。CDHash 表对应 boot 生成信任缓存时读取的用户态 Mach-O。
