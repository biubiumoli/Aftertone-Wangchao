# AFTERTONE: WANGCHAO — Steamworks & Steam Deck Release Checklist

## 1. Build Isolation & Steamworks Activation

1. Default builds (`AFTERTONE_ENABLE_STEAMWORKS=0`) link zero Steamworks libraries, never call `SteamAPI_RestartAppIfNecessary`, and persist achievements cleanly to the local atomic ledger `Saved/SaveGames/aftertone_achievements.json`.
2. Steam Depot builds activate Steamworks by:
   - Enabling `OnlineSubsystem` and `OnlineSubsystemSteam` in `AftertoneUE.uproject`.
   - Merging `Config/Steam/SteamEngine.ini.template` (including all 16 `Achievement_0_Id` .. `Achievement_15_Id` mappings required by UE `FOnlineAchievementsSteam`) into `Config/DefaultEngine.ini` with the assigned production `SteamDevAppId`.
   - Building with environment variable `AFTERTONE_ENABLE_STEAMWORKS=1` (or UBT `-Define:AFTERTONE_ENABLE_STEAMWORKS=1`).
3. Configure the 16 achievements in Steamworks Partner -> Technical Tools -> Stats & Achievements (using `Config/Steam/steam_achievements_schema.vdf` as the canonical localized reference, entering via the Partner web editor or CSV/localization bulk import, then uploading unlocked/locked 64×64 icons and publishing Steamworks changes). Verify 16/16 exact parity across C++, VDF, `SteamEngine.ini.template`, and `en.json` via `python3 Scripts/validate_localization.py --validate`.

## 2. Steam Auto-Cloud Save Mapping (4 Independent JSON Files)

Configure Steamworks Auto-Cloud Root Paths to synchronize strictly the 4 canonical player save files (keeping `AftertoneUserPrefs.json` machine-local so per-device resolution, graphics tier, and sensitivity never overwrite across desktop and Steam Deck):

| Cloud File | Purpose | Schema |
| :--- | :--- | :--- |
| `aftertone_slot0.json` | Active voyage save (Save v5) | Backward-compatible v3.4 / v4.0 JSON |
| `aftertone_endings.json` | Cross-run 7-ending dossier archive | Persistent JSON array |
| `aftertone_acoustics.json` | Cross-run 12-signature acoustic archive | Persistent JSON array |
| `aftertone_achievements.json` | Independent 16-achievement ledger | Schema v1 atomic JSON |

Recommended Auto-Cloud path rules:
- **Windows (`WinAppDataLocal`)**: `AftertoneUE/Saved/SaveGames` — patterns `aftertone_slot0.json`, `aftertone_endings.json`, `aftertone_acoustics.json`, `aftertone_achievements.json` (non-recursive).
- **macOS (`MacAppSupport`)**: `Epic/AftertoneUE/Saved/SaveGames` (sandboxed container or standard AppSupport depending on signing profile) — identical 4 filenames.
- **SteamOS / Proton (`WinAppDataLocal` inside compatdata prefix)**: automatically shares Windows Auto-Cloud rules seamlessly between PC and Steam Deck.

## 3. Steam Deck (`1280×800` 16:10) Controller Verification

- Native `1280×800` resolution validated with 0 HUD overlaps, 0 out-of-bounds panels, and crisp typography across Title, Free Exploration, Investigation Board (5 tabs including Achievements), Settings (Controls + Keybinds), Dialogue Choices, 3D Mechanical Consoles, and Cinema Subtitles.
- Standard Xbox / Steam Deck template ("Gamepad with Joystick Trackpad" recommended):
  - `L-Stick`: Move (0.15 radial deadzone) / Smooth Virtual Cursor in pointer UI
  - `R-Stick`: Frame-rate-independent Look (0.16 radial deadzone, configurable `GamepadSensitivity`, honors `Invert Y`) / Prop Inspect Rotate & Copper Rubbing
  - `A`: Interact / Hold-to-Commit (Valves, Cell, Breaker, Beacon, Dish) / Confirm Choice / Virtual Cursor Click / Skip Cinema
  - `B`: Back / Close Panel / Crouch
  - `X` / `Y`: White Worklight / 365 nm UV Forensics Lamp
  - `LB` / `RB`: Contact Mic / Recorder / Previous & Next Settings or Journal Tab
  - `LT` / `RT`: Zoom / Prop Action & Copper Rubbing / Voiceprint Fine Scrub
  - `D-Pad`: Dialogue Choice Cursor Navigation / Radio Tuning / Voiceprint Step / Quick Slider Step
  - `View` / `Menu`: Investigation Board / Pause Menu
  - `L3` / `R3`: Old Pass Inspect / Minimal HUD Toggle
- Dynamic button glyphs auto-switch cleanly between Keyboard/Mouse and Gamepad (`[A]`, `[LB]`, `[X]`, `[Y]`, `[RB]`, `[View]`, `[Menu]`) in both Simplified Chinese and English.

## 4. Steam Store AI-Generated Content Disclosure Draft

Use transparent, factual disclosure in Steamworks Partner -> Store Page -> Content Survey -> AI-Generated Content Disclosure:

> **Pre-Rendered & Development Assistance Disclosure**
> Certain pre-rendered audio/video and localization workflow assets in *Aftertone: Wangchao* were drafted or assisted with generative AI tools during production and manually edited, mixed, localized, and verified by the developer prior to shipping:
> - Pre-rendered opening and ending cinematic clips and background musical cues were generated with AI media models and edited/color-graded/mastered in post-production.
> - Voice lines and bilingual localization drafts were synthesized/assisted with AI speech and language tools and manually reviewed, timed, and audited for narrative accuracy.
> - **No live generative AI runs at runtime during gameplay.** All gameplay systems, 3D puzzles, physics, audio mixing, subtitles, and narrative branching run 100% locally and deterministically inside Unreal Engine 5.8.
