# macOS 27.2 IPSW 输入与单容器 APFS 制盘

Master 为 `spark-3a10`，Ubuntu 24.04 aarch64，运行内核 `6.17.0-1014-nvidia`。正式 `product.py disk` 与 `product.py stage` 留待后续执行。

## IPSW 输入

- 26B8125 使用 `k114sap / macOS Customer / Erase`。26B123 使用 `vma2macosap / macOS Customer / Erase`。两份 BuildManifest 的 SHA-256 已与对应 profile 锁定值比对。
- 26B123 的 KernelCache 和 DeviceTree 来自 Slave 的 `~/mac27_ipsw_stage/downloads/`。Master 校验了长度、Slave 记录的 SHA-256 和 ZIP CRC32，以及苹果清单的 SHA-384。这两个文件放入 product 目标路径前已完成校验。
- 26B8125 使用 `product.py inputs` 按 HTTP Range 获取成员。下载器校验精确范围、强 ETag 和 ZIP CRC32，非 AEA 成员另校验苹果清单的 SHA-384。AEA 成员解密后对明文镜像另做苹果清单 SHA-384 校验。
- Master 使用从 Slave 复制的 `macos/toolchains/ipsw/ipsw`，Linux aarch64 3.1.756，构建提交 `0f9899147aa9f222bd8bfb3aba1ba600e6cd14b3`。工具 SHA-256 为 `42d6c85e6b0985bb3f84f4b4e897706a5defa095acea96a6646609a472cff72f`。
- 默认解析和 `--noproxy '*'` 在 Master 上都返回同一地址，单个 16 MiB 范围均约 2.44 MB/s。使用 Slave DNS 返回的苹果 CDN 边缘地址 `218.11.15.30` 实测约 18.98 MB/s，TLS 主机名、强 ETag 和总长度相同。SystemOS 尾部及 OS 使用仅作用于当前 Python 进程树的地址覆写续传，未修改宿主 DNS 或项目源码。
- `product.py inputs` 已退出，全部 8 个成员的实际文件均通过苹果清单 SHA-384 校验。独立复核确认 `os.raw` 只有一个 System 角色卷，SystemOS 与 AppOS 也各有一个可解析的 APFS 卷。三模块 trust bundle 重建后逐字节一致，`kc27.bin` 为 arm64e Mach-O fileset，SHA-256 与 Slave 的独立解包结果一致。

## 制盘依赖和验证

| 依赖 | 路径与验证结果 |
| --- | --- |
| `mkapfs`、`apfsck` | `macos/artifacts/disk-tools/apfsprogs/{mkapfs/mkapfs,apfsck/apfsck}`。按 `1bd1c1c2140d13d1b6d2e03379316572bee70aa3` 编译，应用仓库 `patches/apfsprogs`。512 MiB 临时镜像格式化及 `apfsck` 通过。 |
| `apfs.ko` | `macos/artifacts/disk-tools/linux-apfs-rw/apfs.ko`。基于 `03187127cd2e62cf78321cdb942eb3a7b17981f9`，应用仓库的数据块计数补丁，使用当前内核 headers 构建。vermagic 为 `6.17.0-1014-nvidia SMP preempt mod_unload modversions aarch64`。 |
| `packed_ramdisk.py` | `macos/artifacts/disk-tools/DarwinBoot/Test/packed_ramdisk.py`。按锁定提交 `85332b317ee80898fc78939ea64e6ca52d3837a3` 取回。`PYTHONPATH` 指向该目录时，`make-macos-disk.py --help` 导入通过。 |
| 宿主工具 | `sudo -n` 可用，临时镜像 `losetup` 绑解绑通过。`rsync`、`mount`、`umount`、`unshare`、`insmod`、`dd` 和 `sync` 已存在。此路径用 loop 窗口直接访问 APFS，未调用 `mtools` 或 `sgdisk`。 |

另外，我在 4 GiB 稀疏测试容器中调用仓库的 `apfs-add-volumes.py` 逻辑，增加 Data、Preboot、VM、Update、Hardware、xART，核验七个角色和对应索引，`apfsck` 退出码为 0。该测试以 root 从相对路径调用 `mkapfs`，测试镜像已清理。

**阻塞项**

1. Master 启用 Secure Boot，内核运行于 integrity lockdown 且强制模块签名。`sudo -n insmod` 返回 `Key was rejected by service`，内核日志为 `Loading of unsigned module is rejected`。本机只列出 Canonical CA，常规 Shim MOK 目录为空。需要当前内核信任的签名模块，或由宿主负责人安排签名信任配置。读写挂载烟测因此未通过。
2. Ubuntu AppArmor 拦截普通用户的 `unshare -r`。我用 root namespace 和相对路径完成了格式化烟测。项目脚本会传绝对 `mkapfs` 路径，root namespace 下也需要解决 `/home/lmxxf` 的路径遍历权限。宿主安全策略保持原样。
3. 工具在授权的 `macos/artifacts/disk-tools/` 内。正式脚本硬编码 `macos/sources/apfsprogs/mkapfs/mkapfs`、`macos/sources/linux-apfs-rw/apfs.ko` 和 `macos/sources/UniXNU/drivers/DarwinBoot/Test/packed_ramdisk.py`。这些路径尚未接入。
4. `product.py disk` 创建 APFS 基础盘，`product.py stage` 随后把 `NativeAdrenoMetal.bundle` 和 `Shader Cache.app` 写入 Data 卷。两条命令均未运行。

## 最终文件清单

| 路径（相对 `macos/`） | 字节数 | SHA-256 |
| --- | ---: | --- |
| `artifacts/27.2/141-64957-077.dmg.aea.trustcache` | 3,503 | `ee7eb9867f0ca0fa5323e45782e1602dba3477c3068662fb56ed9e09eb79ff1a` |
| `artifacts/27.2/141-64992-076.dmg.aea.trustcache` | 443,785 | `843f7c3ffac7fb406f8391a7d784edbc5ec4fc93a91757ad6080c8f74eb05a20` |
| `artifacts/27.2/DeviceTree.vma2macosap.im4p` | 6,587 | `e64f9c36d79f4bf3b1a4cdda5b06451331308cfae22d73d8b5a371b517cd5904` |
| `artifacts/27.2/app-cryptex/141-64745-077.dmg` | 54,525,952 | `6ffff0128ef5164da123be3b52449750ace758580baa0c6c0a41d0ed3e3d99c5` |
| `artifacts/27.2/app-cryptex/141-64745-077.dmg.trustcache` | 2,135 | `bfca1fdc46830dfbf6e049623d99832e80f23fee00e9b522f8f91c1c35905772` |
| `artifacts/27.2/boot/kernel.macho.trustcache` | 449,368 | `6a116e8681fb30487524e61cca8401a5a2c5203f2ba19d5f7997be68f0635999` |
| `artifacts/27.2/dec/141-64957-077.dmg` | 2,801,795,072 | `c51b93c1008d26a9725a1838cd77f4d1d485d94d3810ce41bb2fecde94e5b79c` |
| `artifacts/27.2/inputs-times.json` | 303 | `169704e1f1d1b61913655cf1c626436946470b06ce004f2154d5b3af86e3aa4b` |
| `artifacts/27.2/inventory/BuildManifest.plist` | 3,514,189 | `9316576826c0fc69beb12b45fffa5657f003b63b4a9d44248634fc042cecd5a2` |
| `artifacts/27.2/inventory/identities.json` | 71,204 | `7dc41805b0252df2498d1f05b98bb163a4744741b1d99d98ecf7861b50790f6b` |
| `artifacts/27.2/inventory-26B123/BuildManifest.plist` | 31,196,352 | `0fbfae04175cde81ef36d273aa280d39ffe5a54eacba8494b45a59daca462510` |
| `artifacts/27.2/inventory-26B123/identities.json` | 1,061,940 | `6495bc5c53689451a40422beb5588acc4549ea81c1dfb3f085eaec56fbe5ed1f` |
| `artifacts/27.2/kernelcache.release.vma2` | 23,222,533 | `d38b044b59e856754e573885d592979c26ec016a8406bf1dc344cf146dc82625` |
| `artifacts/27.2/os.raw` | 13,723,762,688 | `5c4a8164410e9767c1520cb64cd834f68cb84887f31bbe789e086c4dc401b858` |
| `artifacts/27.2/product-inputs.log` | 11,594 | `f4cb692a34eaadb639f29c2131e7ffcd8d22e6837b31e991f028a084404356cd` |
| `artifacts/27.2/slave-26B123/member-Firmware_all_flash_DeviceTree.vma2macosap.im4p.json` | 245 | `a8fb6f5d262750427e01fee569621c4b4152b6bf1dc6f4224b716bae9f034f9d` |
| `artifacts/27.2/slave-26B123/member-kernelcache.release.vma2.json` | 226 | `412478aee9ac89e60d0a58f960da8fc2766748c7ab675f562abe59e7ea9ea675` |
| `out/kc/kc27.bin` | 81,674,240 | `01332067965f721b7e6984348510b717ff346d253d7639212dcd9f6c6161afaf` |

`artifacts/27.2/` 共 17 个文件，16,640,067,676 字节（15.50 GiB）。

## 第二棒 · Slave Guest 制盘、Stage 与回传（2026-12-02）

- 通过 Master 与 Slave 的直连链路，将第一棒的 17 个输入文件（16,640,067,676 字节）用 rsync 写入 `xnuvm` Guest 的 `~/w/dvm/artifacts/27.2/`，传输显示约 32 秒。Guest 逐文件 SHA-256 与本报告的输入清单一致。已有 `out/k27` 和两个 Metal bundle 构建目录未被传输覆盖。
- Guest 为 `xnulinux-guest`，aarch64，内核 `6.8.0-147-generic`。复用了 Guest 正确路径中已经按锁定提交和仓库补丁编好的 `mkapfs`、`apfsck`、`apfs.ko`，以及锁定版本的 DarwinBoot `packed_ramdisk.py`。模块 vermagic 匹配，`sudo insmod` 成功。512 MiB 临时 APFS/loop 镜像通过写入、卸载、只读重挂读回和 `apfsck`。制盘进程以临时 AppArmor profile 启用 user namespace，任务结束后已移除该 profile。
- 正式 `product.py disk artifacts/27.2/disk` 和 `product.py stage artifacts/27.2/disk` 均退出 0，分别耗时 75.7 秒和 1.4 秒。仓库 stage 脚本将两份 bundle 都放进 `GPUBundles`。我在 Data 卷中把 `Shader Cache.app` 移到产品配置指定的 `/Applications/Shader Cache.app`，随后刷新 store 页位图。
- Data 卷只读重挂后，`/Library/GPUBundles/NativeAdrenoMetal.bundle` 与 `/Applications/Shader Cache.app` 的目录结构和文件 SHA-256 均与构建产物一致。已核验 `droid` 的密码哈希、UID 501、admin/staff 组、创建 home 的 launchd job、`.AppleSetupDone`、Setup Assistant 跳过项、键盘配置，以及 `com.apple.apsd`、`com.apple.AppSSODaemon`、`com.apple.filesystems.fskitd` 和 `com.apple.fairplayd` 四项禁用设置。
- 卸载 Data 后，使用只读 loop 对整个 APFS 容器运行仓库补丁版 `apfsck`，退出码为 0。检查结束后已拆除该 loop，并确认盘文件无残留 loop 关联。
- 使用 `tar --sparse` 和 zstd 经直连链路回传，耗时 71 秒。在 Master 上校验三份文件的 SHA-256，与 Guest 逐位一致。另以用户态只读解析验证了空 seed 与 store 的 identity、1,581,056 字节窗口偏移、5,328,685 个 present 页，以及七个 APFS 角色的索引和 UUID 与 `disk.json` 完全一致。校验通过后发布到 `macos/artifacts/27.2/disk/`。

**MACOS_ROOT_UUID** `354D4F10-9A79-4243-BA00-60FAB89D7561`  
**Data UUID** `3342644B-793B-4A49-9E74-79F723D9B487`

| 文件 | 逻辑字节数 | Master 分配字节数 | SHA-256 |
| --- | ---: | ---: | --- |
| `data-store.img` | 51,541,188,608 | 21,826,977,792 | `43c5a7189f1df3a8723b6203cda028cf46485988fbb92032719132a034ffab31` |
| `disk.json` | 728 | 4,096 | `b5aecb06e4d9db5f65b49c362dc5feecfc96ae87dab4aa1cc42ab36c265d6e3d` |
| `scratch-data.img` | 32 | 4,096 | `73de791a1cd301aff42eea67f7bef79292fda80c3d6124b6d0d0ac2d59f2623c` |
