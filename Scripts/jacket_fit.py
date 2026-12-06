"""Garment fitting in the skeletal mesh's component-space centimetres."""
from collections import defaultdict
import math
from awakening_pose import add, sub, mul, dot, cross, length, unit, smooth


def frames(p):
    """Build true anatomical cage segments (using hip_mid & sh_mid instead of offset sacrum pelvis)."""
    left = unit(sub(p["upperarm_l"], p["upperarm_r"]))
    hip_mid = mul(add(p["thigh_l"], p["thigh_r"]), 0.5)
    sh_mid = mul(add(p["upperarm_l"], p["upperarm_r"]), 0.5)
    mid_torso = mul(add(hip_mid, sh_mid), 0.5)
    hip_span = length(sub(p["thigh_l"], p["thigh_r"]))
    sh_span = length(sub(p["upperarm_l"], p["upperarm_r"]))
    forward = unit(cross(left, sub(hip_mid, p["neck_01"])))

    def segment(a_pt, b_pt, guide, width_ref):
        v = sub(b_pt, a_pt)
        axis = unit(v)
        radial = unit(sub(guide, mul(axis, dot(guide, axis))))
        return a_pt, axis, radial, cross(axis, radial), length(v), width_ref

    result = [
        segment(hip_mid, mid_torso, left, 0.55 * hip_span + 0.45 * sh_span),
        segment(mid_torso, sh_mid, left, sh_span),
        segment(sh_mid, p["neck_01"], left, sh_span),
    ]
    for s in ("_l", "_r"):
        palm = sub(p["index_01" + s], p["pinky_01" + s])
        result.extend((
            segment(p["upperarm" + s], p["lowerarm" + s], forward, sh_span),
            segment(p["lowerarm" + s], p["hand" + s], palm, sh_span),
            segment(p["hand" + s], p["middle_01" + s], palm, sh_span),
        ))
    for s in ("_l", "_r"):
        result.extend((
            segment(p["thigh" + s], p["calf" + s], left, hip_span),
            segment(p["calf" + s], p["foot" + s], left, hip_span),
        ))
    return result


def align(p, source, target):
    scores, mapped = [], []
    for i, (a, b) in enumerate(zip(source, target)):
        offset = sub(p, a[0])
        h = dot(offset, a[1])
        nearest = add(a[0], mul(a[1], max(0.0, min(a[4], h))))
        distance = math.dist(p, nearest)
        # Wider smooth torso influence; localized limb influence.
        scores.append((1.0 + (distance / (10.0 if i < 3 else 5.5)) ** 2) ** -3)
        moved = add(b[0], mul(b[1], h * b[4] / a[4]))
        # Proportional cross-section scale (e.g. 0.886 on slimmer MetaHuman shoulders/arms, 0.988 on hips).
        r_scale = max(0.85, min(1.06, b[5] / max(a[5], 1e-4)))
        mapped.append(add(moved, add(
            mul(b[2], dot(offset, a[2]) * r_scale),
            mul(b[3], dot(offset, a[3]) * r_scale),
        )))
    total = sum(scores)
    return tuple(sum(w * x for w, x in zip(scores, axis)) / total for axis in zip(*mapped)), sum(scores[3:9]) > 0.5 * total


def neighbours(count, triangles):
    adj = [set() for _ in range(count)]
    for a, b, c in triangles:
        adj[a].update((b, c))
        adj[b].update((c, a))
        adj[c].update((a, b))
    return adj


def tailoring_layer(green):
    if not math.isfinite(green):
        raise ValueError("Invalid Tailoring green channel")
    if green > .85:
        return "sleeve"
    if green > .65:
        return "overlay"
    if green > .40:
        return "bib"
    if green > .15:
        return "trousers"
    return "shell"


class FitLandmarks:
    def __init__(self, bones):
        self.pelvis_z = bones["pelvis"][2]
        self.leg_boundary = bones["pelvis"][2] + 1.5
        self.spine_z = bones["spine_05"][2]
        self.elbows = (bones["lowerarm_l"], bones["lowerarm_r"])

    def elbow_distance(self, point):
        return min(math.dist(point, joint) for joint in self.elbows)


def clearance_band(layer, point, landmarks):
    """Minimum body-clearance floors only on outer garments (no inward shrink-wrap into groin/spine hollows)."""
    if layer == "sleeve":
        t = max(0., min(1., (9. - landmarks.elbow_distance(point)) / 4.))
        weight = t * t * (3. - 2. * t)
        return 1.00 + .28 * weight, 1.12 + .28 * weight, math.inf
    if layer == "overlay":
        # Positioned via rigid-thickness displacement transfer from shell/sleeve; floor only prevents skin touch.
        return 1.15, 1.28, math.inf
    if layer == "shell":
        return 1.32, 1.44, math.inf
    if layer == "bib":
        return .55, .68, .98
    if layer == "trousers":
        if point[2] >= landmarks.leg_boundary:
            return .50, .62, 1.08
        u = smooth(landmarks.leg_boundary - point[2], 0., 8.)
        return .50 + .35 * u, .62 + .38 * u, math.inf
    raise ValueError(f"Unknown garment layer {layer!r}")


def verify_clearance(points, layers, landmarks, nearest, stats, tol=1e-5):
    samples = {layer: [] for layer in ("sleeve", "overlay", "shell", "bib", "trousers")}
    trouser_bands = {"waist": [], "legs": []}
    elbow_core = []
    elbow_blend = []
    violations = []
    for i, (point, layer) in enumerate(zip(points, layers)):
        q, n = nearest(point)
        distance = dot(sub(point, q), n)
        floor, _, cap = clearance_band(layer, point, landmarks)
        if not math.isfinite(distance) or not floor - tol <= distance <= cap + tol:
            violations.append((i, layer, distance, floor, cap))
        samples[layer].append(distance)
        if layer == "sleeve":
            radius = landmarks.elbow_distance(point)
            if radius <= 5.:
                elbow_core.append(distance)
            elif radius < 9.:
                elbow_blend.append(distance - floor)
        if layer == "trousers":
            trouser_bands["waist" if point[2] >= landmarks.leg_boundary else "legs"].append(distance)
    if any(not distances for distances in samples.values()):
        raise ValueError(f"Missing garment layers: {[k for k, v in samples.items() if not v]}")
    if not all(trouser_bands.values()):
        raise ValueError("Trousers must span the waist and legs")
    if not elbow_core or not elbow_blend:
        raise ValueError("Sleeves must cover the elbow crease and its transition")
    stats.update(
        elbow_crease_vertices=len(elbow_core),
        elbow_crease_min_cm=min(elbow_core),
        elbow_transition_vertices=len(elbow_blend),
        elbow_transition_min_margin_cm=min(elbow_blend),
        trousers={k: dict(vertices=len(v), min_cm=min(v), max_cm=max(v)) for k, v in trouser_bands.items()},
        vertex_count=len(points),
        min_clearance_cm=min(min(d) for d in samples.values()),
        sleeve_min_clearance_cm=min(samples["sleeve"]),
        penetrated_vertex_count=sum(d < 0 for ds in samples.values() for d in ds),
        layers={k: dict(vertices=len(v), min_cm=min(v), max_cm=max(v)) for k, v in samples.items()},
    )
    if violations:
        raise ValueError(f"{len(violations)} garment clearances failed, first: {violations[:3]}")
    bad_tr = [(i, p) for i, (p, l) in enumerate(zip(points, layers))
              if l == "trousers" and (abs(p[0]) > 28.0 or abs(p[1]) > 24.0)]
    if bad_tr:
        raise ValueError(f"Trouser vertex explosion detected ({len(bad_tr)} verts), first: {bad_tr[:3]}")


def enforce(points, layers, landmarks, adj, nearest, stats):
    """Smooth low-frequency displacement field on base garments + rigid-thickness transfer onto 3D overlays."""
    aligned = list(points)

    def project(p, layer):
        for _ in range(48):
            q, n = nearest(p)
            clearance = dot(sub(p, q), n)
            if not math.isfinite(clearance):
                raise ValueError("Non-finite body clearance")
            floor, target, cap = clearance_band(layer, p, landmarks)
            if floor <= clearance <= cap:
                break
            p = add(p, mul(n, target - clearance))
        return p

    # 1) Base garment layers (bib, trousers, sleeve, shell): minimal floor push -> smooth displacement field delta.
    deltas = [(0., 0., 0.)] * len(aligned)
    for i, (p, layer) in enumerate(zip(aligned, layers)):
        if layer == "overlay":
            continue
        p_raw = project(p, layer)
        deltas[i] = sub(p_raw, p)

    # Smooth the displacement vector field (not the vertex positions!) to preserve crisp seams & bridge hollows.
    for _ in range(12):
        next_deltas = list(deltas)
        for i, layer in enumerate(layers):
            if layer == "overlay":
                continue
            nbrs = adj[i]
            if not nbrs:
                raise ValueError(f"Unreferenced garment vertex {i}")
            avg = tuple(sum(deltas[j][k] for j in nbrs) / len(nbrs) for k in range(3))
            next_deltas[i] = tuple(0.65 * deltas[i][k] + 0.35 * avg[k] for k in range(3))
        deltas = next_deltas

    fitted = list(aligned)
    for i, layer in enumerate(layers):
        if layer == "overlay":
            continue
        fitted[i] = project(add(aligned[i], deltas[i]), layer)

    # One gentle tangential polish pass on base layers only.
    base_polished = list(fitted)
    for i, layer in enumerate(layers):
        if layer == "overlay":
            continue
        q, n = nearest(fitted[i])
        nbrs = adj[i]
        mean = tuple(sum(fitted[j][k] for j in nbrs) / len(nbrs) for k in range(3))
        d = sub(mean, fitted[i])
        tang = sub(d, mul(n, dot(d, n)))
        base_polished[i] = project(add(fitted[i], mul(tang, 0.06)), layer)
    fitted = base_polished

    # 2) Rigid-thickness displacement transfer for ALL 3D overlay panels (pockets, lapels, collar, elbow pads, cuffs):
    # Each overlay vertex rides along the smooth local displacement of shell/sleeve right beneath it.
    cell_sz = 3.0
    grid = defaultdict(list)
    for i, layer in enumerate(layers):
        if layer in ("shell", "sleeve"):
            p0 = aligned[i]
            key = (math.floor(p0[0] / cell_sz), math.floor(p0[1] / cell_sz), math.floor(p0[2] / cell_sz))
            grid[key].append((p0, sub(fitted[i], p0)))

    for i, layer in enumerate(layers):
        if layer != "overlay":
            continue
        p0 = aligned[i]
        cx, cy, cz = math.floor(p0[0] / cell_sz), math.floor(p0[1] / cell_sz), math.floor(p0[2] / cell_sz)
        wsum = 0.0
        dsum = [0.0, 0.0, 0.0]
        for rad in (2, 4):
            for x in range(cx - rad, cx + rad + 1):
                for y in range(cy - rad, cy + rad + 1):
                    for z in range(cz - rad, cz + rad + 1):
                        bucket = grid.get((x, y, z))
                        if not bucket:
                            continue
                        for bp, bd in bucket:
                            d2 = (p0[0] - bp[0]) ** 2 + (p0[1] - bp[1]) ** 2 + (p0[2] - bp[2]) ** 2
                            if d2 > (rad * cell_sz) ** 2:
                                continue
                            w = math.exp(-d2 / 1.2)
                            wsum += w
                            dsum[0] += w * bd[0]
                            dsum[1] += w * bd[1]
                            dsum[2] += w * bd[2]
            if wsum > 1e-6:
                break
        transfer = (dsum[0] / wsum, dsum[1] / wsum, dsum[2] / wsum) if wsum > 1e-6 else (0.0, 0.0, 0.0)
        moved = add(p0, transfer)
        _, n_out = nearest(moved)
        fitted[i] = project(add(moved, mul(n_out, 0.34)), "overlay")

    verify_clearance(fitted, layers, landmarks, nearest, stats)
    return fitted
