# 《余响：望潮号 / AFTERTONE: WANGCHAO》v2.0.1（macOS Apple Silicon 正式试玩版）

> 望潮号近地轨道站 · 420 KM ｜ 10 座互联舱室 · 4 条独立主线 · 7 重归港结局

## 运行环境要求

本版本为 Apple Silicon 原生 arm64 Shipping 构建，支持 M1 / M2 / M3 / M4 / M5 系列 Mac，要求 macOS 14.0（Sonoma）或更高版本，安装后约占用 2.6 GB 磁盘空间（镜像约 2.26 GiB）。当前版本暂未提供 Intel Mac 与 Windows 预编译包。

## 下载与安装说明

### 方式一 itch.io 单文件直下（推荐）

前往 [**https://biubiugamehit.itch.io/aftertone-wangchao**](https://biubiugamehit.itch.io/aftertone-wangchao) 免费直接下载完整 macOS Apple Silicon 客户端（免合并分卷），解压后将 `Aftertone.app` 拖入 Applications 文件夹，再按下方第 4 步执行一次解除隔离命令即可启动。

### 方式二 本页 GitHub Releases 分卷（备用）

因 GitHub Releases 单文件附件上限为 2 GiB，完整镜像 `Aftertone_v2.0.1_macOS_arm64.dmg`（2.26 GiB）已拆分为两份分卷上传。

1. 将两份分卷下载至同一目录（例如 `~/Downloads`），分别为 `Aftertone_v2.0.1_macOS_arm64.dmg.part.aa`（1.46 GiB）和 `Aftertone_v2.0.1_macOS_arm64.dmg.part.ab`（811 MiB）。
2. 打开终端进入下载目录，执行以下命令合并还原完整镜像。

```bash
cd ~/Downloads
cat Aftertone_v2.0.1_macOS_arm64.dmg.part.* > Aftertone_v2.0.1_macOS_arm64.dmg
```

3. 双击 `Aftertone_v2.0.1_macOS_arm64.dmg`，将里面的 `Aftertone.app`（显示名「余响：望潮号」）拖入 Applications 文件夹。
4. 个人免费作品未使用付费 Apple Developer 账号公证，首次打开如遇“无法验证开发者”或“文件已损坏”提示，请在终端执行一次以下命令解除隔离属性，随后直接双击启动。

```bash
xattr -cr /Applications/Aftertone.app
```

安装包内附带离线版中文通关手册 `全路线通关手册_WALKTHROUGH_CN.md` 与第三方许可声明。

## 文件完整性校验（SHA-256）

```text
10606a9f8b290a0ec831661c525cf6cd4754d31e8bd140d6dd261f6f31bd8c3e  Aftertone_v2.0.1_macOS_arm64.dmg
47489471f522d8fa9d9a1e3708a248ead8a7f572d91f8d790b410ce675f20835  Aftertone_v2.0.1_macOS_arm64.dmg.part.aa
d078fdf22110eadc9b96c598373ddee234cefd1ee8dede8f394dee4a6e8a2c3c  Aftertone_v2.0.1_macOS_arm64.dmg.part.ab
```

合并完成后可执行 `shasum -a 256 Aftertone_v2.0.1_macOS_arm64.dmg` 核对校验值是否一致。

## 许可与非商业试玩声明

本作属于个人免费非商业开源项目，项目源码、配置与文档采用 Apache License 2.0 协议开源。预编译成品包内含 Unreal Engine 5.8 与 MetaHuman 运行时组件、Google Droid Sans Fallback（Apache-2.0）中文字体、本地 Qwen3-TTS（Apache-2.0）合成语音以及 AI 辅助生成的过场短片，仅供玩家免费体验，不得拆包提取或二次分发成品包内的专有资产，详见 [THIRD_PARTY_LICENSES.md](../THIRD_PARTY_LICENSES.md)。
