"""M1.5 Clinic Interactive Vertical Slice Builder (run inside UE 5.8 -ExecutePythonScript).

Builds ONE single persistent Master LevelSequence (/Game/Cinematics/SEQ_CenYao_ClinicMaster)
containing:
  - [0..480]     Exact v18b Awakening (Body + Face + Canopy + 5 awakening WAVs)
  - [504..624]   Rock-steady Seated Idle loop (0.000 cm body drift + organic blinks)
  - [648..2664]  7 speaking segments (meet, promise, record, confide, testimony, line, shoes)
                 with embedded WAV audio tracks and authored 25 Hz Mandarin visemes from
                 performances.js + 5-tap Gaussian co-articulation smoothing.

Using ONE persistent LevelSequencePlayer eliminates UE 5.8 UControlRigLayerInstance
ControlRig stacking, teardown/respawn hitches, and audio/viseme clock drift.
"""
import base64
import json
import math
import re
import sys
import traceback
from pathlib import Path
import unreal as ue

ROOT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
sys.path.insert(0, str(ROOT / "Scripts"))
from awakening_pose import (
    END,
    FPS,
    SPEECH_FRAME,
    VISEMES,
    Skeleton,
    add,
    build_pose,
    canopy_pitch,
    face,
    length,
    mix,
    qm,
    rotate,
    sub,
)

MAP = "/Game/Maps/L_Clinic_Awakening"
MASTER_SEQ = "/Game/Cinematics/SEQ_CenYao_ClinicMaster"
FACE_RIG = "/MetaHumanCharacter/Face/Face_ControlBoard_CtrlRig"
ANCHORS = ROOT / "RawAssets/Environment/clinic_anchors.json"
PERFORMANCES_JS = ROOT.parent / "aftertone/performances.js"
REPORT = ROOT / "Saved/M1Build/05_m15_clinic.json"
MANAGED_TAG = "AftertoneM15Interactive"

WAKE_CLIPS = {
    "wake_call": 0,
    "wake_grip": 73,
    "wake_rise": 273,
    "wake_breath": 333,
    "awake": SPEECH_FRAME,
}

# Deterministic 24 fps frame table (matches AftertoneClinic.cpp constants 1:1)
SEGMENTS = {
    "awakening": (0, 480),
    "idle": (504, 624),
    "meet": (648, 972),
    "promise": (996, 1344),
    "record": (1368, 1740),
    "confide": (1764, 2004),
    "testimony": (2028, 2172),
    "line": (2196, 2424),
    "shoes": (2448, 2664),
}
MASTER_END = 2688

SPEECH_VISEMES = dict(VISEMES)
SPEECH_VISEMES["f"] = (0.09, 0.06, 0.16, 0.34)

LIB = ue.EditorAssetLibrary
ASSETS = ue.get_editor_subsystem(ue.EditorAssetSubsystem)
TOOLS = ue.AssetToolsHelpers.get_asset_tools()
ACTORS = ue.get_editor_subsystem(ue.EditorActorSubsystem)
LEVELS = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
MESH_ED = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem)
MEL = ue.MaterialEditingLibrary
CR_LIB = ue.ControlRigSequencerLibrary
SEQ_ED = ue.LevelSequenceEditorBlueprintLibrary
V = ue.Vector


def require(ok, msg):
    if not ok:
        raise RuntimeError(msg)


def save(asset):
    require(LIB.save_loaded_asset(asset, False), f"Save failed: {asset.get_path_name()}")


def load_authored_performances():
    text = PERFORMANCES_JS.read_text(encoding="utf-8")
    articulation = {}
    for m in re.finditer(r'"([a-z0-9_-]+)"\s*:\s*"([_a-z]+)"', text):
        key, track = m.group(1), m.group(2)
        if len(track) >= 20:
            articulation[key] = track
    meters = {}
    for m in re.finditer(r'"key"\s*:\s*"([a-z0-9_-]+)".*?"meter"\s*:\s*"([A-Za-z0-9+/=]+)"', text):
        key, b64 = m.group(1), m.group(2)
        meters[key] = [b / 255.0 for b in base64.b64decode(b64)]
    return articulation, meters


def import_file(path: Path, dest_dir: str):
    task = ue.AssetImportTask()
    task.filename = str(path)
    task.destination_path = dest_dir
    task.destination_name = path.stem
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = True
    if path.suffix.lower() == ".fbx":
        opt = ue.FbxImportUI()
        opt.set_editor_property("automated_import_should_detect_type", False)
        opt.mesh_type_to_import = ue.FBXImportType.FBXIT_STATIC_MESH
        opt.import_as_skeletal = False
        opt.import_mesh = True
        opt.override_full_name = True
        opt.import_materials = False
        opt.import_textures = False
        sm_data = opt.static_mesh_import_data
        for k, v in dict(
            combine_meshes=True,
            generate_lightmap_u_vs=False,
            auto_generate_collision=True,
            convert_scene=False,
            convert_scene_unit=True,
            force_front_x_axis=False,
            coordinate_system_policy=ue.CoordinateSystemPolicy.KEEP_XYZ_AXES,
            normal_import_method=ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS,
        ).items():
            sm_data.set_editor_property(k, v)
        task.options = opt
        task.factory = ue.FbxFactory()
    TOOLS.import_asset_tasks([task])
    asset = LIB.load_asset(f"{dest_dir}/{path.stem}")
    require(asset is not None, f"Import failed: {path} -> {dest_dir}/{path.stem}")
    return asset


def make_mat(name, folder, color=(0.5, 0.5, 0.5), rough=0.5, metal=0.0, texture=None, emissive_param=None):
    full = f"{folder}/{name}"
    m = LIB.load_asset(full) if LIB.does_asset_exist(full) else TOOLS.create_asset(
        name, folder, ue.Material, ue.MaterialFactoryNew()
    )
    MEL.delete_all_material_expressions(m)

    def node(cls, x=0, y=0):
        return MEL.create_material_expression(m, cls, x, y)

    def plug(expr, slot, out=""):
        require(
            MEL.connect_material_property(expr, out, getattr(ue.MaterialProperty, "MP_" + slot)),
            f"{name}: connect {out} -> {slot}",
        )

    def scalar(val, x=-240, y=140):
        c = node(ue.MaterialExpressionConstant, x, y)
        c.set_editor_property("r", float(val))
        return c

    if emissive_param:
        vp = node(ue.MaterialExpressionVectorParameter, -420, 0)
        vp.set_editor_property("parameter_name", ue.Name(emissive_param))
        vp.set_editor_property("default_value", ue.LinearColor(color[0], color[1], color[2], 1.0))
        mul = node(ue.MaterialExpressionMultiply, -180, 0)
        mul.set_editor_property("const_b", 5.0)
        MEL.connect_material_expressions(vp, "", mul, "A")
        plug(vp, "BASE_COLOR")
        plug(mul, "EMISSIVE_COLOR")
        plug(scalar(0.22), "ROUGHNESS")
        plug(scalar(0.0), "METALLIC")
    else:
        if texture is not None:
            ts = node(ue.MaterialExpressionTextureSample, -340, -60)
            ts.set_editor_property("texture", texture)
            ts.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_COLOR)
            plug(ts, "BASE_COLOR", "RGB")
        else:
            col = node(ue.MaterialExpressionConstant3Vector, -300, -60)
            col.set_editor_property("constant", ue.LinearColor(color[0], color[1], color[2], 1.0))
            plug(col, "BASE_COLOR")
        plug(scalar(rough, -240, 120), "ROUGHNESS")
        plug(scalar(metal, -240, 220), "METALLIC")

    MEL.recompile_material(m)
    save(m)
    return m


def token(s):
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def vec(v):
    return (v.x, v.y, v.z)


def quat(q):
    return (q.x, q.y, q.z, q.w)


def goto(frame):
    params = ue.MovieSceneSequencePlaybackParams()
    params.frame = ue.FrameTime(frame_number=ue.FrameNumber(value=frame))
    params.position_type = ue.MovieScenePositionType.FRAME
    SEQ_ED.set_global_position(params)


def attach_rig(seq, world, comp, parent, rig_cls, end_frame):
    binding = seq.add_possessable(comp)
    binding.set_parent(parent)
    SEQ_ED.force_update()
    track = CR_LIB.find_or_create_control_rig_track(world, seq, rig_cls, binding, False)
    require(track is not None, f"No control rig track on {comp.get_name()}")
    SEQ_ED.refresh_current_level_sequence()
    goto(0)
    SEQ_ED.force_update()
    rigs = [p.control_rig for p in CR_LIB.get_control_rigs(seq) if p.track == track]
    require(len(rigs) == 1 and len(track.get_sections()) == 1, f"Unresolved rig for {comp.get_name()}")
    section = track.get_sections()[0]
    section.set_range(0, end_frame)
    section.set_completion_mode(ue.MovieSceneCompletionMode.KEEP_STATE)
    return rigs[0], section


def read_skeleton(body, rig):
    h = rig.get_hierarchy()
    p, q, parents = {}, {}, {}
    comp_tr = body.get_world_transform()
    cq = quat(comp_tr.rotation)
    for key in h.get_bones():
        name = str(key.name).lower()
        tr = h.get_global_transform(key, True)
        p[name] = add(vec(comp_tr.translation), rotate(cq, vec(tr.translation)))
        q[name] = qm(cq, quat(tr.rotation))
        par = h.get_first_parent(key)
        if str(par.name).lower() != "none":
            parents[name] = str(par.name).lower()
    return Skeleton(p, q, parents)


def smooth_gaussian_5(vals):
    kernel = (0.08, 0.22, 0.40, 0.22, 0.08)
    n = len(vals)
    return [
        sum(vals[max(0, min(n - 1, i + k - 2))] * w for k, w in enumerate(kernel))
        for i in range(n)
    ]


def sample_authored_visemes(track: str, meter, seg_len: int):
    raw_m, raw_r, raw_w, raw_s, raw_e = [], [], [], [], []
    n_t = len(track)
    n_m = len(meter) if meter else 0
    for i in range(seg_len + 1):
        pos = (i / float(FPS)) * 25.0
        i0 = int(math.floor(pos))
        frac = pos - i0
        c0 = track[i0] if 0 <= i0 < n_t else "_"
        c1 = track[i0 + 1] if 0 <= (i0 + 1) < n_t else "_"
        v = mix(SPEECH_VISEMES.get(c0, SPEECH_VISEMES["_"]), SPEECH_VISEMES.get(c1, SPEECH_VISEMES["_"]), frac)
        if n_m > 0:
            m0 = meter[i0] if 0 <= i0 < n_m else 0.0
            m1 = meter[i0 + 1] if 0 <= (i0 + 1) < n_m else 0.0
            env = m0 * (1.0 - frac) + m1 * frac
        else:
            env = 0.65 if c0 != "_" else 0.0
        # Fade smoothly to neutral over first/last 4 frames of each segment
        fade = min(1.0, i / 4.0, (seg_len - i) / 4.0)
        gain = (0.55 + 0.45 * min(1.0, env * 1.35)) * fade
        raw_m.append(v[0] * gain)
        raw_r.append(v[1] * gain)
        raw_w.append(v[2] * gain)
        raw_s.append(v[3] * fade)
        raw_e.append(env * fade)
    return (
        smooth_gaussian_5(raw_m),
        smooth_gaussian_5(raw_r),
        smooth_gaussian_5(raw_w),
        smooth_gaussian_5(raw_s),
        smooth_gaussian_5(smooth_gaussian_5(raw_e)),
    )


def build_master_sequence(world, cenyao_actor, comps, canopy, fixture, voice_assets):
    """Create ONE unified Master LevelSequence (0..2688) and mathematically verify zero seated drift."""
    # Remove any old separate sequences so only SEQ_CenYao_Awakening (M1) and SEQ_CenYao_ClinicMaster exist
    for old_path in [
        MASTER_SEQ,
        "/Game/Cinematics/SEQ_CenYao_SeatedIdle",
        "/Game/Cinematics/SEQ_CenYao_FaceIdle",
    ] + [
        f"/Game/Cinematics/Speech/{prefix}_{k}"
        for prefix in ("SEQ_Face", "SEQ_CenYao_Speak")
        for k in ("meet", "promise", "record", "confide", "testimony", "line", "shoes")
    ]:
        if ASSETS.does_asset_exist(old_path):
            SEQ_ED.close_level_sequence()
            obj = ue.load_asset(old_path)
            if obj:
                ASSETS.delete_loaded_asset(obj)

    folder, name = MASTER_SEQ.rsplit("/", 1)
    LIB.make_directory(folder)
    seq = TOOLS.create_asset(name, folder, ue.LevelSequence, ue.LevelSequenceFactoryNew())
    require(seq is not None, f"Failed to allocate {MASTER_SEQ}")
    seq.set_display_rate(ue.FrameRate(numerator=FPS, denominator=1))
    seq.set_playback_start(0)
    seq.set_playback_end(MASTER_END)
    require(SEQ_ED.open_level_sequence(seq) and SEQ_ED.get_current_level_sequence() == seq,
            "Failed to open Master LevelSequence")

    try:
        face_asset = ue.load_asset(FACE_RIG)
        require(face_asset is not None, "Missing MetaHuman Face_ControlBoard_CtrlRig")
        parent = seq.add_possessable(cenyao_actor)
        body_rig, body_sec = attach_rig(seq, world, comps["body"], parent, ue.FKControlRig.static_class(), MASTER_END)
        face_rig, face_sec = attach_rig(seq, world, comps["face"], parent, face_asset.get_control_rig_class(), MASTER_END)
        goto(0)
        sk = read_skeleton(comps["body"], body_rig)
        anchors = fixture["anchors_cm"]

        # --- 1. BODY TRACK: exact v18b 0..479, then 100% locked frame-479 pose 479..2688 ---
        body_hierarchy = {str(k.name).casefold(): str(k.name) for k in body_rig.get_hierarchy().get_controls()}
        body_channels = {str(c.channel_name).casefold(): c for c in body_sec.get_all_channels()}
        linear = ue.MovieSceneKeyInterpolation.LINEAR

        wake_poses = [build_pose(sk, anchors, fr / float(FPS)) for fr in range(END)]
        prev_angles = {}
        for fr, pose in enumerate(wake_poses):
            fn = ue.FrameNumber(value=fr)
            for bone_name, (trans, rot_q) in pose.local_controls().items():
                key = bone_name.lower() + "_control"
                rot = ue.Quat(*rot_q).rotator()
                angles = (rot.roll, rot.pitch, rot.yaw)
                if key in prev_angles:
                    angles = tuple(
                        prev + (ang - prev + 180.0) % 360.0 - 180.0
                        for prev, ang in zip(prev_angles[key], angles)
                    )
                else:
                    require(key in body_hierarchy, f"Missing FK control {bone_name}")
                    for ax in "xyz":
                        sc = body_channels[f"{key}.scale.{ax}"]
                        sc.set_default(1.0)
                        sc.add_key(ue.FrameNumber(value=0), 1.0, interpolation=linear)
                        sc.add_key(ue.FrameNumber(value=MASTER_END), 1.0, interpolation=linear)
                prev_angles[key] = angles
                for ax, loc, ang in zip("xyz", trans, angles):
                    body_channels[f"{key}.location.{ax}"].add_key(fn, loc, interpolation=linear)
                    body_channels[f"{key}.rotation.{ax}"].add_key(fn, ang, interpolation=linear)

        # Hold exact unwrapped frame-479 pose rock-solid through MASTER_END (ZERO drift, ZERO jitter!)
        end_controls = wake_poses[-1].local_controls()
        fn_end = ue.FrameNumber(value=MASTER_END)
        for bone_name, (trans, _) in end_controls.items():
            key = bone_name.lower() + "_control"
            angles = prev_angles[key]
            for ax, loc, ang in zip("xyz", trans, angles):
                body_channels[f"{key}.location.{ax}"].add_key(fn_end, loc, interpolation=linear)
                body_channels[f"{key}.rotation.{ax}"].add_key(fn_end, ang, interpolation=linear)

        # --- 2. CANOPY TRACK: exact v18b opening 0..63, then open -104 deg through MASTER_END ---
        hinge = fixture["hinge_cm"]
        cb = seq.add_possessable(canopy)
        csec = cb.add_track(ue.MovieScene3DTransformTrack).add_section()
        csec.set_range(0, MASTER_END)
        csec.set_completion_mode(ue.MovieSceneCompletionMode.KEEP_STATE)
        cch = {str(c.channel_name): c for c in csec.get_all_channels()}
        for i, ax in enumerate("XYZ"):
            cch["Location." + ax].set_default(hinge[i])
            cch["Rotation." + ax].set_default(0.0)
            cch["Scale." + ax].set_default(1.0)
        pitch_ch = cch["Rotation.Y"]
        for fr in range(math.ceil(2.6 * FPS) + 1):
            pitch_ch.add_key(
                ue.FrameNumber(value=fr),
                canopy_pitch(fr / float(FPS), fixture["canopy_pitch_open_deg"]),
                interpolation=linear,
            )
        pitch_ch.add_key(ue.FrameNumber(value=MASTER_END), float(fixture["canopy_pitch_open_deg"]), interpolation=linear)

        # --- 3. FACE TRACK: exact v18b 0..479 + idle blinks + 7 authored 25 Hz Mandarin viseme clips ---
        articulation, meters = load_authored_performances()
        face_keys = [
            "CTRL_C_jaw.Y",
            "CTRL_L_eye_blink", "CTRL_R_eye_blink",
            "CTRL_L_eye.X", "CTRL_R_eye.X",
            "CTRL_L_eye.Y", "CTRL_R_eye.Y",
            "CTRL_L_brow_raiseIn", "CTRL_R_brow_raiseIn",
            "CTRL_L_mouth_funnelU", "CTRL_R_mouth_funnelU",
            "CTRL_L_mouth_funnelD", "CTRL_R_mouth_funnelD",
            "CTRL_L_mouth_stretch", "CTRL_R_mouth_stretch",
            "CTRL_L_mouth_lipsPressU", "CTRL_R_mouth_lipsPressU",
            "CTRL_L_mouth_lipsTogetherD", "CTRL_R_mouth_lipsTogetherD",
        ]
        # Default resting seated face (matches awakening frame 479 smoothly)
        rest = {
            "CTRL_C_jaw.Y": 0.032,
            "CTRL_L_eye_blink": 0.14, "CTRL_R_eye_blink": 0.14,
            "CTRL_L_eye.X": -0.22, "CTRL_R_eye.X": -0.22,
            "CTRL_L_eye.Y": 0.065, "CTRL_R_eye.Y": 0.065,
            "CTRL_L_brow_raiseIn": 0.11, "CTRL_R_brow_raiseIn": 0.11,
            "CTRL_L_mouth_funnelU": 0.0, "CTRL_R_mouth_funnelU": 0.0,
            "CTRL_L_mouth_funnelD": 0.0, "CTRL_R_mouth_funnelD": 0.0,
            "CTRL_L_mouth_stretch": 0.0, "CTRL_R_mouth_stretch": 0.0,
            "CTRL_L_mouth_lipsPressU": 0.0, "CTRL_R_mouth_lipsPressU": 0.0,
            "CTRL_L_mouth_lipsTogetherD": 0.0, "CTRL_R_mouth_lipsTogetherD": 0.0,
        }
        face_timeline = {k: [rest[k]] * (MASTER_END + 1) for k in face_keys}

        # Populate exact v18b frames 0..479
        for fr in range(END):
            fdict = face(fr / float(FPS))
            face_timeline["CTRL_C_jaw.Y"][fr] = fdict["CTRL_C_jaw"][1]
            for side in ("L", "R"):
                p = f"CTRL_{side}_"
                face_timeline[p + "eye_blink"][fr] = fdict[p + "eye_blink"][1]
                face_timeline[p + "eye.X"][fr] = fdict[p + "eye"][0]
                face_timeline[p + "eye.Y"][fr] = fdict[p + "eye"][1]
                face_timeline[p + "brow_raiseIn"][fr] = fdict[p + "brow_raiseIn"][1]
                face_timeline[p + "mouth_funnelU"][fr] = fdict[p + "mouth_funnelU"][1]
                face_timeline[p + "mouth_funnelD"][fr] = fdict[p + "mouth_funnelD"][1]
                face_timeline[p + "mouth_stretch"][fr] = fdict[p + "mouth_stretch"][1]
                face_timeline[p + "mouth_lipsPressU"][fr] = fdict[p + "mouth_lipsPressU"][1]
                face_timeline[p + "mouth_lipsTogetherD"][fr] = fdict[p + "mouth_lipsTogetherD"][1]

        # Populate Seated Idle [504..624]: calm listening gaze + 1 natural blink around frame 560
        i0, i1 = SEGMENTS["idle"]
        for fr in range(i0, i1 + 1):
            u = (fr - i0) / float(i1 - i0)
            face_timeline["CTRL_C_jaw.Y"][fr] = 0.032 + 0.006 * math.sin(2.0 * math.pi * u)
            gx = -0.22 + 0.018 * math.sin(2.0 * math.pi * u)
            face_timeline["CTRL_L_eye.X"][fr] = gx
            face_timeline["CTRL_R_eye.X"][fr] = gx
            dl = abs(fr - 560)
            dr = abs(fr - 561)
            if dl <= 4:
                face_timeline["CTRL_L_eye_blink"][fr] = 0.14 + 0.74 * (math.cos((dl / 4.0) * math.pi * 0.5) ** 1.5)
            if dr <= 4:
                face_timeline["CTRL_R_eye_blink"][fr] = 0.14 + 0.74 * (math.cos((dr / 4.0) * math.pi * 0.5) ** 1.5)

        # Populate all 7 speaking segments with authored 25 Hz Mandarin visemes
        for clip_key in ("meet", "promise", "record", "confide", "testimony", "line", "shoes"):
            s0, s1 = SEGMENTS[clip_key]
            seg_len = s1 - s0
            track_str = articulation.get(clip_key, "")
            require(len(track_str) > 0, f"Missing Mandarin articulation for {clip_key}")
            mouth, rnd, wid, seal, env = sample_authored_visemes(track_str, meters.get(clip_key, []), seg_len)
            for off in range(seg_len + 1):
                fr = s0 + off
                t_loc = off / float(FPS)
                face_timeline["CTRL_C_jaw.Y"][fr] = 0.032 + mouth[off]
                brow = 0.11 + 0.14 * env[off] * (0.7 + 0.3 * math.sin(t_loc * 1.4))
                bl_l = 0.14
                bl_r = 0.14
                if 12 <= off <= seg_len - 12:
                    for c in range(44, seg_len - 10, 92):
                        if abs(off - c) <= 4:
                            bl_l = max(bl_l, 0.14 + 0.74 * (math.cos((abs(off - c) / 4.0) * math.pi * 0.5) ** 1.5))
                        if abs(off - (c + 1)) <= 4:
                            bl_r = max(bl_r, 0.14 + 0.74 * (math.cos((abs(off - (c + 1)) / 4.0) * math.pi * 0.5) ** 1.5))
                for side, bl in (("L", bl_l), ("R", bl_r)):
                    p = f"CTRL_{side}_"
                    face_timeline[p + "eye_blink"][fr] = bl
                    face_timeline[p + "brow_raiseIn"][fr] = brow
                    face_timeline[p + "mouth_funnelU"][fr] = rnd[off]
                    face_timeline[p + "mouth_funnelD"][fr] = rnd[off] * 0.73
                    face_timeline[p + "mouth_stretch"][fr] = wid[off]
                    face_timeline[p + "mouth_lipsPressU"][fr] = seal[off]
                    face_timeline[p + "mouth_lipsTogetherD"][fr] = seal[off] * 0.80

        # Write compressed face keys (skip flat intermediate points)
        face_channels = {str(c.channel_name).casefold(): c for c in face_sec.get_all_channels()}
        for ch_name, vals in face_timeline.items():
            ch = face_channels.get(ch_name.casefold())
            require(ch is not None, f"Missing face channel {ch_name}")
            for fr, val in enumerate(vals):
                if 0 < fr < len(vals) - 1 and abs(vals[fr - 1] - val) < 1e-4 and abs(vals[fr + 1] - val) < 1e-4:
                    continue
                ch.add_key(ue.FrameNumber(value=fr), float(val), interpolation=linear)

        # --- 4. EMBEDDED MASTER AUDIO TRACK (0.0 ms drift!) ---
        audio_track = seq.add_track(ue.MovieSceneAudioTrack)
        for wname, wfr in WAKE_CLIPS.items():
            snd = ue.load_asset(f"/Game/Audio/{wname}")
            require(snd is not None, f"Missing wake audio /Game/Audio/{wname}")
            sec = audio_track.add_section()
            sec.set_sound(snd)
            sec.set_range(wfr, min(END, wfr + math.ceil(snd.duration * FPS)))

        for clip_key in ("meet", "promise", "record", "confide", "testimony", "line", "shoes"):
            s0, s1 = SEGMENTS[clip_key]
            snd = voice_assets[clip_key]
            sec = audio_track.add_section()
            sec.set_sound(snd)
            sec.set_range(s0, min(s1, s0 + math.ceil(snd.duration * FPS) + 2))

        # --- 5. MATHEMATICAL ZERO-DRIFT VERIFICATION IN EDITOR ---
        SEQ_ED.refresh_current_level_sequence()
        proxies = CR_LIB.get_control_rigs(seq)
        active_body_rig = next(
            p.control_rig for p in proxies
            if p.control_rig.get_class() == ue.FKControlRig.static_class()
        )
        bh = active_body_rig.get_hierarchy()
        bones = {str(k.name).lower(): k for k in bh.get_bones()}
        comp_tr = comps["body"].get_world_transform()

        def sample_bones(fr):
            goto(fr)
            SEQ_ED.force_update()
            active_body_rig.execute("Forwards Solve")
            return {
                b: vec(comp_tr.transform_location(bh.get_global_transform(bones[b]).translation))
                for b in ("pelvis", "spine_05", "head", "hand_l", "hand_r", "foot_l", "foot_r")
            }

        ref479 = sample_bones(479)
        max_seated_drift = 0.0
        for check_fr in (480, 504, 560, 624, 648, 780, 972, 996, 1368, 1764, 2028, 2196, 2448, 2664):
            pts = sample_bones(check_fr)
            for b, pt in pts.items():
                max_seated_drift = max(max_seated_drift, length(sub(pt, ref479[b])))
        require(max_seated_drift < 0.02, f"Seated body drifted across master timeline: {max_seated_drift:.4f} cm")

        goto(0)
        save(seq)
        return {
            "master_sequence": MASTER_SEQ,
            "total_frames": MASTER_END,
            "segments": SEGMENTS,
            "max_seated_drift_cm": round(max_seated_drift, 6),
        }
    finally:
        SEQ_ED.close_level_sequence()


def build():
    # 1. Import M1.5 audio (7 clinic voice WAVs + 5 mechanical Foley SFX)
    voice_wavs = sorted((ROOT / "RawAssets/Audio/Voices").glob("*.wav"))
    sfx_wavs = sorted((ROOT / "RawAssets/Audio/SFX").glob("*.wav"))
    voice_assets = {p.stem: import_file(p, "/Game/Audio/Voices") for p in voice_wavs}
    for p in sfx_wavs:
        snd = import_file(p, "/Game/Audio/SFX")
        if p.stem == "sfx_contact_heartbeat":
            snd.set_editor_property("looping", True)
            save(snd)

    radio = LIB.load_asset("/Game/Audio/clinic_radio")
    if radio:
        radio.set_editor_property("looping", True)
        save(radio)

    # 2. Import M1.5 prop textures & create PBR materials
    tex_dir = "/Game/Props/M15/Textures"
    mat_dir = "/Game/Props/M15/Materials"
    LIB.make_directory(tex_dir)
    LIB.make_directory(mat_dir)

    textures = {p.stem: import_file(p, tex_dir) for p in sorted((ROOT / "RawAssets/Props/Textures").glob("*.png"))}

    mats = {
        "passedge": make_mat("M_PassEdge", mat_dir, (0.20, 0.23, 0.24), 0.45, 0.25),
        "passfront": make_mat("M_PassFront", mat_dir, rough=0.34, metal=0.0, texture=textures["T_Pass_Front"]),
        "passback": make_mat("M_PassBack_Curled", mat_dir, rough=0.40, metal=0.0, texture=textures["T_Pass_Back_Curled"]),
        "passbackpressed": make_mat("M_PassBack_Pressed", mat_dir, rough=0.40, metal=0.0, texture=textures["T_Pass_Back_Pressed"]),
        "passmetalclip": make_mat("M_PassMetalClip", mat_dir, (0.64, 0.67, 0.69), 0.28, 0.88),
        "passlanyard": make_mat("M_PassLanyard", mat_dir, (0.14, 0.28, 0.31), 0.85, 0.0),
        "clipboardmetal": make_mat("M_ClipboardMetal", mat_dir, (0.24, 0.28, 0.29), 0.40, 0.82),
        "clipboardclamp": make_mat("M_ClipboardClamp", mat_dir, (0.60, 0.62, 0.64), 0.26, 0.92),
        "charttop": make_mat("M_ChartTop", mat_dir, rough=0.68, metal=0.0, texture=textures["T_Chart_Top"]),
        "chartcarbon": make_mat("M_ChartCarbon", mat_dir, rough=0.26, metal=0.06, texture=textures["T_Chart_Carbon"]),
        "paperedge": make_mat("M_PaperEdge", mat_dir, (0.85, 0.84, 0.79), 0.80, 0.0),
        "towlinerope": make_mat("M_TowlineRope", mat_dir, (0.76, 0.67, 0.44), 0.88, 0.0),
        "towlinebrass": make_mat("M_TowlineBrass", mat_dir, (0.80, 0.60, 0.20), 0.28, 0.90),
        "towlinegriptape": make_mat("M_TowlineGripTape", mat_dir, (0.09, 0.10, 0.11), 0.90, 0.05),
        "towlinetag": make_mat("M_TowlineTag", mat_dir, rough=0.38, metal=0.0, texture=textures["T_Towline_Tag"]),
        "cabinetframe": make_mat("M_CabinetFrame", mat_dir, (0.15, 0.20, 0.22), 0.48, 0.68),
        "safetyyellow": make_mat("M_SafetyYellow", mat_dir, (0.90, 0.66, 0.08), 0.34, 0.20),
        "doorframe": make_mat("M_DoorFrame", mat_dir, (0.11, 0.15, 0.16), 0.54, 0.68),
        "doorleaf": make_mat("M_DoorLeaf", mat_dir, (0.20, 0.25, 0.26), 0.50, 0.55),
        "doorhardware": make_mat("M_DoorHardware", mat_dir, (0.45, 0.49, 0.50), 0.34, 0.85),
        "doorstatusled": make_mat("M_DoorStatusLED", mat_dir, (0.95, 0.30, 0.12), emissive_param="LedColor"),
    }

    # 3. Import M1.5 prop StaticMeshes and wire materials
    meshes = {}
    for p in sorted((ROOT / "RawAssets/Props").glob("SM_Prop_*.fbx")):
        sm = import_file(p, "/Game/Props/M15")
        for idx, slot in enumerate(sm.get_editor_property("static_materials")):
            keys = [token(slot.get_editor_property(k)) for k in ("imported_material_slot_name", "material_slot_name")]
            mat = next((mats[k] for k in keys if k in mats), None)
            require(mat is not None, f"{p.name}: unmatched material slot {keys}")
            sm.set_material(idx, mat)
        if MESH_ED.get_num_uv_channels(sm, 0) >= 2:
            sm.set_editor_property("light_map_coordinate_index", 1)
        save(sm)
        meshes[p.stem] = sm

    # 4. Load L_Clinic_Awakening and spawn M1.5 interactive actors (idempotent)
    require(LEVELS.load_level(MAP), f"Failed to load {MAP}")
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    for a in list(ACTORS.get_all_level_actors()):
        if MANAGED_TAG in [str(t) for t in a.tags]:
            ACTORS.destroy_actor(a)

    interact_cls = ue.load_class(None, "/Script/AftertoneUE.AftertoneInteractableActor")
    require(interact_cls is not None, "AftertoneInteractableActor class missing; compile C++ first!")

    def spawn_interact(label, iid, display, loc, rot=(0, 0, 0), mesh=None, sub_mesh=None,
                       sub_offset=(0, 0, 0), sub_rot=(0, 0, 0), box_extent=(42, 42, 42), box_offset=(0, 0, 0),
                       dist=320.0, is_door=False, unlock_flag="", light_offset=(0, 0, 0)):
        actor = ACTORS.spawn_actor_from_class(
            interact_cls, V(*loc), ue.Rotator(roll=rot[0], pitch=rot[1], yaw=rot[2])
        )
        require(actor is not None, f"Failed to spawn {label}")
        actor.set_actor_label(label)
        actor.set_editor_property("tags", [ue.Name(MANAGED_TAG)])
        actor.set_editor_property("InteractId", ue.Name(iid))
        actor.set_editor_property("DisplayName", display)
        actor.set_editor_property("InteractDistanceCm", float(dist))
        actor.set_editor_property("bIsDoor", bool(is_door))
        if unlock_flag:
            actor.set_editor_property("UnlockRequiredFlag", ue.Name(unlock_flag))

        pm = actor.get_editor_property("PrimaryMesh")
        sm_comp = actor.get_editor_property("SecondaryMesh")
        fv = actor.get_editor_property("FocusVolume")
        sl = actor.get_editor_property("StatusLight")

        if mesh is not None:
            pm.set_static_mesh(mesh)
            pm.set_visibility(True)
        else:
            pm.set_visibility(False)
            pm.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)

        if sub_mesh is not None:
            sm_comp.set_static_mesh(sub_mesh)
            sm_comp.set_relative_location(V(*sub_offset), False, True)
            sm_comp.set_relative_rotation(ue.Rotator(roll=sub_rot[0], pitch=sub_rot[1], yaw=sub_rot[2]), False, True)
            sm_comp.set_visibility(True)
        else:
            sm_comp.set_visibility(False)

        fv.set_box_extent(V(*box_extent))
        fv.set_relative_location(V(*box_offset), False, True)
        if is_door:
            sl.set_relative_location(V(*light_offset), False, True)
            sl.set_intensity(210.0)
        return actor

    placed = [
        spawn_interact(
            "Interact_CenYao", "cen", "唤醒冷眠舱中的岑遥",
            loc=(0, 12, 122), box_extent=(56, 86, 48), dist=320.0,
        ).get_actor_label(),
        spawn_interact(
            "Interact_MedicalChart", "chart", "低温病历夹",
            loc=(192, -172, 107.1), rot=(0, 0, 17.2),
            mesh=meshes["SM_Prop_Chart_Base"],
            sub_mesh=meshes["SM_Prop_Chart_Sheet"],
            sub_offset=(0, -14.8, 0.2),
            box_extent=(22, 26, 12), box_offset=(0, 0, 6), dist=260.0,
        ).get_actor_label(),
        spawn_interact(
            "Interact_RescueCabinet", "cabinet", "黄把手救生柜（双锁牵引绳）",
            loc=(-193, 384.5, 118.0), rot=(0, 0, 0),
            mesh=meshes["SM_Prop_CabinetFrame"],
            sub_mesh=meshes["SM_Prop_Towline"],
            sub_offset=(-2, -2.5, 3), sub_rot=(-90, 0, 0),
            box_extent=(32, 22, 46), dist=280.0,
        ).get_actor_label(),
        spawn_interact(
            "Interact_CryoMonitor", "monitor", "C-07 低温遥测台",
            loc=(228, -206, 166), rot=(0, 0, 17.2),
            box_extent=(58, 22, 26), dist=290.0,
        ).get_actor_label(),
        spawn_interact(
            "Interact_Door_Commons", "door_commons", "气密内门 · 潮汐大厅",
            loc=(120, 434, 0), rot=(0, 0, 0),
            mesh=meshes["SM_Prop_BulkheadDoor"],
            box_extent=(74, 24, 120), box_offset=(0, 0, 118),
            dist=320.0, is_door=True, unlock_flag="", light_offset=(0, -32, 226),
        ).get_actor_label(),
        spawn_interact(
            "Interact_Door_Pumps", "door_pumps", "气密内门 · 潮汐泵房",
            loc=(-115, -434, 0), rot=(0, 0, 180),
            mesh=meshes["SM_Prop_BulkheadDoor"],
            box_extent=(74, 24, 120), box_offset=(0, 0, 118),
            dist=320.0, is_door=True, unlock_flag="cen", light_offset=(0, -32, 226),
        ).get_actor_label(),
    ]
    require(LEVELS.save_current_level(), "Failed to save L_Clinic_Awakening")

    # 5. Build & mathematically verify the ONE persistent Master LevelSequence
    all_actors = ACTORS.get_all_level_actors()
    canopy = next(a for a in all_actors if a.get_actor_label() == "CryoCanopy")
    cenyao = next(a for a in all_actors if a.get_actor_label() == "CenYao")
    comps = {c.get_name().casefold(): c for c in cenyao.get_components_by_class(ue.SkeletalMeshComponent)}
    fixture = json.loads(ANCHORS.read_text())

    master_report = build_master_sequence(world, cenyao, comps, canopy, fixture, voice_assets)

    return {
        "status": "built_m15",
        "map": MAP,
        "props_imported": sorted(meshes.keys()),
        "textures_imported": sorted(textures.keys()),
        "voices_imported": [p.name for p in voice_wavs],
        "sfx_imported": [p.name for p in sfx_wavs],
        "placed_interactables": placed,
        **master_report,
    }


REPORT.parent.mkdir(parents=True, exist_ok=True)
try:
    res = build()
except Exception:
    err = traceback.format_exc()
    REPORT.write_text(json.dumps({"status": "failed", "error": err}, indent=2, ensure_ascii=False))
    ue.log_error(err)
    raise

REPORT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
ue.log("M1.5 clinic slice built cleanly: " + json.dumps(res, ensure_ascii=False))
