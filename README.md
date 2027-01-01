# 红米 K50（rubens）内核云编译

用 GitHub Actions 为 **Redmi K50 / Redmi K50 标准版（rubens，12GB+256GB 等各存储版本通用）** 自动编译 Android 12 GKI 2.0 内核，默认集成 **BakaSU + SUSFS + NoMount + ZRAM LZ4KD/LZ4K + BBG + 网络增强 + CVE 修复链 + Unicode 修复**，并保持与原厂 `5.10.198` 相同的 `uname -r` 与构建时间。

> 本项目参考并复用了 [zzh20188/GKI_KernelSU_SUSFS](https://github.com/zzh20188/GKI_KernelSU_SUSFS)（固定提交 `52c4d421`）的 GKI 构建、SUSFS 兼容脚本、ZRAM LZ4 补丁栈、BBG/网络增强步骤与 CVE-2026-43499 修复链，以及 [Numbersf/Action-Build](https://github.com/Numbersf/Action-Build) 的 Unicode 补丁与极速编译思路（ccache + ThinLTO 链接缓存 + APT 缓存）。**KernelSU 变体、构建管理器通道与运行页面的「构建总结」参考了 [LingLuo17/AnyKernel3](https://github.com/LingLuo17/AnyKernel3)。** ZRAM 的 LZ4K/LZ4KD 与 BBRv3 补丁分别取其上游来源并固定在仓库内。感谢上游作者。

## 适用机型

- 机型：Redmi K50 / Redmi K50 标准版（代号 `rubens`，MT6895，GKI 2.0）；12GB+256GB 版本使用同一份内核，无需按内存/存储容量单独编译
- 原厂内核：`5.10.198-android12-9-00085-g226a9632f13d-ab11136126`
- 源码：AOSP 发布标签 `android12-5.10-2023-11_r2`（5.10.198，提交 `226a9632f13d`，与原厂一致）
- 默认 `uname -v`：`#1 SMP PREEMPT Wed Nov 22 14:16:37 UTC 2023`
- 默认编译者：`build-user@build-host`

如果你的手机 `uname -r` 不是 `5.10.198-...226a9632f13d...`（例如已经升级到 5.10.209 的 OS2.0 系统），请不要直接刷这个包，需要先按手机实际版本修改源码基线、`SUBLEVEL` 和版本后缀。

## 为什么源码是 AOSP

红米 K50 标准版（`rubens`）是 Android 12 **GKI 2.0** 设备：开机镜像里的内核 `Image` 由 Google 的 AOSP common 5.10 源码编译，小米/红米提供的是设备树、`vendor_boot` / `vendor_dlkm` 驱动模块和 ramdisk，而不是另起一套内核基线。原厂版本串里的 `g226a9632f13d` 正对应 AOSP 发布标签 `android12-5.10-2023-11_r2`，因此本仓库是在与原厂同源的 AOSP GKI 源码上集成各功能，并非把不相关的通用内核硬套到 K50。

## 默认集成

| 功能 | 默认 | 说明 |
| --- | --- | --- |
| BakaSU | 开启 | 最新 `main`，由 `kernel/setup.sh` 织入 |
| SUSFS | 开启 | `simonpunk/susfs4ksu` 的 `gki-android12-5.10`，默认固定提交 `276b2328` |
| NoMount | 开启 | `maxsteeel/nomount` dev 内核侧支持，`CONFIG_NOMOUNT=y` |
| ZRAM LZ4 增强 | 开启 | 升级内核 LZ4（ARM64 NEON）+ LZ4K/LZ4KD/LZ4K_OPLUS，内置 ZRAM 默认算法为 `lz4kd` |
| BBG 基带保护 | 开启 | `vc-teahouse/Baseband-guard` 内核 LSM，`CONFIG_BBG=y` |
| 网络增强 | 开启 | BBRv3 作为默认 TCP 拥塞控制，并启用 IPSet、FQ/CAKE、WireGuard、CIFS |
| CVE 修复链 | 开启 | CVE-2026-43499 + CVE-2026-53163 的 rtmutex/scoped_guard 修复链 |
| Unicode 不可见码点绕过修复 | 开启 | 固定 Action-Build 补丁；**源码已包含该修复时自动跳过**，打不上或仍含 `ignore_init` 则构建失败 |
| LTO | Thin LTO | 兼容老款 GKI 与 vendor 模块 |
| 构建管理器 | 正式 (Release) | 按所选通道下载上游管理器 APK，并让内核版本对齐到该管理器对应的提交 |
| 构建总结 | 自动生成 | 运行页面顶部显示变体、管理器版本与提交、通道及全部构建选项 |
| `/proc/config.gz` 伪装 | 开启 | 内核内嵌配置固定为 K50 OS1.0.14.0 原厂 `stock_defconfig`（`config/stock_defconfig`），不暴露实际编译开关 |
| 极速编译 | 开启 | 参考 Action-Build：ccache（上限 5G）+ ThinLTO 链接缓存（3G）+ APT 软件包缓存；首次运行生成缓存，之后同一变体的构建显著提速 |
| 产物 | AnyKernel3 + 管理器 APK | 保留原厂 boot 的 ramdisk，仅替换内核 `Image`；管理器 APK 以 `<变体>-Manager(<版本>)` 形式附带 |

## KernelSU 变体与构建管理器通道

**KernelSU 变体（`ksu_variant`）**

| 变体 | 说明 | 内核源码 | 管理器 APK 来源 |
| --- | --- | --- | --- |
| `BakaSU`（默认） | BakaSU，内核内置 SUSFS | `Baka-SU/BakaSU` `main` | 上游 Release / Actions 产物 |
| `KernelSU` | KernelSU 官方版（原 `Official` 选项）；启用 SUSFS 时内核侧跟随 `main` 最新提交（见下方说明） | `tiann/KernelSU` `main` | 上游 Release / Actions 产物 |
| `KernelSU-Next` | KernelSU-Next；开启 SUSFS 时使用自带 SUSFS 的 `pershoot/KernelSU-Next` `dev-susfs` 分支 | `KernelSU-Next/KernelSU-Next`（SUSFS：`pershoot/KernelSU-Next` `dev-susfs`） | 上游 Release / Actions 产物（`build-manager-ci.yml`） |
| `SukiSU-Nova` | **SukiSU-Nova**，即原 **SukiSU / SukiSU-Ultra** 更名后的项目（不是另一个老版 SukiSU）；管理器包名 `com.sukisu.nova`，APK 文件名以 `SukiSU_Nova_` 开头，应用显示名仍可能写作 SukiSU | `SukiSU-Nova/SukiSU-Nova`（主源为 Forgejo `shirkneko/SukiSU`，SUSFS 时切到 `builtin` 分支） | Forgejo `v3.0.1` Release / `manager-ci` 滚动发行版 |
| `FinaSU` | FinaSU，内核内置 SUSFS 支持，需要把管理器签名证书注入内核第二信任槽 | `LyraVoid/FinaSU` `master` | 上游 Release / Actions 产物 |

> **关于 SukiSU 和 SukiSU-Nova 的命名**：原工作流里的 `SukiSU` 选项背后拉取的仓库一直是 `SukiSU-Nova/SukiSU-Nova`，也就是 SukiSU 更名为 SukiSU-Nova（曾用名 SukiSU-Ultra）之后的同一个项目，并不是两个不同的 Root 方案。为了避免把 `SukiSU` 误认成老版 SukiSU，现在选项统一写为 `SukiSU-Nova`（原 `SukiSU` 项不再单独保留），原 `Official` 改名 `KernelSU`。SukiSU-Nova 的管理器 APK 文件名和应用显示名仍可能不带 "Nova"、只写 SukiSU，属正常现象，以包名 `com.sukisu.nova` 和来源为准。

> **关于内核与管理器的版本对齐**：`BakaSU`、`SukiSU-Nova`、`FinaSU` 以及关闭 SUSFS 时的 `KernelSU` / `KernelSU-Next`，内核源码会对齐到所选通道管理器对应的提交（内核版本号与管理器版本一致）。`KernelSU-Next` 开启 SUSFS 时使用 `pershoot/KernelSU-Next` 的 `dev-susfs` 分支，但版本号仍按管理器提交计算；`KernelSU` 官方版开启 SUSFS 时，SUSFS 的 KernelSU 驱动补丁随上游 `main` 同步，切到较早的发行标签会打不上补丁，因此内核侧保持 `main` 最新提交、版本号按 `main` 计算，正式通道的管理器版本号可能略低于内核版本，属正常现象。

**构建管理器通道（`build_channel`）**

| 通道 | 行为 |
| --- | --- |
| `正式 (Release)`（默认） | 下载各变体最新正式发行版的 arm64 管理器 APK（SukiSU-Nova 为 Forgejo 最新 Release），并把该发行标签对应的提交写入内核版本号，保证内核与管理器版本一致 |
| `最新 (HEAD)` | 取上游最新可用的测试管理器：GitHub 变体使用对应分支最新一次成功的 Actions `manager` / `Manager-release` 产物，SukiSU-Nova 使用 Forgejo 的 `manager-ci` 滚动发行版；内核版本同样对齐到该次构建的提交 |

每次构建都会：

- 把所选通道的管理器 APK 作为 `<变体>-Manager(<版本>)` artifact 上传（例如 `FinaSU-Manager(33499)`）；
- 在运行页面的 **构建总结** 中列出变体、管理器版本/提交、通道、构建开关与产物名称。

> FinaSU 内核通过管理器 APK 签名识别官方管理器：构建时会把所选通道管理器 APK 的签名证书（DER 尺寸与 SHA256）注入 `kernel/Kbuild` 的第二信任槽，因此请安装与本次构建同通道下载的管理器 APK。

## 可选开关

- Root 变体与构建管理器通道：见上一节（`ksu_variant`、`build_channel`）
- `use_nomount`、`use_zram`、`use_bbg`、`use_networking`、`cve_2026_43499_patch`、`fix_unicode_bypass`：均默认开启，可按需关闭
- `enable_susfs`：默认开启；关闭后 `SukiSU-Nova` 使用 `main` 分支（非内置 SUSFS），其余变体保持原有分支并打 SUSFS 主补丁
- `KPM`：仅 `SukiSU-Nova` 支持；BakaSU / KernelSU / KernelSU-Next / FinaSU 目前不支持 KPM，开启会被忽略并给出警告
- `fast_build`：极速编译，默认开启；启用 ccache、ThinLTO 链接缓存与 APT 软件包缓存三级缓存，关闭后只保留普通 ccache，不包装 `ld.lld`、不走 APT 缓存
- 自定义内核后缀和构建时间（默认值与原厂一致；后缀留空则自动生成随机标识）
- `susfs_commit`：默认固定到已验证提交，留空则跟踪上游最新

## 使用方法

1. Fork 或直接使用本仓库，打开 **Actions** → **编译红米 K50 内核（5.10.198）** → **Run workflow**。
2. 第一次构建保持默认值即可（BakaSU + 正式通道），所有功能默认开启；需要其他 Root 方案时再改 `KernelSU 变体` 与 `构建管理器通道`。
3. 等待约 20～30 分钟，在本次 Run 的 **Artifacts** 中下载：
   - `AnyKernel3-K50-<变体>-5.10.198`：AnyKernel3 卡刷包，**不要再次解压后刷入**；
   - `<变体>-Manager(<版本>)`：与本次内核匹配的管理器 APK；
   - `K50-5.10.198-SHA256`：可核对 `Image` 哈希。
   运行页面顶部的 **构建总结** 会显示变体、管理器版本与提交、通道和全部构建选项。
   首次使用某个变体时会先生成缓存（耗时与原来相近或略长），同一变体再次构建时命中缓存会明显加快。
4. **先备份原厂 boot**，再在已安装的 BakaSU / KernelSU / KernelSU-Next / SukiSU-Nova / FinaSU 管理器中「从存储安装」该 AnyKernel3 zip，重启。
5. 首次开机后安装与内核版本匹配的 Root 管理器（即第 3 步下载的 `<变体>-Manager(...)`）。

> 仅支持已经解锁 Bootloader 的设备。刷机有风险，请确保手里有原厂 `boot.img` 可通过 fastboot 救砖。

## 刷入后的模块搭配

- **SUSFS**：BakaSU 自带「SUSFS管理器」，刷入内核后保持该开关开启即可使用内置的 `ksu_susfs`。如果想用第三方 WebUI 的 `susfs4ksu` 模块，保留 BakaSU 内置 SUSFS 管理器开启、内置配置留空，所有规则统一在第三方 WebUI 中配置。
- **NoMount**：本仓库只编译内核侧 `CONFIG_NOMOUNT`，还需要刷入 [maxsteeel/nomount](https://github.com/maxsteeel/nomount) 的用户态挂载元模块（KernelSU 模块格式）。不刷模块时内核侧支持处于闲置状态，不影响其他功能。
- **BBG**：BBG 本身是内核内置的 LSM 保护，**不需要额外刷入用户态模块或安装 APK**；默认开启后用于阻止非法写入基带和关键分区/设备节点。
- **ZRAM LZ4KD**：驱动已编进内核，无需额外模块；实际 zram 容量由系统/宿主的 zram 配置决定，12GB+256GB 版本可直接使用默认 BBRv3 + LZ4KD 组合。
- **网络增强**：BBRv3 已设为内核默认拥塞控制，IPSet/Qdisc/WireGuard/CIFS 均为内核内建能力，无需额外模块。
- **KPM**：仅 SukiSU-Nova 支持（`CONFIG_KPM=y`）；关闭时会显式写入 `# CONFIG_KPM is not set`，因为上游 KPM 默认开启。BakaSU / KernelSU / KernelSU-Next / FinaSU 目前不支持 KPM。

## 和参考仓库的区别

- 固定为红米 K50 原厂对应的 Android 12 / 5.10.198 / `android12-5.10-2023-11_r2`（提交 `226a9632f13d`）源码，只需点一次 Run workflow。
- 所有功能默认打开（BakaSU + SUSFS + NoMount + ZRAM LZ4 + BBG + 网络增强 + CVE 修复链 + Unicode 修复），不再需要手动选择 `FILE`、`KSU_META`、补丁回退次数等参数。
- 参考 [LingLuo17/AnyKernel3](https://github.com/LingLuo17/AnyKernel3) 丰富了 KernelSU 变体：`BakaSU` / `KernelSU` / `KernelSU-Next` / `SukiSU-Nova` / `FinaSU`，并在选项与构建总结中写清 `SukiSU-Nova` 与原 `SukiSU` / `SukiSU-Ultra` 的更名关系。
- 新增构建管理器通道（正式 Release / 最新 HEAD）：自动下载对应通道的管理器 APK，按管理器提交对齐内核版本，FinaSU 还会注入管理器证书到第二信任槽。
- 参考 [Numbersf/Action-Build](https://github.com/Numbersf/Action-Build) 的极速构建思路加入 `fast_build`：ccache + ThinLTO 链接缓存（包装预编译 `ld.lld`，缓存存放 `$KERNEL_ROOT/.thinlto-cache`）+ APT 软件包缓存，三种缓存都用 `actions/cache` 跨运行复用。
- 参考 [shine55155/GKI_KernelSU_SUSFS](https://github.com/shine55155/GKI_KernelSU_SUSFS) 加入「Stock Config 伪装」：`config/stock_defconfig` 就是本机 K50 OS1.0.14.0（5.10.198）原厂内核的配置（与参考仓库同名文件 SHA256 完全一致）；构建时把 `kernel/Makefile` 中 `config_data` 的依赖从实际 `.config` 改为 `arch/arm64/configs/stock_defconfig`，让编译后的 `/proc/config.gz` 输出原厂配置而不是实际编译开关。
- 每次运行自动生成「构建总结」（运行页面顶部），列出变体、管理器版本/提交、通道与全部构建开关。
- 固定 SUSFS 提交和 SUSFS 补丁兼容脚本，避免上游更新导致同一配置突然编不过。
- 将 ZRAM、BBG、网络增强和 CVE 修复链依赖的补丁/脚本固定在仓库内，不依赖构建时拉取可变分支。
- 默认把内核版本后缀、构建时间、编译者对齐到 K50 原厂内核，减少 vendor 模块和检测层面的差异。
- 只上传 AnyKernel3、管理器 APK 和 SHA256，不生成通用的 64 MB boot 镜像，避免误刷不匹配的 ramdisk。

## 目录结构

```text
.github/workflows/build-k50.yml          # 唯一的构建工作流（含管理器通道与构建总结）
scripts/ksu_manager.py                   # 按变体 + 管理器通道获取上游管理器 APK
scripts/finasu_compat/extract_manager_cert.py  # 提取 FinaSU 管理器签名证书
scripts/cache_apt_pkgs.sh                # 极速编译：APT 软件包缓存安装脚本
zram/                                    # zzh20188 的 LZ4/LZ4HC NEON 加速与补丁脚本
config/zram.config                       # ZRAM 压缩算法配置片段
config/stock_defconfig                   # K50 OS1.0.14.0 原厂 5.10.198 配置（用于伪装 /proc/config.gz）
security_patch/                          # CVE-2026-43499 / CVE-2026-53163 修复链
third_party/SukiSU_patch/                # LZ4K/LZ4KD/LZ4K_OPLUS 源码与 5.10 补丁
third_party/kernel_patches/              # BBRv3 for android12-5.10 与 5.10 sysctl 前置补丁
README.md
LICENSE                                  # GPL-2.0
```

## 固定补丁来源

- zzh20188/GKI_KernelSU_SUSFS：`52c4d42183420bac8516d4a5880ed23de7696f81`（`zram/`、`config/zram.config`、`security_patch/`、SUSFS `apply.sh`）
- ShirkNeko/SukiSU_patch：`4ee085a39e3c95e44c9cac7af040e83bf926e6fa`（`other/zram/`）
- WildKernels/kernel_patches：`7960104be8495dcd0a06a0a6c05cddfebc922827`（`common/bbrv3/` 三个补丁）
- Numbersf/Action-Build：`449d142dff1cd76e935fb1a4fd107bf7dbe466f8`（Unicode 补丁）
- shine55155/GKI_KernelSU_SUSFS：`3a8974a57797028c9eba57094cfaae5514c6dad0`（`config/stock_defconfig`，SHA256 `59b3b3bc1ad1b87718c727796d454455d720a8a56462bc228945bd3f45936c4d`，与本机 `E:\Xiaomi\boot\OS1.0.14.0\stock_defconfig` 逐字节一致）

## 常见问题

**构建失败在哪里看？**
失败的 Run 里通常会附带 `K50-Build-Logs` artifact；没有附带时查看「编译内核」或对应补丁步骤末尾的报错。运行页面的「构建总结」也会显示构建状态。

**SukiSU 和 SukiSU-Nova 是同一个吗？**
是同一个项目的先后名字：SukiSU → SukiSU-Ultra → SukiSU-Nova。工作流里统一写 `SukiSU-Nova`，管理器包名 `com.sukisu.nova`；APK 文件名以 `SukiSU_Nova_` 开头，但应用显示名可能仍写作 SukiSU。

**想改回自己的后缀怎么办？**
把 `version` 输入改成例如 `-android12-BakaSU-SUSFS`，不要包含空格；构建产物会变成 `5.10.198-android12-BakaSU-SUSFS`。

**能直接用 Action-Build 的模块/管理器吗？**
可以沿用同一个 Root 管理器安装包，但不同 Root 管理器对应的内核不能混刷：`KernelSU` 需要官方 KernelSU 管理器，`KernelSU-Next` 需要 KernelSU-Next 管理器，`SukiSU-Nova` 需要 SukiSU-Nova 管理器（包名 `com.sukisu.nova`），`FinaSU` 需要 FinaSU 管理器（且应使用与内核同通道的 APK，否则签名校验不过），`BakaSU` 需要 BakaSU 管理器。每次构建都会附带匹配的管理器 APK。

**内核和管理器版本对不上怎么办？**
除 `KernelSU` 官方版开启 SUSFS 的情况外（内核跟随 `main`，版本号会略高于正式通道的发行版管理器），工作流会把内核源码对齐到所选通道管理器对应的提交，并在「构建总结」和管理器日志中显示管理器版本与提交；重新安装本次构建上传的 `<变体>-Manager(<版本>)` 即可。若想 KernelSU 官方版也严格对齐，可改用「最新 (HEAD)」通道，或把 `susfs_commit` 改成与所选发行版对应的 SUSFS 提交。

**极速编译（fast_build）是怎么加速的？缓存怎么清？**
开启后同时使用三层缓存：ccache 编译缓存（上限 5G）、ThinLTO 链接缓存（包装预编译 `ld.lld`，加 `--thinlto-cache-dir`/`--thinlto-cache-policy=cache_size_bytes=3g`，目录 `$KERNEL_ROOT/.thinlto-cache`）和 APT 软件包缓存（`scripts/cache_apt_pkgs.sh`）；三层缓存都只在构建成功后用 `actions/cache/save` 保存，命中后构建会明显变短。缓存是固定 key 的不可变快照（`k50-ccache-...-v1`、`k50-thinlto-...-v1`、`k50-apt-...-v1`）：上游内核或工具链更新后若感觉变慢，把工作流里对应 key 的 `-v1` 改成 `-v2` 重新生成，或在仓库的 Actions → Caches 页面手动删除旧缓存。GitHub 每个仓库的缓存总容量约 10GB，超出后旧缓存会自动淘汰。

**为什么 `/proc/config.gz` 显示的是原厂配置？**
这是有意做的「Stock Config 伪装」（参考 shine55155/GKI_KernelSU_SUSFS）：内核内嵌的 `config_data` 固定取自 `config/stock_defconfig`（K50 OS1.0.14.0 原厂 5.10.198 配置），不会暴露 SUSFS、BBG、ZRAM 等实际编译开关；实际生效的仍是构建时的真实配置。这样也可以避免某些检测通过对比 `/proc/config.gz` 识别出改版内核。

**想更新到 5.10.209？**
本工作流针对 5.10.198 的 `android12-5.10-2023-11_r2`，不建议只改 `SUBLEVEL` 而不换源码；应把工作流里的源码标签/提交、`198`、版本后缀和构建时间一起改为 5.10.209 对应的 AOSP 发布标签与值。

## 许可

GPL-2.0，详见 [LICENSE](LICENSE)。
