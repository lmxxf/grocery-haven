# 《红果免费漫剧》(com.kylin.read) 视频下滑去广告逆向与一键补丁方案

- **目标应用**：《红果免费漫剧》（包名 `com.kylin.read`，底层基于字节番茄 `com.dragon.read` 组件化引擎）
- **实测版本**：`v7.4.7.32`（`versionCode=74732`，`targetSdk=35`，无加固壳，共 26 个 DEX）
- **解决痛点**：点进漫剧视频播放页（`ShortSeriesActivity`）往下滑动切换下一集时，每隔几集强制插入全屏中插视频广告（含强制停留锁滑动画 `SeriesForceWatchSlideAnimator`）、动态漫贴片、完播贴片、暂停广告、横屏全屏广告及外流上下滑信息流广告。

---

## 一、目录文件清单与快速安装方法

| 文件 / 目录 | 说明 |
| :--- | :--- |
| `apk_parts/hongguo-manju-v7.4.7.32-noad.apk.part_*` | 去广告成品 APK 分卷（4 个 `<45 MiB` 分卷，绕过 GitHub 100MB 单文件限制） |
| `hongguo-manju-v7.4.7.32-noad.apk` | 本地现成完整去广告安装包（`151.37 MiB`，已签 v1+v2+v3，`.gitignore` 忽略单大包，跨机拉取后由分卷一键还原） |
| `install_to_phone.sh` | 一键合并分卷（若尚未合并）并安装到已连接 ADB 的安卓手机（支持 Root 绕过 ColorOS/HyperOS 商店拦截框静默秒装，无 Root 自动退回标准 `adb install`） |
| `patch_hongguo_apk.py` | 纯 Python 原位 DEX 字节码微创补丁 + 4KB 页对齐重打包签名脚本（后续 App 升级小版本可复用） |
| `hongguo_clean.jks` | 固定自签名证书（密码 `hongguo123`，别名 `clean`，保证后续自制升级包可同签名直接覆盖安装免卸载） |

### 1. 在新电脑上从 Git 拉取后还原并安装 APK

```bash
cd hongguo-manju-noad-20261128

# 方式 A：连上手机直接一键合并 + 安装
bash install_to_phone.sh

# 方式 B：仅合并出完整 APK（比如发微信/拷贝到别的手机手动点安装）
cat apk_parts/hongguo-manju-v7.4.7.32-noad.apk.part_* > hongguo-manju-v7.4.7.32-noad.apk
sha256sum -c apk_parts/sha256sum.txt
```

> **提示（一加 / OPPO ColorOS 手机手动安装避坑）**：如果不用 Root 直接手动点 APK 安装，ColorOS 安装器会提示“签名异常 / 未知来源”，把硕大的底部按钮做成 **【取消安装】**，而把真正的 **【继续安装】** 藏在中间风险说明灰色小字的最后四个字上；插电脑跑 `bash install_to_phone.sh` 若手机有 KernelSU/Magisk Root，会直接走底层 `su -c "pm install -r ..."` 零弹窗 1 秒装完。

---

## 二、逆向破案全过程（我们是怎么定位并切掉它的）

### 1. 确认包名、插件结构与保护机制
1. 通过 `adb shell su -c 'grep -la "红果免费漫剧" /data/app/*/*/base.apk'` 锁定包名为 `com.kylin.read`（`v7.4.7.32`）。
2. 检查 `/data/data/com.kylin.read/files/plugins` 下的 15 个动态插件（`minigame`、`appbrand`、`player`、`live`、`vmsdk` 等），确认**不存在外置穿山甲广告插件**，全部商业化广告控制逻辑均在主包 `base.apk` 的 `classes.dex ~ classes26.dex` 中，且未加壳。
3. 扫描全量 26 个 DEX 的签名校验引用，仅存在 Tinker 热补丁验签器（`com.tencent.tinker.lib.signature.*`），**无主包自毁式签名强校验**（重打包重签后手机号登录与视频播放完全正常）。

### 2. 顺藤摸瓜抓出“看视频下滑切集广告”的核心咽喉
利用手机内置 `/apex/com.android.art/bin/dexdump -d` 反汇编分析发现，字节番茄/红果工程采用严格的跨模块接口解耦，且**核心广告实现类高度集中在最后一个 `classes26.dex`**：

1. **全局广告配置总闸门 `Lq9Q99/gG96G;`（实现 `NsAdConfigManagerApi`）**：
   - `checkAdAvailable(String pos, String subPos) -> boolean`（里面甚至留着字节为 Google Play 过审写的 `UserRegionAdUtil.isGoogleMarket() -> "命中googleplay渠道，不出广告"` 分支）。将其改为返回 `false`，所有调用该总闸的场景直接走原生 `"服务端广告配置不可用"` 分支。
   - 静态方法 `g6Gg9GQ9(String) -> boolean`（`checkAdAvailableByAbTest`）与 `q9Qgq9Qq(String) -> boolean` 同步置 `false`。
2. **漫剧/短剧内流下滑切集中插广告双适配器（看视频出广告的直接真凶）**：
   - 适配器 1：`com.dragon.read.ad.onestop.seriessdk.adapter.qQgGq`（实现 `SeriesAdHostCore` 子接口）
   - 适配器 2：`com.dragon.read.ad.onestop.munion.adapter.MUnionSeriesAdSdkHostAdapter`（穿山甲 MUnion 聚合中插适配器）
   - **关键机制发现**：在 `Q9q66(SeriesAdScene) -> String`（内部日志标明原名为 `[isAdAllowed]`）与 `QG(SeriesAdScene) -> String` 中，**返回 `null` 代表允许展示中插广告，返回非空字符串代表拦截原因**！反汇编可见原生免广分支会调用 `com.dragon.read.ad.shortseries.privilege.g6Gg9GQ9.g69Q(seriesId)`，命中后打印 `"SDK宿主侧命中短剧免广权益，拦截广告"` 并返回字符串 `"短剧中插免广权益生效"`（`string@0x10afc`）。
   - 同时 `gG96G(int position, OneStopAdModel adModel) -> boolean` 是往视频播放流 `ViewPager2` 列表里实际插入广告页的 `[insertAd]` 动作。
   - **双保险切断**：让 `shortseries.privilege.g6Gg9GQ9` 的 `g69Q(String)`（单剧免广）和 `gQ96GqQQ()`（天级免广）直接返回 `true`；让两个适配器的 `Q9q66` / `QG` 直接返回原生字符串 `"短剧中插免广权益生效"`；让两个适配器的 `gG96G`（`insertAd`）直接返回 `false`。不插广告页，连强制停留倒计时锁滑的 `SeriesForceWatchSlideAnimator` 也自然永不触发。
3. **横屏全屏播放、动态漫贴片、完播贴片、暂停广告、外流与插屏弹窗一锅端（均在 `classes26.dex`）**：
   - **横屏全屏番剧免广**：`BsSeriesLandscapeAdServiceImpl.disableLandscapeMovieOrTvAd()Z` $\rightarrow$ 返回 `true`（点视频中央“全屏观看”横屏追番同样无广告）。
   - **动态漫剧贴片**：`MotionComicPatchAdImpl.enableMotionComicPatchAd()Z` & `canShowMotionComicPatchAd(...)Z` $\rightarrow$ 返回 `false`。
   - **完播贴片**：`PlayEndPatchAdServiceImpl.enableBackPatchAd()Z` $\rightarrow$ `false`，`tryRequest(...)V` $\rightarrow$ `return-void`，`createAdView(...)` $\rightarrow$ `null`。
   - **暂停广告**：`SeriesPauseAdImpl.enablePauseAd()Z` & `canShowPauseAd(...)Z` $\rightarrow$ `false`，`requestAd(...)V` $\rightarrow$ `return-void`。
   - **首页外流上下滑推荐视频广告**：`FeedDrawAdManager.getAd()` $\rightarrow$ `null`，`onPageCreate()V` & `onVideoChange()V` $\rightarrow$ `return-void`（连后台广告预拉取请求都不发）。
   - **Activity 插屏弹窗广告**：`LQqQ69/qq;.q9Qgq9Qq(AbsFragment)V`（实现 `IActivityScreenAdManager`）$\rightarrow$ `return-void`。

---

## 三、两个关键底层工程细节（为什么不用 apktool 反编译全包，而做二进制原位补丁）

1. **保持 `code_item` 16 字节头部不动以通过 ART `DexFileVerifier`**：
   - Android 的 `dexdump -c` 与 `dex2oat` 在校验 DEX 时，会沿着 `map_list` 的 `TYPE_CODE_ITEM` 段顺序紧挨着解析每一个方法的 `code_item`。如果某方法原本含有 `try-catch`（`tries_size > 0`），其指令区后紧跟 `try_item` 与 `encoded_catch_handler_list`。
   - 若贸然把头部的 `tries_size` 清零而不重排整个 DEX 偏移，校验器会漏跳尾部的异常表字节，错把异常表当成下一个方法的头部（报 `outs_size > registers_size`）。
   - 因此 `patch_hongguo_apk.py` **严格保留原 `code_item` 全部 16 字节头部不变**，仅将指令区开头改写为 1-unit 粒度的 `return-void` (`0e 00`) / `const/4 v0, #0/#1; return` (`12 00 0f 00` / `12 10 0f 00`)，剩余长度全部填满单字 `nop` (`00 00`)，保证任意偏移都是合法指令边界，最后重算 DEX 头部 SHA-1（偏移 `12..32`）与 Adler32（偏移 `8..12`），真机 `dexdump -c` 100% 校验通过。
2. **Android 11+ (`targetSdk=35`) 4KB 页对齐硬约束**：
   - `targetSdk >= 30` 要求 `resources.arsc` 必须保持 `ZIP_STORED`（不压缩）且按 **4 字节对齐**，未解压直载的 `lib/**/*.so` 必须保持 `ZIP_STORED` 且按 **4096 字节页对齐**。
   - `patch_hongguo_apk.py` 在重建 ZIP 时动态计算每个 `ZIP_STORED` 条目 Local Header 后的偏移，通过 `ZipInfo.extra` 自动补齐 `4096` / `4` 字节对齐填充，无需外部 `zipalign` 二进制即可通过 `apksigner verify -v` 校验。

---

## 四、后续官方新版一键打补丁方法

如果将来《红果免费漫剧》升级后你想重打新版（只要类名未发生大重构，大部分非混淆接口名如 `MotionComicPatchAdImpl`、`PlayEndPatchAdServiceImpl`、`SeriesPauseAdImpl`、`FeedDrawAdManager`、`BsSeriesLandscapeAdServiceImpl` 都是固定明文）：

```bash
# 1. 从手机拉取新版原包
APK_PATH=$(adb shell pm path com.kylin.read | head -n1 | cut -d: -f2 | tr -d '\r')
adb pull "$APK_PATH" ./orig_new.apk

# 2. 运行补丁脚本生成同签名净化版（与 hongguo_clean.jks 同签名，可直接 adb install -r 覆盖升级！）
python3 patch_hongguo_apk.py ./orig_new.apk ./hongguo-manju-new-noad.apk
```

---

## 五、真机实测结果（2026-11-28 · 一加 13 `PJZ110` Android 15）

- 冷启动秒进 `MainFragmentActivity`，零崩溃、零签名报错，账号正常在线；
- 点进漫剧视频播放页（`ShortSeriesActivity`），从 **第 1 集** 连续执行 **12 次** 下滑手势直达 **第 13 集**（`1 + 12 = 13`），再连续执行 **10 次** 下滑手势直达 **第 23 集**（`13 + 10 = 23`），全程 **0 中插广告页、0 贴片、0 弹窗**。
