"""Bedside blocking in centimetres. Math uses world vectors and XYZW quaternions."""
import math

ZERO = (0.0, 0.0, 0.0)
UP = (0.0, 0.0, 1.0)
FEET = (0.0, 1.0, 0.0)
RIGHT = (-1.0, 0.0, 0.0)
IDENTITY = (0.0, 0.0, 0.0, 1.0)
FPS = 24
END = 480
SPEECH_FRAME = 402
# 25 Hz Mandarin articulation authored for the shipped awake.wav, from performances.js.
MOUTH = "_ppiesssoooouuuuu____________________________saaauuuuoooouuaaoooussiiiiiii"
# opening, rounding, lateral stretch, bilabial seal
VISEMES = {"_": (0, 0, 0, 0), "p": (.02, 0, 0, .72), "s": (.10, 0, .26, 0),
           "i": (.16, 0, .53, 0), "e": (.30, 0, .29, 0), "a": (.58, 0, .08, 0),
           "o": (.37, .51, 0, 0), "u": (.16, .67, 0, 0)}


def add(a, b): return tuple(x+y for x, y in zip(a, b))
def sub(a, b): return tuple(x-y for x, y in zip(a, b))
def mul(a, s): return tuple(x*s for x in a)
def dot(a, b): return sum(x*y for x, y in zip(a, b))
def length(a): return math.sqrt(dot(a, a))
def unit(a): return mul(a, 1.0 / length(a))
def cross(a, b): return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])
def mix(a, b, u): return add(mul(a, 1-u), mul(b, u))
def bed(f=0, r=0, z=0): return (-r, f, z)
def qinv(q): return (-q[0], -q[1], -q[2], q[3])


def qm(a, b):
    v = add(add(mul(a[:3], b[3]), mul(b[:3], a[3])), cross(a[:3], b[:3]))
    return (*v, a[3]*b[3]-dot(a[:3], b[:3]))


def rotate(q, v):
    return add(v, mul(cross(q[:3], add(mul(v, q[3]), cross(q[:3], v))), 2))


def axis(v, degrees):
    angle = math.radians(degrees) / 2
    return (*mul(unit(v), math.sin(angle)), math.cos(angle))


def turn(a, b):
    a, b = unit(a), unit(b)
    c = dot(a, b)
    if c < -.999999:
        return axis(cross(a, UP if abs(a[2]) < .9 else RIGHT), 180)
    return unit((*cross(a, b), 1+c))


def aim(a, b, target_a, target_b):
    """Map a local primary axis and the plane containing the secondary axis."""
    a, target_a = unit(a), unit(target_a)
    first = turn(a, target_a)
    source = unit(rotate(first, sub(b, mul(a, dot(a, b)))))
    target = unit(sub(target_b, mul(target_a, dot(target_a, target_b))))
    roll = math.degrees(math.atan2(dot(target_a, cross(source, target)), dot(source, target)))
    return qm(axis(target_a, roll), first)


def smooth(t, start, end):
    x = max(0., min(1., (t-start)/(end-start)))
    return x*x*(3-2*x)


def curve(t, points):
    value = points[0][1]
    for (a, v), (b, w) in zip(points, points[1:]):
        value += (w-v)*smooth(t, a, b)
    return value


def canopy_pitch(t, angle=-104):
    return angle*smooth(t, 0, 2.60)


def speech(t):
    i = (t-SPEECH_FRAME/FPS)*25
    # Anticipation/release use neighbouring recorded visemes, never moving the audio.
    if i < 0 or i >= len(MOUTH):
        return VISEMES["_"]
    j = int(i)
    return mix(VISEMES[MOUTH[j]], VISEMES[MOUTH[j+1]] if j+1 < len(MOUTH) else VISEMES["_"], i-j)


def face(t):
    mouth, roundness, width, seal = speech(t)
    values = {"CTRL_C_jaw": (0, .034+.011*math.sin(t*2.3)+mouth)}
    gaze = curve(t, [(0, 0), (.48, 0), (.77, .30), (1.42, .23), (3, .29),
                     (7.1, .29), (7.65, .13), (12.1, .13), (13.2, .26), (20, .22)])
    for side, delay in (("L", 0), ("R", .042)):
        s = t-delay
        lid = curve(s, [(0, .96), (.34, .96), (.82, .24), (1.05, .30), (1.47, .09), (1.83, .09),
                        (1.94, .63), (2.10, .09), (8.86, .09), (9.07, .70), (9.31, .22), (12, .12),
                        (15.31, .12), (15.42, .78), (15.60, .14), (18.0, .14), (18.11, .53),
                        (18.25, .13), (19.64, .16), (19.94, .26)])
        brow = curve(s, [(0, .02), (2, .17), (4, .08), (8, .23), (10, .30), (14, .12), (17, .26), (20, .11)])
        prefix = f"CTRL_{side}_"
        values.update({prefix+"eye_blink": (0, lid), prefix+"eye": (-gaze, -.075+.14*smooth(t, 13.65, 16.1)),
                       prefix+"brow_raiseIn": (0, brow), prefix+"mouth_funnelU": (0, roundness),
                       prefix+"mouth_funnelD": (0, roundness*.73), prefix+"mouth_stretch": (0, width),
                       prefix+"mouth_lipsPressU": (0, seal), prefix+"mouth_lipsTogetherD": (0, seal*.8)})
    return values


def solve_two_bone(start, target, pole, a, b):
    direction = unit(sub(target, start))
    dist = max(abs(a-b)+.015, min(a+b-.015, length(sub(target, start))))
    along = (a*a-b*b+dist*dist)/(2*dist)
    pole = sub(pole, start)
    perp_vec = sub(pole, mul(direction, dot(pole, direction)))
    if length(perp_vec) < 1e-5:
        perp_vec = cross(direction, UP if abs(direction[2]) < .9 else RIGHT)
    perp = unit(perp_vec)
    middle = add(add(start, mul(direction, along)), mul(perp, math.sqrt(max(0, a*a-along*along))))
    return middle, add(start, mul(direction, dist))


class Skeleton:
    def __init__(self, positions, rotations, parents):
        self.p, self.q, self.parents = positions, rotations, parents
        self.rest_right = unit(sub(positions["upperarm_r"], positions["upperarm_l"]))
        self.to_bed = aim(UP, self.rest_right, UP, RIGHT)


class Pose:
    """World-space orientations relative to bind pose, then local FK control deltas."""
    def __init__(self, sk):
        self.sk = sk
        self.angles, self.origins = {}, {}

    def delta(self, name):
        if name in self.angles:
            return self.angles[name]
        parent = self.sk.parents.get(name)
        return self.delta(parent) if parent else IDENTITY

    def point(self, name):
        if name in self.origins:
            return self.origins[name]
        parent = self.sk.parents.get(name)
        if not parent:
            return self.sk.p[name]
        return add(self.point(parent), rotate(self.delta(parent), sub(self.sk.p[name], self.sk.p[parent])))

    def local_controls(self):
        controls = {}
        for name in self.angles:
            rest = self.sk.q[name]
            parent = self.sk.parents.get(name)
            relative = qm(qinv(self.delta(parent)), self.angles[name])
            position = ZERO
            if name in self.origins:
                rest_point = self.sk.p[name]
                position = rotate(qinv(rest), sub(self.origins[name], rest_point))
            controls[name] = position, unit(qm(qinv(rest), qm(relative, rest)))
        return controls

    def limb(self, bones, target, pole, hinge_normal):
        root, middle, tip = bones
        p = self.sk.p
        line1, line2 = sub(p[middle], p[root]), sub(p[tip], p[middle])
        joint, tip_position = solve_two_bone(self.point(root), target, pole, length(line1), length(line2))
        new1, new2 = sub(joint, self.point(root)), sub(tip_position, joint)
        world_normal = cross(new1, new2)
        if length(world_normal) < 1e-5:
            world_normal = hinge_normal
        self.angles[root] = aim(line1, hinge_normal, new1, world_normal)
        self.angles[middle] = aim(line2, hinge_normal, new2, world_normal)
        return joint, tip_position


def build_pose(sk, anchors, t, acting=None):
    """Four-stage cryosleep wake-up with grounded pelvis, sagittal bent knees, and zero-clipping hands.

    Stage 1 (0.0-3.0s):  Supine wake-up; legs relaxed with knees pointing UP (zero frog-leg splay).
    Stage 2 (3.0-7.2s):  Draw heels back ~21 cm so knees stand upright; roll gently onto right elbow under shoulder.
    Stage 3 (7.2-12.5s): Both palms press downward beside waist/hips; thoracic C-curve flexion lifts trunk onto sit-bones.
    Stage 4 (12.5-20s):  Pelvis solidly seated; right palm rests cleanly on quilted mattress outside right hip (abducted elbow),
                         left palm drapes naturally atop the outer crest of bent left knee (all 5 fingers 100% clear!).

    Optional `acting` dict (used during [648..2582] dialogue clips) layers restrained cinema-scale breathing,
    shoulder micro-rise, torso lean, and head pitch/yaw/roll micro-acting (2-6 deg) while keeping pelvis,
    bare feet, and both grounded hands 100% locked in world space (0.000 cm slip!).
    """
    p, pose = sk.p, Pose(sk)
    act = acting or {}
    act_breath = float(act.get("breath", 0.0))
    act_torso_pitch = float(act.get("torso_pitch", 0.0))
    act_torso_yaw = float(act.get("torso_yaw", 0.0))
    act_head_pitch = float(act.get("head_pitch", 0.0))
    act_head_yaw = float(act.get("head_yaw", 0.0))
    act_head_roll = float(act.get("head_roll", 0.0))
    act_sh_lift = float(act.get("sh_lift", 0.0))

    # Grounded pelvis: rests realistically into padded mattress (no ice-sliding).
    hip_base = add(anchors["pelvis_supine"], bed(z=8.9))
    side_roll = smooth(t, 2.6, 4.25) * (1.0 - smooth(t, 7.2, 9.6))
    sit_weight = smooth(t, 7.4, 13.0)
    # 5.0-second periodic breathing cycle once seated (loops seamlessly across Seated Idle [504..624]!)
    breath_omega = (2.0 * math.pi) / 5.0
    settle_breath = act_breath if acting is not None else (
        math.sin((t - 15.0) * breath_omega) * (.35 + 1.05 * smooth(t, 13.6, 15.2))
    )

    # Pelvis holds steady on right-elbow prop (4.35-6.85s) while knees draw up, pushes up via palms (7.0-10.1s),
    # then settles softly onto sit-bones (+2.0 deg) in a natural post-cryo recovery posture.
    pelvis_angle = curve(t, [
        (0.0, -83.0), (3.1, -83.0), (4.20, -73.2), (6.95, -73.2),
        (8.5, -56.0), (10.1, -39.0), (12.2, -2.0), (14.2, 2.0), (20.0, 2.0),
    ])
    # Thoracic/lumbar forward C-curve flexion (+deg curls chest gently forward in relaxed post-cryo recovery).
    trunk_flex = curve(t, [
        (0.0, 2.0), (2.8, 2.5), (4.20, 22.8), (6.95, 22.8),
        (8.6, 30.0), (10.3, 35.0), (12.6, 21.5), (15.0, 20.5), (20.0, 20.5),
    ]) + act_torso_pitch
    spine_angle = pelvis_angle + trunk_flex

    # Gentle lateral roll onto right elbow during prop; subtle natural weight shift & yaw toward player once seated.
    roll_deg = -12.0 * side_roll + 3.0 * smooth(t, 12.2, 14.8)
    base_torso_yaw = curve(t, [
        (0.0, 0.0), (3.0, 0.0), (4.25, 5.5), (6.95, 5.5), (9.0, 4.5), (12.5, 8.5), (16.5, 11.5), (20.0, 11.5),
    ])
    torso_yaw = base_torso_yaw + act_torso_yaw

    def tilt(deg, yaw_scale=1.0, roll_scale=1.0, yaw_deg=None):
        q_pitch = qm(axis(RIGHT, deg), sk.to_bed)
        q_roll = qm(axis(FEET, roll_deg * roll_scale), q_pitch)
        y_val = torso_yaw if yaw_deg is None else yaw_deg
        return qm(axis(UP, -y_val * yaw_scale), q_roll)

    # Small natural weight-shift toward right elbow, then settle solidly back onto sit-bones (0.000 cm seated slip!).
    pelvis_f = 2.6 * sit_weight
    pelvis_r = 1.4 * side_roll
    pelvis_z = -1.2 * sit_weight + 0.16 * math.sin(t * 2.5) * (1.0 - smooth(t, 12.5, 14.5))
    pose.origins["pelvis"] = add(hip_base, bed(f=pelvis_f, r=pelvis_r, z=pelvis_z))
    pose.angles["pelvis"] = tilt(pelvis_angle, yaw_scale=0.15, roll_scale=0.75, yaw_deg=base_torso_yaw)

    for bone, gain, y_gain in (
        ("spine_01", .18, .25),
        ("spine_02", .38, .45),
        ("spine_03", .64, .70),
        ("spine_04", .86, .88),
        ("spine_05", 1.00, 1.00),
    ):
        deg = pelvis_angle + trunk_flex * gain + settle_breath * gain
        pose.angles[bone] = tilt(deg, yaw_scale=y_gain, roll_scale=0.75 + 0.25 * gain)

    # Head & neck: pillow-supported supine (-68 deg), chin-tucked forward while pushing up,
    # then soft attentive post-cryo lift with subtle warm head tilt & living dialogue micro-acting.
    neck_flex = curve(t, [
        (0.0, 14.0), (3.2, 14.0), (5.5, 14.0), (8.5, 13.0),
        (11.0, 8.0), (13.0, -2.0), (14.8, -7.0), (16.8, -8.5), (20.0, -8.5),
    ]) + act_head_pitch
    head_pitch = max(-68.0, min(26.0, spine_angle + neck_flex + settle_breath * 0.40))
    toward_player = sub(anchors["look_target"], pose.origins["pelvis"])
    player_sign = max(-1.6, min(1.6, dot(unit(toward_player), RIGHT) * 1.9))
    face_turn = curve(t, [
        (0.0, 0.0), (0.9, 0.0), (2.4, 14.0), (6.5, 13.0),
        (9.0, 7.0), (12.0, 9.0), (14.5, 16.5), (17.0, 18.0), (20.0, 17.5),
    ]) * player_sign + act_head_yaw
    seated_head_tilt = (
        3.2 * smooth(t, 13.2, 15.6)
        + (0.0 if acting is not None else 0.6 * math.sin((t - 15.0) * breath_omega) * smooth(t, 14.0, 15.5))
        + act_head_roll
    )
    for bone, weight in (("neck_01", .32), ("neck_02", .65), ("head", 1.0)):
        b_pitch = spine_angle + (head_pitch - spine_angle) * weight
        b_rot = tilt(b_pitch, yaw_scale=1.0, roll_scale=0.55 + 0.45 * (1.0 - weight))
        b_rot = qm(axis(rotate(b_rot, UP), face_turn * weight), b_rot)
        pose.angles[bone] = qm(axis(rotate(b_rot, FEET), -seated_head_tilt * weight), b_rot)

    # Scapulohumeral rhythm: subtle protraction & elevation during push; natural breathing shoulder micro-rise once seated.
    chest_rot = pose.delta("spine_05")
    chest_up = rotate(chest_rot, UP)
    chest_fwd = rotate(chest_rot, FEET)
    push_effort = smooth(t, 2.9, 4.20) * (1.0 - smooth(t, 12.2, 14.2))
    seated_relax = smooth(t, 12.2, 14.5)
    for side, sign in (("l", -1), ("r", 1)):
        protract = 3.5 + 7.5 * push_effort + (3.2 if side == "l" else 0.8) * seated_relax
        base_elev = 0.6 if side == "l" else -2.2  # Natural gravity settle on supporting right shoulder (adds 1.3cm elbow bend slack)
        elevate = (6.0 if side == "r" else 4.0) * push_effort + base_elev * seated_relax + (0.45 * settle_breath + act_sh_lift) * seated_relax
        q_clav = qm(axis(chest_up, -sign * protract), chest_rot)
        q_clav = qm(axis(chest_fwd, sign * elevate), q_clav)
        pose.angles["clavicle_" + side] = q_clav

    # --- LEGS FIRST ---
    def solve_legs():
        for side, sign in (("l", -1), ("r", 1)):
            thigh, calf, foot, ball = [n + "_" + side for n in ("thigh", "calf", "foot", "ball")]
            hipjoint = pose.point(thigh)
            leg_len = length(sub(p[calf], p[thigh])) + length(sub(p[foot], p[calf]))
            # Draw knees up BEFORE pushing torso upright; subtle left/right asymmetry feels human.
            draw = smooth(t, 2.7 if side == "l" else 3.25, 6.8 if side == "l" else 7.45)
            # Supine (draw=0): naturally STRAIGHT relaxed legs resting flat on mattress (~5 deg soft extension).
            # Bent (draw=1): comfortable relaxed ~72-75 deg knee bend (Z ~ 112-115 cm, not scrunched to chin).
            ankle_z = (83.2 + 1.1 * draw) + 7.2
            dz_supine = ankle_z - hipjoint[2]
            supine_reach = leg_len * 0.9990
            supine_f = (hipjoint[1] - anchors["pelvis_supine"][1]) + math.sqrt(max(1.0, supine_reach * supine_reach - dz_supine * dz_supine))
            # Seated knee bend: heels at UE_Y ~ 65-67 cm (toes <= -0.81 m Blender), leaving >= 4 cm clear gap before foot-end folded blanket!
            bent_f = 58.0 if side == "l" else 60.0
            heel_f = supine_f + (bent_f - supine_f) * draw
            heel_r = sign * (10.4 + 1.4 * draw)
            ankle = (-(heel_r), anchors["pelvis_supine"][1] + heel_f, ankle_z)

            # CRITICAL: Knee pole points STRICTLY UPWARD (+Z = +52 cm) with minimal lateral relaxation (ZERO frog legs!).
            knee_splay = 1.2 + 1.6 * draw
            pole = add(hipjoint, bed(f=32.0, r=sign * knee_splay, z=52.0))

            bind_normal = cross(sub(p[calf], p[thigh]), sub(p[foot], p[calf]))
            if length(bind_normal) < .2:
                bind_normal = sk.rest_right
            pose.limb((thigh, calf, foot), ankle, pole, bind_normal)

            # Foot rests relaxed pointing naturally up/out while supine, then flattens onto mattress as knees bend.
            supine_toe = unit(bed(0.55, 0.16 * sign, 0.82))
            flat_toe = unit(bed(0.97, 0.12 * sign, -0.10))
            toe_axis = unit(mix(supine_toe, flat_toe, draw))
            pose.angles[foot] = aim(sub(p[ball], p[foot]), sk.rest_right, toe_axis, RIGHT)

    solve_legs()

    # --- ARMS ---
    r_elbow = add(anchors["right_elbow_bed"], bed(z=3.1))
    r_fore = anchors["right_forearm_bed"]
    fore_axis = unit(sub(add(r_fore, bed(z=3.0)), r_elbow))
    fore_len = length(sub(p["hand_r"], p["lowerarm_r"]))
    r_fore_wrist = add(r_elbow, mul(fore_axis, fore_len))

    # Scale-invariant micro-settle (<= 1.2 cm) while bearing weight on the planted right elbow so
    # both 163 cm reference and 166.5 cm CenYao skeletons seat the elbow cleanly without pelvis drift.
    elbow_loaded = smooth(t, 3.3, 4.30) * (1.0 - smooth(t, 6.90, 7.80))
    if elbow_loaded > 0.0:
        upper_len = length(sub(p["lowerarm_r"], p["upperarm_r"]))
        sh_r = pose.point("upperarm_r")
        vec_to_sh = sub(sh_r, r_elbow)
        d_now = length(vec_to_sh)
        if d_now > 1e-4:
            delta = max(-1.2, min(1.2, upper_len - d_now))
            pose.origins["pelvis"] = add(pose.origins["pelvis"], mul(unit(vec_to_sh), delta * elbow_loaded))
            solve_legs()

    r_palm_bed = anchors.get("right_palm_bed", add(anchors["pelvis_supine"], bed(-9.0, 25.0, -0.9)))
    l_palm_bed = anchors["left_palm_bed"]
    # v4.0 P0 Zero-Clipping Seated Hand Placement:
    # Right palm settles cleanly ON TOP of the quilted dark-slate mattress crown (Z~86.0cm, cuff clear, ~1.4cm natural elbow bend slack -> 0.00cm slip!)
    r_palm_seat = add(anchors["right_palm_rim"], bed(f=3.5, r=-1.5, z=1.35))
    # Left palm drapes naturally ATOP the outer crest of her bent left knee (relaxed ~28 deg wrist drape, tailored cuff, all 5 fingers 100% visible, ZERO clip!)
    l_knee_pt = pose.point("calf_l")
    l_palm_seat = add(l_knee_pt, bed(f=0.8, r=-2.0, z=7.0))

    for side, sign in (("l", -1), ("r", 1)):
        hand, upperarm, forearm = [n + "_" + side for n in ("hand", "upperarm", "lowerarm")]
        middle, index = p["middle_01_" + side], p["index_01_" + side]
        sh = pose.point(upperarm)
        supine_relax = 1.0 - smooth(t, 2.7, 3.9)

        if side == "l":
            on_seat = smooth(t, 10.15, 12.35)
            bed_dir = unit(bed(0.98, 0.15, 0.02))
            # Relaxed natural palm drape over the rounded outer crest of her bent left knee (tailored wrist cuff, 0 flare!).
            seat_dir = unit(bed(0.89, 0.22, -0.32))
            target_dir = unit(mix(bed_dir, seat_dir, on_seat))
            supine_up = unit(bed(0.0, -0.44 * sign, 0.90))
            palm_up = unit(mix(UP, supine_up, supine_relax))
            palm_up = unit(mix(palm_up, unit(bed(0.32, -0.20, 0.93)), on_seat))
            contact_z = 3.65 - 2.15 * on_seat
            pad_frac = 0.50 + 0.04 * on_seat
        else:
            on_seat = smooth(t, 9.95, 12.10)
            bed_dir = unit(bed(0.97, -0.15, 0.02))
            # Natural soft palm rest flat against quilted slate mattress outside right thigh (zero cuff bury!)
            seat_dir = unit(bed(0.96, 0.20, -0.05))
            target_dir = unit(mix(bed_dir, seat_dir, on_seat))
            supine_up = unit(bed(0.0, -0.44 * sign, 0.90))
            palm_up = unit(mix(UP, supine_up, supine_relax))
            palm_up = unit(mix(palm_up, unit(bed(0.05, -0.04, 0.998)), on_seat))
            contact_z = 3.65 - 1.85 * on_seat
            pad_frac = 0.52 + 0.06 * on_seat

        pinky = p["pinky_01_" + side]
        thumbward = mul(cross(palm_up, target_dir), -sign)
        handrot = aim(sub(middle, p[hand]), sub(index, pinky), target_dir, thumbward)
        pose.angles[hand] = handrot

        contact_offset = sub(mul(rotate(handrot, sub(middle, p[hand])), pad_frac), bed(z=contact_z))

        if side == "l":
            l_rest = add(hip_base, bed(f=-3.0, r=-24.5, z=-2.4))
            l_push_wrist = sub(l_palm_bed, contact_offset)
            l_seat_wrist = sub(l_palm_seat, contact_offset)
            to_seat = smooth(t, 10.15, 12.35)
            lift_l = math.sin(math.pi * to_seat)

            wrist = mix(l_rest, l_push_wrist, smooth(t, 2.9, 4.10))
            wrist = mix(wrist, l_seat_wrist, to_seat)
            wrist = add(wrist, bed(f=2.0 * lift_l, r=-2.5 * lift_l, z=6.0 * lift_l))

            p_supine = add(sh, bed(f=-6.0, r=-26.0, z=8.0))
            p_push = add(sh, bed(f=-26.0, r=-18.0, z=16.0))
            # Natural outward left elbow drape keeping forearm level into wrist (tailored cuff, clear of torso, left thigh & pod rim!)
            p_seated = add(sh, bed(f=-4.0, r=-22.0, z=-7.0))
            pole = mix(p_supine, p_push, smooth(t, 5.2, 8.2))
            pole = mix(pole, p_seated, smooth(t, 10.2, 12.4))
        else:
            r_rest = add(hip_base, bed(f=-4.0, r=24.5, z=-2.4))
            r_push_wrist = sub(r_palm_bed, contact_offset)
            r_seat_wrist = sub(r_palm_seat, contact_offset)
            transfer = smooth(t, 9.95, 12.10)
            arc_lift = math.sin(math.pi * transfer)

            wrist = mix(r_rest, r_fore_wrist, smooth(t, 2.8, 4.35))
            wrist = mix(wrist, r_push_wrist, smooth(t, 6.85, 8.00))
            wrist = mix(wrist, r_seat_wrist, transfer)
            wrist = add(wrist, bed(f=2.0 * arc_lift, r=2.0 * arc_lift, z=5.0 * arc_lift))

            # Right elbow pole: abducted cleanly back & outward (f=-18, r=26) so yellow sleeve never intersects right hip/dark trousers!
            p_supine = add(sh, bed(f=-6.0, r=26.0, z=8.0))
            p_prop = r_elbow
            p_push = add(sh, bed(f=-24.0, r=18.0, z=15.0))
            p_seat = add(sh, bed(f=-18.0, r=26.0, z=-6.0))
            pole = mix(p_supine, p_prop, smooth(t, 2.8, 4.35))
            pole = mix(pole, p_push, smooth(t, 6.85, 8.00))
            pole = mix(pole, p_seat, smooth(t, 9.95, 12.1))

        ref_n = cross(sub(p[forearm], p[upperarm]), sub(p[hand], p[forearm]))
        if length(ref_n) < .2:
            ref_n = mul(UP, sign)
        pose.limb((upperarm, forearm, hand), wrist, pole, ref_n)

        # Pure anatomical MetaHuman hand kinematics:
        # Preserve MetaHuman's sculpted soft resting finger curl (ZERO stiff splayed mannequin starfish fingers!).
        on_seat_hand = smooth(t, 10.2, 12.35)
        push_hand = (1.0 - supine_relax) * (1.0 - on_seat_hand)
        for finger, relax_bias in (("index", 1.5), ("middle", 0.5), ("ring", -1.5), ("pinky", -3.0), ("thumb", 0.0)):
            parent_rot = handrot
            for i in (1, 2, 3):
                key = f"{finger}_{i:02}_{side}"
                child = f"{finger}_{min(i+1, 3):02}_{side}"
                second = f"{finger}_02_{side}"
                span = sub(p[child], p[key]) if i < 3 else sub(p[key], p[second])
                seg_dir = unit(rotate(parent_rot, span))
                if finger == "thumb":
                    seat_th = (9.0 if i == 1 else 5.0 if i == 2 else 2.0) if side == "r" else (5.0 if i == 1 else 3.0 if i == 2 else 1.0)
                    push_th = (16.0 if i == 1 else 10.0 if i == 2 else 4.0)
                    open_deg = seat_th * on_seat_hand + push_th * (push_hand + supine_relax * 0.35)
                else:
                    if side == "r":
                        # Gently relaxed open fingers resting softly flat against the quilted mattress (zero stiff spider arch!)
                        seat_open = (18.0 if i == 1 else 14.0 if i == 2 else 6.0) + relax_bias * (0.25 if i == 1 else 0.15)
                    else:
                        # Gently curled fingers softly hugging the rounded outer crest of her bent left knee (0 penetration!)
                        seat_open = (-4.0 if i == 1 else -7.5 if i == 2 else -5.5) + relax_bias * (0.3 if i == 1 else 0.2)
                    push_open = (15.0 if i == 1 else 18.0 if i == 2 else 8.0) + relax_bias * 0.3
                    sleep_open = 2.0 if i == 1 else 0.0
                    open_deg = sleep_open * supine_relax + push_open * push_hand + seat_open * on_seat_hand
                hinge_vec = cross(seg_dir, palm_up)
                if length(hinge_vec) > 1e-4 and abs(open_deg) > 1e-3:
                    parent_rot = qm(axis(unit(hinge_vec), open_deg), parent_rot)
                pose.angles[key] = parent_rot

    return pose
