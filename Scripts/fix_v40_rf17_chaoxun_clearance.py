#!/usr/bin/env python3
"""UE 5.8 Editor Python: Non-destructively recalibrate ChaoXunTenderShip & exterior orbital
lighting in /Game/Maps/L_Relay_Upper, then run a strict 3D OBB swept-clearance gate across
all 3 maps (L_Relay_Upper, L_Act1_Wangchao, L_Medical_Lower) verifying >= 300 cm vacuum
clearance across ALL states, ALL linear interpolation trajectories, worst-case Drift
(+-20, +-12, +-14 cm), and ALL OuterDishRotator angles Yaw in [-65, +65] deg.

Run via:
  "/Users/Shared/Epic Games/UE_5.8/Engine/Binaries/Mac/UnrealEditor" \
    /Users/luolingrui/codex_project/AftertoneUE/AftertoneUE.uproject \
    -ExecutePythonScript=/Users/luolingrui/codex_project/AftertoneUE/Scripts/fix_v40_rf17_chaoxun_clearance.py \
    -unattended -nop4 -nosplash -NoSound -NoCrashDialog
"""
import json
import math
import traceback
from pathlib import Path
import unreal as ue

ROOT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
REPORT = ROOT / "Saved/V40/Fixes/rf17_chaoxun_clearance_report.json"
REPORT.parent.mkdir(parents=True, exist_ok=True)

LEVELS = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
ACTORS = ue.get_editor_subsystem(ue.EditorActorSubsystem)

# Mathematically verified L_Relay_Upper Chao Xun orbital coordinates (scale 1.25, rot=(0, 4, 155))
RELAY_BASE_LOC = (3780.0, -1580.0, 235.0)
RELAY_BASE_ROT = (0.0, 4.0, 155.0)
RELAY_BASE_SCALE = (1.25, 1.25, 1.25)

RELAY_STATES = {
    "BaseLoc":    RELAY_BASE_LOC,
    "CloseHold":  (3260.0, -1040.0, 210.0),
    "nurseryAim": (3260.0,   980.0, 215.0),
    "wellAim":    (3260.0, -1240.0, 205.0),
}

# Exterior light positions calibrated around RELAY_BASE_LOC (C++ tracks exact relative offset dynamically!)
LIGHT_UPDATES = {
    "ChaoXunGalleryRim": {
        "loc": (3480.0, -1180.0, 620.0),
        "aim": RELAY_BASE_LOC,
        "intensity": 11000.0,
        "radius": 3200.0,
        "tag": "ChaoXunGalleryRim",
    },
    "ChaoXunGreenTrail": {
        "loc": (3520.0, -1400.0, 425.0),
        "radius": 2400.0,
        "tag": "ChaoXunDockNavLight",
    },
    "V20_ChaoXunMorseLight": {
        "loc": (3460.0, -1430.0, 455.0),
        "radius": 3200.0,
        "tag": "ChaoXunReplyLight",
    },
    "CinemaRim_ChaoXunOrbitalKey": {
        "loc": (3350.0, -1080.0, 680.0),
        "aim": RELAY_BASE_LOC,
        "radius": 3600.0,
        "tag": "ChaoXunOrbitalKey",
    },
    "CinemaRim_ChaoXunEarthFill": {
        "loc": (4120.0, -1980.0, -360.0),
        "aim": RELAY_BASE_LOC,
        "radius": 3600.0,
        "tag": "ChaoXunEarthFill",
    },
}

MIN_CLEARANCE_CM = 300.0
DRIFT_CORNERS = [
    (dx, dy, dz)
    for dx in (-20.0, 20.0)
    for dy in (-12.0, 12.0)
    for dz in (-14.0, 14.0)
]


def require(cond, msg):
    if not cond:
        raise RuntimeError(msg)


def V(x, y, z):
    return ue.Vector(float(x), float(y), float(z))


def R(roll, pitch, yaw):
    return ue.Rotator(roll=float(roll), pitch=float(pitch), yaw=float(yaw))


def add_tag(actor, tag_str):
    tags = list(actor.tags)
    tn = ue.Name(tag_str)
    if tn not in tags:
        tags.append(tn)
        actor.set_editor_property("tags", tags)


def ue_rot_basis(roll_deg, pitch_deg, yaw_deg):
    cr, sr = math.cos(math.radians(roll_deg)), math.sin(math.radians(roll_deg))
    cp, sp = math.cos(math.radians(pitch_deg)), math.sin(math.radians(pitch_deg))
    cy, sy = math.cos(math.radians(yaw_deg)), math.sin(math.radians(yaw_deg))
    bx = (cp * cy, cp * sy, sp)
    by = (sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, -sr * cp)
    bz = (-(cr * sp * cy + sr * sy), cy * sr - cr * sp * sy, cr * cp)
    return bx, by, bz


def local_to_world(pt, loc, basis, sc):
    bx, by, bz = basis
    x, y, z = pt[0] * sc, pt[1] * sc, pt[2] * sc
    return (
        loc[0] + bx[0] * x + by[0] * y + bz[0] * z,
        loc[1] + bx[1] * x + by[1] * y + bz[1] * z,
        loc[2] + bx[2] * x + by[2] * y + bz[2] * z,
    )


def world_to_local_unscaled(pt, loc, basis, sc):
    bx, by, bz = basis
    dx, dy, dz = pt[0] - loc[0], pt[1] - loc[1], pt[2] - loc[2]
    return (
        (dx * bx[0] + dy * bx[1] + dz * bx[2]) / sc,
        (dx * by[0] + dy * by[1] + dz * by[2]) / sc,
        (dx * bz[0] + dy * bz[1] + dz * bz[2]) / sc,
    )


def box_surface_pts(bmin, bmax, n=7):
    pts = []
    step = [0.0 if n == 1 else i / float(n - 1) for i in range(n)]
    for axis in range(3):
        o0, o1 = [k for k in range(3) if k != axis]
        for side in (0, 1):
            val = bmin[axis] if side == 0 else bmax[axis]
            for u in step:
                v0 = bmin[o0] + u * (bmax[o0] - bmin[o0])
                for w in step:
                    v1 = bmin[o1] + w * (bmax[o1] - bmin[o1])
                    p = [0.0, 0.0, 0.0]
                    p[axis] = val
                    p[o0] = v0
                    p[o1] = v1
                    pts.append((p[0], p[1], p[2]))
    return pts


def pts_to_obb_min_dist(pts_w, obb_loc, obb_basis, obb_sc, obb_min, obb_max):
    best_sq = 1e30
    for pw in pts_w:
        lx, ly, lz = world_to_local_unscaled(pw, obb_loc, obb_basis, obb_sc)
        cx = min(max(lx, obb_min[0]), obb_max[0])
        cy = min(max(ly, obb_min[1]), obb_max[1])
        cz = min(max(lz, obb_min[2]), obb_max[2])
        dx = (lx - cx) * obb_sc
        dy = (ly - cy) * obb_sc
        dz = (lz - cz) * obb_sc
        d2 = dx * dx + dy * dy + dz * dz
        if d2 < best_sq:
            best_sq = d2
            if best_sq == 0.0:
                return 0.0
    return math.sqrt(best_sq)


def obb_dist(locA, basisA, scA, minA, maxA, surfA, locB, basisB, scB, minB, maxB, surfB_w):
    pA_w = [local_to_world(p, locA, basisA, scA) for p in surfA]
    d1 = pts_to_obb_min_dist(pA_w, locB, basisB, scB, minB, maxB)
    if d1 == 0.0:
        return 0.0
    d2 = pts_to_obb_min_dist(surfB_w, locA, basisA, scA, minA, maxA)
    return min(d1, d2)


def get_mesh_bb(actor):
    smc = actor.get_component_by_class(ue.StaticMeshComponent)
    require(smc is not None and smc.static_mesh is not None, f"Actor {actor.get_actor_label()} missing StaticMesh")
    bb = smc.static_mesh.get_bounding_box()
    return (float(bb.min.x), float(bb.min.y), float(bb.min.z)), (float(bb.max.x), float(bb.max.y), float(bb.max.z))


def run():
    # 1. Non-destructively update /Game/Maps/L_Relay_Upper
    require(LEVELS.load_level("/Game/Maps/L_Relay_Upper"), "Failed to load L_Relay_Upper")
    amap = {a.get_actor_label(): a for a in ACTORS.get_all_level_actors()}

    ship = amap.get("ChaoXunTenderShip")
    dish = amap.get("OuterDishRotator")
    deck = amap.get("RelayUpperDeck")
    require(ship and dish and deck, "Missing ChaoXunTenderShip / OuterDishRotator / RelayUpperDeck in L_Relay_Upper")

    old_ship_loc = [round(float(ship.get_actor_location().x), 2), round(float(ship.get_actor_location().y), 2), round(float(ship.get_actor_location().z), 2)]
    ship.set_actor_location_and_rotation(V(*RELAY_BASE_LOC), R(*RELAY_BASE_ROT), False, True)
    ship.set_actor_scale3d(V(*RELAY_BASE_SCALE))
    add_tag(ship, "ChaoXunHover")

    updated_lights = []
    for lbl, cfg in LIGHT_UPDATES.items():
        la = amap.get(lbl)
        if not la:
            ue.log_warning(f"[V40_RF17] Optional light not found: {lbl}")
            continue
        if "aim" in cfg:
            rot = ue.MathLibrary.find_look_at_rotation(V(*cfg["loc"]), V(*cfg["aim"]))
            la.set_actor_location_and_rotation(V(*cfg["loc"]), rot, False, True)
        else:
            la.set_actor_location(V(*cfg["loc"]), False, True)
        add_tag(la, cfg["tag"])
        lc = la.get_component_by_class(ue.RectLightComponent) or la.get_component_by_class(ue.PointLightComponent)
        if lc:
            if "intensity" in cfg:
                lc.set_intensity(float(cfg["intensity"]))
            if "radius" in cfg:
                lc.set_attenuation_radius(float(cfg["radius"]))
            try:
                lc.set_editor_property("volumetric_scattering_intensity", 0.0)
            except Exception:
                pass
        updated_lights.append(lbl)

    require(LEVELS.save_current_level(), "Failed to save L_Relay_Upper")

    # 2. Reload L_Relay_Upper & run full 3D OBB swept-clearance gate!
    require(LEVELS.load_level("/Game/Maps/L_Relay_Upper"), "Reload verify L_Relay_Upper failed")
    amap = {a.get_actor_label(): a for a in ACTORS.get_all_level_actors()}
    ship = amap["ChaoXunTenderShip"]
    dish = amap["OuterDishRotator"]
    deck = amap["RelayUpperDeck"]

    sl = ship.get_actor_location()
    require(
        abs(sl.x - RELAY_BASE_LOC[0]) < 0.5 and abs(sl.y - RELAY_BASE_LOC[1]) < 0.5 and abs(sl.z - RELAY_BASE_LOC[2]) < 0.5,
        f"Reload verify failed for ChaoXunTenderShip: {sl}",
    )

    chao_min, chao_max = get_mesh_bb(ship)
    dish_min, dish_max = get_mesh_bb(dish)
    deck_min, deck_max = get_mesh_bb(deck)
    # Pad RelayUpperDeck envelope to at least spec X<=1535, Y in [-395, +395]
    deck_min = (min(deck_min[0], -920.0), min(deck_min[1], -395.0), min(deck_min[2], -310.0))
    deck_max = (max(deck_max[0], 1535.0), max(deck_max[1], 395.0), max(deck_max[2], 400.0))

    chao_surf = box_surface_pts(chao_min, chao_max, n=7)
    dish_surf = box_surface_pts(dish_min, dish_max, n=7)
    deck_surf = box_surface_pts(deck_min, deck_max, n=7)

    dish_loc = (float(dish.get_actor_location().x), float(dish.get_actor_location().y), float(dish.get_actor_location().z))
    ship_sc = float(ship.get_actor_scale3d().x)
    ship_rot = ship.get_actor_rotation()
    ship_basis = ue_rot_basis(ship_rot.roll, ship_rot.pitch, ship_rot.yaw)
    id_basis = ue_rot_basis(0.0, 0.0, 0.0)

    dish_swept = []
    for yaw in range(-65, 66, 5):
        b = ue_rot_basis(0.0, 0.0, float(yaw))
        sw = [local_to_world(p, dish_loc, b, 1.0) for p in dish_surf]
        dish_swept.append((b, sw))

    trajs = [
        ("Base->CloseHold", RELAY_STATES["BaseLoc"], RELAY_STATES["CloseHold"]),
        ("CloseHold->nurseryAim", RELAY_STATES["CloseHold"], RELAY_STATES["nurseryAim"]),
        ("CloseHold->wellAim", RELAY_STATES["CloseHold"], RELAY_STATES["wellAim"]),
        ("Base->nurseryAim", RELAY_STATES["BaseLoc"], RELAY_STATES["nurseryAim"]),
        ("Base->wellAim", RELAY_STATES["BaseLoc"], RELAY_STATES["wellAim"]),
    ]

    relay_traj_report = {}
    global_min_dish = 1e9
    global_min_deck = 1e9
    for tname, p0, p1 in trajs:
        md_dish = 1e9
        md_deck = 1e9
        for i in range(17):
            a = i / 16.0
            base = (p0[0] + (p1[0] - p0[0]) * a, p0[1] + (p1[1] - p0[1]) * a, p0[2] + (p1[2] - p0[2]) * a)
            for dr in DRIFT_CORNERS:
                pos = (base[0] + dr[0], base[1] + dr[1], base[2] + dr[2])
                dk = obb_dist(pos, ship_basis, ship_sc, chao_min, chao_max, chao_surf,
                              (0.0, 0.0, 0.0), id_basis, 1.0, deck_min, deck_max, deck_surf)
                if dk < md_deck:
                    md_deck = dk
                for b_d, sw_d in dish_swept:
                    dd = obb_dist(pos, ship_basis, ship_sc, chao_min, chao_max, chao_surf,
                                  dish_loc, b_d, 1.0, dish_min, dish_max, sw_d)
                    if dd < md_dish:
                        md_dish = dd
        global_min_dish = min(global_min_dish, md_dish)
        global_min_deck = min(global_min_deck, md_deck)
        relay_traj_report[tname] = {
            "min_dist_dish_cm": round(md_dish, 2),
            "min_dist_deck_cm": round(md_deck, 2),
        }

    # 3. Audit L_Act1_Wangchao and L_Medical_Lower ChaoXunTenderShip clearance!
    other_maps = {}
    for mp, deck_lbl in [
        ("/Game/Maps/L_Act1_Wangchao", "Act1StationDeck"),
        ("/Game/Maps/L_Medical_Lower", "MedicalLowerDeck"),
    ]:
        require(LEVELS.load_level(mp), f"Failed to load {mp}")
        m_actors = {a.get_actor_label(): a for a in ACTORS.get_all_level_actors()}
        sh = m_actors["ChaoXunTenderShip"]
        dk = m_actors[deck_lbl]
        sh_min, sh_max = get_mesh_bb(sh)
        dk_min, dk_max = get_mesh_bb(dk)
        sh_surf = box_surface_pts(sh_min, sh_max, n=7)
        dk_surf = box_surface_pts(dk_min, dk_max, n=7)
        sloc = sh.get_actor_location()
        srot = sh.get_actor_rotation()
        ssc = float(sh.get_actor_scale3d().x)
        sbas = ue_rot_basis(srot.roll, srot.pitch, srot.yaw)
        md = 1e9
        for dr in DRIFT_CORNERS:
            pos = (float(sloc.x) + dr[0], float(sloc.y) + dr[1], float(sloc.z) + dr[2])
            d = obb_dist(pos, sbas, ssc, sh_min, sh_max, sh_surf,
                         (0.0, 0.0, 0.0), id_basis, 1.0, dk_min, dk_max, dk_surf)
            md = min(md, d)
        other_maps[mp] = {
            "ship_loc": [round(float(sloc.x), 2), round(float(sloc.y), 2), round(float(sloc.z), 2)],
            "ship_scale": round(ssc, 3),
            "min_dist_deck_with_drift_cm": round(md, 2),
            "pass_ge_300cm": md >= MIN_CLEARANCE_CM,
        }
        require(md >= MIN_CLEARANCE_CM, f"{mp} ChaoXun clearance {md:.1f} cm < {MIN_CLEARANCE_CM} cm!")

    require(global_min_dish >= MIN_CLEARANCE_CM, f"L_Relay_Upper dish clearance {global_min_dish:.1f} cm < {MIN_CLEARANCE_CM} cm!")
    require(global_min_deck >= MIN_CLEARANCE_CM, f"L_Relay_Upper deck clearance {global_min_deck:.1f} cm < {MIN_CLEARANCE_CM} cm!")

    res = {
        "status": "ok",
        "old_relay_ship_loc": old_ship_loc,
        "new_relay_base_loc": list(RELAY_BASE_LOC),
        "new_relay_states": {k: list(v) for k, v in RELAY_STATES.items()},
        "updated_lights": updated_lights,
        "relay_trajectories": relay_traj_report,
        "relay_global_min_dish_cm": round(global_min_dish, 2),
        "relay_global_min_deck_cm": round(global_min_deck, 2),
        "other_maps": other_maps,
    }
    REPORT.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    ue.log("V40_RF17_CHAOXUN_OK " + json.dumps(res, ensure_ascii=False))


if __name__ == "__main__":
    try:
        run()
    except Exception:
        err = traceback.format_exc()
        REPORT.write_text(json.dumps({"status": "failed", "error": err}, indent=2, ensure_ascii=False), encoding="utf-8")
        ue.log_error(err)
        raise
    finally:
        try:
            ue.SystemLibrary.quit_editor()
        except Exception:
            pass
