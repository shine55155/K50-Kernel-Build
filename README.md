# 红米 K50（rubens）内核云编译

用 GitHub Actions 为 **Redmi K50 / Redmi K50 标准版（rubens）** 自动编译 Android 12 GKI 2.0 内核，默认集成 **BakaSU + SUSFS + NoMount**，并保持与原厂 `5.10.198` 相同的 `uname -r` 与构建时间。

> 本项目参考并复用了 [zzh20188/GKI_KernelSU_SUSFS](https://github.com/zzh20188/GKI_KernelSU_SUSFS) 的 GKI 构建与 SUSFS 兼容思路，以及 [Numbersf/Action-Build](https://github.com/Numbersf/Action-Build) 的补丁/模块组织方式。感谢上游作者。

## 适用机型

- 机型：Redmi K50 / Redmi K50 标准版（代号 `rubens`，MT6895，GKI 2.0）
- 原厂内核：`5.10.198-android12-9-00085-g226a9632f13d-ab11136126`
- 源码：AOSP 发布标签 `android12-5.10-2023-11_r2`（5.10.198，提交 `226a9632f13d`，与原厂一致）
- 默认 `uname -v`：`#1 SMP PREEMPT Wed Nov 22 14:16:37 UTC 2023`
- 默认编译者：`build-user@build-host`

如果你的手机 `uname -r` 不是 `5.10.198-...226a9632f13d...`（例如已经升级到 5.10.209 的 OS2.0 系统），请不要直接刷这个包，需要先按手机实际版本修改源码基线、`SUBLEVEL` 和版本后缀。

## 为什么源码是 AOSP

红米 K50 标准版（`rubens`）是 Android 12 **GKI 2.0** 设备：开机镜像里的内核 `Image` 由 Google 的 AOSP common 5.10 源码编译，小米/红米提供的是设备树、`vendor_boot` / `vendor_dlkm` 驱动模块和 ramdisk，而不是另起一套内核基线。原厂版本串里的 `g226a9632f13d` 正对应 AOSP 发布标签 `android12-5.10-2023-11_r2`，因此本仓库是在与原厂同源的 AOSP GKI 源码上集成 BakaSU、SUSFS 和 NoMount，并非把不相关的通用内核硬套到 K50。

## 默认集成

| 功能 | 默认 | 说明 |
| --- | --- | --- |
| BakaSU | 开启 | 最新 `main`，由 `kernel/setup.sh` 织入 |
| SUSFS | 开启 | `simonpunk/susfs4ksu` 的 `gki-android12-5.10`，默认固定提交 `276b2328` |
| NoMount | 开启 | `maxsteeel/nomount` dev 内核侧支持，`CONFIG_NOMOUNT=y` |
| Unicode 不可见码点绕过修复 | 开启 | 固定 Action-Build 补丁，修复 `Default_Ignorable_Code_Point` 导致的路径绕过 |
| LTO | Thin LTO | 兼容老款 GKI 与 vendor 模块 |
| 产物 | AnyKernel3 | 保留原厂 boot 的 ramdisk，仅替换内核 `Image` |

也可在运行时切换：

- Root 管理器：`BakaSU`（默认）、`SukiSU`、`Official`（KernelSU 官方）
- Unicode 不可见码点绕过修复：默认开启，可独立关闭；即使关闭 SUSFS 也会按此开关应用
- `KPM`：BakaSU/SukiSU 可开启；Official 不支持，会自动忽略
- `BBG`：基带/关键分区保护，可选，默认关闭
- 自定义内核后缀和构建时间（默认值与原厂一致；后缀留空则自动生成随机标识）
- `susfs_commit`：默认固定到已验证提交，留空则跟踪上游最新

## 使用方法

1. Fork 或直接使用本仓库，打开 **Actions** → **编译红米 K50 内核（5.10.198）** → **Run workflow**。
2. 第一次构建保持默认值即可：`BakaSU`、`SUSFS=开`、`NoMount=开`。
3. 等待 15～25 分钟，在本次 Run 的 **Artifacts** 中下载 `AnyKernel3-K50-BakaSU-5.10.198`。
   - 下载到的 zip 结构就是 AnyKernel3 包，**不要再次解压后刷入**。
   - 同时会提供 `K50-5.10.198-SHA256`，可核对 `Image` 哈希。
4. **先备份原厂 boot**，再在已安装的 BakaSU / KernelSU / SukiSU 管理器中「从存储安装」该 AnyKernel3 zip，重启。
5. 首次开机后安装与内核版本匹配的 Root 管理器（默认 BakaSU）。

> 仅支持已经解锁 Bootloader 的设备。刷机有风险，请确保手里有原厂 `boot.img` 可通过 fastboot 救砖。

## 刷入后的模块搭配

- **SUSFS**：BakaSU 自带「SUSFS管理器」，刷入内核后保持该开关开启即可使用内置的 `ksu_susfs`。如果想用第三方 WebUI 的 `susfs4ksu` 模块，保留 BakaSU 内置 SUSFS 管理器开启、内置配置留空，所有规则统一在第三方 WebUI 中配置。
- **NoMount**：本仓库只编译内核侧 `CONFIG_NOMOUNT`，还需要刷入 [maxsteeel/nomount](https://github.com/maxsteeel/nomount) 的用户态挂载元模块（KernelSU 模块格式）。不刷模块时内核侧支持处于闲置状态，不影响其他功能。
- **BBG（可选）**：BBG 本身是内核内置的 LSM 保护，**不需要额外刷入用户态模块或安装 APK**；在 Run workflow 里把 `use_bbg` 设为开启并刷入对应内核后即生效，用于阻止非法写入基带和关键分区/设备节点。

## 和参考仓库的区别

- 固定为红米 K50 原厂对应的 Android 12 / 5.10.198 / `android12-5.10-2023-11_r2`（提交 `226a9632f13d`）源码，只需点一次 Run workflow。
- 默认打开 BakaSU + SUSFS + NoMount，不再需要手动选择 `FILE`、`KSU_META`、补丁回退次数等参数。
- 固定 SUSFS 提交和 SUSFS 补丁兼容脚本，避免上游更新导致同一配置突然编不过。
- 默认把内核版本后缀、构建时间、编译者对齐到 K50 原厂内核，减少 vendor 模块和检测层面的差异。
- 只上传 AnyKernel3 和 SHA256，不生成通用的 64 MB boot 镜像，避免误刷不匹配的 ramdisk。

## 目录结构

```text
.github/workflows/build-k50.yml   # 唯一的构建工作流
README.md
LICENSE                           # GPL-2.0
```

## 常见问题

**构建失败在哪里看？**
失败的 Run 里通常会附带 `K50-Build-Logs` artifact；没有附带时查看「编译内核」步骤末尾的报错。

**想改回自己的后缀怎么办？**
把 `version` 输入改成例如 `-android12-BakaSU-SUSFS`，不要包含空格；构建产物会变成 `5.10.198-android12-BakaSU-SUSFS`。

**能直接用 Action-Build 的模块/管理器吗？**
可以沿用同一个 Root 管理器安装包。不同 Root 管理器对应的内核不能混刷，`SukiSU` 构建需要搭配 SukiSU 管理器，`Official` 需要搭配官方 KernelSU 管理器。

**想更新到 5.10.209？**
本工作流针对 5.10.198 的 `android12-5.10-2023-11_r2`，不建议只改 `SUBLEVEL` 而不换源码；应把工作流里的源码标签/提交、`198`、版本后缀和构建时间一起改为 5.10.209 对应的 AOSP 发布标签与值。

## 许可

GPL-2.0，详见 [LICENSE](LICENSE)。