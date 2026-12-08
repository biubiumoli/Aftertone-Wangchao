# 《余响：望潮号 / AFTERTONE: WANGCHAO》v2.3.0（第一人称沉浸与活体交互升级版）

> 望潮号近地轨道站 · 420 KM ｜ UE 5.8 原生 58° 第一人称手臂与 MetaHuman RBF 真皮 · [F] 战术工作灯 · 材质脚步拟音 · 物理气闸转场 · NPC 活体视线与口型同步

## 本次 v2.3.0 核心升级亮点

- **UE 5.8 原生第一人称手臂与实机物理交互动画**：启用 UE 5.8 原生 `FirstPersonPrimitiveType::FirstPerson` + 独立 58° 手部视野与 `0.42` 深度范围缩放（手臂保持 1.0x 真实人体物理尺寸参与 Lumen 光照且零穿墙），直接挂载 MetaHuman `SKM_MHC_CenYao_BodyMesh` 并实时运行 220 骨骼 `ABP_Body_PostProcess` RBF 肌肉矫正；皮肤接入 Epic 原生 `SSP_skin_unified` 屏幕空间次表面散射、8K 掌纹/腕纹法线、`105x` 亚毫米细皮纹 `T_SkinMicro3_N` 与微孔腔体 `T_skinMicro3_CAV`，搭配全新暗海军蓝平缝工装袖口与全套实机动作（左手握持工作灯、右手点按控制台、右手 3/4 拧动阀门、左手轻触耳机）。
- **可开关 `[F]` 战术工作灯与拟真镜头手感**：新增 `[F]` 键左手战术工作灯（4200 lm 真实阴影聚光与体积光束，右上角毛玻璃 HUD 实时显示 `◆ 灯开 / ◇ 灯关`）；加入移动侧倾镜头微倾角、自然呼吸节律、二次方衰减微震以及 21 条 48 kHz 表面材质感知脚步与交互拟音（自动识别金属格栅、钢板、实木地板与通风管道）。
- **物理气闸跨图转场**：全站跨舱切换升级为带舱压平衡状态提示、气闸阀门拟音与镜头阻尼微震的物理过场体验。
- **全站 NPC 活体视线追踪、眨眼与语音口型同步**：为诊疗室、泵房、苗圃等关键 NPC 与六名孩童加入实时玩家视线追踪、自然眨眼与语音包络驱动口型同步，并补全全部 12 套孩童形变目标材质。
- **历史版本归档**：原 `v2.2.0`、`v2.1.0`、`v2.0.1` 源码与文档已完整保留在仓库对应 `release/*` 分支与 Git 标签。

## 下载直链（macOS Apple Silicon 免费单文件完整包）

因成品客户端安装包约 2.5 GB（超过 GitHub Releases 单文件 2 GiB 上限），正式试玩客户端通过以下直下入口免费分发：

- **itch.io 官方发布页（v2.3.0 最新版，推荐）**：https://biubiugamehit.itch.io/aftertone-wangchao （Build `#2641755`，约 2.5 GB，免注册直下，支持 itch 客户端增量更新）
- **本地 `.dmg` 镜像校验（`Aftertone_v2.3.0_macOS_arm64.dmg`）**：SHA-256 `dc2e756847bffddda0466e739b9cf30aa4dd45d70d25aa9b8c06b9e2e54fc772`（约 2.5 GB）

## 运行环境要求与首次启动说明

本版本为 Apple Silicon 原生 arm64 Shipping 构建，支持 M1 / M2 / M3 / M4 / M5 系列 Mac，要求 macOS 14.0（Sonoma）或更高版本，解压后约占用 2.8 GB 磁盘空间。当前版本暂未提供 Intel Mac 与 Windows 预编译包。

1. 从上述入口下载安装包，解压 zip 或双击挂载 `.dmg`，将里面的 `Aftertone.app`（系统显示名「余响：望潮号」）拖入 Applications 文件夹。
2. 个人免费开源作品未使用付费 Apple Developer 账号公证，首次打开如遇“无法验证开发者”或“文件已损坏”提示，请在终端执行一次以下命令解除隔离属性，随后直接双击启动。

```bash
xattr -cr /Applications/Aftertone.app
```

安装包内附带离线版中文通关手册 `全路线通关手册_WALKTHROUGH_CN.md` 与第三方许可声明，也可直接在线阅读本仓库的 [**全路线与 7 结局通关手册**](https://github.com/biubiumoli/Aftertone-Wangchao/blob/main/docs/WALKTHROUGH_CN.md)。

## 许可与合规声明

本仓库原创源码、配置、脚本与文档采用 Apache License 2.0 协议开源。预编译成品包内含 Unreal Engine 5.8 与 MetaHuman 运行时组件、Poly Haven（CC0 1.0）实拍材质与 3D 模型、NASA Visible Earth（公有领域）地球卫星纹理、Google Droid Sans Fallback（Apache-2.0）中文字体、本地 Qwen3-TTS（Apache-2.0）合成配音以及 AI 辅助生成的过场短片，详见 [THIRD_PARTY_LICENSES.md](https://github.com/biubiumoli/Aftertone-Wangchao/blob/main/THIRD_PARTY_LICENSES.md)。
