# 《余响：望潮号 / AFTERTONE: WANGCHAO》v4.0.0 版本发布说明

> 望潮号近地轨道站 · 420 KM ｜ 硬科幻科学性精修与 2,039 词条零重启中英双语 · VoxCPM2 48 kHz 演技配音与无硬字幕三轨 24 fps 过场 · 全船 15 角色零穿模精修、4K MetaHuman 换手与岑遥影院级活体微表演 · 全手柄 / Steam Deck `1280×800` 适配与 16 项双语成就

## 一、v3.4.0 → v4.0.0 全量升级总览

`v4.0.0` 是《余响：望潮号》迈向国际多语言发行与影院级视听质感的里程碑版本，涵盖 C1（硬科幻科学性精修与中英双语）、C2（高表现力 48 kHz 配音与三轨过场）、C3（全船 15 名角色零穿模与主角团特写精修）、C4（全手柄、Steam Deck `1280×800` 与 Steamworks 骨架）四大主体章节，以及终检阶段的岑遥影院级双升级、`RF-17` 潮汛号防穿模修复与 3 项体验加固。

### 1. 硬科幻 4+3 项科学性精修与 2,039 词条实时双语热切换（C1）

- **4 项工程与物理硬伤重构 + 3 项硬科幻背景补丁**：修正轨道交会与无线电工程细节（含 `CX-NAV` 250× 倍率顺时针轨道交会与 LVLH 相对运动逻辑、`HYD/04` 气液双缸标定、声学回波与舱体物理描述），同步补齐 3 项轨道站硬科幻背景档案。
- **零重启中英双语实时热切换**：建立完整双语架构（`Content/Localization/en.json` 共 `2,039` 条规范词条，`Content/Localization/cinema_subtitles.json` 驱动全部 8 条过场短片），覆盖对白、工业控制台、四页签设置中心、五页调查板、成就提示与过场字幕；游戏内可在简体中文与 English 间无重启即时切换，`Scripts/validate_localization.py --validate` 全量核验 `2,039 / 2,039` 100% 覆盖、`0` CJK 泄漏、`100%` Printf 格式符一致，并完整兼容 `v3.4` 中文旧存档迁移。

### 2. VoxCPM2 48 kHz 演技配音、岑遥分句情绪重录与三轨 24 fps 过场（C2 + 终检重录）

- **高表现力 48 kHz 演技配音与纯物理拟音母带**：全面升级为 48 kHz VoxCPM2 演技配音与纯物理 Foley 拟音母带；终检阶段针对冷眠室岑遥 8 句关键对白（`awake` / `meet` / `promise` / `record` / `confide` / `testimony` / `line` / `shoes`）引入 4 档 Qwen3-TTS VoiceDesign 情绪锚点 + VoxCPM2 BF16 48 kHz 分句情绪重录（`-16.0 LUFS` 母带标准，实测基频起伏饱满自然）。
- **无硬字幕 24 fps 过场与 24 条三轨锁步音画管线**：全部 8 条过场短片重制为纯净无硬字幕 24 fps 画面，分离为 24 条独立三轨音轨（人声 / 配乐 / 拟音，音画时长差 `0.0000 s`）并叠加实时动态双语字幕；统一过场预加载、暂停冻结、恢复续播、快跳过与退场销毁锁步机制，彻底杜绝音画错位与退场残音。

### 3. 全船 15 名角色零穿模精修、4K MetaHuman 换手与岑遥影院级微表演（C3 + 双升级）

- **全船 15 名角色 BVH 零穿模重调**：覆盖冷眠室、第七苗圃、医疗下层与逃生舱全船 15 名角色，完成盲区实机审校与零穿透校准；梁秋清除面部胡茬暗影与多余面部发丝并确保手部与躯干间隙 `>= 15 mm`。
- **6 名儿童 4K MetaHuman 雕塑换手与叙事手持道具**：第七苗圃与逃生舱 6 名儿童全部换装 4K MetaHuman 雕塑手部，定制 12 套独立前臂/手腕/指节姿态与 5 件叙事手持道具，逃生舱坐姿双手自然贴合膝面零悬空零穿模。
- **冷眠室岑遥影院级双升级**：
  - **自然姿态零穿模**：重调双臂与手部骨架，右前臂与右袖口干净悬空于床垫与大腿外侧（净距 `+9.83 cm`），左手五指自然搭靠屈起的左膝，保留自然赤足质感。
  - **下眼睑与下唇粉边根除**：采用双重根因修复（隐藏槽位 7 `eyeEdge` 材质 + 锁定 `SKM_MHC_CenYao_FaceMesh` 与 4 张面部烘焙贴图 `never_stream = True`），彻底消除首帧 LOD3/4 流式降级导致的下眼睑与下唇粉边穿出。
  - **活体微表演与声韵音素口型**：重构 `SEQ_CenYao_ClinicMaster`，加入自然呼吸肩胸起伏、真实眼跳与不规则眨眼、克制微表情（手部支撑锚点滑动 `<= 0.006 cm`）以及汉语声韵音素驱动的差异化口型（张合、圆唇、展唇分离，皮尔逊相关性 `0.977–0.983`）。
- **`RF-17` 潮汛号 4 状态零穿模修复**：重新标定上层中继站窗外货驳「潮汛号」在 4 种轨道状态下的相对坐标与朝向，各状态距站体安全间隙均 `>= 300 cm`，B1 待命态锁定不漂移。

### 4. 全手柄 / Steam Deck `1280×800` 适配、16 项双语成就与 Steamworks 骨架（C4）

- **原生全手柄控制与动态键位图标**：支持 Xbox / PlayStation / Steam Deck 手柄完整游玩（含左摇杆虚拟游标、右摇杆帧率无关视角与物件旋转、扳机键声纹微调与铜盘拓印、十字键对话与调频微调），所有 HUD 与菜单提示按当前输入设备在键鼠与手柄图标间即时切换。
- **Steam Deck `1280×800` 16:10 掌机界面验收**：全界面（主标题、自由探索、五页调查板、四页设置、对话选项、3D 控制台与过场字幕）在 `1280×800` 实机验证 0 重叠、0 越界、0 截断。
- **16 项双语成就与零侵入 Steamworks / Auto-Cloud 架构**：内置 16 项中英双语成就及本地原子写入账本 `aftertone_achievements.json`；默认编译（`AFTERTONE_ENABLE_STEAMWORKS=0`）不链接任何 Steam 运行时库，纯离线稳定运行；同时在 `Config/Steam/` 完整备齐 `SteamEngine.ini.template`（含 `Achievement_0_Id`..`Achievement_15_Id` 映射）、`steam_achievements_schema.vdf`（16/16 校验一致）及 4 文件 Steam Auto-Cloud 同步配置清单。

### 5. 交互细节与 720p / 高 DPI 体验加固（Stitch Loop 3 项收口）

- **FM 收音机调频弹窗全局互斥**：调频弹窗开启期间阻断世界交互、对话、工牌、调查板与物件检视叠开；`Esc` 与手柄 `B` 优先关闭调频弹窗并清零白噪/电台音轨音量，避免残音与误弹暂停菜单。
- **通风管 `F5`/`F9` 存档一致与旧档兼容**：Save v5 JSON 新增严格可选布尔字段 `insideVentTunnel`（旧档缺键默认 `false`，且仅在医疗下层生效），同图与跨图读档双向同步蹲姿胶囊（`52 cm`）、眼高（`32 cm`）与合法通风管坐标。
- **片头/片尾短片框 720p / 150% DPI 自适应**：实时监听逻辑视口分辨率与 DPI 缩放，在 `1280×720` 或 `1080p @ 150% DPI` 下自动收束短片视口尺寸（片头 `960×540`、片尾 `864×486`），确保底栏字幕与跳过按钮零重叠、零越界。

## 二、平台验证状态与当前封板边界

- **macOS Apple Silicon（`arm64`）Shipping 正式版 — 已全量实机验证**：支持 Apple Silicon Mac（M1 / M2 / M3 / M4 / M5），要求 macOS 14.0（Sonoma）或更高版本，解压后占用约 3.2 GB 磁盘空间。基于 `v4.0.0` `main` 分支已完成干净 `BuildCookRun` 打包、`CFBundleShortVersionString = 4.0.0` 校验、`codesign --verify --deep --strict` 签名校验、`hdiutil verify` 镜像完整性校验，以及挂载 `Aftertone_v4.0.0_macOS_arm64.dmg` 后直接运行镜像内 `Aftertone.app` 的 3 项 Shipping 实机冒烟回归（`v40_stitch_3fixes_audit` @ `1280×720 zh-CN`、`v40_c4_gamepad_steam_audit` @ `1280×800 en`、`v40_fix_rf17_and_lipsync` @ `1920×1080 zh-CN`，全部 `shipping=1` PASS）。
- **Windows 64 位（`Win64` DX12 / SM6）— 待云端实机编译与 DX12 PSO 验收**：Win64 DX12 / SM6 引擎配置、MSVC 静态兼容性、19 项核心 QA + 7 条通关路线自动化脚本（`Scripts/win64/01..03_*.ps1`）及云端操作指南（[docs/WINDOWS_CLOUD_BUILD_GUIDE.md](WINDOWS_CLOUD_BUILD_GUIDE.md)）均已随 `v4.0.0` 完整同步，**目前尚未在真实 Windows GPU 机器上执行 MSVC 编译与 DX12 PSO 采集验收**，待后续租用云端 Windows GPU 完成实机出包后再单独发布 Win64 预编译包。
- **分发说明**：`v4.0.0` 已完成本地封板与签名镜像归档（`Dist/Release_v4.0.0/Aftertone_v4.0.0_macOS_arm64.dmg`），公开下载通道（GitHub Releases / itch.io）将在正式上线时同步更新。

## 三、首次启动说明（macOS）

因个人免费开源作品未使用付费 Apple Developer 账号公证，首次双击若系统提示“无法验证开发者”或“文件已损坏”，请将镜像内的 `Aftertone.app` 拖入 `Applications` 文件夹后，在终端执行一次以下命令解除隔离属性，随后直接双击启动：

```bash
xattr -cr /Applications/Aftertone.app
```

## 四、许可与合规声明

本仓库原创源码、配置、脚本、本地化词条与文档采用 Apache License 2.0 协议开源。预编译成品包内含 Unreal Engine 5.8 与 MetaHuman 运行时组件、SIL OFL 1.1 开源字体（思源黑体、JetBrains Mono）、Google Droid Sans Fallback（Apache-2.0）、Poly Haven（CC0 1.0）实拍 PBR 与 3D 模型、NASA Visible Earth（公有领域）卫星纹理、本地 Qwen3-TTS（Apache-2.0）与 VoxCPM2（Apache-2.0）合成配音以及 AI 辅助生成的过场短片，详见 [THIRD_PARTY_LICENSES.md](../THIRD_PARTY_LICENSES.md)。
