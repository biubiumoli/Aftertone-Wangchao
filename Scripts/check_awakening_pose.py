"""Offline check against Epic's installed UE 5.8 reference skeleton and exported fixture."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import struct
from awakening_pose import (Skeleton, END, FPS, add, build_pose, cross, dot, length, mul,
                            qm, qinv, rotate, sub, unit, speech, FEET, RIGHT, UP, IDENTITY, ZERO, face)


def reference_skeleton(path):
    # UE5 editor USkeleton export: FMeshBoneInfo (FName, ParentIndex, ExportName);
    # followed by TArray<FTransform3d>. Validate structure before using these data.
    data = path.read_bytes()
    marker = struct.pack("<iI", -1, 5) + b"root\0"
    start = data.index(marker)-8
    count, = struct.unpack_from("<I", data, start-4)
    if not 150 < count < 1500:
        raise ValueError("Unsupported reference skeleton serialization")
    cursor = start
    names, parent_indices = [], []
    for i in range(count):
        _, _, parent, size = struct.unpack_from("<IIiI", data, cursor)
        if parent >= i or size < 2 or size > 256:
            raise ValueError("Invalid reference skeleton bone")
        names.append(data[cursor+16:cursor+15+size].decode())
        parent_indices.append(parent)
        cursor += 16+size
    if struct.unpack_from("<I", data, cursor)[0] != count:
        raise ValueError("Reference pose count differs from bone count")
    p, q, parents = {}, {}, {}
    for i, name in enumerate(names):
        values = struct.unpack_from("<10d", data, cursor+4+80*i)
        rot, trans, scale = values[:4], values[4:7], values[7:]
        if abs(dot(rot, rot)-1) > .001 or max(abs(v-1) for v in scale) > .001:
            raise ValueError(f"Unsupported bind pose at {name}")
        if i:
            parent = names[parent_indices[i]]
            parents[name] = parent
            q[name], p[name] = qm(q[parent], rot), add(p[parent], rotate(q[parent], trans))
        else:
            q[name], p[name] = rot, trans
    return Skeleton(p, q, parents)


def contact_errors(points, anchors, t):
    """Contact landmark errors in cm, including soft-tissue offsets from bone centres."""
    errors = {}
    if 4.10 <= t <= 10.10:
        hand, middle = points["hand_l"], points["middle_01_l"]
        marker = add(add(hand, mul(sub(middle, hand), .52)), (0, 0, -3.65))
        errors["left_palm_bed"] = length(sub(marker, anchors["left_palm_bed"]))
    if 4.35 <= t <= 6.85:
        elbow = points["lowerarm_r"]
        errors["right_elbow_bed"] = length(sub(add(elbow, (0, 0, -3.1)), anchors["right_elbow_bed"]))
        fore = anchors["right_forearm_bed"]
        axis = unit(sub(points["hand_r"], elbow))
        mid = add(elbow, mul(axis, dot(sub(fore, elbow), axis)))
        errors["right_forearm_bed"] = length(sub(add(mid, (0, 0, -3.0)), fore))
    if 8.00 <= t <= 9.90 and "right_palm_bed" in anchors:
        hand, middle = points["hand_r"], points["middle_01_r"]
        marker = add(add(hand, mul(sub(middle, hand), .52)), (0, 0, -3.65))
        errors["right_palm_bed"] = length(sub(marker, anchors["right_palm_bed"]))
    if t >= 11.90:
        hand, middle = points["hand_r"], points["middle_01_r"]
        marker = add(add(hand, mul(sub(middle, hand), .60)), (0, 0, -4.70))
        errors["right_palm_rim"] = length(sub(marker, anchors["right_palm_rim"]))
    if t >= 12.20 and "left_palm_seat" in anchors:
        hand, middle = points["hand_l"], points["middle_01_l"]
        marker = add(add(hand, mul(sub(middle, hand), .60)), (0, 0, -4.70))
        errors["left_palm_seat"] = length(sub(marker, anchors["left_palm_seat"]))
    return errors


def seated_lean(points):
    chest = sub(points["spine_05"], points["pelvis"])
    head = sub(points["head"], points["pelvis"])
    forward = dot(chest, FEET)
    angle = math.degrees(math.atan2(forward, dot(chest, UP)))
    return {"chest_forward_cm": forward, "head_forward_cm": dot(head, FEET), "thorax_forward_deg": angle}


def verify_seated_lean(samples):
    minima = {k: min(s[k] for s in samples) for k in samples[0]}
    if minima["chest_forward_cm"] < 5 or minima["head_forward_cm"] < 9 or minima["thorax_forward_deg"] < 9:
        raise ValueError(f"Seated torso is insufficiently forward: {minima}")
    return minima


def biomechanics_metrics(pose, t):
    """Verify anatomical joint limits: no frog legs, no backward shoulder wrench, grounded pelvis."""
    metrics = {}
    # 1. Knee elevation & flexion (reject frog-leg lateral splay on EVERY frame).
    min_knee_up = 1.0
    knee_flex = {}
    for s in ("l", "r"):
        hip = pose.point("thigh_" + s)
        knee = pose.point("calf_" + s)
        ankle = pose.point("foot_" + s)
        v1 = unit(sub(knee, hip))
        v2 = unit(sub(ankle, knee))
        flex_deg = math.degrees(math.acos(max(-1., min(1., dot(v1, v2)))))
        knee_flex[s] = flex_deg
        leg_dir = unit(sub(ankle, hip))
        to_knee = sub(knee, hip)
        perp = sub(to_knee, mul(leg_dir, dot(to_knee, leg_dir)))
        if length(perp) > 0.5:
            up_align = dot(unit(perp), UP)
            min_knee_up = min(min_knee_up, up_align)
    metrics["min_knee_up_dot"] = min_knee_up
    metrics["knee_flex_deg"] = knee_flex

    # 2. Shoulder forward/backward & lateral abduction + elbow/wrist ROM (reject scarecrow wings & broken hanging wrists).
    chest_q = pose.delta("spine_05")
    chest_fwd = rotate(chest_q, FEET)
    chest_down = mul(rotate(chest_q, UP), -1.0)
    chest_right = rotate(chest_q, RIGHT)
    shoulder_fwd = {}
    shoulder_abduct = {}
    elbow_flex = {}
    wrist_bend = {}
    for s, sign in (("l", -1), ("r", 1)):
        sh = pose.point("upperarm_" + s)
        el = pose.point("lowerarm_" + s)
        wr = pose.point("hand_" + s)
        mid = pose.point("middle_01_" + s)
        humerus = unit(sub(el, sh))
        forearm = unit(sub(wr, el))
        hand_dir = unit(sub(mid, wr))
        # Positive = arm forward of torso coronal plane; negative = behind torso plane.
        shoulder_fwd[s] = math.degrees(math.atan2(dot(humerus, chest_fwd), max(1e-5, abs(dot(humerus, chest_down)) + 0.15)))
        shoulder_abduct[s] = math.degrees(math.atan2(dot(humerus, mul(chest_right, sign)), max(1e-5, dot(humerus, chest_down))))
        elbow_flex[s] = math.degrees(math.acos(max(-1., min(1., dot(humerus, forearm)))))
        wrist_bend[s] = math.degrees(math.acos(max(-1., min(1., dot(forearm, hand_dir)))))
    metrics["shoulder_fwd_deg"] = shoulder_fwd
    metrics["shoulder_abduct_deg"] = shoulder_abduct
    metrics["elbow_flex_deg"] = elbow_flex
    metrics["wrist_bend_deg"] = wrist_bend

    # 3. Pelvis uprightness (angle of pelvis up vector vs world UP in sagittal plane).
    pelv_up = rotate(pose.delta("pelvis"), UP)
    metrics["pelvis_pitch_deg"] = math.degrees(math.atan2(dot(pelv_up, FEET), dot(pelv_up, UP)))
    metrics["pelvis_pos"] = pose.point("pelvis")
    # 4. Finger anti-hyperextension check (reject backward-bent claws or dislocated thumbs relative to palm plane).
    max_finger_hyperext = -90.0
    for s, sign in (("l", -1), ("r", 1)):
        h = pose.point("hand_" + s)
        mid = pose.point("middle_01_" + s)
        palm_f = unit(sub(mid, h))
        palm_n = unit(cross(palm_f, sub(pose.point("index_01_" + s), pose.point("pinky_01_" + s))))
        if dot(palm_n, UP) < 0:
            palm_n = mul(palm_n, -1.0)
        for f in ("thumb", "index", "middle", "ring", "pinky"):
            b1, b2, b3 = [pose.point(f"{f}_{i:02}_{s}") for i in (1, 2, 3)]
            for seg in (unit(sub(b2, b1)), unit(sub(b3, b2))):
                up_deg = math.degrees(math.asin(max(-1.0, min(1.0, dot(seg, palm_n)))))
                max_finger_hyperext = max(max_finger_hyperext, up_deg)
    metrics["max_finger_hyperext_deg"] = max_finger_hyperext
    return metrics


def roundtrip_fk(sk, pose):
    """Forward-compose the exact local-offset convention used by UFKControlRig."""
    controls = pose.local_controls()
    points, rotations = {}, {}
    for name in sk.p:
        parent = sk.parents.get(name)
        parent_ref = sk.q.get(parent, IDENTITY)
        local_pos = rotate(qinv(parent_ref), sub(sk.p[name], sk.p.get(parent, ZERO)))
        local_rot = qm(qinv(parent_ref), sk.q[name])
        delta_pos, delta_rot = controls.get(name, (ZERO, IDENTITY))
        p = add(local_pos, rotate(local_rot, delta_pos))
        points[name] = add(points.get(parent, ZERO), rotate(rotations.get(parent, IDENTITY), p))
        rotations[name] = qm(rotations.get(parent, IDENTITY), qm(local_rot, delta_rot))
    return max(length(sub(points[k], pose.point(k))) for k in controls)


if __name__ == "__main__":
    default = Path("/Users/Shared/Epic Games/UE_5.8/Engine/Plugins/MetaHuman/MetaHumanCharacter/Content/Female/Medium/NormalWeight/Body/metahuman_base_skel.uasset")
    parser = argparse.ArgumentParser()
    parser.add_argument("--skeleton", type=Path, default=default)
    opts = parser.parse_args()
    raw = Path(__file__).resolve().parents[1] / "RawAssets" / "Environment" / "clinic_anchors.json"
    anchors = json.loads(raw.read_text())["anchors_cm"]
    sk = reference_skeleton(opts.skeleton)
    errors, samples = {}, {}
    seated = []
    roundtrip_error = 0.0
    pelvis_ys, pelvis_zs = [], []
    bio_summary = {
        "min_knee_up_dot": 1.0,
        "supine_knee_flex_deg": None,
        "seated_min_knee_flex_deg": 180.0,
        "seated_13s_pelvis_pitch_deg": None,
        "seated_13s_right_shoulder_fwd_deg": None,
        "min_elbow_flex_deg": 180.0,
        "max_elbow_flex_deg": 0.0,
        "seated_min_right_shoulder_fwd_deg": 180.0,
        "seated_max_shoulder_abduct_deg": 0.0,
        "seated_max_wrist_bend_deg": 0.0,
        "max_finger_hyperext_deg": -90.0,
    }
    for frame in range(END):
        t = frame / FPS
        pose = build_pose(sk, anchors, t)
        points = {name: pose.point(name) for name in ("hand_l", "hand_r", "middle_01_r", "middle_01_l", "lowerarm_r")}
        if t >= 15:
            seated.append(seated_lean({k: pose.point(k) for k in ("head", "spine_05", "pelvis")}))
        for k, err in contact_errors(points, anchors, t).items():
            errors[k] = max(errors.get(k, (0, 0)), (round(err, 4), frame))
        bm = biomechanics_metrics(pose, t)
        bio_summary["min_knee_up_dot"] = min(bio_summary["min_knee_up_dot"], bm["min_knee_up_dot"])
        bio_summary["min_elbow_flex_deg"] = min(bio_summary["min_elbow_flex_deg"], *bm["elbow_flex_deg"].values())
        bio_summary["max_elbow_flex_deg"] = max(bio_summary["max_elbow_flex_deg"], *bm["elbow_flex_deg"].values())
        bio_summary["max_finger_hyperext_deg"] = max(bio_summary["max_finger_hyperext_deg"], bm["max_finger_hyperext_deg"])
        if frame == 0:
            bio_summary["supine_knee_flex_deg"] = {k: round(v, 1) for k, v in bm["knee_flex_deg"].items()}
        if t >= 7.5:
            bio_summary["seated_min_knee_flex_deg"] = min(bio_summary["seated_min_knee_flex_deg"], *bm["knee_flex_deg"].values())
        if frame == 312:  # 13.0s Audit_ThreeQuarter
            bio_summary["seated_13s_pelvis_pitch_deg"] = round(bm["pelvis_pitch_deg"], 1)
            bio_summary["seated_13s_right_shoulder_fwd_deg"] = round(bm["shoulder_fwd_deg"]["r"], 1)
        if t >= 12.8:
            bio_summary["seated_min_right_shoulder_fwd_deg"] = min(
                bio_summary["seated_min_right_shoulder_fwd_deg"], bm["shoulder_fwd_deg"]["r"]
            )
            bio_summary["seated_max_shoulder_abduct_deg"] = max(
                bio_summary["seated_max_shoulder_abduct_deg"], *bm["shoulder_abduct_deg"].values()
            )
            bio_summary["seated_max_wrist_bend_deg"] = max(
                bio_summary["seated_max_wrist_bend_deg"], *bm["wrist_bend_deg"].values()
            )
        pelvis_ys.append(bm["pelvis_pos"][1])
        pelvis_zs.append(bm["pelvis_pos"][2])
        if frame in (0, 105, 144, 164, 197, 204, 232, 269, 312, 372, 406, 447, 479):
            samples[frame] = {k: [round(v, 3) for v in pose.point(k)] for k in ("head", "spine_05", "pelvis", "hand_l", "hand_r", "calf_l", "calf_r")}
            roundtrip_error = max(roundtrip_error, roundtrip_fk(sk, pose))
        for trans, rot in pose.local_controls().values():
            assert all(abs(v) < 1000 for v in trans) and abs(dot(rot, rot) - 1) < 1e-5

    bio_summary["pelvis_y_span_cm"] = round(max(pelvis_ys) - min(pelvis_ys), 2)
    bio_summary["pelvis_z_range_cm"] = [round(min(pelvis_zs), 2), round(max(pelvis_zs), 2)]

    # Hard anatomical / biomechanical gates:
    assert bio_summary["min_knee_up_dot"] >= 0.90, f"Frog-leg knee splay detected: {bio_summary}"
    assert max(bio_summary["supine_knee_flex_deg"].values()) <= 14.0, f"Supine legs should rest naturally straight: {bio_summary}"
    assert bio_summary["seated_min_knee_flex_deg"] >= 55.0, f"Legs insufficiently bent while rising/seated: {bio_summary}"
    assert bio_summary["pelvis_y_span_cm"] <= 5.0, f"Pelvis ice-sliding detected: {bio_summary}"
    assert bio_summary["seated_13s_pelvis_pitch_deg"] >= -15.0, f"Pelvis not seated by 13s: {bio_summary}"
    assert bio_summary["seated_min_right_shoulder_fwd_deg"] >= -12.0, f"Right arm wrenched behind torso while seated: {bio_summary}"
    assert bio_summary["seated_max_shoulder_abduct_deg"] <= 28.0, f"Seated arm sticking sideways like scarecrow: {bio_summary}"
    assert bio_summary["seated_max_wrist_bend_deg"] <= 64.0, f"Seated wrist extension exceeds physiological ROM: {bio_summary}"
    assert bio_summary["max_finger_hyperext_deg"] <= 6.0, f"Finger backward hyper-extension detected: {bio_summary}"
    assert 6.0 <= bio_summary["min_elbow_flex_deg"] and bio_summary["max_elbow_flex_deg"] <= 135.0, f"Elbow ROM exceeded: {bio_summary}"

    report = {"reference": str(opts.skeleton), "frames": END, "fps": FPS,
              "source_sha256": {str(f.name): hashlib.sha256(f.read_bytes()).hexdigest() for f in
                                (raw, opts.skeleton, Path(__file__).with_name("awakening_pose.py"))},
              "contact_intervals_s": {"left_palm_bed": [4.10, 10.10], "right_elbow_bed": [4.35, 6.85],
                                      "right_forearm_bed": [4.35, 6.85], "right_palm_bed": [8.00, 9.90],
                                      "right_palm_rim": [11.90, 20.0], "left_palm_seat": [12.20, 20.0]},
              "max_error_cm_and_frame": errors, "local_fk_roundtrip_max_cm": roundtrip_error,
              "biomechanics": bio_summary,
              "seated_15_to_20s_minima": verify_seated_lean(seated), "audit_reference_joints_cm": samples}
    assert speech(17.8) == (0, 0, 0, 0) and speech(18.7)[0] > 0
    assert face(.85)["CTRL_L_eye"][0] < -.2 and face(0)["CTRL_L_eye_blink"][1] > .9
    assert roundtrip_error < .0001
    assert len(errors) == 6 and all(value[0] <= (1.25 if key == "right_forearm_bed" else .65) for key, value in errors.items()), errors
    target = raw.parents[2] / "Saved/M1Build/03_pose_offline.json"
    target.write_text(json.dumps(report, indent=2))
    print(json.dumps({"max_error_cm_and_frame": errors, "biomechanics": bio_summary, "local_fk_roundtrip_max_cm": roundtrip_error, "report": str(target)}, indent=2))
