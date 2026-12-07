# 《余响：望潮号 / AFTERTONE: WANGCHAO》v2.1.0（实拍级材质与 3D 轨道地球视觉换代版）

> 望潮号近地轨道站 · 420 KM ｜ 全站 2K 实拍扫描 PBR · 三层 3D NASA 地球 · 毛玻璃航天 HUD · 动态景深

## 本次 v2.1.0 核心升级亮点

- **全站 2K 实拍 PBR 材质换代**：引入 7 套 2K 真实摄影扫描 CC0 PBR 贴图与 12 套高精度工业/生活 3D 模型，全面替换全 4 张地图共 70 套旧版程序化网格材质（含磨损铆接钢壁、锈蚀防滑钢格栅、哑光阳极氧化控制台、全站磨损金属气密门与暖色实木苗圃/档案库）。
- **四图窗外三层 3D NASA 轨道地球**：外环 270° 观景廊、潮汐大厅、休眠诊所与逃生艇坞全景舷窗外全面架设三层 3D 球体 NASA 卫星地球（大陆海洋实体内核 + 独立缓慢旋转的真实气旋云层壳 + 蔚蓝瑞利散射 Fresnel 大气边缘光），同步将雷达碟与潮汛号升级为实拍磨损装甲钢。
- **重工业细节与丝印信息板融入环境**：为潮汐泵房四座压力罐定制 3D 铆接圆顶、带紧固螺栓的钢箍、正面液位视窗与黄铜气压表；重做全站 11 套 3D 铸铁螺栓信息板外框与 18 套做旧丝印板面材质，彻底消除贴纸感；上层通风管换代为 5 层嵌套红橙体积定向受光湍流蒸汽。
- **毛玻璃航天 HUD、动态光学浅景深与锻造铁质工牌**：全套状态栏、手记与 11 套控制台升级为 UE 原生 `SBackgroundBlur` 实时毛玻璃与发光四角定位支架，精简左上角键位堆叠并引入琥珀色四弧聚焦准星；开启 `r.DepthOfFieldQuality=2` 并按手持道具精确对焦（24 cm–42 cm，`f/3.2`）；将旧挂绳工牌重塑为带四角微铆钉的锻造氧化铁边框、立体拉丝钢鳄鱼夹与高金属度蚀刻铁牌面。
- **历史版本归档**：原 `v2.0.1` 源码与文档已完整保留在仓库 [`release/v2.0.1`](https://github.com/biubiumoli/Aftertone-Wangchao/tree/release/v2.0.1) 分支与 `v2.0.1` 标签。

## 下载直链（macOS Apple Silicon 免费单文件完整包）

因成品客户端压缩包约 2.4 GB（超过 GitHub Releases 单文件 2 GiB 上限），正式试玩客户端通过以下直下入口免费分发（无需合并分卷）：

- **itch.io 官方发布页（v2.1.0 最新版，推荐）**：https://biubiugamehit.itch.io/aftertone-wangchao （Build `#2629668`，约 2.4 GB，免注册直下，支持 itch 客户端增量更新）
- **本地 DMG 校验和（`Aftertone_v2.1.0_macOS_arm64.dmg`）**：SHA-256 `b0e82908ff16c8ab455d1c446a6682bc017d97723f6b191cd01673f5b592cace`（国内百度网盘与 Google Drive `v2.1.0` 单文件镜像补充完成后将同步追加至本页与 README）

## 运行环境要求与首次启动说明

本版本为 Apple Silicon 原生 arm64 Shipping 构建，支持 M1 / M2 / M3 / M4 / M5 系列 Mac，要求 macOS 14.0（Sonoma）或更高版本，解压后约占用 2.8 GB 磁盘空间。当前版本暂未提供 Intel Mac 与 Windows 预编译包。

1. 从上述入口下载安装包，解压 zip 或双击挂载 `.dmg`，将里面的 `Aftertone.app`（显示名「余响：望潮号」）拖入 Applications 文件夹。
2. 个人免费开源作品未使用付费 Apple Developer 账号公证，首次打开如遇“无法验证开发者”或“文件已损坏”提示，请在终端执行一次以下命令解除隔离属性，随后直接双击启动。

```bash
xattr -cr /Applications/Aftertone.app
```

安装包内附带离线版中文通关手册 `全路线通关手册_WALKTHROUGH_CN.md` 与第三方许可声明，也可直接在线阅读本仓库的 [**全路线与 7 结局通关手册**](https://github.com/biubiumoli/Aftertone-Wangchao/blob/main/docs/WALKTHROUGH_CN.md)。

## 许可与合规声明

本仓库原创源码、配置、脚本与文档采用 Apache License 2.0 协议开源。预编译成品包内含 Unreal Engine 5.8 与 MetaHuman 运行时组件、Poly Haven（CC0 1.0）实拍材质与 3D 模型、NASA Visible Earth（公有领域）地球卫星纹理、Google Droid Sans Fallback（Apache-2.0）中文字体、本地 Qwen3-TTS（Apache-2.0）合成配音以及 AI 辅助生成的过场短片，详见 [THIRD_PARTY_LICENSES.md](https://github.com/biubiumoli/Aftertone-Wangchao/blob/main/THIRD_PARTY_LICENSES.md)。
