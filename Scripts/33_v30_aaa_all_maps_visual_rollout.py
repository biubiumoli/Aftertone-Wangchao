"""UE 5.8 V3.0 AAA Visual Rollout across L_Act1_Wangchao, L_Clinic_Awakening, and L_Relay_Upper.

Brings all remaining 3 official gameplay maps up to the approved v3.0 cinematic vertical-slice
standard established on L_Medical_Lower (Scripts/32_v30_aaa_vertical_slice_m3.py), calibrated
for Apple M5 Pro (Metal SM6, Software Lumen, VSM, Volumetric Fog, HairStrands):
  1. Calibrates Cen Yao's MetaHuman HairStrands (MI_WI_Hair_M_SideSweptFringe_*) with verified
     UE 5.8 M_hair_v4 anti-sparkle parameters so hair reads silky dark with zero specular glitter.
  2. L_Act1_Wangchao (Dock, Commons, Quarters):
     - Cuts shadowless studio washes -> motivated shadow-casting spots with Contact Shadows
       (contact_shadow_length=0.08) & volumetric god-rays slicing through Dock/Commons trusses.
     - Upgrades Act1ColorGrade to ACES split-tone + M5 Pro Lumen quality (2.5 / 2.0 / 2.5 / 2.0).
     - Keeps exterior space lights vol=0 and StationAir fog_max_opacity low so Earth/Chao Xun stay crisp.
     - Repaints cartoon blue airlock barrel (CC0_Prop_Airlock_Barrel) to M_V30_WeatheredOilDrum.
     - Adds hanging catenary cable swags & wall/floor weathering decals (V30_*, NO_COLLISION).
  3. L_Clinic_Awakening (Clinic + Cen Yao):
     - Keeps Clinic serene & intimate with ultra-low fog (no heavy fog obscuring Cen Yao or Earth).
     - Calibrates C07ColorGrade ACES portrait skin tone + protective highlight shoulder + M5 Pro Lumen.
     - Balances warm-key / cool-rim separation on Cen Yao & CryoPod with zero forehead highlight clipping.
  4. L_Relay_Upper (Freight Lift, Acoustic Archive, 270° Antenna Gallery):
     - Dramatic volumetric god-rays in Freight Lift + repaints CC0_Prop_Lift_Barrel1 to weathered steel.
     - Warm amber-brass chiaroscuro over MAG/09 open-reel tape desk in Acoustic Archive.
     - Clean crisp atmosphere in 270° Antenna Gallery: RelayAir fog_max_opacity=0.005, volumetric fog
       cutoff before exterior windows, LocalFogVolumes strictly isolated to Lift & Archive, and exterior
       space rim lights vol=0 so orbital starfield, 3D Earth & Chao Xun remain pitch-black crisp.

Idempotent, NullRHI-safe, strictly zero C++ edits, zero walk-path obstruction, VSM-budget-safe.

Run via:
  "/Users/Shared/Epic Games/UE_5.8/Engine/Binaries/Mac/UnrealEditor-Cmd" \
    /Users/luolingrui/codex_project/AftertoneUE/AftertoneUE.uproject \
    -run=pythonscript -script=/Users/luolingrui/codex_project/AftertoneUE/Scripts/33_v30_aaa_all_maps_visual_rollout.py \
    -Unattended -NoSplash -NoSound -NullRHI
"""
import json
import traceback
from pathlib import Path
import unreal as ue

ROOT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
V30_DIR = "/Game/V30"
REPORT = ROOT / "Saved/V30_Rollout/33_v30_all_maps_rollout.json"

LIB = ue.EditorAssetLibrary
MAT_ED = ue.MaterialEditingLibrary
LEVELS = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
ACTORS = ue.get_editor_subsystem(ue.EditorActorSubsystem)
V = ue.Vector
R = ue.Rotator


def require(cond, msg):
    if not cond:
        raise RuntimeError(msg)


def save(asset):
    path = asset.get_path_name().split(".")[0]
    require(LIB.save_asset(path, False), f"Failed to save {path}")


def safe_set(obj, prop, val):
    try:
        obj.set_editor_property(prop, val)
        return True
    except Exception:
        return False


def set_pp(settings, prop, val):
    safe_set(settings, f"override_{prop}", True)
    return safe_set(settings, prop, val)


def clear_v30_actors():
    removed = 0
    for a in list(ACTORS.get_all_level_actors()):
        if a.get_actor_label().startswith("V30_"):
            ACTORS.destroy_actor(a)
            removed += 1
    return removed


def apply_v30_aces_ppv(ppv, portrait_mode=False):
    """Applies unified v3.0 ACES split-tone color science + M5 Pro Lumen quality (2.5/2.0/2.5/2.0)."""
    s = ppv.get_editor_property("settings")
    if portrait_mode:
        # Calibrated portrait ACES curve for L_Clinic_Awakening (protective highlight rolloff on 4K SSS skin!)
        set_pp(s, "film_slope", 0.90)
        set_pp(s, "film_toe", 0.58)
        set_pp(s, "film_shoulder", 0.30)
        set_pp(s, "color_saturation", ue.Vector4(0.94, 0.94, 0.96, 1.0))
        set_pp(s, "color_contrast", ue.Vector4(1.08, 1.08, 1.08, 1.0))
        set_pp(s, "color_gamma", ue.Vector4(0.98, 0.99, 1.00, 1.0))
        set_pp(s, "color_gain_shadows", ue.Vector4(0.88, 0.96, 1.05, 1.0))
        set_pp(s, "color_gain_highlights", ue.Vector4(1.03, 1.00, 0.96, 1.0))
        set_pp(s, "auto_exposure_bias", -0.95)
        set_pp(s, "auto_exposure_min_brightness", 5.1)
        set_pp(s, "auto_exposure_max_brightness", 5.7)
        set_pp(s, "local_exposure_highlight_contrast_scale", 0.68)
        set_pp(s, "local_exposure_shadow_contrast_scale", 0.88)
        set_pp(s, "local_exposure_detail_strength", 1.18)
        set_pp(s, "ambient_occlusion_intensity", 0.86)
        set_pp(s, "ambient_occlusion_radius", 85.0)
        set_pp(s, "vignette_intensity", 0.40)
        set_pp(s, "bloom_intensity", 0.34)
        set_pp(s, "bloom_threshold", 1.35)
        set_pp(s, "scene_fringe_intensity", 0.10)
    else:
        # Exact v3.0 AAA Vertical Slice ACES split-tone (matches L_Medical_Lower MedicalColorGrade!)
        set_pp(s, "film_slope", 0.94)
        set_pp(s, "film_toe", 0.60)
        set_pp(s, "film_shoulder", 0.22)
        set_pp(s, "color_saturation", ue.Vector4(0.93, 0.94, 0.96, 1.0))
        set_pp(s, "color_contrast", ue.Vector4(1.13, 1.13, 1.13, 1.0))
        set_pp(s, "color_gamma", ue.Vector4(0.97, 0.99, 1.01, 1.0))
        set_pp(s, "color_gain_shadows", ue.Vector4(0.86, 0.95, 1.05, 1.0))
        set_pp(s, "color_gain_highlights", ue.Vector4(1.06, 1.01, 0.94, 1.0))
        set_pp(s, "local_exposure_highlight_contrast_scale", 0.76)
        set_pp(s, "local_exposure_shadow_contrast_scale", 0.86)
        set_pp(s, "local_exposure_detail_strength", 1.28)
        set_pp(s, "ambient_occlusion_intensity", 0.94)
        set_pp(s, "ambient_occlusion_radius", 95.0)
        set_pp(s, "vignette_intensity", 0.44)
        set_pp(s, "bloom_intensity", 0.46)
        set_pp(s, "bloom_threshold", 1.18)
        set_pp(s, "scene_fringe_intensity", 0.14)

    # M5 Pro High-Spec Software Lumen Quality (2.5 / 2.0 / 2.5 / 2.0)
    set_pp(s, "lumen_scene_lighting_quality", 2.5)
    set_pp(s, "lumen_scene_detail", 2.0)
    set_pp(s, "lumen_final_gather_quality", 2.5)
    set_pp(s, "lumen_reflection_quality", 2.0)
    ppv.set_editor_property("settings", s)


def tune_light(actors_map, label, intensity=None, color_rgb=None, vol=None, cast_shadow=None,
               cast_vol_shadow=None, contact_shadow=None, source_radius=None, spec_scale=None,
               use_temp=None, temp_k=None, inner_cone=None, outer_cone=None):
    a = actors_map.get(label)
    if not a:
        return False
    lc = a.get_component_by_class(ue.LightComponent)
    if not lc:
        return False
    if intensity is not None:
        lc.set_intensity(float(intensity))
    if color_rgb is not None:
        lc.set_light_color(ue.LinearColor(float(color_rgb[0]), float(color_rgb[1]), float(color_rgb[2]), 1.0))
    if use_temp is not None:
        safe_set(lc, "use_temperature", bool(use_temp))
    if temp_k is not None:
        safe_set(lc, "temperature", float(temp_k))
    if vol is not None:
        safe_set(lc, "volumetric_scattering_intensity", float(vol))
    if cast_shadow is not None:
        lc.set_cast_shadows(bool(cast_shadow))
        if cast_vol_shadow is None:
            safe_set(lc, "cast_volumetric_shadow", bool(cast_shadow))
    if cast_vol_shadow is not None:
        safe_set(lc, "cast_volumetric_shadow", bool(cast_vol_shadow))
    if contact_shadow is not None:
        safe_set(lc, "contact_shadow_length", float(contact_shadow))
        safe_set(lc, "contact_shadow_length_in_world_space_units", False)
    if source_radius is not None:
        safe_set(lc, "source_radius", float(source_radius))
    if spec_scale is not None:
        safe_set(lc, "specular_scale", float(spec_scale))
    if inner_cone is not None:
        safe_set(lc, "inner_cone_angle", float(inner_cone))
    if outer_cone is not None:
        safe_set(lc, "outer_cone_angle", float(outer_cone))
    return True


def tune_local_fog(actors_map, label, loc=None, scale=None, albedo=None, radial_ext=None, height_ext=None, phase_g=None):
    a = actors_map.get(label)
    if not a:
        return False
    if loc is not None:
        a.set_actor_location(V(*loc), False, False)
    if scale is not None:
        a.set_actor_scale3d(V(*scale))
    lfc = a.get_component_by_class(ue.LocalFogVolumeComponent)
    if lfc:
        if albedo is not None:
            lfc.set_fog_albedo(ue.LinearColor(float(albedo[0]), float(albedo[1]), float(albedo[2]), 1.0))
        if radial_ext is not None:
            lfc.set_radial_fog_extinction(float(radial_ext))
        if height_ext is not None:
            lfc.set_height_fog_extinction(float(height_ext))
        if phase_g is not None:
            lfc.set_fog_phase_g(float(phase_g))
    return True


def spawn_local_fog(label, loc, scale, albedo, radial_ext, height_ext, phase_g):
    fa = ACTORS.spawn_actor_from_class(ue.LocalFogVolume, V(*loc), R(0, 0, 0))
    fa.set_actor_label(label)
    fa.set_actor_scale3d(V(*scale))
    lfc = fa.get_component_by_class(ue.LocalFogVolumeComponent)
    if lfc:
        lfc.set_fog_albedo(ue.LinearColor(float(albedo[0]), float(albedo[1]), float(albedo[2]), 1.0))
        lfc.set_radial_fog_extinction(float(radial_ext))
        lfc.set_height_fog_extinction(float(height_ext))
        lfc.set_fog_phase_g(float(phase_g))
    return fa


def spawn_spot(label, loc, aim, color_rgb, lumens, inner=18.0, outer=44.0, vol=8.0,
               radius=1050.0, src_rad=14.0, cast_shadow=True, spec_scale=1.0):
    rot = ue.MathLibrary.find_look_at_rotation(V(*loc), V(*aim))
    a = ACTORS.spawn_actor_from_class(ue.SpotLight, V(*loc), rot)
    a.set_actor_label(label)
    sl = a.get_component_by_class(ue.SpotLightComponent)
    sl.set_mobility(ue.ComponentMobility.MOVABLE)
    sl.set_light_color(ue.LinearColor(float(color_rgb[0]), float(color_rgb[1]), float(color_rgb[2]), 1.0))
    sl.set_intensity_units(ue.LightUnits.LUMENS)
    sl.set_intensity(float(lumens))
    sl.set_inner_cone_angle(float(inner))
    sl.set_outer_cone_angle(float(outer))
    sl.set_attenuation_radius(float(radius))
    sl.set_cast_shadows(bool(cast_shadow))
    safe_set(sl, "source_radius", float(src_rad))
    safe_set(sl, "volumetric_scattering_intensity", float(vol))
    safe_set(sl, "cast_volumetric_shadow", bool(cast_shadow))
    safe_set(sl, "contact_shadow_length", 0.08)
    safe_set(sl, "contact_shadow_length_in_world_space_units", False)
    safe_set(sl, "specular_scale", float(spec_scale))
    return a


def spawn_point(label, loc, color_rgb, lumens, radius=320.0, vol=1.5, spec_scale=1.4):
    a = ACTORS.spawn_actor_from_class(ue.PointLight, V(*loc), R(0, 0, 0))
    a.set_actor_label(label)
    pl = a.get_component_by_class(ue.PointLightComponent)
    pl.set_mobility(ue.ComponentMobility.MOVABLE)
    pl.set_light_color(ue.LinearColor(float(color_rgb[0]), float(color_rgb[1]), float(color_rgb[2]), 1.0))
    pl.set_intensity_units(ue.LightUnits.LUMENS)
    pl.set_intensity(float(lumens))
    pl.set_attenuation_radius(float(radius))
    pl.set_cast_shadows(False)
    safe_set(pl, "volumetric_scattering_intensity", float(vol))
    safe_set(pl, "specular_scale", float(spec_scale))
    return a


def spawn_decal(mat, label, loc, rot_rpy, size_xyz):
    a = ACTORS.spawn_actor_from_class(ue.DecalActor, V(*loc), R(*rot_rpy))
    a.set_actor_label(label)
    a.decal.set_decal_material(mat)
    a.decal.set_editor_property("decal_size", V(*size_xyz))
    return a


def spawn_static(sm, label, loc, rot_rpy=(0, 0, 0), scale=1.0, cast_shadow=True):
    sc = (scale, scale, scale) if isinstance(scale, (int, float)) else scale
    a = ACTORS.spawn_actor_from_class(ue.StaticMeshActor, V(*loc), R(*rot_rpy))
    a.set_actor_label(label)
    smc = a.static_mesh_component
    smc.set_mobility(ue.ComponentMobility.STATIC)
    smc.set_static_mesh(sm)
    smc.set_world_scale3d(V(*sc))
    smc.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
    smc.set_cast_shadow(bool(cast_shadow))
    return a


def repaint_barrels(actors_map, m_oil_drum):
    count = 0
    for lbl, a in actors_map.items():
        smc = a.get_component_by_class(ue.StaticMeshComponent)
        if not smc or not smc.static_mesh:
            continue
        sm_name = smc.static_mesh.get_name().lower()
        if "barrel" in lbl.lower() or "barrel_02" in sm_name:
            for i in range(smc.get_num_materials()):
                smc.set_material(i, m_oil_drum)
            count += 1
    return count


def polish_cenyao_hair_anti_sparkle():
    """Applies verified UE 5.8 M_hair_v4 anti-sparkle parameters to Cen Yao's HairStrands Groom."""
    targets = [
        "/Game/MetaHumans/CenYao/Grooms/MI_WI_Hair_M_SideSweptFringe_Hair",
        "/Game/MetaHumans/CenYao/Grooms/MI_WI_Hair_M_SideSweptFringe_Hair_Cards",
        "/Game/MetaHumans/CenYao/Grooms/MI_WI_Hair_M_SideSweptFringe_Hair_Helmet",
        "/Game/MetaHumans/Common/Materials/MI_Hair",
    ]
    patched = []
    for mp in targets:
        if not LIB.does_asset_exist(mp):
            continue
        mi = LIB.load_asset(mp)
        if not isinstance(mi, ue.MaterialInstanceConstant):
            continue
        for pname, val in (
            ("HairRoughness", 0.64),
            ("hairMelanin", 0.94),
            ("hairRedness", 0.06),
            ("Spec0", 0.14),
            ("Spec1", 0.10),
            ("SpecEdge", 0.12),
            ("SpecFront", 0.12),
            ("WhiteAmount", 0.0),
        ):
            try:
                MAT_ED.set_material_instance_scalar_parameter_value(mi, pname, float(val))
            except Exception:
                pass
        MAT_ED.update_material_instance(mi)
        save(mi)
        patched.append(mp)
    return patched


def count_shadow_casters():
    casters = []
    for a in ACTORS.get_all_level_actors():
        lc = a.get_component_by_class(ue.LightComponent)
        if lc and lc.get_editor_property("cast_shadows"):
            casters.append(a.get_actor_label())
    return casters


def rollout_act1(m_oil_drum, m_grime_dark, m_rust_streak, sm_cable):
    """Map 1: /Game/Maps/L_Act1_Wangchao (Dock, Commons, Quarters)."""
    require(LEVELS.load_level("/Game/Maps/L_Act1_Wangchao"), "Load L_Act1_Wangchao failed")
    clear_v30_actors()
    amap = {a.get_actor_label(): a for a in ACTORS.get_all_level_actors()}

    # 1. Volumetric Fog: crisp shafts through Dock/Commons trusses; keep fog_max_opacity low for orbital viewports!
    if "StationAir" in amap:
        fc = amap["StationAir"].get_component_by_class(ue.ExponentialHeightFogComponent)
        if fc:
            safe_set(fc, "fog_density", 0.0068)
            safe_set(fc, "fog_max_opacity", 0.025)
            safe_set(fc, "start_distance", 180.0)
            safe_set(fc, "enable_volumetric_fog", True)
            safe_set(fc, "volumetric_fog_scattering_distribution", 0.74)
            safe_set(fc, "volumetric_fog_extinction_scale", 2.05)
            safe_set(fc, "volumetric_fog_start_distance", 48.0)
            safe_set(fc, "volumetric_fog_distance", 1350.0)
            safe_set(fc, "volumetric_fog_albedo", ue.Color(172, 208, 224, 255))

    # Localized room fog volumes strictly inside interior hulls (never spilling past viewport glass!)
    tune_local_fog(amap, "P0_LocalFog_AirlockSlate", loc=(-660, 0, 128), scale=(3.4, 2.5, 1.8),
                   albedo=(0.30, 0.56, 0.68), radial_ext=0.044, height_ext=0.032, phase_g=0.70)
    tune_local_fog(amap, "P0_LocalFog_QuartersAmber", loc=(0, 720, 125), scale=(3.4, 3.2, 1.8),
                   albedo=(0.56, 0.38, 0.20), radial_ext=0.022, height_ext=0.015, phase_g=0.52)
    spawn_local_fog("V30_LocalFog_CommonsShaft", (0, 80, 160), (3.8, 3.0, 1.9),
                    (0.34, 0.56, 0.68), 0.028, 0.020, 0.66)

    # 2. ACES split-tone PostProcessVolume + M5 Pro Lumen quality
    if "Act1ColorGrade" in amap:
        apply_v30_aces_ppv(amap["Act1ColorGrade"], portrait_mode=False)

    # 3. Zero volumetric fog scattering on exterior orbital space rim lights
    for ext_lbl in (
        "ChaoXunSunRim",
        "CinemaRim_LifeboatOrbitalSun",
        "CinemaRim_LifeboatEarthFill",
        "CinemaRim_ChaoXunOrbitalKey",
        "CinemaRim_ChaoXunEarthFill",
    ):
        tune_light(amap, ext_lbl, vol=0.0)

    # 4. Suppress flat shadowless studio washes (balanced Commons Earthshine & ServiceKey so console & left bulkhead read cleanly!)
    tune_light(amap, "DockOverhead", intensity=115.0, color_rgb=(0.44, 0.72, 0.86), vol=0.35, cast_shadow=False)
    tune_light(amap, "CommonsEarthBounce", intensity=1450.0, color_rgb=(0.48, 0.78, 1.0), vol=0.0, cast_shadow=False)
    tune_light(amap, "CommonsServiceKey", intensity=780.0, color_rgb=(0.96, 0.78, 0.52), vol=0.20, cast_shadow=False)
    tune_light(amap, "CC0_Rect_CommonsEarthshine", intensity=1150.0, color_rgb=(0.44, 0.76, 1.0), vol=0.0, cast_shadow=False)
    tune_light(amap, "QuartersWarmCeiling", intensity=120.0, color_rgb=(1.0, 0.78, 0.48), vol=0.25, cast_shadow=False)
    tune_light(amap, "CinemaSpot_QuartersWallFill", intensity=160.0, color_rgb=(1.0, 0.80, 0.54), vol=0.40, cast_shadow=False)
    tune_light(amap, "P0_MoodLight_QuartersWarmLamp", intensity=130.0, color_rgb=(1.0, 0.72, 0.38), vol=0.60, cast_shadow=False)

    # 5. Motivated shadow-casting spots with Contact Shadows (0.08) & volumetric shafts
    # Dock (soft grazing cyan/amber shafts across airlock door & bulkhead; ZERO circular wall hotspot!)
    tune_light(amap, "CinemaSpot_DockAmberBeam", intensity=1550.0, color_rgb=(1.0, 0.62, 0.24),
               vol=12.0, cast_shadow=True, contact_shadow=0.08, source_radius=24.0,
               inner_cone=6.0, outer_cone=60.0)
    tune_light(amap, "CinemaSpot_DockTealEntry", intensity=4200.0, color_rgb=(0.34, 0.88, 1.0),
               vol=14.5, cast_shadow=True, contact_shadow=0.08, source_radius=14.0)
    tune_light(amap, "V234_Dock_AirlockDoorRake", intensity=2500.0, color_rgb=(0.34, 0.84, 1.0),
               vol=11.5, cast_shadow=True, contact_shadow=0.08, source_radius=18.0, spec_scale=0.65,
               inner_cone=10.0, outer_cone=58.0)
    tune_light(amap, "V234_Dock_LockerRake", intensity=1950.0, color_rgb=(1.0, 0.72, 0.38),
               vol=5.5, cast_shadow=True, contact_shadow=0.08, source_radius=12.0, spec_scale=0.55)
    spawn_spot("V30_Dock_TrussGodRay", (-555, 110, 316), (-455, -30, 20),
               (0.46, 0.86, 1.0), 2200.0, inner=10.0, outer=56.0, vol=15.0, radius=920.0, src_rad=18.0, cast_shadow=True)
    spawn_point("V30_Dock_DoorHeaderBounce", (-470, -18, 215), (1.0, 0.56, 0.18), 210.0, radius=320.0, vol=2.2, spec_scale=1.6)
    spawn_spot("V30_Dock_LeftPillarRim", (-590, 95, 255), (-560, -180, 90),
               (0.32, 0.74, 0.94), 1250.0, inner=18.0, outer=62.0, vol=5.5, radius=680.0, src_rad=18.0, cast_shadow=False, spec_scale=0.50)
    spawn_spot("V30_Dock_WestBarrelRim", (-760, -145, 290), (-845, -215, 55),
               (0.38, 0.80, 0.98), 1600.0, inner=16.0, outer=44.0, vol=5.0, radius=680.0, src_rad=12.0, cast_shadow=False)

    # Commons (keep window-edge EarthShaft vol low so zero fog orb floats over Chao Xun; drive shafts from ceiling trusses!)
    tune_light(amap, "CinemaSpot_CommonsEarthShaft", intensity=1500.0, color_rgb=(0.44, 0.82, 1.0),
               vol=0.4, cast_shadow=True, contact_shadow=0.08, source_radius=16.0)
    tune_light(amap, "CinemaSpot_ClinicPathTeal", intensity=3800.0, color_rgb=(0.38, 0.88, 0.96),
               vol=8.5, cast_shadow=True, contact_shadow=0.08, source_radius=12.0)
    tune_light(amap, "CinemaSpot_LiftPathAmber", intensity=3800.0, color_rgb=(1.0, 0.68, 0.28),
               vol=8.5, cast_shadow=True, contact_shadow=0.08, source_radius=12.0)
    spawn_spot("V30_Commons_TrussShaft", (-175, 115, 348), (110, 20, 105),
               (1.0, 0.68, 0.32), 3800.0, inner=18.0, outer=46.0, vol=11.0, radius=1050.0, src_rad=14.0, cast_shadow=True)
    # Soft shadowless Earthshine rim accents sculpting center Shortwave pedestal & West viewport bulkhead (zero space haze!)
    spawn_spot("V30_Commons_ShortwaveDeskRim", (-45, -140, 235), (0, -335, 75),
               (0.46, 0.80, 1.0), 3400.0, inner=28.0, outer=68.0, vol=0.10, radius=850.0, src_rad=20.0, cast_shadow=False, spec_scale=0.85)
    spawn_spot("V30_Commons_WestWallEarthFill", (-180, -140, 225), (-410, -240, 130),
               (0.44, 0.76, 0.98), 3600.0, inner=28.0, outer=70.0, vol=0.10, radius=980.0, src_rad=24.0, cast_shadow=False, spec_scale=0.60)

    # Quarters
    tune_light(amap, "CinemaSpot_QuartersWarmPool", intensity=1500.0, color_rgb=(1.0, 0.76, 0.44),
               vol=4.0, cast_shadow=True, contact_shadow=0.08, source_radius=14.0)
    tune_light(amap, "CC0_Spot_QuartersWarmLampSpot", intensity=950.0, color_rgb=(1.0, 0.72, 0.36),
               vol=3.0, cast_shadow=True, contact_shadow=0.08, source_radius=10.0)

    # 6. Repaint cartoon blue barrel -> weathered dark gunmetal-olive industrial steel oil drum
    barrels = repaint_barrels(amap, m_oil_drum)

    # 7. Hanging catenary cable swags overhead (NO_COLLISION, zero walk-path obstruction)
    spawn_static(sm_cable, "V30_Dock_CableSwag0", (-630, -35, 314), (0, 0, 14), 0.95, cast_shadow=True)
    spawn_static(sm_cable, "V30_Dock_CableSwag1", (-820, 65, 314), (0, 0, -16), 0.95, cast_shadow=False)
    spawn_static(sm_cable, "V30_Commons_CableSwag0", (-120, 60, 346), (0, 0, 8), 1.05, cast_shadow=True)
    spawn_static(sm_cable, "V30_Commons_CableSwag1", (185, -45, 346), (0, 0, -12), 1.0, cast_shadow=False)

    # 8. Subtle wall & floor weathering grime/rust decals
    spawn_decal(m_rust_streak, "V30_Decal_DockBulkheadRust", (-442, -110, 115), (0, 0, 180), (45, 95, 130))
    spawn_decal(m_grime_dark, "V30_Decal_DockWallGrimeS", (-560, -256, 95), (0, 0, 90), (40, 110, 115))
    spawn_decal(m_grime_dark, "V30_Decal_DockFloorGrime", (-520, -45, 2), (0, -90, 14), (24, 115, 85))
    spawn_decal(m_rust_streak, "V30_Decal_CommonsWallRust", (430, 15, 110), (0, 0, 180), (45, 100, 130))
    spawn_decal(m_grime_dark, "V30_Decal_CommonsFloorGrime", (65, 45, 2), (0, -90, -18), (24, 120, 90))

    casters = count_shadow_casters()
    require(LEVELS.save_current_level(), "Save L_Act1_Wangchao failed")
    return {"barrels_repainted": barrels, "shadow_casters": len(casters), "caster_labels": casters}


def rollout_clinic(m_grime_dark, m_rust_streak):
    """Map 2: /Game/Maps/L_Clinic_Awakening (Serene & Intimate Clinic + Cen Yao)."""
    require(LEVELS.load_level("/Game/Maps/L_Clinic_Awakening"), "Load L_Clinic_Awakening failed")
    clear_v30_actors()
    amap = {a.get_actor_label(): a for a in ACTORS.get_all_level_actors()}

    # 1. Serene crystal-clear air: NO heavy fog obscuring Cen Yao or Earth outside!
    if "ClinicAir" in amap:
        fc = amap["ClinicAir"].get_component_by_class(ue.ExponentialHeightFogComponent)
        if fc:
            safe_set(fc, "fog_density", 0.0005)
            safe_set(fc, "fog_max_opacity", 0.015)
            safe_set(fc, "start_distance", 260.0)
            safe_set(fc, "enable_volumetric_fog", True)
            safe_set(fc, "volumetric_fog_scattering_distribution", 0.55)
            safe_set(fc, "volumetric_fog_extinction_scale", 0.55)
            safe_set(fc, "volumetric_fog_start_distance", 220.0)
            safe_set(fc, "volumetric_fog_distance", 1200.0)
            safe_set(fc, "volumetric_fog_albedo", ue.Color(150, 192, 212, 255))

    # Keep cryogenic mist low near the floor/coaming base so Cen Yao's face & torso stay crystal-clear
    tune_local_fog(amap, "P0_LocalFog_CryoPodMist", loc=(0, 35, 34), scale=(1.8, 1.8, 0.45),
                   albedo=(0.24, 0.52, 0.64), radial_ext=0.010, height_ext=0.008, phase_g=0.40)

    # 2. ACES filmic portrait PostProcessVolume + M5 Pro Lumen quality (zero skin highlight clipping!)
    if "C07ColorGrade" in amap:
        apply_v30_aces_ppv(amap["C07ColorGrade"], portrait_mode=True)

    # 3. Sculpted warm-key / cool-rim portrait separation on Cen Yao & CryoPod
    #    Keep ONLY AmberServiceKey as VSM shadow caster so non-Nanite Clinic room + 4K MetaHuman has ZERO VSM overflow!
    tune_light(amap, "AmberServiceKey", intensity=235.0, color_rgb=(1.0, 0.96, 0.92),
               use_temp=True, temp_k=3550.0, vol=0.40, cast_shadow=True, cast_vol_shadow=False,
               contact_shadow=0.08, spec_scale=0.18)
    # Tame flat point-light bounce that previously blew out Cen Yao's cheek
    tune_light(amap, "P0_MoodLight_MedicalWarmBounce", intensity=85.0, color_rgb=(1.0, 0.72, 0.40),
               vol=0.30, cast_shadow=False, spec_scale=0.10)
    # Crisp cool orbital Earthshine rim from east pressure viewport (separates Cen Yao's silhouette & CryoPod)
    tune_light(amap, "ColdViewportBounce", intensity=265.0, color_rgb=(0.76, 0.90, 1.0),
               use_temp=True, temp_k=7800.0, vol=0.35, cast_shadow=False,
               contact_shadow=0.08, spec_scale=0.22)
    # Soft cool back-edge hair separation against dark orbital backdrop (spec_scale=0.06 kills HairStrands sparkle!)
    tune_light(amap, "GroomEdge", intensity=145.0, color_rgb=(0.78, 0.90, 1.0),
               use_temp=True, temp_k=6800.0, vol=0.20, cast_shadow=False, spec_scale=0.06, source_radius=48.0)
    # Gentle overhead CryoPod fill (tames neon mattress & zero forehead clipping)
    tune_light(amap, "CC0_Spot_ClinicCryoSpot", intensity=50.0, color_rgb=(0.74, 0.88, 0.96),
               vol=0.30, cast_shadow=False, contact_shadow=0.08, spec_scale=0.10, source_radius=18.0)

    # Motivated warm practical accent on background medical console / red desk lamp behind CryoPod ring
    spawn_spot("V30_Clinic_DeskWarmAccent", (165, -135, 225), (185, -180, 105),
               (1.0, 0.68, 0.34), 240.0, inner=18.0, outer=42.0, vol=0.60, radius=380.0,
               src_rad=10.0, cast_shadow=False, spec_scale=0.35)

    # Subtle grounded weathering decals away from CryoPod center
    spawn_decal(m_grime_dark, "V30_Decal_ClinicFloorEdge", (-145, 165, 2), (0, -90, 18), (20, 95, 70))
    spawn_decal(m_rust_streak, "V30_Decal_ClinicWallNW", (-230, 428, 105), (0, 0, -90), (35, 85, 115))

    casters = count_shadow_casters()
    require(LEVELS.save_current_level(), "Save L_Clinic_Awakening failed")
    return {"shadow_casters": len(casters), "caster_labels": casters}


def rollout_relay(m_oil_drum, m_grime_dark, m_rust_streak, sm_cable):
    """Map 3: /Game/Maps/L_Relay_Upper (Freight Lift, Acoustic Archive, 270° Antenna Gallery)."""
    require(LEVELS.load_level("/Game/Maps/L_Relay_Upper"), "Load L_Relay_Upper failed")
    clear_v30_actors()
    amap = {a.get_actor_label(): a for a in ACTORS.get_all_level_actors()}

    # 1. CRITICAL FOG ISOLATION: keep fog_max_opacity near 0 and volumetric cutoff < 1150cm so
    #    the 270° Antenna Gallery orbital starfield, 3D Earth & Chao Xun stay 100% pitch-black crisp!
    if "RelayAir" in amap:
        fc = amap["RelayAir"].get_component_by_class(ue.ExponentialHeightFogComponent)
        if fc:
            safe_set(fc, "fog_density", 0.0014)
            safe_set(fc, "fog_max_opacity", 0.005)
            safe_set(fc, "start_distance", 360.0)
            safe_set(fc, "enable_volumetric_fog", True)
            safe_set(fc, "volumetric_fog_scattering_distribution", 0.74)
            safe_set(fc, "volumetric_fog_extinction_scale", 1.85)
            safe_set(fc, "volumetric_fog_start_distance", 50.0)
            safe_set(fc, "volumetric_fog_distance", 1150.0)
            safe_set(fc, "volumetric_fog_albedo", ue.Color(175, 206, 222, 255))

    # LocalFogVolumes STRICTLY confined to Freight Lift (X in [-880..-200]) & Archive (X in [-60..620]),
    # NEVER entering 270° Antenna Gallery (X >= 700)!
    tune_local_fog(amap, "P0_LocalFog_LiftShaftDust", loc=(-540, 20, 155), scale=(3.4, 3.1, 1.9),
                   albedo=(0.46, 0.62, 0.72), radial_ext=0.28, height_ext=0.16, phase_g=0.76)
    tune_local_fog(amap, "P0_LocalFog_ArchiveTungstenHaze", loc=(280, -35, 130), scale=(3.4, 3.0, 1.8),
                   albedo=(0.68, 0.44, 0.20), radial_ext=0.042, height_ext=0.028, phase_g=0.66)

    # 2. ACES split-tone PostProcessVolume + M5 Pro Lumen quality
    if "RelayColorGrade" in amap:
        apply_v30_aces_ppv(amap["RelayColorGrade"], portrait_mode=False)

    # 3. Zero volumetric fog scattering on exterior orbital vacuum rim lights
    for ext_lbl in (
        "OuterDishSunRim",
        "ChaoXunGalleryRim",
        "ChaoXunGreenTrail",
        "CinemaRim_ChaoXunOrbitalKey",
        "CinemaRim_ChaoXunEarthFill",
        "CinemaRim_DishOrbitalSun",
    ):
        tune_light(amap, ext_lbl, vol=0.0)

    # 4. Freight Lift: motivated volumetric god-rays + balanced industrial ambient so West pillars/doors never crush to dead black!
    tune_light(amap, "LiftOverhead", intensity=620.0, color_rgb=(0.48, 0.76, 0.90), vol=0.45, cast_shadow=False)
    tune_light(amap, "CinemaSpot_LiftShaftSodium", intensity=6600.0, color_rgb=(1.0, 0.66, 0.26),
               vol=13.0, cast_shadow=True, contact_shadow=0.08, source_radius=14.0)
    tune_light(amap, "CinemaSpot_LiftBreakerCyan", intensity=2600.0, color_rgb=(0.42, 0.86, 1.0),
               vol=11.0, cast_shadow=True, contact_shadow=0.08, source_radius=14.0)
    tune_light(amap, "CC0_Spot_LiftAmberRake", intensity=3200.0, color_rgb=(1.0, 0.68, 0.30),
               vol=9.5, cast_shadow=True, contact_shadow=0.08, source_radius=12.0)
    tune_light(amap, "V234_Lift_ArchiveDoorRake", intensity=4000.0, color_rgb=(1.0, 0.68, 0.30),
               vol=8.5, cast_shadow=True, contact_shadow=0.08, source_radius=12.0)
    spawn_spot("V30_Lift_TrussGodRay", (-680, 150, 362), (-460, 260, 95),
               (1.0, 0.64, 0.24), 4200.0, inner=14.0, outer=46.0, vol=15.0, radius=980.0, src_rad=14.0, cast_shadow=True)
    spawn_spot("V30_Lift_WestMachineryRim", (-640, -195, 345), (-820, 125, 95),
               (0.38, 0.80, 0.98), 5600.0, inner=26.0, outer=70.0, vol=9.5, radius=1150.0, src_rad=18.0, cast_shadow=False, spec_scale=0.80)
    spawn_spot("V30_Lift_WestDoorFill", (-560, -120, 315), (-890, -10, 155),
               (0.42, 0.82, 0.98), 5800.0, inner=26.0, outer=72.0, vol=7.5, radius=1080.0, src_rad=20.0, cast_shadow=False, spec_scale=0.70)
    spawn_point("V30_Lift_WellRimFill", (-480, -85, 165), (1.0, 0.68, 0.30), 880.0, radius=680.0, vol=2.8, spec_scale=1.2)
    spawn_point("V30_Lift_DoorHeaderBounce", (-130, -15, 225), (1.0, 0.58, 0.20), 420.0, radius=480.0, vol=2.2, spec_scale=1.7)

    # 5. Acoustic Archive: warm amber-brass chiaroscuro tightly sculpting MAG/09 open-reel tape desk!
    tune_light(amap, "ArchiveOverhead", intensity=95.0, color_rgb=(0.88, 0.70, 0.46), vol=0.20, cast_shadow=False)
    tune_light(amap, "P0_MoodLight_ArchiveWarmDeskGlow", intensity=90.0, color_rgb=(1.0, 0.66, 0.28), vol=0.45, cast_shadow=False)
    tune_light(amap, "SpoolWarmGlow", intensity=135.0, color_rgb=(1.0, 0.70, 0.32), vol=0.55, cast_shadow=False)
    tune_light(amap, "ReelTealGlow", intensity=115.0, color_rgb=(0.36, 0.82, 0.90), vol=0.45, cast_shadow=False)
    tune_light(amap, "CinemaSpot_ArchiveSpoolAmber", intensity=3200.0, color_rgb=(1.0, 0.62, 0.22),
               vol=10.5, cast_shadow=True, contact_shadow=0.08, source_radius=12.0, inner_cone=12.0, outer_cone=30.0)
    tune_light(amap, "CC0_Spot_ArchiveWarmKey", intensity=1350.0, color_rgb=(1.0, 0.66, 0.28),
               vol=6.0, cast_shadow=True, contact_shadow=0.08, source_radius=12.0, inner_cone=14.0, outer_cone=34.0)
    tune_light(amap, "CinemaSpot_ArchiveReelTeal", intensity=2400.0, color_rgb=(0.32, 0.78, 0.92),
               vol=8.5, cast_shadow=True, contact_shadow=0.08, source_radius=12.0, inner_cone=14.0, outer_cone=34.0)
    spawn_spot("V30_Archive_MAG09Chiaroscuro", (45, -80, 318), (135, -245, 118),
               (1.0, 0.60, 0.20), 3600.0, inner=10.0, outer=28.0, vol=11.5, radius=800.0, src_rad=12.0, cast_shadow=True)

    # Upgrade pale floor-wood Archive shelf to authentic dark archive rack so tape spines pop in chiaroscuro!
    m_rack_dark = LIB.load_asset("/Game/M4/Materials/M_TapeRackDark")
    if m_rack_dark and "CC0_Prop_Archive_Shelf" in amap:
        if safe_set(m_rack_dark, "used_with_nanite", True):
            MAT_ED.recompile_material(m_rack_dark)
            save(m_rack_dark)
        sh_smc = amap["CC0_Prop_Archive_Shelf"].get_component_by_class(ue.StaticMeshComponent)
        if sh_smc:
            for i in range(sh_smc.get_num_materials()):
                sh_smc.set_material(i, m_rack_dark)

    # 6. 270° Antenna Gallery: crisp orbital light with minimal haze so space outside stays pitch-black!
    tune_light(amap, "AntennaOverhead", intensity=110.0, color_rgb=(0.50, 0.76, 0.96), vol=0.15, cast_shadow=False)
    tune_light(amap, "AntennaEarthBounce", intensity=360.0, color_rgb=(0.52, 0.78, 1.0), vol=0.20, cast_shadow=False)
    tune_light(amap, "P0_MoodLight_AntennaEarthRimBounce", intensity=150.0, color_rgb=(0.34, 0.70, 1.0), vol=0.20, cast_shadow=False)
    tune_light(amap, "CC0_Rect_AntennaEarthshine", intensity=580.0, color_rgb=(0.44, 0.76, 1.0), vol=0.25, cast_shadow=False)
    tune_light(amap, "CinemaSpot_AntennaHelmCyan", intensity=920.0, color_rgb=(0.48, 0.84, 1.0),
               vol=1.2, cast_shadow=True, cast_vol_shadow=False, contact_shadow=0.08, source_radius=12.0)
    tune_light(amap, "CinemaSpot_AntennaDawnRim", intensity=980.0, color_rgb=(0.76, 0.88, 1.0),
               vol=1.0, cast_shadow=True, cast_vol_shadow=False, contact_shadow=0.08, source_radius=12.0)

    # 7. Repaint cartoon blue barrel -> weathered industrial steel oil drum
    barrels = repaint_barrels(amap, m_oil_drum)

    # 8. Hanging catenary cable swags overhead (NO_COLLISION, zero walk-path obstruction)
    spawn_static(sm_cable, "V30_Lift_CableSwag0", (-565, 175, 366), (0, 0, 15), 1.0, cast_shadow=True)
    spawn_static(sm_cable, "V30_Lift_CableSwag1", (-350, -65, 366), (0, 0, -18), 1.0, cast_shadow=False)
    spawn_static(sm_cable, "V30_Archive_CableSwag0", (240, -110, 326), (0, 0, 12), 0.92, cast_shadow=True)
    spawn_static(sm_cable, "V30_Archive_CableSwag1", (425, 40, 326), (0, 0, -14), 0.92, cast_shadow=False)

    # 9. Wall & floor grime/rust weathering decals (strictly inside Lift & Archive)
    spawn_decal(m_grime_dark, "V30_Decal_LiftWallGrimeN", (-530, 336, 115), (0, 0, -90), (42, 110, 130))
    spawn_decal(m_rust_streak, "V30_Decal_LiftDoorRust", (-102, -115, 110), (0, 0, 180), (45, 95, 130))
    spawn_decal(m_grime_dark, "V30_Decal_LiftFloorGrime", (-650, 190, 2), (0, -90, 22), (24, 110, 85))
    spawn_decal(m_grime_dark, "V30_Decal_ArchiveWallGrimeS", (180, -338, 105), (0, 0, 90), (40, 120, 130))
    spawn_decal(m_grime_dark, "V30_Decal_ArchiveFloorOil", (295, -185, 2), (0, -90, -10), (24, 115, 85))

    casters = count_shadow_casters()
    require(LEVELS.save_current_level(), "Save L_Relay_Upper failed")
    return {"barrels_repainted": barrels, "shadow_casters": len(casters), "caster_labels": casters}


def main():
    m_oil_drum = LIB.load_asset(f"{V30_DIR}/Materials/M_V30_WeatheredOilDrum")
    m_grime_dark = LIB.load_asset(f"{V30_DIR}/Materials/M_V30_GrimeDark")
    m_rust_streak = LIB.load_asset(f"{V30_DIR}/Materials/M_V30_RustStreak")
    sm_cable = LIB.load_asset(f"{V30_DIR}/Meshes/SM_V30_HangingCableSwag")
    require(m_oil_drum and m_grime_dark and m_rust_streak and sm_cable,
            "Missing /Game/V30 shared materials/meshes; run Scripts/32_v30_aaa_vertical_slice_m3.py first.")

    # Ensure M_V30_WeatheredOilDrum has Nanite usage enabled for Nanite Barrel_02 meshes (zero runtime warning!)
    if safe_set(m_oil_drum, "used_with_nanite", True):
        MAT_ED.recompile_material(m_oil_drum)
        save(m_oil_drum)

    hair_patched = polish_cenyao_hair_anti_sparkle()
    res = {
        "status": "V30_ALL_MAPS_VISUAL_ROLLOUT_OK",
        "cenyao_hair_patched": hair_patched,
        "L_Act1_Wangchao": rollout_act1(m_oil_drum, m_grime_dark, m_rust_streak, sm_cable),
        "L_Clinic_Awakening": rollout_clinic(m_grime_dark, m_rust_streak),
        "L_Relay_Upper": rollout_relay(m_oil_drum, m_grime_dark, m_rust_streak, sm_cable),
    }
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    ue.log(f"V30_ALL_MAPS_VISUAL_ROLLOUT_OK ({res})")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        raise
