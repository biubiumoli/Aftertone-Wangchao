# 《余响：望潮号 / AFTERTONE: WANGCHAO》v3.1.0（沉浸式实操与全船电影级光照大版本）

> 望潮号近地轨道站 · 420 KM ｜ `[V]` 365 nm UV 紫外荧光勘察 · 4 项硬核实操机制 · `[Tab]` 00:17 矛盾连线 · 全船 13 处环境小机关 · 全 4 图体积光与 ACES 电影调色

## 本次 v3.1.0 更新内容（较 v2.3.2 跨代升级）

- **`[V]` 365 nm UV 紫外荧光勘察与 6 处隐藏线索**：工作灯独立拆分为 `[F]` 白光照明与 `[V]` 365 nm 紫外勘察。全船 4 张地图共布设 6 处自定义材质隐藏荧光贴花，白光下完全隐形（透明度与自发光均为 `0.0`），开启 `[V]` 紫光束照射约 `0.55 s` 后自动完成取证并记入调查板。
- **四项硬核实操机制**：潮汐泵房 `7.7 s` 高压间歇喷汽安全窗（爆喷推回 + `1.8 s` 镜头水雾打断，须卡 `3.4 s` 安全窗长按 `[E]` 三段锁死）；升降井 `PWR/06` 过载电弧跳闸、`1.5 s` 全舱黑灯与 `2.5 s` `8500 lm` 暗红脉动应急照明；档案库 `00:17` 铜盘 1D 石墨往复摩擦拓印；`MAG/09` 1 kHz 消磁头真实温控累积与 `1.2 s` 过热断电保护。
- **`[Tab]` 调查板「矛盾连线」与全船 13 处沉浸式环境小机关**：新增第 4 页签「矛盾连线」矢量贝塞尔发光连线推理，破解 4 组 `00:17` 时间线矛盾解锁深层对话质询；补齐 4 份检视纸张的斜光压痕显影材质；新增 6 处 Lumen 实体舱灯开关、4 处可旋开 `78°` 的铰链藏信柜门、2 台 `88.0–108.0 MHz` 轨道 FM 收音机与 1 处第七苗圃水培喷雾润叶按钮。
- **v3.0 电影级画面与无干扰交互底层**：全船 4 图统一升级体积雾丁达尔光柱、ACES 电影调色、Apple Silicon Lumen 调优、重工铆接舱门与零变形儿童体格及编织毛线帽；新增 `[Q]` 180° 声学听诊雷达与 12 处空间残响、5 块实机 3D 机台屏幕、底部 30% 无遮挡控制台、非阻塞悬浮字幕与 `[H]` 极简纯净 HUD 模式。

## 下载入口（macOS Apple Silicon 免费完整版）

本版本为 Apple Silicon 原生 `arm64` Shipping 构建，支持 M1 / M2 / M3 / M4 / M5 系列 Mac，要求 macOS 14.0（Sonoma）或更高版本，解压后约占用 2.9 GB 磁盘空间。

- **itch.io 官方发布页（v3.1.0 最新版，推荐直下）**：https://biubiugamehit.itch.io/aftertone-wangchao （Build `#2727292`，约 2.5 GB，免注册直下，支持 itch 客户端 113.93 MiB 增量热更新）
- **百度网盘国内单文件直连（v3.1.0 最新版，永久有效）**：https://pan.baidu.com/s/1YJ9Nt0AlP12wBa4tDvB0Lw （提取码 `9syj`，单文件 `Aftertone_v3.1.0_macOS_arm64.dmg`，约 2.6 GB）
- **GitHub Releases 官方发布页（分卷直下 + 1080p 演示视频）**：https://github.com/biubiumoli/Aftertone-Wangchao/releases/tag/v3.1.0
- **完整 `.dmg` 镜像 SHA-256**：`20e64940647f9a5afca23081bc93169c9eb2a818587ea9ba04b95fe1ea3908c5`

## 首次启动说明

个人免费开源作品未使用付费 Apple Developer 账号公证，首次打开如遇“无法验证开发者”或“文件已损坏”提示，请在终端执行一次以下命令解除隔离属性，随后直接双击启动：

```bash
xattr -cr /Applications/Aftertone.app
```

## 许可与合规声明

本仓库原创源码、配置、脚本与文档采用 Apache License 2.0 协议开源。预编译成品包内含 Unreal Engine 5.8 与 MetaHuman 运行时组件、Poly Haven（CC0 1.0）实拍材质与 3D 模型、NASA Visible Earth（公有领域）地球卫星纹理、Google Droid Sans Fallback（Apache-2.0）中文字体、本地 Qwen3-TTS（Apache-2.0）合成配音以及 AI 辅助生成的过场短片，详见 [THIRD_PARTY_LICENSES.md](../THIRD_PARTY_LICENSES.md)。
