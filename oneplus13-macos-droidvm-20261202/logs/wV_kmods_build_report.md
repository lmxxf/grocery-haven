# OnePlus 13 宿主模块构建与离线审计

目标为 `6.6.66-android15-8-g29d86c5fc9dd-abogki428889875-4k`。本机构建通过严格的 Kbuild modpost，三枚模块已发布到 `host-phone/built-kmods/`。离线阶段未触碰手机。

## ABI 基准

我通过 HTTP Range 从 ColorOS 官方 PKR110 15.0.0.871 OTA 提取 boot 分区，验证 OTA manifest 分区 SHA256 `831924651ab3625df856ddf7df9ba9f51276cee93a682f428b7d724ab744c473`。其 arm64 Image 的 release、build ID、内嵌原始配置和 BTF 与 PJZ110 导出输入一致。Image SHA256 为 `ddd760da9fc14107921d99e1a61f0eeaff5f60be08b554a683491bab0190aa36`。BTF / 配置 SHA256 分别为 `c6af852df8adcb22804ec95cec787c19417422a2c3ec99415b4aabd55bc59afb`、`8ee64975fb4fb0ab267900f85bab7eb5ad40e11c84f2e5156b2cdb91001c2936`。

从 Image 自带的 `__ksymtab`、`__kcrctab` 和 GPL 表读出 8,552 项内核导出及命名空间，从其 GKI 策略表读出 8,719 项 unsigned module allowlist。`module_layout` 为 `0x4e276f37`，`vm_map_ram` 为 `0x9e58a0ea`，`vm_unmap_ram` 为 `0x03fd2571`。仅 96 枚 system_dlkm 的 vermagic 对应目标版本，另 399 枚 vendor_dlkm 分属两个 6.6.89 版本。对应目标的 system_dlkm CRC 与 Image 交叉核验均一致。

公开 OnePlus 6.6.66 源码使用 `9920459dfb0080dd8a81c41d95701483857f804a`，其 Kconfig 缺少 stock 的 `HMBIRD_SCHED`。编译使用真机配置转换出的 Kbuild 配置、Ubuntu Clang/LLD 18.1.3 和 stock Image 的导出表及 BTF。运行二进制使用 Android clang 18.0.0 r510928。离线核对实际对象、布局和 kCFI 哈希。

- ColorOS OTA [官方 CDN](https://component-ota-afs.coloros.com/component-ota/25/09/20/0bc7e8aca013444a99758910a569825f.zip)
- OnePlus [公开 6.6.66 源码](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8750/tree/9920459dfb0080dd8a81c41d95701483857f804a)

## 构建选择与 App 接口

- `gh_hugepage_reserve` 来自 Droid-VM `00c8a03`。App 读取和写入 `/sys/module/gh_hugepage_reserve/parameters/` 下的 `pool_want`、`pool_want_with_cma`、`acquire`、`refill_stat` 等，并可使用 `/dev/gh_pinprobe`。附 `magisk-gh-hugepage-reserve/`，没有开机加载脚本。Stock 不含可选的 `android_vh_free_one_page_bypass` hook。实际 `kallsyms_lookup_name` 的 kCFI 是 `0xaa7e236f`，和模块一致。上游 BTF helper 的 uchar 诊断来自其对 BTF char 的归类。
- `gunyah_host_share` 来自 Droid-VM `44e8ae5` 的 GKI6.6 版本，提供 `/dev/gunyah_share` 与 SHARE_BLOB、UNSHARE_BLOB、SHARE_DMABUF。Stock BTF 的 `gunyah_vm.vmid/rm/vm_status` 分别为 0、504、536 字节，与源码默认值一致。内置 dev APK 以 `android15-6.6/gunyah-host-share-gki-6.6.ko` 分发。6.1 的 kvcalloc 修复和 gfxstream 用的 gh_unmovable 不属于此三枚模块。
- `udmabuf` 提供 `/dev/udmabuf`，是 Linux 6.6.66 驱动的 GKI 模块化适配。stock 不导出原版直接引用的 `shmem_aops` 和 `memfd_fcntl`。适配用普通 tmpfs inode 和 address-space owner 校验，再读 BTF 核对过的 shmem seals，保留原有 F_SEAL_SHRINK 与 F_SEAL_WRITE 检查。另添加 GPL 模块元数据和 DMA_BUF 导入。未使用查找私有符号的后备路径。补丁见 `host-phone/built-kmods/udmabuf-oneplus-gki.patch`。

## 离线校验

| 模块 | `__versions` | 同版 system_dlkm 交叉证据 | 共享具名布局 |
| --- | ---: | ---: | ---: |
| gh_hugepage_reserve | 73 | 55 | 354 |
| gunyah_host_share | 52 | 40 | 277 |
| udmabuf | 37 | 25 | 369 |

162 条 CRC 含三份 module_layout 均与 stock Image 一致。所有 UND 都在真机 kallsyms、Image 导出表和 unsigned import allowlist，DMA_BUF namespace 已声明。三枚均为 ELF64 / AArch64 / ET_REL、e_flags 0、PAC GNU property，模块头 1,536 字节、64 字节对齐，vermagic 精确一致。Split BTF 用真机 base BTF 成功解码。共享具名 struct/union 大小和逐成员偏移无差异。模块私有或 UAPI 类型单列于 JSON。

38 项 kCFI 对照包括私有调用的目标入口字、kprobe/kretprobe 与可用 tracepoint 回调、三枚 init/exit 入口，全部和 Image 一致。逐段、重定位种类及字节摘要见 `abi-audit.json`、`validation.json`、`kcfi-check.txt`、`SHA256SUMS`。
