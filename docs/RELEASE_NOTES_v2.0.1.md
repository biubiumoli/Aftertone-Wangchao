# 《余响：望潮号 / AFTERTONE: WANGCHAO》v2.0.1（macOS Apple Silicon 正式试玩版）

> 望潮号近地轨道站 · 420 KM ｜ 10 座互联舱室 · 4 条独立主线 · 7 重归港结局

## 下载直链（免费单文件，无需合并分卷）

因成品客户端压缩包约 2.2 GB（略超 GitHub Releases 单文件 2 GiB 上限），正式试玩客户端同时提供以下三个单文件直下入口，任选其一即可：

- **itch.io 官方发布页（推荐）**：https://biubiugamehit.itch.io/aftertone-wangchao （约 2.2 GB zip，免注册直下，支持 itch 客户端）
- **百度网盘分流（国内直连）**：https://pan.baidu.com/s/1NVIFgWb8MEtR_9u-bNJi_Q （提取码 `2u77`，约 2.26 GiB `.dmg`，永久有效）
- **Google Drive 完整镜像分流**：https://drive.google.com/file/d/1vPvDvmHmjrnfjxrbIeLtKGbrO7m6koh4/view?usp=sharing （约 2.26 GiB `.dmg`，SHA-256 为 `10606a9f8b290a0ec831661c525cf6cd4754d31e8bd140d6dd261f6f31bd8c3e`）

## 运行环境要求

本版本为 Apple Silicon 原生 arm64 Shipping 构建，支持 M1 / M2 / M3 / M4 / M5 系列 Mac，要求 macOS 14.0（Sonoma）或更高版本，解压后约占用 2.6 GB 磁盘空间。当前版本暂未提供 Intel Mac 与 Windows 预编译包。

## 安装与首次启动说明

1. 从上述任一链接免费下载安装包（itch.io 为 zip 包，Google Drive 为 `.dmg` 镜像）。
2. 双击解压 zip 或双击挂载 `.dmg`，将里面的 `Aftertone.app`（显示名「余响：望潮号」）拖入 Applications 文件夹。
3. 个人免费作品未使用付费 Apple Developer 账号公证，首次打开如遇“无法验证开发者”或“文件已损坏”提示，请在终端执行一次以下命令解除隔离属性，随后直接双击启动。

```bash
xattr -cr /Applications/Aftertone.app
```

安装包内附带离线版中文通关手册 `全路线通关手册_WALKTHROUGH_CN.md` 与第三方许可声明，也可直接在线阅读本仓库的 [**全路线与 7 结局通关手册**](https://github.com/biubiumoli/Aftertone-Wangchao/blob/main/docs/WALKTHROUGH_CN.md)。

## 许可与非商业试玩声明

本作属于个人免费非商业开源项目，本仓库源码、配置与文档采用 Apache License 2.0 协议开源。预编译成品包内含 Unreal Engine 5.8 与 MetaHuman 运行时组件、Google Droid Sans Fallback（Apache-2.0）中文字体、本地 Qwen3-TTS（Apache-2.0）合成语音以及 AI 辅助生成的过场短片，仅供玩家免费体验，不得拆包提取或二次分发成品包内的专有资产，详见 [THIRD_PARTY_LICENSES.md](https://github.com/biubiumoli/Aftertone-Wangchao/blob/main/THIRD_PARTY_LICENSES.md)。
