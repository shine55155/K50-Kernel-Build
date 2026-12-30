# 红米 K50（rubens）内核云编译

用 GitHub Actions 为 **Redmi K50 / Redmi K50 标准版（rubens，12GB+256GB 等各存储版本通用）** 自动编译 Android 12 GKI 2.0 内核，默认集成 **BakaSU + SUSFS + NoMount + ZRAM LZ4KD/LZ4K + BBG + 网络增强 + CVE 修复链 + Unicode 修复**，并保持与原厂 `5.10.198` 相同的 `uname -r` 与构建时间。

> 本项目参考并复用了 [zzh20188/GKI_KernelSU_SUSFS](https://github.com/zzh20188/GKI_KernelSU_SUSFS)（固定提交 `52c4d421`）的 GKI 构建、SUSFS 兼容脚本、ZRAM LZ4 补丁栈、BBG/网络增强步骤与 CVE-2026-43499 修复链，以及 [Numbersf/Action-Build](https://github.com/Numbersf/Action-Build) 的 Unicode 补丁。ZRAM 的 LZ4K/LZ4KD 与 BBRv3 补丁分别取自其上游来源并固定在仓库内。感谢上游作者。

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
| 产物 | AnyKernel3 | 保留原厂 boot 的 ramdisk，仅替换内核 `Image` |

也可在运行时切换：

- Root 管理器：`BakaSU`（默认）、`SukiSU`、`Official`（KernelSU 官方）
- `use_nomount`、`use_zram`、`use_bbg`、`use_networking`、`cve_2026_43499_patch`、`fix_unicode_bypass`：均默认开启，可按需关闭
- `KPM`：BakaSU/SukiSU 可开启；Official 不支持，会自动忽略
- 自定义内核后缀和构建时间（默认值与原厂一致；后缀留空则自动生成随机标识）
- `susfs_commit`：默认固定到已验证提交，留空则跟踪上游最新

## 使用方法

1. Fork 或直接使用本仓库，打开 **Actions** → **编译红米 K50 内核（5.10.198）** → **Run workflow**。
2. 第一次构建保持默认值即可，所有功能默认开启。
3. 等待约 20～30 分钟，在本次 Run 的 **Artifacts** 中下载 `AnyKernel3-K50-BakaSU-5.10.198`。
   - 下载到的 zip 结构就是 AnyKernel3 包，**不要再次解压后刷入**。
   - 同时会提供 `K50-5.10.198-SHA256`，可核对 `Image` 哈希。
4. **先备份原厂 boot**，再在已安装的 BakaSU / KernelSU / SukiSU 管理器中「从存储安装」该 AnyKernel3 zip，重启。
5. 首次开机后安装与内核版本匹配的 Root 管理器（默认 BakaSU）。

> 仅支持已经解锁 Bootloader 的设备。刷机有风险，请确保手里有原厂 `boot.img` 可通过 fastboot 救砖。

## 刷入后的模块搭配

- **SUSFS**：BakaSU 自带「SUSFS管理器」，刷入内核后保持该开关开启即可使用内置的 `ksu_susfs`。如果想用第三方 WebUI 的 `susfs4ksu` 模块，保留 BakaSU 内置 SUSFS 管理器开启、内置配置留空，所有规则统一在第三方 WebUI 中配置。
- **NoMount**：本仓库只编译内核侧 `CONFIG_NOMOUNT`，还需要刷入 [maxsteeel/nomount](https://github.com/maxsteeel/nomount) 的用户态挂载元模块（KernelSU 模块格式）。不刷模块时内核侧支持处于闲置状态，不影响其他功能。
- **BBG**：BBG 本身是内核内置的 LSM 保护，**不需要额外刷入用户态模块或安装 APK**；默认开启后用于阻止非法写入基带和关键分区/设备节点。
- **ZRAM LZ4KD**：驱动已编进内核，无需额外模块；实际 zram 容量由系统/宿主的 zram 配置决定，12GB+256GB 版本可直接使用默认 BBRv3 + LZ4KD 组合。
- **网络增强**：BBRv3 已设为内核默认拥塞控制，IPSet/Qdisc/WireGuard/CIFS 均为内核内建能力，无需额外模块。

## 和参考仓库的区别

- 固定为红米 K50 原厂对应的 Android 12 / 5.10.198 / `android12-5.10-2023-11_r2`（提交 `226a9632f13d`）源码，只需点一次 Run workflow。
- 所有功能默认打开（BakaSU + SUSFS + NoMount + ZRAM LZ4 + BBG + 网络增强 + CVE 修复链 + Unicode 修复），不再需要手动选择 `FILE`、`KSU_META`、补丁回退次数等参数。
- 固定 SUSFS 提交和 SUSFS 补丁兼容脚本，避免上游更新导致同一配置突然编不过。
- 将 ZRAM、BBG、网络增强和 CVE 修复链依赖的补丁/脚本固定在仓库内，不依赖构建时拉取可变分支。
- 默认把内核版本后缀、构建时间、编译者对齐到 K50 原厂内核，减少 vendor 模块和检测层面的差异。
- 只上传 AnyKernel3 和 SHA256，不生成通用的 64 MB boot 镜像，避免误刷不匹配的 ramdisk。

## 目录结构

```text
.github/workflows/build-k50.yml   # 唯一的构建工作流
zram/                             # zzh20188 的 LZ4/LZ4HC NEON 加速与补丁脚本
config/zram.config                # ZRAM 压缩算法配置片段
security_patch/                   # CVE-2026-43499 / CVE-2026-53163 修复链
third_party/SukiSU_patch/         # LZ4K/LZ4KD/LZ4K_OPLUS 源码与 5.10 补丁
third_party/kernel_patches/       # BBRv3 for android12-5.10 与 5.10 sysctl 前置补丁
README.md
LICENSE                           # GPL-2.0
```

## 固定补丁来源

- zzh20188/GKI_KernelSU_SUSFS：`52c4d42183420bac8516d4a5880ed23de7696f81`（`zram/`、`config/zram.config`、`security_patch/`、SUSFS `apply.sh`）
- ShirkNeko/SukiSU_patch：`4ee085a39e3c95e44c9cac7af040e83bf926e6fa`（`other/zram/`）
- WildKernels/kernel_patches：`7960104be8495dcd0a06a0a6c05cddfebc922827`（`common/bbrv3/` 三个补丁）
- Numbersf/Action-Build：`449d142dff1cd76e935fb1a4fd107bf7dbe466f8`（Unicode 补丁）

## 常见问题

**构建失败在哪里看？**
失败的 Run 里通常会附带 `K50-Build-Logs` artifact；没有附带时查看「编译内核」或对应补丁步骤末尾的报错。

**想改回自己的后缀怎么办？**
把 `version` 输入改成例如 `-android12-BakaSU-SUSFS`，不要包含空格；构建产物会变成 `5.10.198-android12-BakaSU-SUSFS`。

**能直接用 Action-Build 的模块/管理器吗？**
可以沿用同一个 Root 管理器安装包。不同 Root 管理器对应的内核不能混刷，`SukiSU` 构建需要搭配 SukiSU 管理器，`Official` 需要搭配官方 KernelSU 管理器。

**想更新到 5.10.209？**
本工作流针对 5.10.198 的 `android12-5.10-2023-11_r2`，不建议只改 `SUBLEVEL` 而不换源码；应把工作流里的源码标签/提交、`198`、版本后缀和构建时间一起改为 5.10.209 对应的 AOSP 发布标签与值。

## 许可

GPL-2.0，详见 [LICENSE](LICENSE)。
