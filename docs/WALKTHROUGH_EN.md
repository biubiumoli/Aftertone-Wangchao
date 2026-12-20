# AFTERTONE: WANGCHAO — Complete Routes, Mechanics & 7-Ending Walkthrough (v4.0)

This guide is verified directly against the v4.0 codebase and all four station maps. It covers live bilingual switching, default controls, acoustic and 3D physical puzzle solutions (incorporating the v4.0 aerospace, hydropneumatic, 500 V megohmmeter, and magnetic bias-erase revisions), optional forensic loops, all 4 main branches, all 7 endings, and post-clear Voyage Rewind branch jumps.

## Controls & System Settings

Every primary action can be rebound under `Esc` → **Settings** → **Keybinds**. Graphics quality presets (Low / Medium / High / Cinematic), 4-channel audio sliders (Master / Music / Voice / SFX), world FOV, subtitle scale (Standard / 122% Large), and UI language (**简体中文 / English live zero-restart hot-switch**) persist independently in `Saved/Config/AftertoneUserPrefs.json` and stay completely decoupled from Save v5 progress (`aftertone_slot0.json`), allowing seamless loading of saves across languages.

| Default Key | Function | Notes |
| --- | --- | --- |
| `W / A / S / D` | Move / Fine Tune | Standard movement; also scrubs the Voiceprint Aligner, vintage FM dial, and lead-copper disc graphite rubbing |
| Mouse / Trackpad / Arrows | Look / Rotate Prop | Tilt held 3D paper props to catch grazing cold light and reveal blue carbon impressions |
| `E` | Interact / Hold-to-Act | Tap to inspect or open consoles; hold `E` or `Space` for steam valves, winch hoist, power cell, main breaker, and broadcast dead-man switch |
| `Q` / `RMB` | Contact Mic & Hull Knock | Toggle between Open Radio and Contact Mic; while listening on Contact Mic, press `LMB` to knock on any metal bulkhead for 180° directional sonar replies |
| `F` | Tactical Worklight | Illuminates dark corridors, pump steam hazards, and maintenance ducts |
| `V` | 365nm UV Lamp | Reveals 6 invisible fluorescent marks across the station (~0.55 s scan to log; keeping the beam on logged marks displays English translation captions) |
| `R` | Voice Recorder & Broadcast Sample | Press `R` in Act 1 to sample the looping *"All hands evacuated"* breath cue for the Quarters Voiceprint Aligner; governs Cen Yao's on-record testimony in Cryo Clinic |
| `G` | Inspect Old Badge | Press `LMB` to flip to the back and flatten the curled yellow tape to read Cen Yao's hidden note |
| `C` / `Z` | Crouch / Optical Zoom | Crouch to crawl through maintenance vents; zoom in on wall engineering plaques, copper teeth marks, and nursery children |
| `Tab` | Investigation Board | 4 tabs: Voyage Log & Evidence, 12 Acoustic Spatial Memories, 7-Ending Archive, and the **00:17 Contradiction Board (4 pairs)** |
| `F5` / `F9` | Quick Save / Quick Load | Cross-map Save v5 persistence (`aftertone_slot0.json`); quick-save before irreversible decisions |
| `1 – 6` | Dialogue Choices | Or click directly (including Full Forensics confrontation options) |
| `Esc` | Back / Close / Pause | Exits consoles, lowers held 3D props (including the copper seal), or opens Pause & Settings |

> [!TIP]
> Completing any 1 ending permanently unlocks **★ Voyage Rewind · Direct Branch Select** on both the Title Screen and Arrival Report:
> - **Tide Hall · Before Single-Cell Choice**: Leaves the shortwave channel undecided so you can freely choose either the **Official Port Channel** or the **Ship-to-Ship Private Line (Chao Xun blue cylinders)** at the south panoramic window before committing to Route A or B.
> - **Tidal Pump Room · Before HYD/04 & Diverter**: Starts with Cen Yao awakened, the 00:17 medical carbon copy lifted, and both leaking steam valves sealed, leading straight into Endings 1–3.
> - **Voiceprint Archive · Before MAG/09 Master**: Starts with PWR/06 restored and the 00:17 copper seal rubbed, leading straight into Endings 4–7.

## Full Branch & 7-Ending Map

```mermaid
flowchart TD
    Act1["Act 1: Airlock COM/02 -> Quarters Voiceprint Aligner -> PWR-MAIN Single-Cell Choice"]
    Act1 -->|"Route A: Left Slot · Power Cryo Clinic (Lift offline)"| Clinic["Cryo Clinic C-07 -> Awaken Cen Yao -> Tidal Pump Room"]
    Act1 -->|"Route B: Right Slot · Power Cargo Lift (Clinic offline)"| Lift["Cargo Lift PWR/06 -> 00:17 Copper Seal Rubbing -> Voiceprint Archive"]

    Clinic --> Pumps["Pump Room: Seal 2 steam valves in 3.4s green window -> HYD/04 Hydropneumatic Accumulator -> Gas Diverter"]
    Pumps -->|"A1: Hold Pressure for Service Shaft (Save Liang Qiu)"| A1["Clinic Twin-Lock Towline -> Winch Hoist -> ACU/12 Coupler & Door Knock"]
    Pumps -->|"A2: Hold Pressure for Seventh Nursery"| A2["Northeast 3D Steam Vent -> ECLSS-07 Breathing Mix & 3D SSSL Knock"]

    A1 -->|"Follow Beluga Mural -> Quarters Folding Sling + NUR-07 ID & Grouping"| E1["Ending 1: Eight Signatures (All 8 recovered)"]
    A1 -->|"Skip Folding Sling, evacuate outer 3 children"| E2["Ending 2: Warmth of a Palm"]
    A2 --> E3["Ending 3: Six Small Chairs"]

    Lift --> Archive["ARC-03 Archive Terminal: Assign Single Outbound Channel"]
    Archive -->|"B1: Broadcast Incident Master to 12 Ports"| B1["00:17 Copper Seal -> MAG/09 1 kHz Bias-Erase Overdub -> RF/17 Bearing K07"]
    Archive -->|"B2: Guide Freight Barge Chao Xun"| B2["Record Ship-Calling Song -> MORSE-270 Signal Lamp R -> CX-NAV LVLH Rendezvous"]

    B1 -->|"Preserve all 6 original tracks"| E4["Ending 4: An Irrevocable Recording"]
    B1 -->|"Bias-erase child names [4-6], OR hold both Height Roster & Drill Tape"| E5["Ending 5: Unlisted Names"]
    B2 -->|"Light Port Beacon for Seventh Nursery"| E6["Ending 6: Spring in the Coordinates"]
    B2 -->|"Light Starboard Beacon for Service Shaft"| E7["Ending 7: A Light Over Black Water"]
```

## Two Optional Exploration Payoff Loops

1. **Pump Room 365nm UV Shortcut on HYD/04**: Press `V` in the Tidal Pump Room and scan the fluorescent chalk note above the red valves (`uv_pumps`: *"V-01 / V-03 3.4s relief window"*). Opening **HYD/04** then unlocks a purple-gold **★ [UV Shortcut] Cut directly to Old Yan's 3.4s stabilization bypass** button that locks both accumulators to `4.00 MPa` in one click.
2. **106.6 MHz Jury-Rigged Relay + 4/4 Contradictions → Hidden Confrontation & ★ FULL FORENSICS Badge**:
   - In Crew Quarters or Tide Hall, inspect the crew's smuggled vintage FM radio (which catches trans-ionospheric East China Sea coastal FM spillover across `88–108 MHz` on orbital pass) and tune with `A / D` or scroll wheel to **106.6 MHz** to intercept the jury-rigged civilian-band relay (*"This is Seventh Nursery… do not report zero…"*).
   - After gathering evidence and UV marks, press `Tab` → Tab 4 (**00:17 Contradictions**) and connect all 4 pairs (`deduce_1` through `deduce_4`; both Route A and Route B can legitimately unlock 4/4 via their respective clinic/manifest records and beluga/archive UV clues).
   - Completing both unlocks exclusive **★ [Full Forensics Confrontation]** dialogue with Lu He, Cen Yao, Liang Qiu, or ARC-03, and stamps the golden **★ FULL FORENSICS** badge onto any Arrival Report.

## Act 1 Common Opening (Airlock, Crew Quarters & Tide Hall)

### 1. Recovery Airlock (AX-01) & Ship-Wide Hull Sonar

1. Pull the highlighted **Maintenance Power Cell** on the north console to unlock the inner airlock bulkhead into Tide Hall.
2. Check the old locker tag to read the autonomous unmanned attitude-control record showing the last scheduled 420 km periodic reboost outside the quarantine perimeter (explaining how Wangchao Station avoided orbital decay for three years while its rotating centrifuge ring maintained simulated gravity).
3. Press `R` to sample the recurring breath catch inside the *"All hands evacuated"* loop, and try `[Q]` Contact Mic + `LMB` wall knocks to locate directional sonar echoes across any of the four station maps.
4. Operate the south **COM/02 Beacon Duplex Console**: click the red mute button to silence the looping broadcast speaker, then transmit **Short-Long-Short** and **Long-Short-Short** cadences. Compare the two paper tapes—one loops a dead `SSL` recording while the live line adapts to your rhythm. Connect the live line to clear COM/02.
5. Press `G` to inspect A-Cheng's old badge, flip it with `LMB`, flatten the curled tape, and tilt it under the cold overhead light to reveal Cen Yao's handwritten line: *"When the last ferry docks, call me. I'll come get you."*

### 2. Crew Quarters (Q-04) & Dual-Track Voiceprint Aligner

Enter Crew Quarters from the north corridor of Tide Hall:

- Inspect the **Height Roster** on the desk (contract reverse listing all six nursery children).
- Press `E` at the bedside reel-to-reel deck to open the bottom-docked **Dual-Track Voiceprint Aligner** while the 3D twin aluminum reels spin above. Drag directly on the waveform (or use scroll wheel / `A` / `D` / nudge buttons) to align the amber rehearsal tape with the cyan COM/02 broadcast breath peak within **±35 ms**, then click **Lock & Extract Independent Time Track**.
- The **Folding Transfer Pod** inside the northwest tool cabinet unlocks after observing the Seventh Nursery beluga mural (or with Cen Yao's on-record voiceprint) and is required for Ending 1 (*Eight Signatures*).

### 3. Tide Hall (RING-00) Shortwave & Single-Cell Distribution

1. At the south panoramic window, press `E` to contact **Lu He** aboard freight barge *Chao Xun*: transferring her to **East China Sea Recovery Port (Official Channel)** opens the 00:17 blue carbon copy & pod-bay countersignature chain; keeping a **Ship-to-Ship Private Line** arms two emergency blue oxygen cylinders awaiting the old pier lamp code (`· — ·`).
2. Approach **PWR-MAIN** on the east bulkhead (3D twin-slot titanium housing: Left Slot A cyan = Cryo Clinic, Right Slot B amber = Cargo Lift). Choose your route and **hold `E` or `Space` for 1.5 s**—the single power cell slides in and fuses permanently while the unpowered wing drops into emergency red blackout.

## Route A: Cryo Clinic & Tidal Pump Room (Endings 1 / 2 / 3)

### 1. Cryo Clinic (C-07)

Wait for the cryo pod to warm up, talk to Cen Yao, and choose whether to extinguish the `[R]` recording lamp. Inspect the **Medical Chart** (lift the top sheet with `LMB` and tilt to reveal the 00:17 blue carbon impression; margin notes document how the three-year deep solar minimum and the nursery's outer double-walled potable water tank shielding kept pediatric radiation doses well within safe bounds). Check the C-07 telemetry console, scan the UV coolant handprint by the rescue cabinet, and enter the south airlock to the Tidal Pump Room.

### 2. Tidal Pump Room (HYD-04): Steam Valves, Hydropneumatic Accumulator & Diverter

1. **Seal the 2 Leaking Steam Valves in the 3.4 s Green Window**: Among the four red handwheel valves, northwest **V-01** and southeast **V-03** cycle on a **7.7 s period** (3.4 s high-pressure blast → **3.4 s green safe window** → 0.9 s amber hiss warning). Use `[Q]` Contact Mic or watch the indicator beacon, then **hold `E`** through three turn stages during the green window. Sealing both unlocks **HYD/04**.
2. **Operate HYD/04 Hydropneumatic Accumulator (N2 Back-Pressure Interlock)**: Isothermal Boyle's law governs the compressible nitrogen gas bladders driving the 3D transparent hydraulic sight glasses (`V_A = 20 L`, `V_B = 60 L`, `Bypass = 20 L`). Reach **4.00 MPa** across `80 L` (`320 MPa·L` total) with Bypass zeroed:
   - **Standard Physics Solution**: ① Close Bypass Leak Valve → ② Recover Bypass Residual (`+40 MPa·L` into Sub B) → ③ Inject 1× N2 Bottle (`+120 MPa·L` → `160 + 40 + 120 = 320 MPa·L`) → ④ Open Equalization Valve (`320 / 80 = 4.00 MPa`, hydraulic interlock releases green).
   - **UV Shortcut**: If you scanned `uv_pumps`, click the purple-gold **★ [UV Shortcut]** bar to lock `4.00 MPa` directly.
3. **Gas Diverter Valve (A1 / A2 Split)**: Hold the lever for 1.5 s toward **Service Shaft** (A1) or **Seventh Nursery** (A2).

### 3. Branch A1: Rescue Liang Qiu & Seventh Nursery (Endings 1 & 2)

1. Return to Cryo Clinic C-07 and retrieve the **Twin-Lock Towline** from the yellow-handled rescue cabinet.
2. Back at the Pump Room winch, **hold `E` / `Space`** across three hoist stages to pull Liang Qiu up (release for ~0.4 s whenever cable tension spikes red).
3. In the Seventh Nursery vestibule, tune **ACU/12**: Channel 1 = 4 cycles (100 Hz), Phase 135°; Channel 2 = 6 cycles (150 Hz), Phase 225°. In Stage 2, step up to the steel door and tap **three short, one long (`SSSL`: short < 0.32 s, long ≥ 0.32 s)** using `Space` or `LMB`.
4. **NUR-07 Visual ID & Weight-Balanced Grouping**:
   - **Ending 1 — *Eight Signatures*** (all 8 recovered): After viewing the beluga mural, backtrack to Crew Quarters for the **Folding Transfer Pod**, then open **NUR-07**. Visual ID left to right: **Xiaosui** (tallest, mustard raglan), **Douzi** (sage hoodie + terracotta beanie), **A-Zhao** (striped shirt, leaning left, shortest). Each group limit is **≤ 45 kg**; inner-room children (Douzi / Xiami / A-Zhao) must ride Pod A or B, and A-Zhao cannot be alone. Valid split: Pod A = **Xiaosui (24) + Douzi (17) = 41 kg**, Pod B = **Xiami (15) + A-Zhao (13) = 28 kg**, Walk = **Xiaonan (22) + Yanyan (19) = 41 kg**. Depart via **POD-04**.
   - **Ending 2 — *Warmth of a Palm***: Evacuate immediately with Liang Qiu and the outer three children without retrieving the folding transfer pod.

### 4. Branch A2: 3D Steam Vent & ECLSS-07 (Ending 3 — *Six Small Chairs*)

1. After diverting pressure to Seventh Nursery, climb the northeast yellow ladder (`E`) into the upper 3D maintenance duct, time your crawl past both cyclic steam jets, and drop into the nursery vestibule.
2. Operate **ECLSS-07** (target total pressure `95–105 kPa`, `O2 19.5%–23.5%`, `CO2 < 0.5%`): while Wangchao's main ring ran on regenerative molecular sieves for three years, sealed-hatch emergencies rely on **single-use emergency LiOH cartridges**. Bleed `O2` from `55 kPa` down to **~21 kPa**, boost `N2` from `25 kPa` up to **~75 kPa**, engage the **Emergency LiOH Cartridge** (`CO2 → 0.2 kPa`), lock the breathing mix, then tap **three short, one long (`SSSL`)** on the door to evacuate all six children via **POD-04**.

## Route B: Cargo Lift, Voiceprint Archive & 270° Observation Gallery (Endings 4 / 5 / 6 / 7)

### 1. Cargo Lift (PWR/06): 500 V Megohmmeter Flashover & 48 V DC Load-Shedding

1. **Stage 1 · 500 V DC Megohmmeter Insulation Test (Safe Floor ≥ 5.0 MΩ)**: Probe feeds A / B / C / D. On **Feed C (Inspection Strip)**, moisture and salt-fog carbonized tracking has dropped insulation to **0.2 MΩ**, causing the **500 V DC test pulse** to flash across the carbonized gap in a blue-white 3D arc and slam the analog needle into the red zone. Click **Isolate Selected Fault Feed** to throw the 3D knife switch 54° open.
2. **Stage 2 · 48 V DC Bus Load-Shedding (Limit 30.0 A / 1440 W)**: Keep **L-01 Lift Motor (960 W / 20 A)** and **L-02 Rail Lock (240 W / 5 A)** online, shed **L-03 Shaft Fan (8 A)** and **L-04 Defrost (9 A)** (`42.0 A → 25.0 A`), then exit to the 3D cabinet and **hold `E` / `Space` for 1.5 s** to throw the physical 48 V main breaker and raise the cargo platform.

### 2. 00:17 Lead-Copper Disc Dynamic Graphite Rubbing

Press `E` on the **00:17 Lead-Copper Disc** atop the raised cargo platform. Scrub horizontally with the mouse (or tap `A / D` / `Space`) from 0% to 100% until the graphite coating reveals the mechanical clock teeth stamped at station time `00:17`.

### 3. Voiceprint Archive (ARC-03) Channel Split

- **Branch B1 · Public Incident Broadcast (Ending 4 — *An Irrevocable Recording* / Ending 5 — *Unlisted Names*)**:
  1. Operate **MAG/09 1 kHz Bias-Erase Overdub Deck** (`0.0–8.0 s` = core evidence [1–3], NEVER erase; `8.0–16.0 s` = six children's real names [4–6]):
     - **Child-Safe Redaction Path**: Click **▶ Start Redaction (7.0s)** to cue 1 s before the children's voices, then hold `Space` / Bias-Erase over tracks `[4–6]`. Watch the **High-Frequency Bias Oscillator Coil Thermal Load** gauge (~5.0 s continuous hold trips a 1.2 s thermal cutoff; pulse-hold after `08.0 s`, or click **↺ Retry from 7.0s** if you miss a track). Once the pass finishes, click **▶ Verify 00:17 Proof · Seal [Child-Safe Dub]** at the bottom of the deck to seal the dub and unlock the east airlock to the 270° Outer Antenna Gallery.
     - **Full Unredacted Path**: You may click **▶ Verify 00:17 Proof · Seal [Full Original Master]** directly (without erasing tracks `[4–6]`, or after listening through) to seal the read-only master and unlock the east airlock.
     - At the final broadcast dish, if you sealed a redacted dub at MAG/09 **or** hold both the Quarters Height Roster and Original Drill Tape, you can choose `[1]` **Redacted Copy → Ending 5 (*Unlisted Names*)** or `[2]` **Unredacted Master → Ending 4 (*An Irrevocable Recording*)**.
  2. In the 270° Outer Antenna Gallery, operate **RF/17 Dual-Baseline Direction Finder**: tune Array A to **+54°** and Array B to **-54°**, log both bearings, and lock onto intersecting contact **K07**.
  3. Hold `E` / `Space` for **2.5 s** on the northeast dish dead-man switch, then depart via **POD-04**.
- **Branch B2 · Guide Freight Barge *Chao Xun* (Ending 6 — *Spring in the Coordinates* / Ending 7 — *A Light Over Black Water*)**:
  1. Record *"the ship-calling song"* at the southeast Ferry Reel in Voiceprint Archive, then enter the 270° Observation Gallery.
  2. Operate the east window **MORSE-270 Brass Signal Lamp** and tap international Morse **R (`· — ·`, short < 0.35 s, long ≥ 0.35 s)**; *Chao Xun* flashes back twice in white.
  3. Operate **CX-NAV Close-Range LVLH Rendezvous Console** (`420 km` LEO relative frame integrated at explicit `×250` orbital time-warp: initial radial offset `Δr = +600 m`, along-track range `Δx = +1,200 m / 1.20 km`): click **▼ Retro (-400m)** three times to drop into `Δr = -600 m` (CW closing speed `+1.02 m/s`); once `Δx` closes inside `±430 m`, raise orbit with **▲ Prograde (+400m)** so radial offset enters `±250 m`, click **◎ RCS Circularize** to brake into the **`±25 m` / `< 0.2 m/s`** docking gate, then click **✓ Lock Docking Gate**.
  4. At the south Navigation Beacon, hold the lever for 1.5 s to guide *Chao Xun* to **Port / Seventh Nursery (Ending 6 — *Spring in the Coordinates*)** or **Starboard / Service Shaft (Ending 7 — *A Light Over Black Water*)**, then depart via **POD-04**.

## Quick Troubleshooting

- **HYD/04 reports pressure loss**: Switch to `[Q]` Contact Mic, locate the two whistling red handwheel valves (northwest V-01 & southeast V-03), and hold `E` during each 3.4 s green safe window to seal them.
- **Voiceprint Aligner won't lock**: Slide the amber rehearsal track into the center green gate until offset reads within **±35 ms**, then click Lock.
- **PWR/06 triggers blackout overload**: Total 48 V DC load still exceeds `30.0 A`; wait 1.5 s for emergency red lights to reset, reopen PWR/06, and switch off L-03 & L-04 (`25.0 A`).
- **Collecting remaining endings quickly**: After any first clear, use **★ Voyage Rewind · Direct Branch Select** on the Title Screen or Arrival Report to jump straight to any divergence point.
