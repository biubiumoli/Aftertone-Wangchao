# 《余响 / AFTERTONE》v2.0.1（macOS Apple Silicon 正式试玩版）

> 望潮号近地轨道站 · 420 KM ｜ 10 座互联舱室 · 4 条独立主线 · 7 重归港结局

## 运行环境要求

- **芯片**：Apple Silicon Mac（M1 / M2 / M3 / M4 / M5，原生 `arm64` `Shipping` 构建）
- **系统**：macOS 14.0（Sonoma）或更高版本
- **磁盘空间**：安装后约占用 2.6 GB（镜像约 2.19 GiB）
- 当前版本暂未提供 Intel Mac 与 Windows 预编译包

## 下载与安装说明

因 GitHub Releases 单文件附件上限为 2 GiB，本版本的 `Aftertone_v2.0.1_macOS_arm64.dmg`（2.19 GiB）已切分为两个分卷上传：

1. 下载以下两个分卷文件到同一目录（如 `~/Downloads`）：
   - `Aftertone_v2.0.1_macOS_arm64.dmg.part.aa`（1.46 GiB）
   - `Aftertone_v2.0.1_macOS_arm64.dmg.part.ab`（746 MiB）
2. 打开「终端（Terminal）」，进入下载目录并合并还原完整镜像：

```bash
cd ~/Downloads
cat Aftertone_v2.0.1_macOS_arm64.dmg.part.* > Aftertone_v2.0.1_macOS_arm64.dmg
```

3. 双击 `Aftertone_v2.0.1_macOS_arm64.dmg`，将里面的 `Aftertone.app`（显示名 `余响 AFTERTONE`）拖入 `Applications`（应用程序）文件夹。
4. **解除 macOS Gatekeeper 隔离提示（必做）**：因个人免费作品未使用付费 Apple Developer 账号公证，首次打开若提示“无法验证开发者”或“文件已损坏”，请在终端执行一次：

```bash
xattr -cr /Applications/Aftertone.app
```

随后双击 `Aftertone.app` 即可开始游戏。镜像内已随附离线中文通关手册（`全路线通关手册_WALKTHROUGH_CN.md`）与第三方许可声明。

## 文件完整性校验（SHA-256）

```text
dec16df54479c654faeb615ff9a3a38fea421f84d124da322efadd42aa52749b  Aftertone_v2.0.1_macOS_arm64.dmg
0a02444167abf8887befdc40e2dd35d6cb134baee1906640a8d528fea5f963a4  Aftertone_v2.0.1_macOS_arm64.dmg.part.aa
52ae053fe218e96eeb61b10e6e8597fa343d964c665f7d1c65fc8c396aa65c16  Aftertone_v2.0.1_macOS_arm64.dmg.part.ab
```

可通过 `shasum -a 256 Aftertone_v2.0.1_macOS_arm64.dmg` 核对合并后的镜像是否完整无损。

## 许可与非商业试玩声明

- 本作品为个人免费非商业开源项目，项目代码与文档采用 Apache License 2.0 协议开源。
- 预编译成品包内包含 Unreal Engine 5.8 / MetaHuman 运行时内容、Google `Droid Sans Fallback`（Apache-2.0）中文字体、本地 `Qwen3-TTS`（Apache-2.0）语音合成与 AI 辅助生成的过场短片，仅供免费体验，不得拆包提取并二次分发成品包内的专有资产。详见 [THIRD_PARTY_LICENSES.md](../THIRD_PARTY_LICENSES.md)。
